"""Backend-agnostic constants, coordinate helpers, and input key codes.

Zero third-party dependencies: shared by both the Pyglet 2.x OpenGL backend
and the optional PySide QPainter backend (``pyggy.qt``).
"""

import sys
from typing import Any

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]
Color = tuple[float, float, float, float]

# Draw layer ordering (shared across OpenGL Batch Groups and QPainter)
LAYER_BG = 0
LAYER_BOX = 10
LAYER_WIDGET = 20
LAYER_WIDGET_FG = 30
LAYER_CONTENT = 40
LAYER_OVERLAY_OFFSET = 100
LAYER_OVERLAY_BG = 150
LAYER_OVERLAY_WIDGET = 160
LAYER_OVERLAY_CONTENT = 170
LAYER_TOOLTIP_BG = 180
LAYER_TOOLTIP_CONTENT = 190

# Mouse button masks (identical to pyglet.window.mouse)
MOUSE_LEFT = 1
MOUSE_MIDDLE = 2
MOUSE_RIGHT = 4

# Modifier masks (identical to pyglet.window.key)
MOD_SHIFT = 0x1
MOD_CTRL = 0x2
MOD_ALT = 0x4
MOD_COMMAND = 0x40
MOD_ACCEL = MOD_COMMAND if sys.platform == 'darwin' else MOD_CTRL
MOD_SHORTCUT_MASK = MOD_ACCEL | MOD_SHIFT | MOD_ALT

# Key symbols & text motions (identical to pyglet.window.key)
KEY_SPACE = 0x20
KEY_PLUS = 0x2B
KEY_MINUS = 0x2D
KEY_ESCAPE = 0xFF1B
KEY_ENTER = 0xFF0D
KEY_RETURN = 0xFF0D
KEY_TAB = 0xFF09
KEY_ISO_LEFT_TAB = 0xFE20
KEY_BACKSPACE = 0xFF08
KEY_DELETE = 0xFFFF
KEY_INSERT = 0xFF63
KEY_HOME = 0xFF50
KEY_LEFT = 0xFF51
KEY_UP = 0xFF52
KEY_RIGHT = 0xFF53
KEY_DOWN = 0xFF54
KEY_PAGEUP = 0xFF55
KEY_PAGEDOWN = 0xFF56
KEY_END = 0xFF57
KEY_F1 = 0xFFBE
KEY_A = 0x61
KEY_C = 0x63
KEY_V = 0x76
KEY_X = 0x78
KEY_LSHIFT = 0xFFE1
KEY_RSHIFT = 0xFFE2
KEY_LALT = 0xFFE9
KEY_RALT = 0xFFEA
KEY_LCTRL = 0xFFE3
KEY_RCTRL = 0xFFE4

MOTION_LEFT = 0xFF51
MOTION_UP = 0xFF52
MOTION_RIGHT = 0xFF53
MOTION_DOWN = 0xFF54
MOTION_BACKSPACE = 0xFF08
MOTION_DELETE = 0xFFFF
MOTION_NEXT_WORD = 0x1
MOTION_PREVIOUS_WORD = 0x2
MOTION_BEGINNING_OF_LINE = 0x3
MOTION_END_OF_LINE = 0x4
MOTION_BEGINNING_OF_FILE = 0x5
MOTION_END_OF_FILE = 0x6
MOTION_COPY = 0x7
MOTION_PASTE = 0x8

_NAMED_KEYS: dict[str, int] = {
    'space': KEY_SPACE,
    'enter': KEY_ENTER,
    'return': KEY_RETURN,
    'tab': KEY_TAB,
    'esc': KEY_ESCAPE,
    'escape': KEY_ESCAPE,
    'backspace': KEY_BACKSPACE,
    'del': KEY_DELETE,
    'delete': KEY_DELETE,
    'ins': KEY_INSERT,
    'insert': KEY_INSERT,
    'home': KEY_HOME,
    'end': KEY_END,
    'pageup': KEY_PAGEUP,
    'pagedown': KEY_PAGEDOWN,
    'left': KEY_LEFT,
    'up': KEY_UP,
    'right': KEY_RIGHT,
    'down': KEY_DOWN,
    'plus': KEY_PLUS,
    'minus': KEY_MINUS,
}
for _i in range(1, 13):
    _NAMED_KEYS[f'f{_i}'] = KEY_F1 + _i - 1

