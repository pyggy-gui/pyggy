"""Optional pure-QPainter PySide integration (PySide6 and PySide2).

Importing ``pyggy.qt`` requires no OpenGL and no ``pyglet`` installation:
all widgets, layouts, overlays, text editors, and ``Canvas`` primitives render
natively via ``QtGui.QPainter`` inside a standard ``QtWidgets.QWidget``.
Designed for both standalone PySide apps and VFX DCCs (Nuke, Maya, Houdini).
"""

import importlib
import os
import re
import sys
import time
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pyggy import common, dialogs, icons, theme as theme_mod
from pyggy.layout import Layout
from pyggy.ui import DrawFunc, FileDropFunc, UiContext


def _load_qt_binding() -> tuple[Any, Any, Any]:
    """Import (QtCore, QtGui, QtWidgets) from QT_BINDING or PySide6/2"""
    binding = os.environ.get('QT_BINDING')
    names = [binding] if binding else ['PySide6', 'PySide2']
    if not binding and 'PySide2' in sys.modules:
        names = ['PySide2', 'PySide6']
    for name in names:
        try:
            return (
                importlib.import_module(f'{name}.QtCore'),
                importlib.import_module(f'{name}.QtGui'),
                importlib.import_module(f'{name}.QtWidgets'),
            )
        except ImportError:
            pass
    raise ImportError('pyggy.qt requires PySide6 or PySide2.')


QtCore, QtGui, QtWidgets = _load_qt_binding()


def _enum(container: Any, group: str, name: str) -> Any:
    """Resolve a Qt6 scoped enum with automatic Qt5 flat fallback."""
    sub = getattr(container, group, None)
    if sub is not None and hasattr(sub, name):
        return getattr(sub, name)
    return getattr(container, name)


_SHIFT_MOD = _enum(QtCore.Qt, 'KeyboardModifier', 'ShiftModifier')
_CTRL_MOD = _enum(QtCore.Qt, 'KeyboardModifier', 'ControlModifier')
_ALT_MOD = _enum(QtCore.Qt, 'KeyboardModifier', 'AltModifier')

_LEFT_BTN = _enum(QtCore.Qt, 'MouseButton', 'LeftButton')
_RIGHT_BTN = _enum(QtCore.Qt, 'MouseButton', 'RightButton')
_MID_BTN = _enum(QtCore.Qt, 'MouseButton', 'MiddleButton')

_STRONG_FOCUS = _enum(QtCore.Qt, 'FocusPolicy', 'StrongFocus')
_POPUP_WINDOW = _enum(QtCore.Qt, 'WindowType', 'Popup')
_QT_CURSORS = {
    'default': _enum(QtCore.Qt, 'CursorShape', 'ArrowCursor'),
    'text': _enum(QtCore.Qt, 'CursorShape', 'IBeamCursor'),
    'size_ew': _enum(QtCore.Qt, 'CursorShape', 'SizeHorCursor'),
    'size_ns': _enum(QtCore.Qt, 'CursorShape', 'SizeVerCursor'),
    'move': _enum(QtCore.Qt, 'CursorShape', 'ClosedHandCursor'),
    'hand': _enum(QtCore.Qt, 'CursorShape', 'PointingHandCursor'),
}
_NO_PEN = _enum(QtCore.Qt, 'PenStyle', 'NoPen')
_NO_BRUSH = _enum(QtCore.Qt, 'BrushStyle', 'NoBrush')
_ROUND_CAP = _enum(QtCore.Qt, 'PenCapStyle', 'RoundCap')
_ROUND_JOIN = _enum(QtCore.Qt, 'PenJoinStyle', 'RoundJoin')
_ANTIALIAS = _enum(QtGui.QPainter, 'RenderHint', 'Antialiasing')
_TEXT_AA = _enum(QtGui.QPainter, 'RenderHint', 'TextAntialiasing')
_SMOOTH_PIX = _enum(QtGui.QPainter, 'RenderHint', 'SmoothPixmapTransform')
_INTERSECT_CLIP = _enum(QtCore.Qt, 'ClipOperation', 'IntersectClip')

_QT_KEY_TO_MOTION = {
    _enum(QtCore.Qt, 'Key', 'Key_Left'): common.MOTION_LEFT,
    _enum(QtCore.Qt, 'Key', 'Key_Right'): common.MOTION_RIGHT,
    _enum(QtCore.Qt, 'Key', 'Key_Up'): common.MOTION_UP,
    _enum(QtCore.Qt, 'Key', 'Key_Down'): common.MOTION_DOWN,
    _enum(QtCore.Qt, 'Key', 'Key_Home'): common.MOTION_BEGINNING_OF_LINE,
    _enum(QtCore.Qt, 'Key', 'Key_End'): common.MOTION_END_OF_LINE,
    _enum(QtCore.Qt, 'Key', 'Key_Backspace'): common.MOTION_BACKSPACE,
    _enum(QtCore.Qt, 'Key', 'Key_Delete'): common.MOTION_DELETE,
}

_QT_KEY_TO_CTRL_MOTION = {
    _enum(QtCore.Qt, 'Key', 'Key_Left'): common.MOTION_PREVIOUS_WORD,
    _enum(QtCore.Qt, 'Key', 'Key_Right'): common.MOTION_NEXT_WORD,
    _enum(QtCore.Qt, 'Key', 'Key_Home'): common.MOTION_BEGINNING_OF_FILE,
    _enum(QtCore.Qt, 'Key', 'Key_End'): common.MOTION_END_OF_FILE,
}

_QT_BACKTAB = _enum(QtCore.Qt, 'Key', 'Key_Backtab')
_QT_KEY_TO_SYMBOL: dict[Any, int] = {
    _enum(QtCore.Qt, 'Key', 'Key_Space'): common.KEY_SPACE,
    _enum(QtCore.Qt, 'Key', 'Key_Plus'): common.KEY_PLUS,
    _enum(QtCore.Qt, 'Key', 'Key_Minus'): common.KEY_MINUS,
    _enum(QtCore.Qt, 'Key', 'Key_Return'): common.KEY_ENTER,
    _enum(QtCore.Qt, 'Key', 'Key_Enter'): common.KEY_ENTER,
    _enum(QtCore.Qt, 'Key', 'Key_Escape'): common.KEY_ESCAPE,
    _enum(QtCore.Qt, 'Key', 'Key_Tab'): common.KEY_TAB,
    _QT_BACKTAB: common.KEY_TAB,
    _enum(QtCore.Qt, 'Key', 'Key_Backspace'): common.KEY_BACKSPACE,
    _enum(QtCore.Qt, 'Key', 'Key_Delete'): common.KEY_DELETE,
    _enum(QtCore.Qt, 'Key', 'Key_Insert'): common.KEY_INSERT,
    _enum(QtCore.Qt, 'Key', 'Key_Home'): common.KEY_HOME,
    _enum(QtCore.Qt, 'Key', 'Key_End'): common.KEY_END,
    _enum(QtCore.Qt, 'Key', 'Key_PageUp'): common.KEY_PAGEUP,
    _enum(QtCore.Qt, 'Key', 'Key_PageDown'): common.KEY_PAGEDOWN,
    _enum(QtCore.Qt, 'Key', 'Key_Left'): common.KEY_LEFT,
    _enum(QtCore.Qt, 'Key', 'Key_Up'): common.KEY_UP,
    _enum(QtCore.Qt, 'Key', 'Key_Right'): common.KEY_RIGHT,
    _enum(QtCore.Qt, 'Key', 'Key_Down'): common.KEY_DOWN,
    _enum(QtCore.Qt, 'Key', 'Key_Shift'): common.KEY_LSHIFT,
    _enum(QtCore.Qt, 'Key', 'Key_Alt'): common.KEY_LALT,
    _enum(QtCore.Qt, 'Key', 'Key_Control'): common.KEY_LCTRL,
}
for _ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
    _QT_KEY_TO_SYMBOL[_enum(QtCore.Qt, 'Key', f'Key_{_ch}')] = ord(
        _ch.lower(),
    )
for _d in '0123456789':
    _QT_KEY_TO_SYMBOL[_enum(QtCore.Qt, 'Key', f'Key_{_d}')] = ord(_d)
for _fn in range(1, 13):
    _QT_KEY_TO_SYMBOL[_enum(QtCore.Qt, 'Key', f'Key_F{_fn}')] = (
        common.KEY_F1 + _fn - 1
    )


def _qt_mods(mods: Any) -> int:
    out = 0
    if mods & _SHIFT_MOD:
        out |= common.MOD_SHIFT
    if mods & _CTRL_MOD:
        out |= common.MOD_ACCEL
    if mods & _ALT_MOD:
        out |= common.MOD_ALT
    return out


def _qt_button(btn: Any) -> int:
    if btn == _LEFT_BTN:
        return common.MOUSE_LEFT
    if btn == _RIGHT_BTN:
        return common.MOUSE_RIGHT
    if btn == _MID_BTN:
        return common.MOUSE_MIDDLE
    return 0


