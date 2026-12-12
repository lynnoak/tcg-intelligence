"""Normalized structural paths and concrete JSON Pointer locators."""

import json
from collections.abc import Iterable
from enum import Enum
from typing import Literal, TypedDict


class ArrayStep(Enum):
    """A normalized step over every element of an array."""

    EACH = "each"


EACH = ArrayStep.EACH
type JsonPath = tuple[str | ArrayStep, ...]


class FieldToken(TypedDict):
    field: str


class EachToken(TypedDict):
    each: Literal[True]


def serialize_path(path: JsonPath) -> list[FieldToken | EachToken]:
    """Serialize a normalized path without conflating field and array steps."""
    return [{"each": True} if step is EACH else {"field": step} for step in path]


def display_path(path: JsonPath) -> str:
    """Render a structural path with unambiguous quoted object fields."""
    return "$" + "".join("[*]" if step is EACH else f"[{json.dumps(step)}]" for step in path)


def path_sort_key(path: JsonPath) -> tuple[tuple[int, str], ...]:
    """Order fields lexically before wildcard steps at the same prefix."""
    return tuple((1, "") if step is EACH else (0, step) for step in path)


def json_pointer(steps: Iterable[str | int] = ()) -> str:
    """Build a concrete pointer from object keys and nonnegative array indexes."""
    parts = []
    for step in steps:
        if type(step) is int and step >= 0:
            parts.append(str(step))
        elif isinstance(step, str):
            parts.append(step.replace("~", "~0").replace("/", "~1"))
        else:
            raise ValueError("JSON Pointer steps must be strings or nonnegative integer indexes")
    return "".join(f"/{part}" for part in parts)
