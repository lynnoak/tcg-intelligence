"""Offline JSON structural discovery with no source or game dependencies."""

from .equality import ProfilingLimits
from .keys import CandidateKeys, discover_candidate_keys
from .parsing import StrictJsonError, strict_json_loads
from .paths import EACH, JsonPath, display_path, json_pointer, serialize_path
from .relationships import (
    RelationshipReport,
    RelationshipSpec,
    evaluate_relationship,
    evaluate_relationships,
)
from .reports import DiscoveryResult
from .schema import DiscoveryLimits, InputRecord, InvalidJsonRecord, discover_schema
from .statistics import FieldProfile, profile_fields

__all__ = [
    "EACH",
    "CandidateKeys",
    "DiscoveryLimits",
    "DiscoveryResult",
    "FieldProfile",
    "InputRecord",
    "InvalidJsonRecord",
    "JsonPath",
    "ProfilingLimits",
    "RelationshipReport",
    "RelationshipSpec",
    "StrictJsonError",
    "discover_candidate_keys",
    "discover_schema",
    "display_path",
    "evaluate_relationship",
    "evaluate_relationships",
    "json_pointer",
    "profile_fields",
    "serialize_path",
    "strict_json_loads",
]
