"""Data-binding layer (prop): agnostic access to dicts and plain objects.

This module has zero Pyglet dependency and never mutates application data
with UI state.
"""

import math
from typing import Any


def get_prop(data: Any, key: str) -> Any:
    """Read property ``key`` from a dict or a plain Python object."""
    if isinstance(data, dict):
        return data[key]
    return getattr(data, key)


def set_prop(data: Any, key: str, value: Any) -> None:
    """Write property ``key`` on a dict or a plain Python object."""
    if isinstance(data, dict):
        data[key] = value
    else:
        setattr(data, key, value)


def default_label(key: str) -> str:
    """Convert a snake_case key into a readable label without altering case."""
    return key.replace('_', ' ').strip()


def resolve_widget(value: Any, widget: str | None = None) -> str:
    """Determine the widget kind from an explicit override or value type."""
    if widget is not None:
        return widget
    if isinstance(value, bool):
        return 'toggle'
    if isinstance(value, int):
        return 'int'
    if isinstance(value, float):
        return 'float'
    if isinstance(value, str):
        return 'str'
    if isinstance(value, (list, tuple)) and 2 <= len(value) <= 4:
        if all(isinstance(v, (int, float)) and not isinstance(v, bool)
               for v in value):
            return 'vec'
    raise TypeError(
        f'Unsupported property type {type(value).__name__!r}; '
        "pass widget='...' explicitly."
    )


def clamp_value(
    value: int | float,
    min_val: int | float | None,
    max_val: int | float | None,
) -> int | float:
    """Clamp a numeric value to optional inclusive bounds."""
    if min_val is not None and value < min_val:
        value = min_val
    if max_val is not None and value > max_val:
        value = max_val
    return value


def parse_number(
    raw: str,
    is_int: bool,
    min_val: int | float | None = None,
    max_val: int | float | None = None,
) -> int | float | None:
    """Parse a user-typed numeric string, returning None on invalid input."""
    text = raw.strip()
    if not text:
        return None
    try:
        raw_float = float(text)
    except ValueError:
        return None
    if not math.isfinite(raw_float):
        return None
    parsed: int | float = int(round(raw_float)) if is_int else raw_float
    clamped = clamp_value(parsed, min_val, max_val)
    return int(round(clamped)) if is_int else float(clamped)


def format_number(
    value: int | float,
    is_int: bool,
    precision: int = 2,
) -> str:
    """Format an int or float for compact numeric field display."""
    if is_int:
        return str(int(round(value)))
    return f'{float(value):.{precision}f}'
