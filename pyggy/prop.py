"""Data-binding layer (prop): agnostic access to dicts and plain objects.

This module has zero Pyglet dependency and never mutates application data
with UI state.
"""

from decimal import Decimal, InvalidOperation
import json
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


def _parse_number_seq(text: str) -> list[float] | None:
    """Parse a JSON list, tuple, or comma/space-separated sequence of floats"""
    s = text.strip()
    if not s:
        return None
    try:
        parsed = json.loads(s)
    except ValueError:
        parsed = None
    if isinstance(parsed, list) and parsed:
        out: list[float] = []
        for item in parsed:
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                return None
            fv = float(item)
            if not math.isfinite(fv):
                return None
            out.append(fv)
        return out
    if (s.startswith('(') and s.endswith(')')) or (
        s.startswith('[') and s.endswith(']')
    ):
        s = s[1:-1].strip()
    tokens = s.replace(',', ' ').split()
    if not tokens:
        return None
    out = []
    for tok in tokens:
        try:
            fv = float(tok)
        except ValueError:
            return None
        if not math.isfinite(fv):
            return None
        out.append(fv)
    return out


def _parse_hex_color(text: str) -> list[float] | None:
    """Parse #RGB, #RGBA, #RRGGBB, or #RRGGBBAA into 0..1 floats"""
    s = text.strip()
    if not s.startswith('#'):
        return None
    hx = s[1:]
    if len(hx) in (3, 4):
        try:
            return [int(ch * 2, 16) / 255.0 for ch in hx]
        except ValueError:
            return None
    if len(hx) in (6, 8):
        try:
            return [
                int(hx[i:i + 2], 16) / 255.0 for i in range(0, len(hx), 2)
            ]
        except ValueError:
            return None
    return None


def format_prop_clipboard(value: Any, kind: str) -> str:
    """Format a property value as readable clipboard text"""
    if kind in ('toggle', 'checkbox'):
        return 'true' if bool(value) else 'false'
    if kind in ('vec', 'color'):
        return json.dumps(list(value))
    if kind in ('str', 'text_area', 'enum'):
        return '' if value is None else str(value)
    return str(value)


def parse_prop_clipboard(
    text: str,
    current: Any,
    kind: str,
    min_val: int | float | None = None,
    max_val: int | float | None = None,
    items: Any = None,
    editable: bool = False,
    wheel: str = 'hsv',
) -> tuple[bool, Any]:
    """Parse clipboard text into a value compatible with a prop widget"""
    if kind in ('int', 'float', 'slider'):
        is_int = (
            isinstance(current, int) and not isinstance(current, bool)
            if kind == 'slider' else (kind == 'int')
        )
        parsed = parse_number(text, is_int, min_val, max_val)
        return (True, parsed) if parsed is not None else (False, None)

    if kind in ('toggle', 'checkbox'):
        low = text.strip().lower()
        if low in ('true', '1', 'yes', 'on'):
            return True, True
        if low in ('false', '0', 'no', 'off'):
            return True, False
        return False, None

    if kind == 'text_area':
        return True, text

    if kind == 'str':
        return True, text.replace('\r\n', ' ').replace('\r', ' ').replace(
            '\n', ' ',
        )

    if kind == 'enum':
        if editable:
            return True, text.replace('\r\n', ' ').replace('\r', ' ').replace(
                '\n', ' ',
            )
        raw = text.strip()
        if not items:
            return False, None
        pairs: list[tuple[Any, str]] = []
        for it in items:
            if isinstance(it, dict):
                val = it.get('value', it.get('id', it.get('label')))
                lbl = str(it.get('label', val))
            elif isinstance(it, (tuple, list)) and len(it) >= 2:
                val, lbl = it[0], str(it[1])
            else:
                val, lbl = it, str(it)
            if val is None or lbl == '---':
                continue
            pairs.append((val, lbl))
        for val, _ in pairs:
            if val == raw or str(val) == raw:
                return True, val
        low = raw.lower()
        for val, lbl in pairs:
            if str(val).lower() == low or lbl.lower() == low:
                return True, val
        return False, None

    if kind == 'vec':
        nums = _parse_number_seq(text)
        if nums is None or len(nums) != len(current):
            return False, None
        out_vec: list[int | float] = []
        for orig, num in zip(current, nums):
            clamped = clamp_value(num, min_val, max_val)
            if isinstance(orig, int) and not isinstance(orig, bool):
                out_vec.append(int(round(clamped)))
            else:
                out_vec.append(float(clamped))
        return True, (
            tuple(out_vec) if isinstance(current, tuple) else out_vec
        )

    if kind == 'color':
        nums = _parse_hex_color(text)
        if nums is None:
            nums = _parse_number_seq(text)
        if nums is None or len(nums) not in (3, 4):
            return False, None
        count = len(current)
        if len(nums) == 3 and count >= 4:
            nums = [*nums, float(current[3])]
        elif len(nums) > count:
            nums = nums[:count]
        out_col: list[float] = []
        for idx, num in enumerate(nums):
            if idx == 3:
                num = max(0.0, min(1.0, num))
            elif wheel == 'hsv':
                num = max(0.0, num)
            out_col.append(round(num, 4))
        return True, (
            tuple(out_col) if isinstance(current, tuple) else out_col
        )

    return False, None
