"""Strict, bounded parsing for offline JSON inputs."""

import json
import math
import re
from typing import Any


class StrictJsonError(ValueError):
    """Input could not be decoded as strict JSON."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise StrictJsonError("Duplicate JSON object key")
        result[key] = value
    return result


def _finite_number(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise StrictJsonError("Non-finite JSON number")
    return value


_STRUCTURAL_CHARACTERS = re.compile(r'["\\\[\]{}]')


def _check_nesting(text: str, max_nesting: int) -> None:
    nesting = 0
    in_string = False
    escaped_position = -1
    for token in _STRUCTURAL_CHARACTERS.finditer(text):
        symbol = token[0]
        if token.start() == escaped_position:
            continue
        if symbol == '"':
            in_string = not in_string
        elif in_string:
            if symbol == "\\":
                escaped_position = token.start() + 1
        elif symbol in "[{":
            nesting += 1
            if nesting > max_nesting:
                raise StrictJsonError("JSON nesting exceeds max_nesting")
        elif symbol in "]}":
            nesting -= 1


def strict_json_loads(
    data: str | bytes,
    *,
    max_bytes: int = 16 * 1024 * 1024,
    max_nesting: int = 128,
) -> Any:
    """Decode one UTF-8 JSON value with a byte ceiling and safe errors."""
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer")
    if type(max_nesting) is not int or max_nesting < 0:
        raise ValueError("max_nesting must be a nonnegative integer")
    if not isinstance(data, (str, bytes)):
        raise StrictJsonError("JSON input must be text or UTF-8 bytes")
    if len(data) > max_bytes:
        raise StrictJsonError("JSON input exceeds max_bytes")
    try:
        encoded = data.encode("utf-8") if isinstance(data, str) else data
        if len(encoded) > max_bytes:
            raise StrictJsonError("JSON input exceeds max_bytes")
        text = encoded.decode("utf-8")
        _check_nesting(text, max_nesting)
        return json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=_finite_number,
            parse_float=_finite_number,
        )
    except StrictJsonError:
        raise
    except UnicodeError:
        pass
    except RecursionError:
        raise StrictJsonError("JSON nesting exceeds parser capacity") from None
    except json.JSONDecodeError as error:
        raise StrictJsonError(
            f"Invalid JSON at line {error.lineno}, column {error.colno}"
        ) from None
    except ValueError:
        raise StrictJsonError("JSON number exceeds parser capacity") from None
    raise StrictJsonError("JSON input must be valid UTF-8")
