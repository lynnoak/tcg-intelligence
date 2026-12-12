"""Single-pass structural discovery for explicitly supplied JSON roots."""

import math
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field

from .paths import EACH, JsonPath, path_sort_key
from .reports import (
    BlockedBranch,
    BlockedCause,
    CollectionSummary,
    DiscoveryResult,
    LimitEvent,
    LimitName,
    MissingnessProfile,
    NativeType,
    PathOrigin,
    SchemaField,
)


class InvalidJsonRecord(ValueError):
    """A parsed record contains an unsupported or cyclic value."""


@dataclass(frozen=True, slots=True)
class InputRecord:
    """An explicit root with opaque caller context excluded from all reports."""

    value: object = field(repr=False)
    provenance: object = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class DiscoveryLimits:
    """Engineering ceilings for one discovery pass."""

    max_depth: int = 32
    max_paths: int = 10_000
    max_records: int = 100_000
    max_nodes: int = 5_000_000

    def __post_init__(self) -> None:
        for name in ("max_depth", "max_paths", "max_records", "max_nodes"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")


_TYPES: dict[type, NativeType] = {
    type(None): "null",
    bool: "boolean",
    int: "integer",
    float: "number",
    str: "string",
    dict: "object",
    list: "array",
}


@dataclass(slots=True)
class _Containers:
    empty: int = 0
    smallest: int | None = None
    largest: int = 0
    total_size: int = 0
    root_count: int = 0
    last_root: int = 0

    def add(self, size: int, root: int) -> None:
        self.empty += size == 0
        self.smallest = size if self.smallest is None else min(self.smallest, size)
        self.largest = max(self.largest, size)
        self.total_size += size
        if self.last_root != root:
            self.last_root = root
            self.root_count += 1


@dataclass(slots=True)
class _Node:
    histogram: Counter[NativeType] = field(default_factory=Counter)
    count: int = 0
    root_count: int = 0
    last_root: int = 0
    objects: _Containers = field(default_factory=_Containers)
    arrays: _Containers = field(default_factory=_Containers)

    def observe(self, kind: NativeType, value: object, root: int) -> None:
        self.histogram[kind] += 1
        self.count += 1
        if self.last_root != root:
            self.last_root = root
            self.root_count += 1
        if isinstance(value, dict):
            self.objects.add(len(value), root)
        elif isinstance(value, list):
            self.arrays.add(len(value), root)

    def collections(self) -> tuple[CollectionSummary, ...]:
        summaries = []
        for kind, sizes in (("object", self.objects), ("array", self.arrays)):
            if sizes.smallest is not None:
                summaries.append(
                    CollectionSummary(
                        kind,
                        self.histogram[kind],
                        sizes.empty,
                        sizes.smallest,
                        sizes.largest,
                        sizes.total_size,
                    )
                )
        return tuple(summaries)


class _LimitReached(Exception):
    def __init__(self, event: LimitEvent) -> None:
        self.event = event


def _check_limit(name: LimitName, ceiling: int, attempted: int) -> None:
    if attempted > ceiling:
        raise _LimitReached(LimitEvent(name, ceiling, attempted))


def _children(value: dict | list, path: JsonPath) -> Iterator[tuple[JsonPath, object]]:
    if isinstance(value, dict):
        for key, child in value.items():
            if type(key) is not str:
                raise InvalidJsonRecord("JSON object keys must be strings")
            yield (*path, key), child
    else:
        child_path = (*path, EACH)
        for child in value:
            yield child_path, child


class _Discovery:
    def __init__(self, limits: DiscoveryLimits) -> None:
        self.limits = limits
        self.nodes: dict[JsonPath, _Node] = {}
        self.expected: set[JsonPath] = set()
        self.roots = 0
        self.visited = 0

    def _node(self, path: JsonPath) -> _Node:
        node = self.nodes.get(path)
        if node is None:
            _check_limit("max_paths", self.limits.max_paths, len(self.nodes) + 1)
            self.nodes[path] = node = _Node()
        return node

    def add_expectations(self, paths: Iterable[JsonPath]) -> None:
        for path in paths:
            if not isinstance(path, tuple) or any(
                type(step) is not str and step is not EACH for step in path
            ):
                raise ValueError("Expected paths must be tuples of string keys and EACH")
            _check_limit("max_depth", self.limits.max_depth, len(path))
            for depth in range(len(path) + 1):
                self._node(path[:depth])
            self.expected.add(path)

    def walk(
        self,
        value: object,
        observe: Callable[[JsonPath, NativeType, object], None] | None = None,
    ) -> None:
        _check_limit("max_records", self.limits.max_records, self.roots + 1)
        self.roots += 1
        active: set[int] = set()
        stack: list[tuple[int | None, Iterator[tuple[JsonPath, object]]]] = [
            (None, iter((((), value),)))
        ]
        while stack:
            container, siblings = stack[-1]
            item = next(siblings, None)
            if item is None:
                stack.pop()
                if container is not None:
                    active.remove(container)
                continue
            path, current = item
            _check_limit("max_depth", self.limits.max_depth, len(path))
            _check_limit("max_nodes", self.limits.max_nodes, self.visited + 1)
            kind = _TYPES.get(type(current))
            if kind is None or (isinstance(current, float) and not math.isfinite(current)):
                raise InvalidJsonRecord("Unsupported JSON value or non-finite number")
            if isinstance(current, (list, dict)):
                identity = id(current)
                if identity in active:
                    raise InvalidJsonRecord("Cyclic JSON record")
                active.add(identity)
                stack.append((identity, _children(current, path)))
            self._node(path).observe(kind, current, self.roots)
            self.visited += 1
            if observe is not None:
                observe(path, kind, current)

    def finish(self, event: LimitEvent | None) -> DiscoveryResult:
        complete = event is None
        schema = []
        missingness = []
        blocked: dict[JsonPath, tuple[BlockedBranch, ...]] = {}
        for path in sorted(self.nodes, key=path_sort_key):
            node = self.nodes[path]
            profile = self._missingness(path, node, blocked, complete)
            blocked[path] = profile.blocked_branches
            expected = path in self.expected
            if node.count or expected:
                origin: PathOrigin = "expected_only"
                if node.count:
                    origin = "observed_and_expected" if expected else "observed"
                schema.append(
                    SchemaField(
                        path,
                        origin,
                        tuple(
                            (kind, node.histogram[kind])
                            for kind in _TYPES.values()
                            if node.histogram[kind]
                        ),
                        node.count,
                        node.root_count,
                        node.collections(),
                        complete,
                    )
                )
                missingness.append(profile)
        return DiscoveryResult(tuple(schema), tuple(missingness), self.roots, self.visited, event)

    def _missingness(
        self,
        path: JsonPath,
        node: _Node,
        inherited: dict[JsonPath, tuple[BlockedBranch, ...]],
        complete: bool,
    ) -> MissingnessProfile:
        unit = "root_record"
        opportunities = reached_roots = node.count
        branches: tuple[BlockedBranch, ...] = ()
        if path:
            parent_path = path[:-1]
            parent = self.nodes[parent_path]
            array_step = path[-1] is EACH
            unit = "array_element" if array_step else "object_member"
            kind = "array" if array_step else "object"
            sizes = parent.arrays if array_step else parent.objects
            opportunities = sizes.total_size if array_step else parent.histogram[kind]
            reached_roots = sizes.root_count
            if complete:
                missing_parent = _absent_at(parent_path, parent, self.nodes)
                null_parent = parent.histogram["null"]
                causes: tuple[tuple[BlockedCause, int], ...] = (
                    ("missing_ancestor", missing_parent),
                    ("null_ancestor", null_parent),
                    ("wrong_container", parent.count - null_parent - parent.histogram[kind]),
                    ("empty_array", sizes.empty if array_step else 0),
                )
                branches = inherited[parent_path] + tuple(
                    BlockedBranch(parent_path, cause, count) for cause, count in causes if count
                )
        nulls = node.histogram["null"]
        non_nulls = node.count - nulls
        return MissingnessProfile(
            path,
            unit,
            self.roots,
            reached_roots,
            node.root_count,
            reached_roots / self.roots if complete and self.roots else None,
            opportunities if complete else None,
            opportunities - node.count if complete else None,
            nulls,
            non_nulls,
            node.count / opportunities if complete and opportunities else None,
            non_nulls / opportunities if complete and opportunities else None,
            node.objects.empty,
            node.arrays.empty,
            branches,
            complete,
        )


def _absent_at(path: JsonPath, node: _Node, nodes: dict[JsonPath, _Node]) -> int:
    if not path or path[-1] is EACH:
        return 0
    return nodes[path[:-1]].histogram["object"] - node.count


def discover_schema(
    records: Iterable[object],
    *,
    expected_paths: Iterable[JsonPath] = (),
    limits: DiscoveryLimits = DiscoveryLimits(),
) -> DiscoveryResult:
    """Profile each supplied item as one root, including arrays and scalar values.

    Optional InputRecord wrappers carry caller context without exporting it.
    A limit stops traversal and suppresses absence counts and ratios globally.
    Invalid visited values raise InvalidJsonRecord instead of yielding a report.
    """
    return _discover(records, expected_paths, limits)


def _discover(
    records: Iterable[object],
    expected_paths: Iterable[JsonPath],
    limits: DiscoveryLimits,
    observe: Callable[[JsonPath, NativeType, object], None] | None = None,
) -> DiscoveryResult:
    discovery, event = _scan(records, expected_paths, limits, observe)
    return discovery.finish(event)


def _scan(
    records: Iterable[object],
    expected_paths: Iterable[JsonPath],
    limits: DiscoveryLimits,
    observe: Callable[[JsonPath, NativeType, object], None] | None = None,
    finish_record: Callable[[object], None] | None = None,
) -> tuple[_Discovery, LimitEvent | None]:
    discovery = _Discovery(limits)
    event = None
    try:
        discovery.add_expectations(expected_paths)
        for record in records:
            value = record.value if isinstance(record, InputRecord) else record
            discovery.walk(value, observe)
            if finish_record is not None:
                finish_record(value)
    except _LimitReached as error:
        event = error.event
    return discovery, event