def _qt_buttons(btns: Any) -> int:
    out = 0
    if btns & _LEFT_BTN:
        out |= common.MOUSE_LEFT
    if btns & _RIGHT_BTN:
        out |= common.MOUSE_RIGHT
    if btns & _MID_BTN:
        out |= common.MOUSE_MIDDLE
    return out


def _event_xy(event: Any) -> tuple[float, float]:
    """Extract widget-local (x, y) across Qt6 (position) and Qt5 (pos)."""
    if hasattr(event, 'position'):
        pt = event.position()
    elif hasattr(event, 'localPos'):
        pt = event.localPos()
    else:
        pt = event.pos()
    return (float(pt.x()), float(pt.y()))


def _event_global_xy(event: Any) -> tuple[float, float]:
    """Extract screen-global (x, y) across Qt6 and Qt5."""
    if hasattr(event, 'globalPosition'):
        pt = event.globalPosition()
    else:
        pt = event.globalPos()
    return (float(pt.x()), float(pt.y()))


def _local_drop_paths(event: Any) -> list[str]:
    mime = event.mimeData()
    if mime is None or not mime.hasUrls():
        return []
    return [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]


def _qcolor(rgba: common.Color) -> Any:
    r, g, b, a = common.to_rgba_u8(rgba)
    return QtGui.QColor(r, g, b, a)


def _qfont(
    font_name: str | list[str] | tuple[str, ...] | None,
    font_size: float,
) -> Any:
    if isinstance(font_name, (list, tuple)):
        name = font_name[0] if font_name else None
    else:
        name = font_name
    font = QtGui.QFont(name) if name else QtGui.QFont()
    font.setPointSizeF(max(6.0, font_size))
    return font


def _rounded_rect_path(
    x: float,
    y: float,
    w: float,
    h: float,
    radii: common.Radii,
) -> Any:
    """Build a QPainterPath with 4 independent (tl, tr, br, bl) radii."""
    max_r = max(0.0, min(w, h) * 0.5)
    tl = max(0.0, min(max_r, radii[0]))
    tr = max(0.0, min(max_r, radii[1]))
    br = max(0.0, min(max_r, radii[2]))
    bl = max(0.0, min(max_r, radii[3]))

    path = QtGui.QPainterPath()
    path.moveTo(x + tl, y)
    path.lineTo(x + w - tr, y)
    if tr > 0.0:
        path.arcTo(x + w - 2.0 * tr, y, 2.0 * tr, 2.0 * tr, 90.0, -90.0)
    path.lineTo(x + w, y + h - br)
    if br > 0.0:
        path.arcTo(
            x + w - 2.0 * br, y + h - 2.0 * br, 2.0 * br, 2.0 * br, 0.0, -90.0,
        )
    path.lineTo(x + bl, y + h)
    if bl > 0.0:
        path.arcTo(x, y + h - 2.0 * bl, 2.0 * bl, 2.0 * bl, 270.0, -90.0)
    path.lineTo(x, y + tl)
    if tl > 0.0:
        path.arcTo(x, y, 2.0 * tl, 2.0 * tl, 180.0, -90.0)
    path.closeSubpath()
    return path


def _order_key(parent: Any, order: int) -> tuple[int, ...]:
    """Build hierarchical sort key matching Pyglet Group preorder."""
    if parent is None:
        return (order,)
    chain: list[int] = []
    cur = parent
    while cur is not None:
        chain.append(cur.order)
        cur = cur.parent
    chain.reverse()
    chain.append(order)
    return tuple(chain)


class _QtScissor:
    """Nested Top-Left clip rectangle for QPainter."""

    def __init__(
        self,
        rect_gl: tuple[int, int, int, int],
        order: int,
        parent: '_QtScissor | None',
    ) -> None:
        self.rect_gl = rect_gl
        self.order = order
        self.parent = parent

    def qt_rect(self, win_height: float) -> Any:
        gx, gy, w, h = self.rect_gl
        rect = QtCore.QRectF(
            gx, win_height - gy - h, w, h,
        )
        if self.parent is not None:
            rect = rect.intersected(self.parent.qt_rect(win_height))
        return rect


class _QtDoc:
    """Minimal document model matching Pyglet UnformattedDocument API."""

    def __init__(self, text_value: str = '') -> None:
        self.text = text_value
        self.style: dict[str, Any] = {}

    def insert_text(self, start: int, text_value: str) -> None:
        pos = max(0, min(len(self.text), start))
        self.text = self.text[:pos] + text_value + self.text[pos:]

    def delete_text(self, start: int, end: int) -> None:
        s = max(0, min(len(self.text), start))
        e = max(s, min(len(self.text), end))
        self.text = self.text[:s] + self.text[e:]

    def set_style(
        self, _start: int, _end: int, attrs: dict[str, Any],
    ) -> None:
        self.style.update(attrs)


class _QtTextLayout:
    """Minimal text layout state matching Pyglet IncrementalTextLayout API."""

    def __init__(self, multiline: bool) -> None:
        self.multiline = multiline
        self.visible = True
        self.x = 0.0
        self.y = 0.0
        self.width = 100.0
        self.height = 20.0
        self.view_x = 0.0
        self.view_y = 0.0
        self.content_height = 20.0
        self.sel_start = 0
        self.sel_end = 0

    def set_selection(self, start: int, end: int) -> None:
        self.sel_start = start
        self.sel_end = end


def _split_lines_with_offsets(text_val: str) -> list[tuple[int, str]]:
    """Return [(start_char_index, line_text), ...] for each newline line."""
    parts = text_val.split('\n')
    out: list[tuple[int, str]] = []
    offset = 0
    for part in parts:
        out.append((offset, part))
        offset += len(part) + 1
    return out


# Same word boundaries as Pyglet's Caret
_NEXT_WORD_RE = re.compile(r'(?<=\W)\w')
_PREVIOUS_WORD_RE = re.compile(r'(?<=\W)\w+\W*$')