_MOD_NAMES: dict[str, int] = {
    'ctrl': MOD_ACCEL,
    'control': MOD_ACCEL,
    'cmd': MOD_ACCEL,
    'accel': MOD_ACCEL,
    'shift': MOD_SHIFT,
    'alt': MOD_ALT,
}

_SHORTCUT_CACHE: dict[str, tuple[int, int]] = {}


def parse_shortcut(combo: str) -> tuple[int, int]:
    """Parse a shortcut string like 'ctrl+s' or 'delete' into (sym, mods)."""
    key_str = combo.strip().lower()
    cached = _SHORTCUT_CACHE.get(key_str)
    if cached is not None:
        return cached

    mods = 0
    sym = 0
    if key_str == '+':
        parts = ['plus']
    elif key_str.endswith('++'):
        head = [p.strip() for p in key_str[:-2].split('+') if p.strip()]
        parts = [*head, 'plus']
    else:
        parts = [p.strip() for p in key_str.split('+') if p.strip()]
    for part in parts:
        mod_bit = _MOD_NAMES.get(part)
        if mod_bit is not None:
            mods |= mod_bit
        elif part in _NAMED_KEYS:
            sym = _NAMED_KEYS[part]
        elif len(part) == 1 and ('a' <= part <= 'z' or '0' <= part <= '9'):
            sym = ord(part)
        elif part == '-':
            sym = KEY_MINUS
        else:
            raise ValueError(
                f'Unknown key token {part!r} in shortcut {combo!r}',
            )
    if sym == 0:
        raise ValueError(f'Shortcut {combo!r} must include a key.')
    result = (sym, mods)
    _SHORTCUT_CACHE[key_str] = result
    return result


def to_gl_rect(rect: Rect, win_height: float) -> Rect:
    """Convert a Top-Left (x, y, w, h) rect to Bottom-Left coords."""
    x, y, w, h = rect
    return (x, win_height - y - h, w, h)


def to_gl_scissor(
    rect: Rect,
    win_height: float,
    pixel_ratio: float = 1.0,
) -> tuple[int, int, int, int]:
    """Convert a Top-Left rect to Bottom-Left framebuffer scissor pixels."""
    gx, gy, w, h = to_gl_rect(rect, win_height)
    scale = max(0.01, float(pixel_ratio))
    return (
        int(round(gx * scale)),
        int(round(gy * scale)),
        max(0, int(round(w * scale))),
        max(0, int(round(h * scale))),
    )


def scale_color(color: Any, alpha_scale: float) -> Color:
    """Normalize a 3- or 4-float RGBA color [0.0, 1.0] and scale alpha."""
    r = max(0.0, min(1.0, float(color[0])))
    g = max(0.0, min(1.0, float(color[1])))
    b = max(0.0, min(1.0, float(color[2])))
    a = max(0.0, min(1.0, float(color[3]))) if len(color) >= 4 else 1.0
    if alpha_scale < 0.999:
        a = max(0.0, min(1.0, a * alpha_scale))
    return (r, g, b, a)


def to_rgba_u8(
    color: Any,
    alpha_scale: float = 1.0,
) -> tuple[int, int, int, int]:
    """Convert a [0.0, 1.0] RGB/RGBA float color into 0-255 RGBA ints."""
    r, g, b, a = scale_color(color, alpha_scale)
    return (
        int(round(r * 255.0)),
        int(round(g * 255.0)),
        int(round(b * 255.0)),
        int(round(a * 255.0)),
    )
