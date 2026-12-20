"""Data-binding layer (prop): agnostic access to dicts and plain objects.

This module has zero Pyglet dependency and never mutates application data
with UI state.
"""

from decimal import Decimal, InvalidOperation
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


def nudge_number_text(
    raw: str,
    caret_pos: int,
    direction: int,
    is_int: bool,
    min_val: int | float | None = None,
    max_val: int | float | None = None,
    max_decimals: int = 8,
) -> tuple[str, int, int | float] | None:
    """Nuke-style increment/decrement of the decimal place after caret_pos

    Always targets the digit after the caret (skipping '.' or '-'). At the
    end of a float, nudges the next implicit decimal place and appends it.
    Returns (new_text, new_caret_pos, numeric_value) or None if raw is not a
    valid finite number.
    """
    lead = len(raw) - len(raw.lstrip())
    text = raw.strip()
    if not text:
        return None
    try:
        val = Decimal(text)
    except InvalidOperation:
        return None
    if not val.is_finite():
        return None
    if 'e' in text or 'E' in text:
        text = format(val, 'f')
        pos = len(text)
    else:
        pos = max(0, min(len(text), caret_pos - lead))

    dot = text.find('.')
    decimals = 0 if (is_int or dot == -1) else (len(text) - dot - 1)

    # Always pick the first digit at or after caret (never backwards on float)
    target = -1
    for i in range(pos, len(text)):
        if text[i].isdigit():
            target = i
            break

    was_int_end = False
    if target >= 0:
        if dot == -1:
            exp = (len(text) - 1) - target
        elif target < dot:
            exp = (dot - 1) - target
        else:
            exp = dot - target
        if is_int and exp < 0:
            exp = 0
    elif not is_int and decimals < max_decimals:
        decimals += 1
        exp = -decimals
    else:
        for i in range(len(text) - 1, -1, -1):
            if text[i].isdigit():
                target = i
                break
        if target < 0:
            return None
        exp = 0 if is_int else -decimals
        was_int_end = is_int

    step = Decimal(1).scaleb(exp)
    new_val = val + (step if direction >= 0 else -step)
    if min_val is not None:
        lo = Decimal(str(min_val))
        if new_val < lo:
            new_val = lo
    if max_val is not None:
        hi = Decimal(str(max_val))
        if new_val > hi:
            new_val = hi
    if new_val == 0:
        new_val = Decimal(0)

    if is_int:
        num: int | float = int(round(new_val))
        new_text = str(num)
    else:
        num = float(new_val)
        new_text = (
            f'{new_val:.{decimals}f}' if decimals > 0 else f'{new_val:.0f}'
        )

    new_dot = new_text.find('.')
    if was_int_end:
        new_pos = len(new_text)
    elif new_dot == -1:
        new_pos = len(new_text) - 1 - exp
    elif exp >= 0:
        new_pos = new_dot - 1 - exp
    else:
        new_pos = new_dot - exp
    min_pos = 1 if new_text.startswith('-') else 0
    new_pos = max(min_pos, min(len(new_text), new_pos))
    return new_text, new_pos, num


def extend_number_decimal(
    raw: str,
    caret_pos: int,
    is_int: bool,
    max_decimals: int = 8,
) -> tuple[str, int] | None:
    """Append '.0' or '0' when pressing Right at the end of a float"""
    if is_int or caret_pos != len(raw):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        val = Decimal(text)
    except InvalidOperation:
        return None
    if not val.is_finite():
        return None
    if 'e' in text or 'E' in text:
        text = format(val, 'f')
    dot = text.find('.')
    if dot == -1:
        new_text = text + '.0'
    else:
        if len(text) - dot - 1 >= max_decimals:
            return None
        new_text = text + '0'
    return new_text, len(new_text)