class _QtCaret:
    """Pure-Python caret matching Pyglet Caret editing and selection API."""

    def __init__(
        self,
        doc: _QtDoc,
        layout: _QtTextLayout,
        cache: 'QtPainterCache',
    ) -> None:
        self._doc = doc
        self._layout = layout
        self._cache = cache
        self.position = 0
        self.mark: int | None = None
        self.visible = False
        self.blink_on = True
        # Time, position, and count of quick clicks for word/line selection
        self._click_time = 0.0
        self._click_pos = (-999.0, -999.0)
        self._click_count = 0

    def _sync_selection(self) -> None:
        if self.mark is None:
            self._layout.set_selection(0, 0)
        else:
            s = min(self.mark, self.position)
            e = max(self.mark, self.position)
            self._layout.set_selection(s, e)

    def _clamp(self) -> None:
        n = len(self._doc.text)
        self.position = max(0, min(n, self.position))
        if self.mark is not None:
            self.mark = max(0, min(n, self.mark))
        self._sync_selection()

    def _delete_selection(self) -> bool:
        if self.mark is None or self.mark == self.position:
            self.mark = None
            self._sync_selection()
            return False
        s = min(self.mark, self.position)
        e = max(self.mark, self.position)
        self._doc.delete_text(s, e)
        self.position = s
        self.mark = None
        self._sync_selection()
        return True

    def select_all(self) -> None:
        self.mark = 0
        self.position = len(self._doc.text)
        self._sync_selection()

    def on_text(self, text_value: str) -> None:
        self._delete_selection()
        if not self._layout.multiline:
            text_value = text_value.replace('\r', '').replace('\n', '')
        else:
            text_value = text_value.replace('\r\n', '\n').replace('\r', '\n')
        if not text_value:
            return
        self._doc.insert_text(self.position, text_value)
        self.position += len(text_value)
        self.blink_on = True
        self._clamp()

    def _move_pos(self, motion: int) -> int:
        txt = self._doc.text
        pos = max(0, min(len(txt), self.position))
        if motion == common.MOTION_LEFT:
            return max(0, pos - 1)
        if motion == common.MOTION_RIGHT:
            return min(len(txt), pos + 1)
        if motion == common.MOTION_BEGINNING_OF_LINE:
            nl = txt.rfind('\n', 0, pos)
            return nl + 1
        if motion == common.MOTION_END_OF_LINE:
            nl = txt.find('\n', pos)
            return len(txt) if nl == -1 else nl
        if motion == common.MOTION_BEGINNING_OF_FILE:
            return 0
        if motion == common.MOTION_END_OF_FILE:
            return len(txt)
        if motion == common.MOTION_PREVIOUS_WORD:
            found = _PREVIOUS_WORD_RE.search(txt, 0, pos)
            return found.start() if found else 0
        if motion == common.MOTION_NEXT_WORD:
            found = _NEXT_WORD_RE.search(txt, pos + 1)
            return found.start() if found else len(txt)
        if motion in (common.MOTION_UP, common.MOTION_DOWN):
            lines = _split_lines_with_offsets(txt)
            cur_idx = 0
            for idx, (off, line_str) in enumerate(lines):
                if off <= pos <= off + len(line_str):
                    cur_idx = idx
                    break
            col = pos - lines[cur_idx][0]
            nxt = cur_idx - 1 if motion == common.MOTION_UP else cur_idx + 1
            if 0 <= nxt < len(lines):
                off, line_str = lines[nxt]
                return off + min(col, len(line_str))
            return 0 if motion == common.MOTION_UP else len(txt)
        return pos

    def on_text_motion(self, motion: int) -> None:
        if motion == common.MOTION_BACKSPACE:
            if not self._delete_selection() and self.position > 0:
                self._doc.delete_text(self.position - 1, self.position)
                self.position -= 1
            self.blink_on = True
            self._clamp()
            return
        if motion == common.MOTION_DELETE:
            if not self._delete_selection() and self.position < len(
                self._doc.text,
            ):
                self._doc.delete_text(self.position, self.position + 1)
            self.blink_on = True
            self._clamp()
            return
        if (
            self.mark is not None
            and motion in (common.MOTION_LEFT, common.MOTION_RIGHT)
        ):
            self.position = (
                min(self.mark, self.position)
                if motion == common.MOTION_LEFT
                else max(self.mark, self.position)
            )
            self.mark = None
        else:
            self.mark = None
            self.position = self._move_pos(motion)
        self.blink_on = True
        self._clamp()

    def on_text_motion_select(self, motion: int) -> None:
        if self.mark is None:
            self.mark = self.position
        self.position = self._move_pos(motion)
        self.blink_on = True
        self._clamp()

    def _hit_index(self, gl_x: float, gl_y: float) -> int:
        _, fm = self._cache._get_font_metrics(
            self._doc.style.get('font_name'),
            float(self._doc.style.get('font_size', 10.0)),
        )
        line_h = max(14.0, fm.lineSpacing())
        qt_x = gl_x - self._layout.x + self._layout.view_x
        qt_y = (
            (self._cache.win_height - gl_y)
            - self._layout.y
            - self._layout.view_y
        )
        lines = _split_lines_with_offsets(self._doc.text)
        if self._layout.multiline:
            row = max(0, min(len(lines) - 1, int(qt_y // line_h)))
        else:
            row = 0
        off, line_str = lines[row]
        if qt_x <= 0.0 or not line_str:
            return off
        lo, hi = 0, len(line_str)
        while lo < hi:
            mid = (lo + hi) // 2
            if fm.horizontalAdvance(line_str[:mid]) < qt_x:
                lo = mid + 1
            else:
                hi = mid
        best = lo
        if lo > 0:
            d_hi = abs(qt_x - fm.horizontalAdvance(line_str[:lo]))
            d_lo = abs(qt_x - fm.horizontalAdvance(line_str[:lo - 1]))
            if d_lo <= d_hi:
                best = lo - 1
        return off + best

    def _count_click(self, x: float, y: float) -> int:
        now = time.monotonic()
        interval = QtWidgets.QApplication.doubleClickInterval() / 1000.0
        lx, ly = self._click_pos
        near = abs(x - lx) <= 5.0 and abs(y - ly) <= 5.0
        if now - self._click_time <= interval and near:
            self._click_count += 1
        else:
            self._click_count = 1
        self._click_time = now
        self._click_pos = (x, y)
        return self._click_count

    def _select_word(self, idx: int) -> None:
        txt = self._doc.text
        start = end = idx
        while start > 0 and (
            txt[start - 1].isalnum() or txt[start - 1] == '_'
        ):
            start -= 1
        while end < len(txt) and (txt[end].isalnum() or txt[end] == '_'):
            end += 1
        self.mark = start
        self.position = end

    def _select_line(self, idx: int) -> None:
        txt = self._doc.text
        self.mark = txt.rfind('\n', 0, idx) + 1
        end = txt.find('\n', idx)
        self.position = len(txt) if end == -1 else end

    def move_to_point(self, x: float, y: float) -> None:
        # The click giving focus counts as the first click of a double click
        self._count_click(x, y)
        self.mark = None
        self.position = self._hit_index(x, y)
        self.blink_on = True
        self._clamp()

    def on_mouse_press(
        self, x: float, y: float, _button: int, modifiers: int,
    ) -> None:
        idx = self._hit_index(x, y)
        count = self._count_click(x, y)
        if modifiers & common.MOD_SHIFT:
            if self.mark is None:
                self.mark = self.position
            self.position = idx
        elif count == 2:
            self._select_word(idx)
        elif count >= 3:
            self._select_line(idx)
            self._click_count = 0
        else:
            self.mark = None
            self.position = idx
        self.blink_on = True
        self._clamp()

    def on_mouse_drag(
        self,
        x: float,
        y: float,
        _dx: float,
        _dy: float,
        _buttons: int,
        _modifiers: int,
    ) -> None:
        if self.mark is None:
            self.mark = self.position
        self.position = self._hit_index(x, y)
        self.blink_on = True
        self._clamp()

    def on_mouse_scroll(
        self, _x: float, _y: float, _sx: float, scroll_y: float,
    ) -> None:
        if not self._layout.multiline:
            return
        max_scroll = max(
            0.0, self._layout.content_height - self._layout.height,
        )
        new_y = self._layout.view_y + scroll_y * 24.0
        self._layout.view_y = max(-max_scroll, min(0.0, new_y))


class QtPainterCache:
    """Backend-compatible primitive cache painted with QtGui.QPainter."""

    def __init__(self) -> None:
        self.alpha_scale = 1.0
        self.win_height = 600.0
        self._draw_list: list[dict[str, Any]] = []
        self._seq = 0
        self._text_bundles: dict[Any, dict[str, Any]] = {}
        self._used_text_keys: set[Any] = set()
        self._text_stale: dict[Any, int] = {}
        self._scissors: dict[Any, _QtScissor] = {}
        self._used_scissors: set[Any] = set()
        self._scissor_stale: dict[Any, int] = {}
        self._images: OrderedDict[str, Any] = OrderedDict()
        self._wheel_pixmaps: OrderedDict[tuple[int, int, int], Any] = (
            OrderedDict()
        )
        self._image_exts: frozenset[str] | None = None
        self._font_metrics: dict[tuple[Any, float], tuple[Any, Any]] = {}
        self._text_widths: dict[tuple[Any, float, str], float] = {}
        self._last_draw_list: list[dict[str, Any]] = []

    def _get_font_metrics(
        self,
        font_name: str | list[str] | tuple[str, ...] | None,
        font_size: float,
    ) -> tuple[Any, Any]:
        f_key = (
            tuple(font_name) if isinstance(font_name, list) else font_name
        )
        key = (f_key, font_size)
        pair = self._font_metrics.get(key)
        if pair is None:
            if len(self._font_metrics) >= 128:
                self._font_metrics.clear()
            font = _qfont(font_name, font_size)
            pair = (font, QtGui.QFontMetricsF(font))
            self._font_metrics[key] = pair
        return pair

    def text_width(
        self,
        content: str,
        font_name: str | list[str] | tuple[str, ...] | None,
        font_size: float,
    ) -> float:
        """Return the rendered width of content in pixels."""
        if not content:
            return 0.0
        f_key = (
            tuple(font_name) if isinstance(font_name, list) else font_name
        )
        w_key = (f_key, font_size, content)
        cached = self._text_widths.get(w_key)
        if cached is not None:
            return cached
        _, metrics = self._get_font_metrics(font_name, font_size)
        width = float(metrics.horizontalAdvance(content))
        if len(self._text_widths) >= 2048:
            self._text_widths.clear()
        self._text_widths[w_key] = width
        return width

    def begin_frame(self) -> None:
        """Reset per-frame draw command list."""
        self._draw_list.clear()
        self._seq = 0
        self._used_text_keys.clear()
        self._used_scissors.clear()

    def end_frame(self) -> None:
        """Hide unused text bundles and prune stale editors and scissors."""
        stale_txt: list[Any] = []
        for key, bundle in self._text_bundles.items():
            if key in self._used_text_keys:
                self._text_stale[key] = 0
            else:
                bundle['layout'].visible = False
                bundle['caret'].visible = False
                cnt = self._text_stale.get(key, 0) + 1
                self._text_stale[key] = cnt
                if cnt >= 60:
                    stale_txt.append(key)
        for key in stale_txt:
            self._text_bundles.pop(key, None)
            self._text_stale.pop(key, None)

        stale_sc: list[Any] = []
        for s_key in self._scissors:
            if s_key in self._used_scissors:
                self._scissor_stale[s_key] = 0
            else:
                cnt = self._scissor_stale.get(s_key, 0) + 1
                self._scissor_stale[s_key] = cnt
                if cnt >= 60:
                    stale_sc.append(s_key)
        for s_key in stale_sc:
            self._scissors.pop(s_key, None)
            self._scissor_stale.pop(s_key, None)
        self._last_draw_list = list(self._draw_list)

    def prune_hidden(self) -> None:
        """Remove inactive cached text editors."""
        stale = [
            k for k, b in self._text_bundles.items()
            if not b['layout'].visible
        ]
        for key in stale:
            self._text_bundles.pop(key, None)
            self._text_stale.pop(key, None)

    def delete_all(self) -> None:
        """Clear all cached commands, scissors, editors, and images"""
        self._draw_list.clear()
        self._last_draw_list.clear()
        self._text_bundles.clear()
        self._text_stale.clear()
        self._scissors.clear()
        self._scissor_stale.clear()
        self._images.clear()
        self._wheel_pixmaps.clear()
        self._font_metrics.clear()
        self._text_widths.clear()

    def peek_scissor(self, key: Any) -> _QtScissor | None:
        """Return an existing clip node without mutating it"""
        return self._scissors.get(key)

    def _push(
        self,
        kind: str,
        order: int,
        parent: Any,
        payload: dict[str, Any],
    ) -> None:
        self._seq += 1
        self._draw_list.append({
            'kind': kind,
            'order_key': _order_key(parent, order),
            'seq': self._seq,
            'clip': parent if isinstance(parent, _QtScissor) else None,
            'payload': payload,
        })

    def get_scissor(
        self,
        key: Any,
        scissor_rect: tuple[int, int, int, int],
        order: int = 0,
        parent: Any = None,
    ) -> _QtScissor:
        """Create or update a cached nested QPainter clip node."""
        self._used_scissors.add(key)
        par = parent if isinstance(parent, _QtScissor) else None
        node = self._scissors.get(key)
        if node is None:
            node = _QtScissor(scissor_rect, order, par)
            self._scissors[key] = node
        else:
            node.rect_gl = scissor_rect
            node.order = order
            node.parent = par
        return node

    def get_group(self, order: int, parent: Any = None) -> Any:
        """Return a lightweight group wrapper for Canvas.layer()."""
        return _QtScissor(
            parent.rect_gl if isinstance(parent, _QtScissor) else (
                0, 0, 100000, 100000,
            ),
            order,
            parent if isinstance(parent, _QtScissor) else None,
        )

    def rect(
        self,
        key: Any,
        gl_rect: common.Rect,
        color: common.Color,
        order: int,
        parent: Any = None,
        radii: common.Radii = (0.0, 0.0, 0.0, 0.0),
    ) -> None:
        self.rounded_box(
            key, gl_rect, color, color, 0.0, radii, order, parent=parent,
        )

    def bordered_rect(
        self,
        key: Any,
        gl_rect: common.Rect,
        color: common.Color,
        border_color: common.Color,
        border: float,
        order: int,
        parent: Any = None,
        radii: common.Radii = (0.0, 0.0, 0.0, 0.0),
    ) -> None:
        self.rounded_box(
            key, gl_rect, color, border_color, border, radii, order,
            parent=parent,
        )

    def rounded_box(
        self,
        _key: Any,
        gl_rect: common.Rect,
        color: common.Color,
        border_color: common.Color,
        border: float,
        radii: common.Radii,
        order: int,
        parent: Any = None,
    ) -> None:
        self._push('box', order, parent, {
            'gl_rect': gl_rect,
            'color': common.scale_color(color, self.alpha_scale),
            'border_color': common.scale_color(border_color, self.alpha_scale),
            'border': border,
            'radii': radii,
        })

    def v_gradient_rect(
        self,
        _key: Any,
        gl_rect: common.Rect,
        top_color: common.Color,
        bottom_color: common.Color,
        border_color: common.Color,
        border: float,
        radii: common.Radii,
        order: int,
        parent: Any = None,
    ) -> None:
        self._push('v_grad', order, parent, {
            'gl_rect': gl_rect,
            'top_color': common.scale_color(top_color, self.alpha_scale),
            'bottom_color': common.scale_color(bottom_color, self.alpha_scale),
            'border_color': common.scale_color(border_color, self.alpha_scale),
            'border': border,
            'radii': radii,
        })

    def color_wheel(
        self,
        _key: Any,
        gl_rect: common.Rect,
        value: float,
        border_color: common.Color,
        border: float,
        order: int,
        parent: Any = None,
    ) -> None:
        self._push('color_wheel', order, parent, {
            'gl_rect': gl_rect,
            'value': max(0.0, min(1.0, value)),
            'alpha': max(0.0, min(1.0, self.alpha_scale)),
            'border_color': common.scale_color(border_color, self.alpha_scale),
            'border': border,
        })

    def chevron(
        self,
        _key: Any,
        cx: float,
        cy: float,
        size: float,
        direction: str,
        color: common.Color,
        order: int,
        thickness: float = 0.75,
        parent: Any = None,
    ) -> None:
        self._push('chevron', order, parent, {
            'cx': cx,
            'cy': cy,
            'size': size,
            'direction': direction,
            'color': common.scale_color(color, self.alpha_scale),
            'thickness': thickness,
        })

    def line(
        self,
        _key: Any,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        thickness: float,
        color: common.Color,
        order: int,
        parent: Any = None,
    ) -> None:
        self._push('line', order, parent, {
            'pts': (x1, y1, x2, y2),
            'thickness': thickness,
            'color': common.scale_color(color, self.alpha_scale),
        })

    def polyline(
        self,
        _key: Any,
        points: list[tuple[float, float]],
        thickness: float,
        color: common.Color,
        order: int,
        parent: Any = None,
    ) -> None:
        if len(points) < 2:
            return
        self._push('polyline', order, parent, {
            'pts': tuple(points),
            'thickness': thickness,
            'color': common.scale_color(color, self.alpha_scale),
        })

    def supported_image_exts(self) -> frozenset[str]:
        """Return lowercase image file extensions decoded by Qt."""
        if self._image_exts is None:
            self._image_exts = frozenset(
                '.' + bytes(fmt).decode('ascii', 'ignore').lower()
                for fmt in QtGui.QImageReader.supportedImageFormats()
            )
        return self._image_exts

    def resolve_image(self, source: Any) -> Any | None:
        """Load and cache a file path, QIcon, QPixmap, QImage, or image."""
        if source is None:
            return None
        if isinstance(source, (str, Path)):
            path = Path(source)
            path_str = str(path)
            try:
                mtime = path.stat().st_mtime
            except OSError:
                self._images.pop(path_str, None)
                return None
            cached = self._images.get(path_str)
            if cached is not None and cached[0] == mtime:
                self._images.move_to_end(path_str)
                return cached[1]
            pix = QtGui.QPixmap()
            if path.suffix.lower() == '.svg':
                pix = QtGui.QIcon(path_str).pixmap(256, 256)
            if pix.isNull():
                pix = QtGui.QPixmap(path_str)
            result = None if pix.isNull() else pix
            self._images[path_str] = (mtime, result)
            self._images.move_to_end(path_str)
            while len(self._images) > 256:
                self._images.popitem(last=False)
            return result
        if isinstance(source, QtGui.QIcon):
            pix = source.pixmap(256, 256)
            return None if pix.isNull() else pix
        if isinstance(source, QtGui.QPixmap):
            return source
        if isinstance(source, QtGui.QImage):
            return QtGui.QPixmap.fromImage(source)
        # Duck-typed Pyglet ImageData fallback (for shared demos)
        if hasattr(source, 'get_data') and hasattr(source, 'width'):
            w, h = int(source.width), int(source.height)
            raw = source.get_data('RGBA', -w * 4)
            fmt = _enum(QtGui.QImage, 'Format', 'Format_RGBA8888')
            qimg = QtGui.QImage(raw, w, h, w * 4, fmt)
            return QtGui.QPixmap.fromImage(qimg.copy())
        return None

    def sprite(
        self,
        _key: Any,
        source: Any,
        gl_rect: common.Rect,
        order: int,
        parent: Any = None,
        opacity: float = 1.0,
    ) -> None:
        pix = self.resolve_image(source)
        if pix is None:
            return
        eff_op = max(0.0, min(1.0, float(opacity) * self.alpha_scale))
        self._push('sprite', order, parent, {
            'pixmap': pix,
            'gl_rect': gl_rect,
            'opacity': eff_op,
        })

    def label(
        self,
        _key: Any,
        content: str,
        x: float,
        y: float,
        color: common.Color,
        font_name: str | None,
        font_size: float,
        anchor_x: str,
        anchor_y: str,
        order: int,
        parent: Any = None,
    ) -> None:
        self._push('label', order, parent, {
            'text': content,
            'x': x,
            'y': y,
            'color': common.scale_color(color, self.alpha_scale),
            'font_name': font_name,
            'font_size': font_size,
            'anchor_x': anchor_x,
            'anchor_y': anchor_y,
        })

    def text_input(
        self,
        key: Any,
        gl_rect: common.Rect,
        theme: dict[str, Any],
        order: int,
        multiline: bool = False,
        parent: Any = None,
    ) -> dict[str, Any]:
        """Create or update a pure-Qt text editor bundle and schedule draw."""
        self._used_text_keys.add(key)
        bundle = self._text_bundles.get(key)
        if bundle is None:
            doc = _QtDoc('')
            layout = _QtTextLayout(multiline)
            caret = _QtCaret(doc, layout, self)
            bundle = {
                'doc': doc,
                'layout': layout,
                'caret': caret,
                'multiline': multiline,
            }
            self._text_bundles[key] = bundle

        gx, gy, w, h = gl_rect
        qt_y = self.win_height - gy - h
        layout = bundle['layout']
        layout.visible = True
        layout.x = gx
        layout.y = qt_y
        layout.width = max(4.0, w)
        layout.height = max(4.0, h)

        text_col = common.scale_color(theme['text'], self.alpha_scale)
        bundle['doc'].set_style(0, len(bundle['doc'].text), {
            'font_name': theme['font_name'],
            'font_size': theme['font_size'],
            'color': text_col,
        })
        self._push('text_input', order, parent, {
            'bundle': bundle,
            'theme': theme,
            'text_color': text_col,
        })
        return bundle

    def paint(
        self,
        painter: Any,
        win_height: float,
        draw_list: list[dict[str, Any]] | None = None,
    ) -> None:
        """Render the current frame's primitives via QtGui.QPainter"""
        self.win_height = win_height
        painter.setRenderHint(_ANTIALIAS, True)
        painter.setRenderHint(_TEXT_AA, True)
        painter.setRenderHint(_SMOOTH_PIX, True)

        cmds = self._draw_list if draw_list is None else draw_list
        items = sorted(
            cmds,
            key=lambda it: (it['order_key'], it['seq']),
        )
        active_clip: _QtScissor | None = None
        for item in items:
            clip = item['clip']
            if clip is not active_clip:
                painter.setClipping(False)
                if clip is not None:
                    painter.setClipRect(clip.qt_rect(self.win_height))
                active_clip = clip

            kind = item['kind']
            p = item['payload']
            if kind == 'box':
                self._paint_box(painter, p)
            elif kind == 'v_grad':
                self._paint_v_grad(painter, p)
            elif kind == 'color_wheel':
                self._paint_color_wheel(painter, p)
            elif kind == 'chevron':
                self._paint_chevron(painter, p)
            elif kind == 'line':
                self._paint_line(painter, p)
            elif kind == 'polyline':
                self._paint_polyline(painter, p)
            elif kind == 'sprite':
                self._paint_sprite(painter, p)
            elif kind == 'label':
                self._paint_label(painter, p)
            elif kind == 'text_input':
                self._paint_text_input(painter, p)
        painter.setClipping(False)

    def _paint_box(self, painter: Any, p: dict[str, Any]) -> None:
        gx, gy, w, h = p['gl_rect']
        if w <= 0.0 or h <= 0.0:
            return
        x = gx
        y = self.win_height - gy - h
        bw = p['border']
        inset = bw * 0.5 if bw > 0.0 else 0.0
        rx, ry = x + inset, y + inset
        rw, rh = max(0.5, w - 2.0 * inset), max(0.5, h - 2.0 * inset)
        radii = p['radii']
        painter.setBrush(QtGui.QBrush(_qcolor(p['color'])))
        if bw > 0.0:
            painter.setPen(QtGui.QPen(_qcolor(p['border_color']), bw))
        else:
            painter.setPen(_NO_PEN)
        if radii == (0.0, 0.0, 0.0, 0.0):
            painter.drawRect(QtCore.QRectF(rx, ry, rw, rh))
        else:
            painter.drawPath(_rounded_rect_path(rx, ry, rw, rh, radii))

    def _paint_v_grad(self, painter: Any, p: dict[str, Any]) -> None:
        gx, gy, w, h = p['gl_rect']
        if w <= 0.0 or h <= 0.0:
            return
        x = gx
        y = self.win_height - gy - h
        bw = p['border']
        inset = bw * 0.5 if bw > 0.0 else 0.0
        rx, ry = x + inset, y + inset
        rw, rh = max(0.5, w - 2.0 * inset), max(0.5, h - 2.0 * inset)
        radii = p['radii']
        grad = QtGui.QLinearGradient(x, y, x, y + h)
        grad.setColorAt(0.0, _qcolor(p['top_color']))
        grad.setColorAt(1.0, _qcolor(p['bottom_color']))
        painter.setBrush(QtGui.QBrush(grad))
        if bw > 0.0:
            painter.setPen(QtGui.QPen(_qcolor(p['border_color']), bw))
        else:
            painter.setPen(_NO_PEN)
        if radii == (0.0, 0.0, 0.0, 0.0):
            painter.drawRect(QtCore.QRectF(rx, ry, rw, rh))
        else:
            painter.drawPath(_rounded_rect_path(rx, ry, rw, rh, radii))

    def _get_wheel_pixmap(self, rad: float, value: float) -> Any:
        dpr = 2.0
        diam = max(4, int(round(rad * 2.0)))
        val_key = int(round(value * 255.0))
        key = (diam, val_key, 2)
        pix = self._wheel_pixmaps.get(key)
        if pix is not None:
            self._wheel_pixmaps.move_to_end(key)
            return pix
        px_sz = max(4, int(round(diam * dpr)))
        pix = QtGui.QPixmap(px_sz, px_sz)
        pix.setDevicePixelRatio(dpr)
        pix.fill(QtGui.QColor(0, 0, 0, 0))
        wp = QtGui.QPainter(pix)
        wp.setRenderHint(_ANTIALIAS, True)
        c = diam * 0.5
        r_px = max(1.0, c)
        circle = QtGui.QPainterPath()
        circle.addEllipse(QtCore.QPointF(c, c), r_px, r_px)
        wp.setClipPath(circle)
        conical = QtGui.QConicalGradient(c, c, 0.0)
        v = value
        stops = (
            (0.0, (v, 0.0, 0.0, 1.0)),
            (1.0 / 6.0, (v, v, 0.0, 1.0)),
            (2.0 / 6.0, (0.0, v, 0.0, 1.0)),
            (3.0 / 6.0, (0.0, v, v, 1.0)),
            (4.0 / 6.0, (0.0, 0.0, v, 1.0)),
            (5.0 / 6.0, (v, 0.0, v, 1.0)),
            (1.0, (v, 0.0, 0.0, 1.0)),
        )
        for pos, col in stops:
            conical.setColorAt(pos, _qcolor(col))
        wp.setPen(_NO_PEN)
        wp.setBrush(QtGui.QBrush(conical))
        wp.drawEllipse(QtCore.QPointF(c, c), r_px, r_px)
        radial = QtGui.QRadialGradient(c, c, r_px)
        radial.setColorAt(0.0, _qcolor((v, v, v, 1.0)))
        radial.setColorAt(1.0, _qcolor((v, v, v, 0.0)))
        wp.setBrush(QtGui.QBrush(radial))
        wp.drawEllipse(QtCore.QPointF(c, c), r_px, r_px)
        wp.end()
        self._wheel_pixmaps[key] = pix
        self._wheel_pixmaps.move_to_end(key)
        while len(self._wheel_pixmaps) > 16:
            self._wheel_pixmaps.popitem(last=False)
        return pix

    def _paint_color_wheel(self, painter: Any, p: dict[str, Any]) -> None:
        gx, gy, w, h = p['gl_rect']
        if w <= 1.0 or h <= 1.0:
            return
        x = gx
        y = self.win_height - gy - h
        rad = min(w, h) * 0.5
        cx = x + w * 0.5
        cy = y + h * 0.5
        bw = p['border']
        v = p['value']
        alpha = p['alpha']
        inner_r = max(1.0, rad - bw * 0.5)
        pix = self._get_wheel_pixmap(inner_r, v)
        target = QtCore.QRectF(
            cx - inner_r, cy - inner_r, inner_r * 2.0, inner_r * 2.0,
        )
        src = QtCore.QRectF(0.0, 0.0, pix.width(), pix.height())

        painter.save()
        if alpha < 0.999:
            painter.setOpacity(alpha)
        painter.drawPixmap(target, pix, src)
        painter.restore()

        if bw > 0.0:
            painter.setBrush(_NO_BRUSH)
            painter.setPen(QtGui.QPen(_qcolor(p['border_color']), bw))
            painter.drawEllipse(QtCore.QPointF(cx, cy), inner_r, inner_r)

    def _paint_chevron(self, painter: Any, p: dict[str, Any]) -> None:
        cx = p['cx']
        cy = self.win_height - p['cy']
        s = p['size']
        d = p['direction']
        if d == 'right':
            pts = (
                (cx - s * 0.22, cy - s * 0.42),
                (cx + s * 0.24, cy),
                (cx - s * 0.22, cy + s * 0.42),
            )
        elif d == 'up':
            pts = (
                (cx - s * 0.42, cy + s * 0.22),
                (cx, cy - s * 0.24),
                (cx + s * 0.42, cy + s * 0.22),
            )
        elif d == 'check':
            pts = (
                (cx - s * 0.45, cy - s * 0.02),
                (cx - s * 0.12, cy + s * 0.34),
                (cx + s * 0.48, cy - s * 0.36),
            )
        else:
            pts = (
                (cx - s * 0.42, cy - s * 0.22),
                (cx, cy + s * 0.24),
                (cx + s * 0.42, cy - s * 0.22),
            )
        pen = QtGui.QPen(_qcolor(p['color']), max(1.2, p['thickness'] * 1.8))
        pen.setCapStyle(_ROUND_CAP)
        pen.setJoinStyle(_ROUND_JOIN)
        painter.setPen(pen)
        painter.setBrush(_NO_BRUSH)
        poly = QtGui.QPolygonF([QtCore.QPointF(px, py) for px, py in pts])
        painter.drawPolyline(poly)

    def _paint_line(self, painter: Any, p: dict[str, Any]) -> None:
        x1, y1, x2, y2 = p['pts']
        pen = QtGui.QPen(_qcolor(p['color']), max(1.0, p['thickness']))
        pen.setCapStyle(_ROUND_CAP)
        painter.setPen(pen)
        painter.drawLine(
            QtCore.QPointF(x1, self.win_height - y1),
            QtCore.QPointF(x2, self.win_height - y2),
        )

    def _paint_polyline(self, painter: Any, p: dict[str, Any]) -> None:
        pen = QtGui.QPen(_qcolor(p['color']), max(1.0, p['thickness']))
        pen.setCapStyle(_ROUND_CAP)
        pen.setJoinStyle(_ROUND_JOIN)
        painter.setPen(pen)
        painter.setBrush(_NO_BRUSH)
        wh = self.win_height
        poly = QtGui.QPolygonF([
            QtCore.QPointF(px, wh - py) for px, py in p['pts']
        ])
        painter.drawPolyline(poly)

    def _paint_sprite(self, painter: Any, p: dict[str, Any]) -> None:
        gx, gy, w, h = p['gl_rect']
        if w <= 0.0 or h <= 0.0:
            return
        y = self.win_height - gy - h
        target = QtCore.QRectF(gx, y, w, h)
        pix = p['pixmap']
        src = QtCore.QRectF(0.0, 0.0, pix.width(), pix.height())
        painter.save()
        painter.setOpacity(p['opacity'])
        painter.drawPixmap(target, pix, src)
        painter.restore()

    def _paint_label(self, painter: Any, p: dict[str, Any]) -> None:
        content = p['text']
        if not content:
            return
        font, fm = self._get_font_metrics(p['font_name'], p['font_size'])
        painter.setFont(font)
        painter.setPen(_qcolor(p['color']))
        x = p['x']
        ax = p['anchor_x']
        if ax == 'center':
            x -= self.text_width(content, p['font_name'], p['font_size']) * 0.5
        elif ax == 'right':
            x -= self.text_width(content, p['font_name'], p['font_size'])
        y_qt = self.win_height - p['y']
        ay = p['anchor_y']
        if ay == 'top':
            baseline = y_qt + fm.ascent()
        elif ay == 'bottom':
            baseline = y_qt - fm.descent()
        elif ay == 'baseline':
            baseline = y_qt
        else:
            baseline = y_qt + (fm.ascent() - fm.descent()) * 0.5
        painter.drawText(QtCore.QPointF(x, baseline), content)

    def _paint_text_input(self, painter: Any, p: dict[str, Any]) -> None:
        bundle = p['bundle']
        layout: _QtTextLayout = bundle['layout']
        doc: _QtDoc = bundle['doc']
        caret: _QtCaret = bundle['caret']
        theme = p['theme']

        font, fm = self._get_font_metrics(
            theme['font_name'], theme['font_size'],
        )
        line_h = max(14.0, fm.lineSpacing())
        lines = _split_lines_with_offsets(doc.text)
        layout.content_height = max(line_h, len(lines) * line_h)

        # Keep caret horizontally visible in single-line fields
        if not layout.multiline:
            total_w = fm.horizontalAdvance(doc.text)
            if total_w <= layout.width - 4.0:
                layout.view_x = 0.0
            else:
                cx_adv = fm.horizontalAdvance(doc.text[:caret.position])
                if cx_adv - layout.view_x > layout.width - 4.0:
                    layout.view_x = max(0.0, cx_adv - layout.width + 8.0)
                elif cx_adv - layout.view_x < 0.0:
                    layout.view_x = max(0.0, cx_adv - 8.0)
        else:
            layout.view_x = 0.0
            max_scroll = max(0.0, layout.content_height - layout.height)
            layout.view_y = max(-max_scroll, min(0.0, layout.view_y))

        box = QtCore.QRectF(layout.x, layout.y, layout.width, layout.height)
        painter.save()
        painter.setClipRect(box, _INTERSECT_CLIP)
        painter.setFont(font)

        sel_s = layout.sel_start
        sel_e = layout.sel_end
        has_sel = caret.visible and sel_e > sel_s
        sel_bg = _qcolor(theme['selection_bg'])
        sel_fg = _qcolor(theme['selection_text'])
        txt_fg = _qcolor(p['text_color'])
        caret_col = _qcolor(theme['caret'])

        base_y = (
            layout.y + layout.view_y
            if layout.multiline
            else layout.y + (layout.height - line_h) * 0.5
        )
        ascent = fm.ascent()

        for row_idx, (off, line_str) in enumerate(lines):
            ly = base_y + row_idx * line_h
            if ly + line_h < layout.y or ly > layout.y + layout.height:
                continue
            lx = layout.x - layout.view_x
            line_end = off + len(line_str)

            # Selection highlight
            if has_sel and sel_e > off and sel_s < line_end:
                ls = max(0, sel_s - off)
                le = min(len(line_str), sel_e - off)
                sx0 = lx + fm.horizontalAdvance(line_str[:ls])
                sx1 = lx + fm.horizontalAdvance(line_str[:le])
                painter.fillRect(
                    QtCore.QRectF(sx0, ly, max(2.0, sx1 - sx0), line_h),
                    sel_bg,
                )
                painter.setPen(txt_fg)
                if ls > 0:
                    painter.drawText(
                        QtCore.QPointF(lx, ly + ascent), line_str[:ls],
                    )
                painter.setPen(sel_fg)
                painter.drawText(
                    QtCore.QPointF(sx0, ly + ascent), line_str[ls:le],
                )
                painter.setPen(txt_fg)
                if le < len(line_str):
                    painter.drawText(
                        QtCore.QPointF(sx1, ly + ascent), line_str[le:],
                    )
            else:
                painter.setPen(txt_fg)
                painter.drawText(QtCore.QPointF(lx, ly + ascent), line_str)

            # Blinking caret line
            if (
                caret.visible
                and caret.blink_on
                and off <= caret.position <= line_end
            ):
                cx = lx + fm.horizontalAdvance(
                    line_str[:caret.position - off],
                )
                painter.setPen(QtGui.QPen(caret_col, 1.2))
                painter.drawLine(
                    QtCore.QPointF(cx, ly + 1.0),
                    QtCore.QPointF(cx, ly + line_h - 1.0),
                )

        painter.restore()


class PyggyWidget(QtWidgets.QWidget):
    """Pure-QPainter QWidget hosting an event-driven pyggy UiContext."""

    def __init__(
        self,
        draw_fn: Callable[[Layout], None],
        theme: dict[str, Any] | None = None,
        parent: Any = None,
        on_file_drop: FileDropFunc | None = None,
        file_drops: bool | None = None,
    ) -> None:
        super().__init__(parent)
        self._draw_fn = draw_fn
        self._timers: dict[Callable[..., Any], Any] = {}
        self._last_pos: tuple[float, float] = (0.0, 0.0)
        self._last_global_pos: tuple[float, float] | None = None
        self._lock_active = False
        self._lock_restore: Any = None
        self._lock_anchor: Any = None
        self._lock_bounds: Any = None
        self._lock_last: tuple[float, float] | None = None
        self._lock_warping = False
        self._in_build = False
        self._pending_repaint = False
        self._file_drops_explicit = file_drops
        self._cache = QtPainterCache()
        self.ui = UiContext(
            width=max(1, self.width()),
            height=max(1, self.height()),
            theme=theme,
            cache=self._cache,
            hooks={
                'redraw': self.update,
                'schedule_once': self._schedule_once,
                'schedule_interval': self._schedule_interval,
                'unschedule': self._unschedule,
                'clipboard_get': self._qt_clipboard_get,
                'clipboard_set': self._qt_clipboard_set,
                'cursor': self._apply_cursor,
                'mouse_lock': self._apply_mouse_lock,
                'file_drop': on_file_drop,
                'enable_drops': self._enable_file_drops,
            },
        )
        self.setMouseTracking(True)
        self.setFocusPolicy(_STRONG_FOCUS)
        accept = (
            on_file_drop is not None
            if file_drops is None
            else bool(file_drops)
        )
        self.setAcceptDrops(accept)

    def _enable_file_drops(self) -> None:
        if self._file_drops_explicit is False:
            return
        if not self.acceptDrops():
            self.setAcceptDrops(True)

    @staticmethod
    def _screen_geometry(gpos: Any) -> Any:
        scr = QtGui.QGuiApplication.screenAt(gpos)
        if scr is None:
            scr = QtGui.QGuiApplication.primaryScreen()
        return scr.geometry() if scr is not None else None

    def _apply_mouse_lock(self, locked: bool) -> None:
        if locked:
            gpos = QtGui.QCursor.pos()
            bounds = self._screen_geometry(gpos)
            anchor = bounds.center() if bounds is not None else gpos
            self._lock_active = True
            self._lock_restore = gpos
            self._lock_bounds = bounds
            self._lock_anchor = anchor
            self._lock_last = (
                self._last_global_pos
                if self._last_global_pos is not None
                else (float(gpos.x()), float(gpos.y()))
            )
            self._lock_warping = False
            self.setCursor(_enum(QtCore.Qt, 'CursorShape', 'BlankCursor'))
            if bounds is not None:
                m = 24
                if (
                    gpos.x() <= bounds.left() + m
                    or gpos.x() >= bounds.right() - m
                    or gpos.y() <= bounds.top() + m
                    or gpos.y() >= bounds.bottom() - m
                ):
                    self._lock_warping = True
                    QtGui.QCursor.setPos(anchor)
        else:
            self._lock_active = False
            restore = self._lock_restore
            self._lock_restore = None
            self._lock_anchor = None
            self._lock_bounds = None
            self._lock_last = None
            self._lock_warping = False
            if restore is not None:
                QtGui.QCursor.setPos(restore)
                self._last_global_pos = (
                    float(restore.x()), float(restore.y()),
                )
            self._last_pos = (
                self.ui.mouse_x, self.ui.win_height - self.ui.mouse_y,
            )
            self._apply_cursor(self.ui.cursor)

    def _apply_cursor(self, name: str) -> None:
        if self._lock_active:
            return
        shape = _QT_CURSORS.get(name, _QT_CURSORS['default'])
        self.setCursor(QtGui.QCursor(shape))

    @staticmethod
    def _qt_clipboard_get() -> str:
        cb = QtGui.QGuiApplication.clipboard()
        return str(cb.text()) if cb is not None else ''

    @staticmethod
    def _qt_clipboard_set(value: str) -> None:
        cb = QtGui.QGuiApplication.clipboard()
        if cb is not None:
            cb.setText(value)

    def _schedule_once(self, fn: Callable[..., Any], delay: float) -> None:
        self._unschedule(fn)
        timer = QtCore.QTimer(self)
        timer.setSingleShot(True)

        def fire() -> None:
            self._timers.pop(fn, None)
            timer.deleteLater()
            fn(delay)

        timer.timeout.connect(fire)
        self._timers[fn] = timer
        timer.start(max(1, int(round(delay * 1000.0))))

    def _schedule_interval(
        self, fn: Callable[..., Any], interval: float,
    ) -> None:
        self._unschedule(fn)
        timer = QtCore.QTimer(self)
        timer.setSingleShot(False)

        def fire() -> None:
            if self.ui.focused_editor is not None:
                caret = self.ui.focused_editor['bundle']['caret']
                if hasattr(caret, 'blink_on'):
                    caret.blink_on = not caret.blink_on
            fn(interval)

        timer.timeout.connect(fire)
        self._timers[fn] = timer
        timer.start(max(16, int(round(interval * 1000.0))))

    def _unschedule(self, fn: Callable[..., Any]) -> None:
        timer = self._timers.pop(fn, None)
        if timer is not None:
            timer.stop()
            timer.deleteLater()

    @property
    def theme(self) -> dict[str, Any]:
        """Return the active live theme dict."""
        return self.ui.theme

    def set_theme(self, theme: dict[str, Any]) -> None:
        """Replace the active theme dict and redraw."""
        self.ui.set_theme(theme)

    def set_draw_fn(self, draw_fn: Callable[[Layout], None]) -> None:
        """Replace the draw_ui callback and request a redraw."""
        self._draw_fn = draw_fn
        self.refresh()

    def set_on_file_drop(self, callback: FileDropFunc | None) -> None:
        """Register or clear the OS file drop callback"""
        if callback is None:
            self.ui.hooks.pop('file_drop', None)
        else:
            self.ui.hooks['file_drop'] = callback
        if self._file_drops_explicit is None:
            self.setAcceptDrops(
                callback is not None or self.ui._has_drop_zones,
            )

    def refresh(self) -> None:
        """Request a redraw after mutating app_data outside pyggy."""
        self.ui.request_redraw()

    def invalidate(self) -> None:
        """Release focus and resync all widgets after reloading app_data."""
        self.ui.invalidate()

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        w = max(1, self.width())
        h = max(1, self.height())
        self.ui.on_resize(w, h)
        self._cache.win_height = self.ui.win_height

    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        w = max(1, self.width())
        h = max(1, self.height())
        s = self.ui.ui_scale()
        if self._in_build:
            self._pending_repaint = True
            draw_list = self._cache._last_draw_list
        else:
            self.ui.raw_width = float(w)
            self.ui.raw_height = float(h)
            self._cache.win_height = max(1.0, float(h) / s)
            self.ui.needs_redraw = False
            self._in_build = True
            try:
                self.ui.build(self._draw_fn)
            finally:
                self._in_build = False
            draw_list = self._cache._draw_list

        painter = QtGui.QPainter(self)
        if painter.isActive():
            # Qt crashes if the widget is destroyed with an active painter
            try:
                painter.fillRect(
                    0, 0, w, h, _qcolor(self.ui.theme['window_bg']),
                )
                if abs(s - 1.0) > 1e-4:
                    painter.scale(s, s)
                self._cache.paint(
                    painter, self.ui.win_height, draw_list=draw_list,
                )
            finally:
                painter.end()

        if self._pending_repaint and not self._in_build:
            self._pending_repaint = False
            self.update()

    def _gl_pos(self, event: Any) -> tuple[float, float]:
        x, y = _event_xy(event)
        s = self.ui.ui_scale()
        return (x / s, (float(self.height()) - y) / s)

    def mouseMoveEvent(self, event: Any) -> None:  # noqa: N802
        gxy = _event_global_xy(event)
        self._last_global_pos = gxy
        if self._lock_active and self._lock_last is not None:
            gx_s, gy_s = gxy
            lx, ly = self._lock_last
            if self._lock_warping and self._lock_anchor is not None:
                ax = float(self._lock_anchor.x())
                ay = float(self._lock_anchor.y())
                d_anc = (gx_s - ax) ** 2 + (gy_s - ay) ** 2
                d_last = (gx_s - lx) ** 2 + (gy_s - ly) ** 2
                if d_anc < d_last:
                    dx, dy = gx_s - ax, gy_s - ay
                    self._lock_warping = False
                else:
                    dx, dy = gx_s - lx, gy_s - ly
            else:
                dx, dy = gx_s - lx, gy_s - ly
            self._lock_last = (gx_s, gy_s)
            if (
                not self._lock_warping
                and self._lock_bounds is not None
                and self._lock_anchor is not None
            ):
                b = self._lock_bounds
                m = 24
                if (
                    gx_s <= b.left() + m
                    or gx_s >= b.right() - m
                    or gy_s <= b.top() + m
                    or gy_s >= b.bottom() - m
                ):
                    self._lock_warping = True
                    QtGui.QCursor.setPos(self._lock_anchor)
            if dx == 0.0 and dy == 0.0:
                return
            btns = _qt_buttons(event.buttons())
            if btns:
                s = self.ui.ui_scale()
                self.ui.on_mouse_drag(
                    self.ui.mouse_x,
                    self.ui.win_height - self.ui.mouse_y,
                    dx / s,
                    -dy / s,
                    btns,
                    _qt_mods(event.modifiers()),
                )
            return
        gx, gy = self._gl_pos(event)
        dx, dy = gx - self._last_pos[0], gy - self._last_pos[1]
        self._last_pos = (gx, gy)
        btns = _qt_buttons(event.buttons())
        if btns:
            self.ui.on_mouse_drag(
                gx, gy, dx, dy, btns, _qt_mods(event.modifiers()),
            )
        else:
            self.ui.on_mouse_motion(gx, gy, dx, dy)

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        x, y = _event_xy(event)
        is_outside = not (0 <= x < self.width() and 0 <= y < self.height())
        if self.windowType() == _POPUP_WINDOW and is_outside:
            # Qt closes a popup window clicked outside in QWidget's handler
            super().mousePressEvent(event)
            return
        self.setFocus()
        self._last_global_pos = _event_global_xy(event)
        gx, gy = self._gl_pos(event)
        self._last_pos = (gx, gy)
        self.ui.on_mouse_press(
            gx, gy, _qt_button(event.button()), _qt_mods(event.modifiers()),
        )

    def mouseDoubleClickEvent(self, event: Any) -> None:  # noqa: N802
        self.mousePressEvent(event)
        if _qt_button(event.button()) == common.MOUSE_LEFT:
            self.ui.double_clicked = True

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802
        gx, gy = self._gl_pos(event)
        self._last_pos = (gx, gy)
        self.ui.on_mouse_release(
            gx, gy, _qt_button(event.button()), _qt_mods(event.modifiers()),
        )

    def wheelEvent(self, event: Any) -> None:  # noqa: N802
        gx, gy = self._gl_pos(event)
        delta = event.angleDelta()
        self.ui.on_mouse_scroll(gx, gy, delta.x() / 120.0, delta.y() / 120.0)

    def focusNextPrevChild(self, next_child: bool) -> bool:  # noqa: N802
        if self.ui._focusables:
            return False
        return super().focusNextPrevChild(next_child)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802
        qt_k = event.key()
        mods = _qt_mods(event.modifiers())
        if qt_k == _QT_BACKTAB:
            mods |= common.MOD_SHIFT
        motions = (
            _QT_KEY_TO_CTRL_MOTION
            if mods & common.MOD_ACCEL
            else _QT_KEY_TO_MOTION
        )
        if (
            qt_k in motions
            and self.ui.focused_editor is not None
            and self.ui.open_menu is None
            and not (mods & common.MOD_ALT)
        ):
            motion = motions[qt_k]
            is_del = motion in (common.MOTION_BACKSPACE, common.MOTION_DELETE)
            if (mods & common.MOD_SHIFT) and not is_del:
                self.ui.on_text_motion_select(motion)
            else:
                self.ui.on_text_motion(motion)
            return
        sym = _QT_KEY_TO_SYMBOL.get(qt_k)
        if sym is not None:
            if self.ui.on_key_press(sym, mods):
                return
            if sym == common.KEY_ESCAPE:
                # Unused Escape: Qt closes a popup window in QWidget's handler
                super().keyPressEvent(event)
                return
        txt = event.text()
        ctrl_only = bool(mods & common.MOD_ACCEL) and not (
            mods & common.MOD_ALT
        )
        if (
            txt
            and not ctrl_only
            and (ord(txt[0]) >= 32 or txt in ('\r', '\n'))
        ):
            self.ui.on_text(txt)

    def keyReleaseEvent(self, event: Any) -> None:  # noqa: N802
        qt_k = event.key()
        if qt_k in _QT_KEY_TO_SYMBOL:
            self.ui.on_key_release(
                _QT_KEY_TO_SYMBOL[qt_k], _qt_mods(event.modifiers()),
            )

    def leaveEvent(self, event: Any) -> None:  # noqa: N802
        if not self._lock_active:
            self.ui.on_mouse_leave()
        super().leaveEvent(event)

    def focusOutEvent(self, event: Any) -> None:  # noqa: N802
        self.ui.set_mouse_lock(False)
        if self.ui.focused_id is not None:
            self.ui.clear_focus(commit=True)
        super().focusOutEvent(event)

    def _drops_enabled(self) -> bool:
        return bool(
            self.acceptDrops()
            and (
                self.ui.hooks.get('file_drop') is not None
                or self.ui._has_drop_zones
            )
        )

    def dragEnterEvent(self, event: Any) -> None:  # noqa: N802
        if self._drops_enabled() and _local_drop_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: Any) -> None:  # noqa: N802
        if self._drops_enabled() and _local_drop_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: Any) -> None:  # noqa: N802
        paths = _local_drop_paths(event) if self._drops_enabled() else []
        if not paths:
            event.ignore()
            return
        gx, gy = self._gl_pos(event)
        self._last_pos = (gx, gy)
        self.ui.on_file_drop(gx, gy, paths)
        event.acceptProposedAction()

    def closeEvent(self, event: Any) -> None:  # noqa: N802
        self.ui.delete()
        super().closeEvent(event)


def _resolve_qcolor(
    color: Any, alpha_scale: float = 1.0,
) -> QtGui.QColor:
    if isinstance(color, QtGui.QColor):
        qc = QtGui.QColor(color)
        if alpha_scale < 0.999:
            qc.setAlpha(max(0, min(255, int(round(qc.alpha() * alpha_scale)))))
        return qc
    if isinstance(color, str):
        qc = QtGui.QColor(color)
        if alpha_scale < 0.999:
            qc.setAlpha(max(0, min(255, int(round(qc.alpha() * alpha_scale)))))
        return qc
    src = theme_mod.DEFAULT_THEME['text'] if color is None else color
    r, g, b, a = common.to_rgba_u8(src, alpha_scale)
    return QtGui.QColor(r, g, b, a)


def make_pixmap(
    name: str,
    size: int = 16,
    color: Any = None,
    thickness: float | None = None,
    alpha_scale: float = 1.0,
) -> QtGui.QPixmap:
    """Render a built-in pyggy line icon into a HiDPI QPixmap"""
    strokes = icons._GLYPH_STROKES.get(name)
    if strokes is None:
        raise ValueError(
            f'Unknown icon {name!r}; expected one of {icons.glyph_names}',
        )
    dpr = 2.0
    px_size = max(4, int(round(size * dpr)))
    pix = QtGui.QPixmap(px_size, px_size)
    pix.setDevicePixelRatio(dpr)
    pix.fill(QtGui.QColor(0, 0, 0, 0))

    is_small = name in icons._SMALL_GLYPHS
    scale = 0.56 if is_small else 0.78
    r = size * scale * 0.5
    cx = size * 0.5
    cy = size * 0.5
    pen_w = (
        thickness
        if thickness is not None
        else max(1.0, (1.5 if is_small else 1.35) * (size / 16.0))
    )

    painter = QtGui.QPainter(pix)
    painter.setRenderHint(_ANTIALIAS, True)
    pen = QtGui.QPen(_resolve_qcolor(color, alpha_scale))
    pen.setWidthF(pen_w)
    pen.setCapStyle(_ROUND_CAP)
    pen.setJoinStyle(_ROUND_JOIN)
    painter.setPen(pen)
    painter.setBrush(_NO_BRUSH)
    for stroke in strokes:
        path = QtGui.QPainterPath()
        x0, y0 = stroke[0]
        path.moveTo(cx + x0 * r, cy + y0 * r)
        for px, py in stroke[1:]:
            path.lineTo(cx + px * r, cy + py * r)
        painter.drawPath(path)
    painter.end()
    return pix


def make_icon(
    name: str,
    size: int = 16,
    color: Any = None,
    thickness: float | None = None,
) -> QtGui.QIcon:
    """Build a standard QIcon from a built-in pyggy line icon"""
    ico = QtGui.QIcon()
    normal_mode = _enum(QtGui.QIcon, 'Mode', 'Normal')
    disabled_mode = _enum(QtGui.QIcon, 'Mode', 'Disabled')
    ico.addPixmap(
        make_pixmap(name, size=size, color=color, thickness=thickness),
        normal_mode,
    )
    ico.addPixmap(
        make_pixmap(
            name,
            size=size,
            color=color,
            thickness=thickness,
            alpha_scale=theme_mod.DEFAULT_THEME['disabled_alpha'],
        ),
        disabled_mode,
    )
    return ico


def _qt_file_dialog(
    mode: str,
    title: str,
    directory: str | Path | None,
    default_name: str | None,
    filters: list[tuple[str, list[str]]],
    multiple: bool,
) -> Any:
    """Native QFileDialog backend registered into pyggy.dialogs"""
    if QtWidgets.QApplication.instance() is None:
        return dialogs.UNHANDLED
    parent = QtWidgets.QApplication.activeWindow()
    start = dialogs._start_path(
        directory, default_name if mode == 'save' else None,
    )
    q_filter = ''
    if filters:
        parts = [f"{lbl} ({' '.join(pats)})" for lbl, pats in filters]
        if not any('*' in pats for _, pats in filters):
            parts.append('All files (*)')
        q_filter = ';;'.join(parts)

    dlg = QtWidgets.QFileDialog
    if mode == 'dir':
        res = dlg.getExistingDirectory(parent, title, start)
        return str(res) if res else None
    if mode == 'save':
        res, _ = dlg.getSaveFileName(parent, title, start, q_filter)
        return str(res) if res else None
    if multiple:
        res_list, _ = dlg.getOpenFileNames(parent, title, start, q_filter)
        return [str(p) for p in res_list if p]
    res, _ = dlg.getOpenFileName(parent, title, start, q_filter)
    return str(res) if res else None


dialogs.register_dialog_backend(_qt_file_dialog)


def run(
    draw_fn: DrawFunc,
    title: str = 'pyggy',
    width: int = 800,
    height: int = 600,
    resizable: bool = True,
    theme: dict[str, Any] | None = None,
    icon: str | Path | Any | None = None,
    on_file_drop: FileDropFunc | None = None,
    file_drops: bool = True,
) -> PyggyWidget:
    """Create and run a standalone Qt window hosting a PyggyWidget"""
    app = QtWidgets.QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QtWidgets.QApplication([])
    widget = PyggyWidget(
        draw_fn,
        theme=theme,
        on_file_drop=on_file_drop,
        file_drops=file_drops,
    )
    widget.setWindowTitle(title)
    if resizable:
        widget.resize(width, height)
    else:
        widget.setFixedSize(width, height)
    if icon is not None:
        if isinstance(icon, QtGui.QIcon):
            widget.setWindowIcon(icon)
        elif isinstance(icon, str) and icon in icons._GLYPH_STROKES:
            widget.setWindowIcon(make_icon(icon))
        elif isinstance(icon, (str, Path)):
            widget.setWindowIcon(QtGui.QIcon(str(icon)))
        elif isinstance(icon, QtGui.QPixmap):
            widget.setWindowIcon(QtGui.QIcon(icon))
    widget.show()
    if owns_app:
        exec_fn = getattr(app, 'exec', None) or getattr(app, 'exec_')
        exec_fn()
    return widget


__all__ = [
    'PyggyWidget',
    'QtPainterCache',
    'make_icon',
    'make_pixmap',
    'run',
]
