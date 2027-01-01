"""UI context, event routing, clipboard helper, and event-driven App window."""

import os
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pyggy import (
    common,
    layout as layout_mod,
    overlays,
    theme as theme_mod,
)

Rect = tuple[float, float, float, float]
# Ellipsis rather than object(): it stays the same object when the module is
# reloaded, while open widgets keep the old default argument values
_UNSET = ...
DrawFunc = Callable[[layout_mod.Layout], None]
FileDropFunc = Callable[[list[str]], None]

_CLIPBOARD_FALLBACK: list[str] = ['']
_CLIPBOARD_CACHE: dict[str, list[str] | None] = {}


def _detect_clipboard_cmd(
    mode: str,
    candidates: tuple[list[str], ...],
) -> list[str] | None:
    """Detect and cache an available OS clipboard CLI command."""
    if mode not in _CLIPBOARD_CACHE:
        found: list[str] | None = None
        for cmd in candidates:
            if cmd[0].startswith('wl-') and not os.environ.get(
                'WAYLAND_DISPLAY',
            ):
                continue
            if shutil.which(cmd[0]) is not None:
                found = cmd
                break
        _CLIPBOARD_CACHE[mode] = found
    return _CLIPBOARD_CACHE[mode]


def clipboard_set(value: str) -> bool:
    """Write text to the OS clipboard with silent fallback."""
    _CLIPBOARD_FALLBACK[0] = value
    cmd = _detect_clipboard_cmd(
        'set',
        (
            ['wl-copy'],
            ['xclip', '-selection', 'clipboard'],
            ['xsel', '--clipboard', '--input'],
        ),
    )
    if cmd is None:
        return False
    try:
        if cmd[0] in ('wl-copy', 'xclip'):
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            if proc.stdin is not None:
                proc.stdin.write(value.encode('utf-8'))
                proc.stdin.close()
            return True
        subprocess.run(
            cmd,
            input=value.encode('utf-8'),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=1.0,
            check=True,
        )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def clipboard_get() -> str:
    """Read text from the OS clipboard with silent fallback."""
    cmd = _detect_clipboard_cmd(
        'get',
        (
            ['wl-paste', '--no-newline'],
            ['xclip', '-selection', 'clipboard', '-o'],
            ['xsel', '--clipboard', '--output'],
        ),
    )
    if cmd is None:
        return _CLIPBOARD_FALLBACK[0]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=1.0,
            check=True,
        )
        return proc.stdout.decode('utf-8', errors='replace')
    except (OSError, subprocess.SubprocessError):
        return _CLIPBOARD_FALLBACK[0]


class UiContext:
    """Holds all transient UI state, Pyglet batch/cache, and input routing."""

    def __init__(
        self,
        width: float = 800.0,
        height: float = 600.0,
        theme: dict[str, Any] | None = None,
        batch: Any = None,
        cache: Any = None,
        hooks: dict[str, Callable[..., Any]] | None = None,
    ) -> None:
        self.raw_width = float(width)
        self.raw_height = float(height)
        self.pixel_ratio = 1.0
        self.theme = theme_mod.bind_theme(theme)
        s = self.ui_scale()
        self.win_width = max(1.0, self.raw_width / s)
        self.win_height = max(1.0, self.raw_height / s)
        if cache is not None:
            self.batch = batch
            self.cache = cache
        else:
            from pyglet import graphics as pg_graphics
            from pyggy import graphics as pg_cache

            self.batch = batch if batch is not None else pg_graphics.Batch()
            self.cache = pg_cache.PrimitiveCache(self.batch)
        self.hooks: dict[str, Callable[..., Any]] = {
            k: v for k, v in (hooks or {}).items() if v is not None
        }
        self.layout = layout_mod.Layout(self)
        self._has_drop_zones = False
        self.dropped_files: list[str] = []
        self._drop_pos: tuple[float, float] | None = None
        self.cursor = 'default'
        self._applied_cursor = 'default'
        self._mouse_locked = False

        # Interaction state (never stored in app_data)
        self.hot_id: Any = None
        self.active_id: Any = None
        self.focused_id: Any = None
        self.focused_editor: dict[str, Any] | None = None
        self.open_menu: dict[str, Any] | None = None
        self.menu_result: tuple[Any, Any] | None = None
        self.open_popup: dict[str, Any] | None = None
        self.popup_nodes: list[dict[str, Any]] = []
        self.overlay_rect: Rect | None = None
        self.panel_states: dict[Any, bool] = {}
        self.tree_states: dict[Any, dict[Any, bool]] = {}
        self.rects: dict[Any, Rect] = {}
        self.rect_clips: dict[Any, Rect | None] = {}
        self.rect_themes: dict[Any, dict[str, Any]] = {}
        self._next_rects: dict[Any, Rect] = {}
        self._next_rect_clips: dict[Any, Rect | None] = {}
        self._next_rect_themes: dict[Any, dict[str, Any]] = {}
        self._focusables: list[tuple[Any, Callable[[], None], bool]] = []
        self._next_focusables: list[tuple[Any, Callable[[], None], bool]] = []
        self.pressed_keys: list[tuple[int, int]] = []
        self.scroll_states: dict[Any, list[float]] = {}
        self.scroll_drag: dict[str, Any] | None = None
        self.split_states: dict[Any, list[float]] = {}
        self.split_saved_weights: dict[Any, dict[int, float]] = {}
        self.split_drag: dict[str, Any] | None = None
        self.table_sort_states: dict[Any, tuple[int | None, bool]] = {}
        self.table_active_col: dict[Any, int] = {}
        self.table_edit_pending: tuple[Any, int, int] | None = None
        self.selection_states: dict[Any, dict[str, Any]] = {}
        self.color_states: dict[Any, tuple[float, float]] = {}
        self.canvas_states: dict[Any, dict[str, Any]] = {}
        self.canvas_pan_id: Any = None
        self.canvas_left_id: Any = None
        self._with_stack: list[layout_mod.Layout] = []
        self.drag_state: dict[str, Any] | None = None
        self.dnd: dict[str, Any] | None = None
        self._dnd_pending: dict[str, Any] | None = None
        self._dnd_hover_rect: Rect | None = None
        self._dnd_consumed = False
        self.current_clip: Any = None
        self.current_clip_rect: Rect | None = None
        self.layer_offset = 0
        self.in_overlay = False
        self.disabled = False

        # Tooltip state (event-driven one-shot timer, 0% idle CPU)
        self.tooltip_hover_id: Any = None
        self.tooltip_text: str | None = None
        self.tooltip_ready = False
        self.tooltip_pos: tuple[float, float] = (0.0, 0.0)
        self._frame_tooltip: tuple[Any, str] | None = None
        self._tooltip_timer_active = False

        # Frame and redraw flags
        self.needs_redraw = True
        self.force_sync = False
        self.modified_ids: set[Any] = set()
        self._post_draw_modified: set[Any] = set()
        self._in_post_draw = False
        self._editor_seen = False
        self._caret_timer_active = False

        # Pointer and modifier state (Top-Left coordinates)
        self.mouse_x = -1.0
        self.mouse_y = -1.0
        self.mouse_dx = 0.0
        self.mouse_dy = 0.0
        self.mouse_down = False
        self.mouse_pressed = False
        self.mouse_released = False
        self.double_clicked = False
        self._last_click_time = -1.0
        self._last_click_pos = (-999.0, -999.0)
        self.middle_down = False
        self.middle_pressed = False
        self.middle_released = False
        self.right_pressed = False
        self.scroll_dx = 0.0
        self.scroll_dy = 0.0
        self.shift_down = False
        self.alt_down = False
        self.ctrl_down = False

    def layer(self, base_order: int) -> int:
        """Return layer order adjusted for active overlay popups."""
        return base_order + self.layer_offset

    def draw_rect(
        self,
        key: Any,
        rect: Rect,
        color: common.Color,
        order: int,
        radii: common.Radii = (0.0, 0.0, 0.0, 0.0),
        parent: Any = _UNSET,
    ) -> Any:
        """Draw a filled rectangle using Top-Left screen coordinates."""
        par = self.current_clip if parent is _UNSET else parent
        return self.cache.rect(
            key, common.to_gl_rect(rect, self.win_height), color, order,
            parent=par, radii=radii,
        )

    def draw_box(
        self,
        key: Any,
        rect: Rect,
        bg: common.Color,
        border_color: common.Color,
        order: int,
        border: float | None = None,
        radii: common.Radii = (0.0, 0.0, 0.0, 0.0),
        parent: Any = _UNSET,
    ) -> Any:
        """Draw a bordered rectangle using Top-Left screen coordinates."""
        par = self.current_clip if parent is _UNSET else parent
        bw = self.theme['border_width'] if border is None else border
        return self.cache.bordered_rect(
            key, common.to_gl_rect(rect, self.win_height), bg, border_color,
            bw, order, parent=par, radii=radii,
        )

    def draw_text(
        self,
        key: Any,
        content: str,
        x: float,
        y: float,
        color: common.Color,
        order: int,
        align: str = 'left',
        anchor_y: str = 'center',
        size: float | None = None,
        parent: Any = _UNSET,
    ) -> Any:
        """Draw themed text at Top-Left coordinates (x, y)."""
        par = self.current_clip if parent is _UNSET else parent
        theme = self.theme
        return self.cache.label(
            key, content, x, self.win_height - y, color,
            theme['font_name'],
            theme['font_size'] if size is None else size,
            align, anchor_y, order, parent=par,
        )

    def scissor(
        self,
        key: Any,
        rect: Rect,
        order: int,
        parent: Any = _UNSET,
    ) -> Any:
        """Create or update a cached clip region from a Top-Left rect."""
        par = self.current_clip if parent is _UNSET else parent
        return self.cache.get_scissor(
            key,
            common.to_gl_scissor(rect, self.win_height, self.pixel_ratio),
            order=order,
            parent=par,
        )

    def set_cursor(self, name: str) -> None:
        """Request a contextual pointer cursor for the current frame."""
        self.cursor = name

    def set_mouse_lock(self, locked: bool) -> None:
        """Lock/hide pointer for infinite relative drag, or restore it"""
        locked = bool(locked)
        if locked == self._mouse_locked:
            return
        self._mouse_locked = locked
        hook = self.hooks.get('mouse_lock')
        if hook is not None:
            hook(locked)

    def request_redraw(self) -> None:
        """Mark the UI dirty so the next event-loop tick repaints once."""
        self.needs_redraw = True
        hook = self.hooks.get('redraw')
        if hook is not None:
            hook()

    def get_clipboard(self) -> str:
        """Read text from the active backend clipboard"""
        fn = self.hooks.get('clipboard_get', clipboard_get)
        return str(fn())

    def set_clipboard(self, value: str) -> None:
        """Write text to the active backend clipboard"""
        fn = self.hooks.get('clipboard_set', clipboard_set)
        fn(value)

    def text_width(self, content: str, size: float | None = None) -> float:
        """Return the rendered width of content with the theme font."""
        if size is None:
            size = self.theme['font_size']
        return self.cache.text_width(content, self.theme['font_name'], size)

    def ui_scale(self) -> float:
        """Return the clamped global UI scale factor from theme['ui_scale']"""
        raw = self.theme.get('ui_scale', 1.0)
        if not isinstance(raw, (int, float)) or isinstance(raw, bool):
            return 1.0
        return max(0.5, min(3.0, float(raw)))

    def _sync_scale(self) -> float:
        """Keep logical viewport size and pointer aligned with ui_scale"""
        s = self.ui_scale()
        new_w = max(1.0, self.raw_width / s)
        new_h = max(1.0, self.raw_height / s)
        if (
            abs(new_w - self.win_width) > 1e-4
            or abs(new_h - self.win_height) > 1e-4
        ):
            if self.mouse_x >= 0.0 and self.mouse_y >= 0.0:
                rx = new_w / max(1.0, self.win_width)
                ry = new_h / max(1.0, self.win_height)
                self.mouse_x *= rx
                self.mouse_y *= ry
            self.win_width = new_w
            self.win_height = new_h
        return s

    def set_theme(self, theme: dict[str, Any]) -> None:
        """Bind a new external theme dict and redraw"""
        self.theme = theme_mod.bind_theme(theme)
        self._sync_scale()
        self.request_redraw()

    def refresh(self) -> None:
        """Request a redraw after mutating app_data outside pyggy."""
        self.request_redraw()

    def invalidate(self) -> None:
        """Release focus and force all widgets to resync from app_data."""
        self.clear_focus(commit=False)
        self.close_menu()
        self.close_popup()
        self._cancel_tooltip()
        self.set_mouse_lock(False)
        self.active_id = None
        self.drag_state = None
        self.scroll_drag = None
        self.split_drag = None
        self.table_edit_pending = None
        self.menu_result = None
        self.canvas_pan_id = None
        self.canvas_left_id = None
        self.selection_states.clear()
        self.color_states.clear()
        self.force_sync = True
        if hasattr(self.cache, 'prune_hidden'):
            self.cache.prune_hidden()
        self.request_redraw()

    def store_rect(self, widget_id: Any, rect: Rect) -> None:
        """Record a solved widget rect and its active clip for next frame."""
        self._next_rects[widget_id] = rect
        self._next_rect_clips[widget_id] = self.current_clip_rect
        self._next_rect_themes[widget_id] = self.theme
        self.rects[widget_id] = rect
        self.rect_clips[widget_id] = self.current_clip_rect
        self.rect_themes[widget_id] = self.theme

    def get_canvas_state(self, canvas_id: Any) -> dict[str, Any]:
        """Return persistent pan/zoom state dict for a canvas."""
        state = self.canvas_states.get(canvas_id)
        if state is None:
            state = {'pan_x': 0.0, 'pan_y': 0.0, 'zoom': 1.0}
            self.canvas_states[canvas_id] = state
        return state

    def get_panel_open(self, panel_id: Any, default_open: bool) -> bool:
        """Return whether a collapsible panel is currently expanded."""
        if panel_id not in self.panel_states:
            self.panel_states[panel_id] = default_open
        return self.panel_states[panel_id]

    def get_tree_open(
        self, tree_id: Any, node_id: Any, default_open: bool = True,
    ) -> bool:
        """Return whether a tree_view node is currently expanded."""
        states = self.tree_states.setdefault(tree_id, {})
        if node_id not in states:
            states[node_id] = default_open
        return states[node_id]

    def toggle_tree_open(
        self, tree_id: Any, node_id: Any, default_open: bool = True,
    ) -> bool:
        """Toggle expanded state of a tree_view node and return new value."""
        states = self.tree_states.setdefault(tree_id, {})
        new_val = not states.get(node_id, default_open)
        states[node_id] = new_val
        self.request_redraw()
        return new_val

    def get_scroll(self, frame_id: Any) -> list[float]:
        """Return mutable [scroll_x, scroll_y] offset for a scrollable zone."""
        state = self.scroll_states.get(frame_id)
        if state is None:
            state = [0.0, 0.0]
            self.scroll_states[frame_id] = state
        return state

    def get_split_weights(
        self,
        split_id: Any,
        defaults: list[float],
    ) -> list[float]:
        """Return persistent normalized weights for a resizable row/column."""
        state = self.split_states.get(split_id)
        if state is None or len(state) != len(defaults):
            state = list(defaults)
            self.split_states[split_id] = state
        return state

    def get_table_sort(self, table_id: Any) -> tuple[int | None, bool]:
        """Return (column_index_or_None, descending) sort state for a table."""
        return self.table_sort_states.get(table_id, (None, False))

    def cycle_table_sort(
        self, table_id: Any, col_idx: int,
    ) -> tuple[int | None, bool]:
        """Cycle table sort: unsorted -> asc -> desc -> unsorted."""
        cur_col, cur_desc = self.table_sort_states.get(table_id, (None, False))
        if cur_col != col_idx:
            nxt: tuple[int | None, bool] = (col_idx, False)
        elif not cur_desc:
            nxt = (col_idx, True)
        else:
            nxt = (None, False)
        self.table_sort_states[table_id] = nxt
        self.request_redraw()
        return nxt

    def get_table_col(self, table_id: Any, col_count: int) -> int:
        """Return clamped active column index for keyboard nav in a table."""
        if col_count <= 0:
            return 0
        cur = self.table_active_col.get(table_id, 0)
        return max(0, min(col_count - 1, cur))

    def set_table_col(self, table_id: Any, col_idx: int) -> None:
        """Set active column index for keyboard navigation in a table."""
        self.table_active_col[table_id] = max(0, int(col_idx))
        self.request_redraw()

    def mark_modified(self, widget_id: Any) -> None:
        """Record that widget_id mutated data on this frame"""
        self.modified_ids.add(widget_id)
        if self._in_post_draw:
            self._post_draw_modified.add(widget_id)
        self.request_redraw()

    def was_modified(self, widget_id: Any) -> bool:
        """Return True if widget_id mutated data on this frame."""
        return widget_id in self.modified_ids

    def point_in_rect(
        self,
        rect: Rect,
        px: float | None = None,
        py: float | None = None,
    ) -> bool:
        """Return True if Top-Left point (px, py) lies inside rect."""
        mx = self.mouse_x if px is None else px
        my = self.mouse_y if py is None else py
        x, y, w, h = rect
        return x <= mx <= x + w and y <= my <= y + h

    def hit_test(
        self,
        rect: Rect,
        widget_id: Any = None,
        allow_disabled: bool = False,
    ) -> bool:
        """Test pointer hover against rect, respecting overlays & clipping."""
        if self.disabled and not allow_disabled:
            return False
        if self.split_drag is not None:
            return False
        if self.open_menu is not None:
            kind = self.open_menu['kind']
            anchor = self.open_menu.get('anchor_rect') or self.open_menu.get(
                'rect',
            )
            is_dd_btn = kind == 'dropdown' and rect == anchor
            is_bar_item = (
                kind == 'menu_bar'
                and isinstance(widget_id, tuple)
                and len(widget_id) >= 2
                and widget_id[0] == self.open_menu.get('bar_id')
            )
            if not (is_dd_btn or is_bar_item):
                return False
        if self.open_popup is not None and not self.in_overlay:
            return False
        clip = (
            self.rect_clips.get(widget_id)
            if widget_id is not None
            else self.current_clip_rect
        )
        if clip is not None and not self.point_in_rect(clip):
            return False
        return self.point_in_rect(rect)

    def handle_button_click(self, widget_id: Any, hovered: bool) -> bool:
        """Standard press/release click state machine for button widgets."""
        if hovered and self.mouse_pressed:
            self.active_id = widget_id
        if self.active_id == widget_id and self.mouse_released:
            self.active_id = None
            if hovered:
                self.request_redraw()
                return True
        return False

    def open_context_menu(
        self,
        menu_id: Any,
        items: list[tuple[Any, str, Any]],
        pos: tuple[float, float] | None = None,
    ) -> None:
        """Open a floating context menu at pos (or pointer position)."""
        px, py = (self.mouse_x, self.mouse_y) if pos is None else pos
        if self.focused_id is not None:
            self.clear_focus(commit=True)
        self._cancel_tooltip()
        self.open_menu = {
            'id': menu_id,
            'kind': 'context',
            'rect': (px, py, 0.0, 0.0),
            'pos': (px, py),
            'items': items,
        }
        self.request_redraw()

    def consume_menu_result(self, menu_id: Any) -> Any:
        """Return and clear the chosen item for menu_id if just selected."""
        if self.menu_result is not None and self.menu_result[0] == menu_id:
            value = self.menu_result[1]
            self.menu_result = None
            return value
        return None

    def close_menu(self) -> None:
        """Close any currently open dropdown or context menu."""
        self.open_menu = None
        self.overlay_rect = None
        self.request_redraw()

    def open_popup_at(
        self,
        popup_id: Any,
        pos: tuple[float, float] | None = None,
    ) -> None:
        """Open a floating popup panel at pos (or pointer position)."""
        px, py = (self.mouse_x, self.mouse_y) if pos is None else pos
        if self.focused_id is not None:
            self.clear_focus(commit=True)
        self.close_menu()
        self._cancel_tooltip()
        self.open_popup = {
            'id': popup_id,
            'pos': (px, py),
            'rect': None,
            'just_opened': True,
        }
        self.request_redraw()

    def is_popup_open(self, popup_id: Any) -> bool:
        """Return True if popup_id is currently open."""
        return (
            self.open_popup is not None
            and self.open_popup['id'] == popup_id
        )

    def close_popup(self) -> None:
        """Close the active floating popup panel."""
        if self.open_popup is not None:
            if self.focused_id is not None:
                self.clear_focus(commit=False)
            self.open_popup = None
            self.request_redraw()

    def register_tooltip(self, widget_id: Any, text: str) -> None:
        """Record a hovered widget's tooltip text for this frame."""
        if (
            not text
            or self.mouse_down
            or self.open_menu is not None
            or self.dnd is not None
        ):
            return
        self._frame_tooltip = (widget_id, text)

    def _update_dnd_state(self) -> None:
        """Promote pending drag source past threshold or cancel if busy"""
        self._dnd_hover_rect = None
        self._dnd_consumed = False
        if (
            self.drag_state is not None
            or self.scroll_drag is not None
            or self.split_drag is not None
            or self.open_menu is not None
        ):
            self._dnd_pending = None
            return
        if (
            self._dnd_pending is not None
            and self.dnd is None
            and self.mouse_down
        ):
            dx = self.mouse_x - self._dnd_pending['x']
            dy = self.mouse_y - self._dnd_pending['y']
            if dx * dx + dy * dy >= 25.0:
                self.dnd = {
                    'id': self._dnd_pending['id'],
                    'kind': self._dnd_pending['kind'],
                    'payload': self._dnd_pending['payload'],
                    'label': self._dnd_pending['label'],
                }
                self._dnd_pending = None
                if self.active_id == self.dnd['id']:
                    self.active_id = None

    def handle_drag_source(
        self,
        anchor_id: Any,
        rect: Rect | None,
        payload: Any,
        kind: str = 'item',
        label: str | None = None,
    ) -> bool:
        """Track a drag source on rect; return True while actively dragged"""
        if (
            rect is not None
            and self.mouse_pressed
            and self.dnd is None
            and self.drag_state is None
            and self.scroll_drag is None
            and self.split_drag is None
            and self.open_menu is None
            and self.hit_test(rect, anchor_id)
        ):
            lbl = str(payload) if label is None else str(label)
            self._dnd_pending = {
                'id': anchor_id,
                'kind': kind,
                'payload': payload,
                'label': lbl,
                'x': self.mouse_x,
                'y': self.mouse_y,
            }
        return self.dnd is not None and self.dnd['id'] == anchor_id

    def handle_drop_target(
        self,
        anchor_id: Any,
        rect: Rect | None,
        accept: Any = None,
    ) -> Any:
        """Highlight rect during matching drag and return payload on drop"""
        dnd = self.dnd
        if dnd is None or rect is None or self.open_menu is not None:
            return None
        if accept is not None:
            if isinstance(accept, str):
                if dnd['kind'] != accept:
                    return None
            elif dnd['kind'] not in accept:
                return None
        if not self.hit_test(rect, anchor_id):
            return None
        self._dnd_hover_rect = rect
        self.set_cursor('hand')
        if self.mouse_released and not self._dnd_consumed:
            self._dnd_consumed = True
            self.request_redraw()
            return dnd['payload']
        return None

    def _sched_once(self, fn: Callable[..., Any], delay: float) -> None:
        hook = self.hooks.get('schedule_once')
        if hook is not None:
            hook(fn, delay)
            return
        from pyglet import clock

        clock.schedule_once(fn, delay)

    def _sched_interval(self, fn: Callable[..., Any], interval: float) -> None:
        hook = self.hooks.get('schedule_interval')
        if hook is not None:
            hook(fn, interval)
            return
        from pyglet import clock

        clock.schedule_interval(fn, interval)

    def _unsched(self, fn: Callable[..., Any]) -> None:
        hook = self.hooks.get('unschedule')
        if hook is not None:
            hook(fn)
            return
        from pyglet import clock

        clock.unschedule(fn)

    def _cancel_tooltip(self) -> None:
        if self._tooltip_timer_active:
            self._unsched(self._on_tooltip_ready)
            self._tooltip_timer_active = False
        self.tooltip_hover_id = None
        self.tooltip_text = None
        self.tooltip_ready = False

    def _on_tooltip_ready(self, _dt: float) -> None:
        self._tooltip_timer_active = False
        if self.tooltip_hover_id is not None and not self.mouse_down:
            self.tooltip_ready = True
            self.request_redraw()

    def _update_tooltip(self) -> None:
        if self._frame_tooltip is None:
            if self.tooltip_hover_id is not None or self.tooltip_ready:
                self._cancel_tooltip()
            return
        wid, text = self._frame_tooltip
        if wid != self.tooltip_hover_id:
            self._cancel_tooltip()
            self.tooltip_hover_id = wid
            self.tooltip_text = text
            self.tooltip_pos = (self.mouse_x, self.mouse_y)
            delay = self.theme['tooltip_delay']
            if delay <= 0.0:
                self.tooltip_ready = True
            else:
                self._sched_once(self._on_tooltip_ready, delay)
                self._tooltip_timer_active = True
        else:
            self.tooltip_text = text
        if self.tooltip_ready and self.tooltip_text:
            overlays.draw_tooltip_overlay(self)

    def _start_caret_timer(self) -> None:
        if not self._caret_timer_active:
            self._sched_interval(self._on_caret_blink, 0.5)
            self._caret_timer_active = True

    def _stop_caret_timer(self) -> None:
        if self._caret_timer_active:
            self._unsched(self._on_caret_blink)
            self._caret_timer_active = False

    def _on_caret_blink(self, _dt: float) -> None:
        if self.focused_id is None:
            self._stop_caret_timer()
            return
        self.request_redraw()

    def register_focusable(
        self,
        widget_id: Any,
        activate_fn: Callable[[], None],
    ) -> None:
        """Register an enabled focusable field in Tab navigation order."""
        self._next_focusables.append((widget_id, activate_fn, self.in_overlay))

    def focus_widget(self, widget_id: Any) -> None:
        """Assign keyboard focus to a non-text widget (e.g. enum)."""
        if self.focused_editor is not None:
            self.clear_focus(commit=True)
        self.focused_id = widget_id
        self.focused_editor = None
        self.request_redraw()

    def consume_key(self, symbol: int, mods: int = 0) -> bool:
        """Return True and consume (symbol, mods) from pressed_keys."""
        for idx, (p_sym, p_mods) in enumerate(self.pressed_keys):
            if p_sym == symbol and p_mods == mods:
                self.pressed_keys.pop(idx)
                return True
        return False

    def consume_shortcut(
        self,
        combo: str,
        when_typing: bool | None = None,
    ) -> bool:
        """Return True and consume combo if pressed on this frame."""
        if not self.pressed_keys:
            return False
        sym, req_mods = common.parse_shortcut(combo)
        allow_typing = (
            bool(req_mods & common.MOD_ACCEL)
            if when_typing is None
            else bool(when_typing)
        )
        if self.focused_editor is not None and not allow_typing:
            return False
        return self.consume_key(sym, req_mods)

    def _cycle_focus(self, backward: bool = False) -> bool:
        """Move focus to the next or previous enabled editable field."""
        if self.open_popup is not None:
            pool = [item for item in self._focusables if item[2]]
        else:
            pool = [item for item in self._focusables if not item[2]]
        if not pool:
            return False
        ids = [item[0] for item in pool]
        if self.focused_id in ids:
            cur_idx = ids.index(self.focused_id)
            nxt_idx = (cur_idx + (-1 if backward else 1)) % len(pool)
            self.clear_focus(commit=True)
        else:
            nxt_idx = len(pool) - 1 if backward else 0
        pool[nxt_idx][1]()
        self.request_redraw()
        return True

    def register_focused_editor(
        self,
        widget_id: Any,
        bundle: dict[str, Any],
        rect: Rect,
        on_change: Callable[[str], None] | None,
        on_commit: Callable[[str], None] | None,
        multiline: bool,
        on_step: Callable[[int], bool] | None = None,
    ) -> None:
        """Refresh the metadata of the currently focused text editor."""
        self._editor_seen = True
        self.focused_editor = {
            'id': widget_id,
            'bundle': bundle,
            'rect': rect,
            'on_change': on_change,
            'on_commit': on_commit,
            'multiline': multiline,
            'on_step': on_step,
        }

    def focus_text_editor(
        self,
        widget_id: Any,
        bundle: dict[str, Any],
        rect: Rect,
        on_change: Callable[[str], None] | None,
        on_commit: Callable[[str], None] | None,
        multiline: bool,
        click_pos: tuple[float, float] | None = None,
        select_all: bool = False,
        on_step: Callable[[int], bool] | None = None,
    ) -> None:
        """Give keyboard focus to a text editor and position its Caret."""
        if self.focused_id != widget_id:
            self.clear_focus(commit=True)

        self.focused_id = widget_id
        self.register_focused_editor(
            widget_id, bundle, rect, on_change, on_commit, multiline,
            on_step=on_step,
        )
        caret = bundle['caret']
        caret.visible = True
        if select_all:
            caret.select_all()
        elif click_pos is not None:
            rs = getattr(self.cache, 'render_scale', 1.0)
            gl_x = click_pos[0] * rs
            gl_y = (self.win_height - click_pos[1]) * rs
            caret.move_to_point(gl_x, gl_y)
        else:
            caret.position = len(bundle['doc'].text)
        self._start_caret_timer()
        self.request_redraw()

    def clear_focus(self, commit: bool = True) -> None:
        """Release keyboard focus and hide the active Caret."""
        editor = self.focused_editor
        self.focused_id = None
        self.focused_editor = None
        self._stop_caret_timer()
        self.request_redraw()
        if editor is None:
            return
        bundle = editor['bundle']
        caret = bundle['caret']
        caret.mark = None
        bundle['layout'].set_selection(0, 0)
        caret.visible = False
        # Last, so an error in on_commit cannot leave the editor focused
        if commit and editor['on_commit'] is not None:
            res = editor['on_commit'](bundle['doc'].text)
            if res is not False:
                self.mark_modified(editor['id'])

    def build(self, draw_fn: DrawFunc) -> None:
        """Run one frame, leaving a clean state behind if user code raises"""
        base_theme = self.theme
        try:
            self._build_frame(draw_fn)
        except Exception:
            # Widgets swap in zoomed themes, and an uncleared click would
            # raise the same error again on every following frame
            self.theme = base_theme
            self._end_input_frame()
            raise

    def _build_frame(self, draw_fn: DrawFunc) -> None:
        """Execute draw_fn, solve layout & overlays, and update cache"""
        build_scale = self._sync_scale()
        self.hot_id = None
        self.cursor = 'default'
        self.overlay_rect = None
        self.popup_nodes.clear()
        self._frame_tooltip = None
        self._editor_seen = False
        self._in_post_draw = False
        self._post_draw_modified = set()
        self._next_rects = {}
        self._next_rect_clips = {}
        self._next_rect_themes = {}
        self._next_focusables = []
        self.layer_offset = 0
        self.in_overlay = False
        self.disabled = False
        self.cache.alpha_scale = 1.0
        self.current_clip = None
        self.current_clip_rect = None

        self.cache.begin_frame()
        self._update_dnd_state()
        self.layout.reset(self.win_width, self.win_height)
        draw_fn(self.layout)
        self.in_overlay = False
        self.layout.solve()

        # Solve any open floating popup and menu overlays on top
        self._in_post_draw = True
        if self.popup_nodes:
            self._solve_popups()
        # A popup opened after its popup() call is first declared next frame
        if self.open_popup is not None and not self.open_popup['just_opened']:
            open_pid = self.open_popup['id']
            if not any(p['id'] == open_pid for p in self.popup_nodes):
                self.close_popup()

        overlays.draw_menu_overlay(self)
        if self.focused_editor is not None and not self._editor_seen:
            # Its widget is gone: keep the typed value, as when clicking away
            self.clear_focus(commit=True)
        elif (
            self.focused_id is not None
            and self.focused_editor is None
            and self.focused_id not in self._next_rects
        ):
            self.focused_id = None
        self._in_post_draw = False
        self._update_tooltip()
        overlays.draw_dnd_overlay(self)
        self.cache.end_frame()
        self.rects = self._next_rects
        self.rect_clips = self._next_rect_clips
        self.rect_themes = self._next_rect_themes
        self._focusables = self._next_focusables

        if self.cursor != self._applied_cursor:
            self._applied_cursor = self.cursor
            hook = self.hooks.get('cursor')
            if hook is not None:
                hook(self.cursor)

        self._end_input_frame()
        self.force_sync = False
        if abs(self.ui_scale() - build_scale) > 1e-4:
            self._sync_scale()
            self.request_redraw()

    def _end_input_frame(self) -> None:
        """Finish released drags and clear all one-frame input state"""
        if self.mouse_released:
            self.set_mouse_lock(False)
            self.active_id = None
            self.drag_state = None
            self.dnd = None
            self._dnd_pending = None
            self.scroll_drag = None
            self.split_drag = None
            self.canvas_left_id = None
            if not self.middle_down:
                self.canvas_pan_id = None
        elif not self.mouse_down and (
            self.dnd is not None or self._dnd_pending is not None
        ):
            self.dnd = None
            self._dnd_pending = None
        elif self._mouse_locked and self.drag_state is None:
            self.set_mouse_lock(False)
        if self.middle_released:
            self.canvas_pan_id = None
        if self.open_popup is not None:
            self.open_popup['just_opened'] = False
        self.mouse_dx = 0.0
        self.mouse_dy = 0.0
        self.mouse_pressed = False
        self.mouse_released = False
        self.double_clicked = False
        self.middle_pressed = False
        self.middle_released = False
        self.right_pressed = False
        self.scroll_dx = 0.0
        self.scroll_dy = 0.0
        self.pressed_keys.clear()
        self.dropped_files = []
        self._drop_pos = None
        self.modified_ids = self._post_draw_modified
        self._post_draw_modified = set()

    def _solve_popups(self) -> None:
        """Lay out and render open popup panels on top of the main UI"""
        self.layer_offset = common.LAYER_OVERLAY_OFFSET
        self.in_overlay = True
        self.current_clip = None
        self.current_clip_rect = None
        for pnode in self.popup_nodes:
            rect = layout_mod.solve_popup(pnode, self)
            if self.open_popup and self.open_popup['id'] == pnode['id']:
                self.open_popup['rect'] = rect
                just_opened = self.open_popup.get('just_opened', False)
                dismiss = pnode.get('dismiss_on_outside', True)
                if (
                    dismiss
                    and self.mouse_pressed
                    and not just_opened
                    and not self.point_in_rect(rect)
                    and self.open_menu is None
                ):
                    self.close_popup()
        self.layer_offset = 0
        self.in_overlay = False

    def _sync_editor_change(self) -> None:
        editor = self.focused_editor
        if editor is None:
            return
        if editor['on_change'] is not None:
            editor['on_change'](editor['bundle']['doc'].text)
            self.mark_modified(editor['id'])

    def _get_selected_text(self, bundle: dict[str, Any]) -> str:
        caret = bundle['caret']
        if caret.mark is None:
            return ''
        start = min(caret.position, caret.mark)
        end = max(caret.position, caret.mark)
        return bundle['doc'].text[start:end]

    def _delete_selection(self, bundle: dict[str, Any]) -> bool:
        caret = bundle['caret']
        if caret.mark is None:
            return False
        start = min(caret.position, caret.mark)
        end = max(caret.position, caret.mark)
        if end > start:
            bundle['doc'].delete_text(start, end)
            caret.position = start
        caret.mark = None
        bundle['layout'].set_selection(0, 0)
        return True

    def on_resize(self, width: int, height: int) -> None:
        """Update viewport dimensions, dismiss floating menus, and redraw."""
        self.raw_width = float(width)
        self.raw_height = float(height)
        s = self.ui_scale()
        fw = max(1.0, self.raw_width / s)
        fh = max(1.0, self.raw_height / s)
        changed = fw != self.win_width or fh != self.win_height
        self.win_width = fw
        self.win_height = fh
        if changed and self.open_menu is not None:
            self.close_menu()
        self.request_redraw()

    def on_mouse_motion(
        self, x: float, y: float, dx: float, dy: float,
    ) -> None:
        """Track pointer position in Top-Left coordinates"""
        self._sync_scale()
        self.mouse_x = x
        self.mouse_y = self.win_height - y
        self.mouse_dx += dx
        self.mouse_dy -= dy
        self.request_redraw()

    def on_mouse_leave(self) -> None:
        """Reset pointer hover state when cursor leaves the viewport"""
        if self.mouse_down or self.middle_down:
            # A drag continues outside the window from its last position
            return
        self.mouse_x = -1.0
        self.mouse_y = -1.0
        self._cancel_tooltip()
        self.request_redraw()

    def on_mouse_press(
        self, x: float, y: float, button: int, modifiers: int,
    ) -> None:
        """Handle left/middle/right mouse press and outside-click unfocus"""
        self._sync_scale()
        self.mouse_x = x
        self.mouse_y = self.win_height - y
        self.mouse_dx = 0.0
        self.mouse_dy = 0.0
        self.shift_down = bool(modifiers & common.MOD_SHIFT)
        self.alt_down = bool(modifiers & common.MOD_ALT)
        self.ctrl_down = bool(modifiers & common.MOD_ACCEL)
        self._cancel_tooltip()

        if button == common.MOUSE_MIDDLE:
            self.middle_down = True
            self.middle_pressed = True
            self.request_redraw()
            return
        if button == common.MOUSE_RIGHT:
            self.right_pressed = True
            self.request_redraw()
            return
        if button != common.MOUSE_LEFT:
            return

        if self.focused_editor is not None:
            ed_id = self.focused_editor['id']
            ed_clip = self.rect_clips.get(ed_id)
            in_clip = ed_clip is None or self.point_in_rect(ed_clip)
            if (
                self.open_menu is None
                and in_clip
                and self.point_in_rect(self.focused_editor['rect'])
            ):
                caret = self.focused_editor['bundle']['caret']
                rs = getattr(self.cache, 'render_scale', 1.0)
                caret.on_mouse_press(x * rs, y * rs, button, modifiers)
                self.request_redraw()
                return
            self.clear_focus(commit=True)
        elif self.focused_id is not None:
            self.focused_id = None

        now = time.monotonic()
        lx, ly = self._last_click_pos
        if (
            now - self._last_click_time <= 0.45
            and abs(self.mouse_x - lx) <= 6.0
            and abs(self.mouse_y - ly) <= 6.0
        ):
            self.double_clicked = True
            self._last_click_time = -1.0
        else:
            self.double_clicked = False
            self._last_click_time = now
            self._last_click_pos = (self.mouse_x, self.mouse_y)

        self.mouse_down = True
        self.mouse_pressed = True
        self.request_redraw()

    def on_mouse_drag(
        self,
        x: float,
        y: float,
        dx: float,
        dy: float,
        buttons: int,
        modifiers: int,
    ) -> None:
        """Route drag to focused Caret, canvas pan, or draggable widgets"""
        self._sync_scale()
        if not self._mouse_locked:
            self.mouse_x = x
            self.mouse_y = self.win_height - y
        self.shift_down = bool(modifiers & common.MOD_SHIFT)
        self.alt_down = bool(modifiers & common.MOD_ALT)
        self.ctrl_down = bool(modifiers & common.MOD_ACCEL)
        if not (buttons & (common.MOUSE_LEFT | common.MOUSE_MIDDLE)):
            return
        self.mouse_dx += dx
        self.mouse_dy -= dy
        if buttons & common.MOUSE_MIDDLE:
            self.request_redraw()
            return
        lx, ly = self._last_click_pos
        if abs(self.mouse_x - lx) > 6.0 or abs(self.mouse_y - ly) > 6.0:
            self._last_click_time = -1.0
        if (
            self.focused_editor is not None
            and self.active_id is None
            and self.scroll_drag is None
        ):
            caret = self.focused_editor['bundle']['caret']
            rs = getattr(self.cache, 'render_scale', 1.0)
            caret.on_mouse_drag(
                x * rs, y * rs, dx * rs, dy * rs, buttons, modifiers,
            )
            self.request_redraw()
            return
        self.request_redraw()

    def on_mouse_release(
        self, x: float, y: float, button: int, modifiers: int,
    ) -> None:
        """Handle mouse button release"""
        self._sync_scale()
        if not self._mouse_locked:
            self.mouse_x = x
            self.mouse_y = self.win_height - y
        self.shift_down = bool(modifiers & common.MOD_SHIFT)
        self.alt_down = bool(modifiers & common.MOD_ALT)
        self.ctrl_down = bool(modifiers & common.MOD_ACCEL)
        if button == common.MOUSE_MIDDLE:
            self.middle_down = False
            self.middle_released = True
            self.request_redraw()
            return
        if button != common.MOUSE_LEFT:
            return
        self.set_mouse_lock(False)
        self.mouse_down = False
        self.mouse_released = True
        self.request_redraw()

    def on_mouse_scroll(
        self, x: float, y: float, scroll_x: float, scroll_y: float,
    ) -> None:
        """Route scroll wheel to focused multiline text_area or scroll area"""
        self._sync_scale()
        self.mouse_x = x
        self.mouse_y = self.win_height - y
        self._cancel_tooltip()

        editor = self.focused_editor
        if (
            editor is not None
            and editor['multiline']
            and self.open_menu is None
            and self.point_in_rect(editor['rect'])
        ):
            ed_clip = self.rect_clips.get(editor['id'])
            if ed_clip is None or self.point_in_rect(ed_clip):
                txt_layout = editor['bundle']['layout']
                if txt_layout.content_height > txt_layout.height:
                    rs = getattr(self.cache, 'render_scale', 1.0)
                    editor['bundle']['caret'].on_mouse_scroll(
                        x * rs, y * rs, scroll_x, scroll_y,
                    )
                    self.request_redraw()
                    return

        self.scroll_dx += scroll_x
        self.scroll_dy += scroll_y
        self.request_redraw()

    def on_key_press(self, symbol: int, modifiers: int) -> bool:
        """Handle shortcut keys, Tab cycling, focus exit, and clipboard."""
        self.shift_down = bool(modifiers & common.MOD_SHIFT)
        self.alt_down = bool(modifiers & common.MOD_ALT)
        self.ctrl_down = bool(modifiers & common.MOD_ACCEL)
        if symbol == common.KEY_ESCAPE:
            if self.dnd is not None or self._dnd_pending is not None:
                self.dnd = None
                self._dnd_pending = None
                self.request_redraw()
                return True
            if self._mouse_locked:
                self.set_mouse_lock(False)
                self.drag_state = None
                self.active_id = None
                self.request_redraw()
                return True
            if self.open_menu is not None:
                self.close_menu()
                return True
            if self.open_popup is not None:
                self.close_popup()
                return True
            if self.focused_id is not None:
                prev_id = self.focused_id
                self.clear_focus(commit=False)
                if (
                    isinstance(prev_id, tuple)
                    and len(prev_id) == 4
                    and prev_id[1] == 't_edit'
                ):
                    self.focused_id = prev_id[0]
                return True
            self.pressed_keys.append(
                (symbol, modifiers & common.MOD_SHORTCUT_MASK),
            )
            self.request_redraw()
            return False

        if (
            symbol in (common.KEY_TAB, common.KEY_ISO_LEFT_TAB)
            and self.open_menu is None
            and not (modifiers & (common.MOD_ACCEL | common.MOD_ALT))
        ):
            backward = (
                symbol == common.KEY_ISO_LEFT_TAB
                or bool(modifiers & common.MOD_SHIFT)
            )
            if self._cycle_focus(backward=backward):
                return True

        ctrl = bool(modifiers & common.MOD_ACCEL)
        if self.open_menu is not None and self.open_menu.get('searchable'):
            if symbol == common.KEY_BACKSPACE:
                cur_q = str(self.open_menu.get('query') or '')
                self.open_menu['query'] = '' if ctrl else cur_q[:-1]
                self.open_menu['scroll'] = 0.0
                self.open_menu['kb_idx'] = None
                self.request_redraw()
                return True
            if ctrl and symbol == common.KEY_V:
                pasted = (
                    self.get_clipboard()
                    .replace('\r', '')
                    .replace('\n', '')
                    .replace('\t', '')
                )
                if pasted:
                    self.open_menu['query'] = (
                        str(self.open_menu.get('query') or '') + pasted
                    )
                    self.open_menu['scroll'] = 0.0
                    self.open_menu['kb_idx'] = None
                    self.request_redraw()
                return True
            nav_keys = (
                common.KEY_UP,
                common.KEY_DOWN,
                common.KEY_HOME,
                common.KEY_END,
                common.KEY_PAGEUP,
                common.KEY_PAGEDOWN,
                common.KEY_ENTER,
                common.KEY_RETURN,
            )
            if symbol in nav_keys:
                self.pressed_keys.append(
                    (symbol, modifiers & common.MOD_SHORTCUT_MASK),
                )
                self.request_redraw()
                return True
            return False

        editor = self.focused_editor
        if editor is not None and self.open_menu is None:
            if (
                ctrl
                and symbol in (common.KEY_BACKSPACE, common.KEY_DELETE)
                and not (modifiers & common.MOD_ALT)
            ):
                is_bs = symbol == common.KEY_BACKSPACE
                caret = editor['bundle']['caret']
                if caret.mark is None or caret.mark == caret.position:
                    self.on_text_motion_select(
                        common.MOTION_PREVIOUS_WORD
                        if is_bs
                        else common.MOTION_NEXT_WORD,
                    )
                self.on_text_motion(
                    common.MOTION_BACKSPACE
                    if is_bs
                    else common.MOTION_DELETE,
                )
                return True
            if (
                symbol in (common.KEY_RETURN, common.KEY_ENTER)
                and not editor['multiline']
            ):
                prev_id = self.focused_id
                self.clear_focus(commit=True)
                if (
                    isinstance(prev_id, tuple)
                    and len(prev_id) == 4
                    and prev_id[1] == 't_edit'
                ):
                    self.focused_id = prev_id[0]
                return True

            if (
                editor.get('on_step') is not None
                and symbol in (common.KEY_UP, common.KEY_DOWN)
                and not (modifiers & common.MOD_SHORTCUT_MASK)
            ):
                return True

            if ctrl and not (modifiers & (common.MOD_SHIFT | common.MOD_ALT)):
                bundle = editor['bundle']
                caret = bundle['caret']
                if symbol == common.KEY_A:
                    caret.select_all()
                    self.request_redraw()
                    return True
                if symbol == common.KEY_C:
                    selected = self._get_selected_text(bundle)
                    if selected:
                        self.set_clipboard(selected)
                    return True
                if symbol == common.KEY_X:
                    selected = self._get_selected_text(bundle)
                    if selected:
                        self.set_clipboard(selected)
                        self._delete_selection(bundle)
                        self._sync_editor_change()
                        self.request_redraw()
                    return True
                if symbol == common.KEY_V:
                    pasted = self.get_clipboard()
                    pasted = pasted.replace('\r\n', '\n').replace('\r', '\n')
                    if not editor['multiline']:
                        pasted = pasted.replace('\n', ' ')
                    if pasted:
                        self._delete_selection(bundle)
                        pos = caret.position
                        bundle['doc'].insert_text(pos, pasted)
                        caret.position = pos + len(pasted)
                        self._sync_editor_change()
                        self.request_redraw()
                    return True

        bare_mods = (
            common.KEY_LSHIFT,
            common.KEY_RSHIFT,
            common.KEY_LALT,
            common.KEY_RALT,
            common.KEY_LCTRL,
            common.KEY_RCTRL,
        )
        if symbol not in bare_mods:
            self.pressed_keys.append(
                (symbol, modifiers & common.MOD_SHORTCUT_MASK),
            )
            self.request_redraw()
        return False

    def on_key_release(self, _symbol: int, modifiers: int) -> None:
        """Track modifier key release."""
        self.shift_down = bool(modifiers & common.MOD_SHIFT)
        self.alt_down = bool(modifiers & common.MOD_ALT)
        self.ctrl_down = bool(modifiers & common.MOD_ACCEL)

    def on_text(self, text_value: str) -> bool:
        """Route typed text to searchable menus or the focused Caret."""
        if self.open_menu is not None and self.open_menu.get('searchable'):
            clean = (
                text_value.replace('\r', '')
                .replace('\n', '')
                .replace('\t', '')
            )
            if not clean:
                return True
            self.open_menu['query'] = (
                str(self.open_menu.get('query') or '') + clean
            )
            self.open_menu['scroll'] = 0.0
            self.open_menu['kb_idx'] = None
            self.request_redraw()
            return True
        editor = self.focused_editor
        if editor is None or self.open_menu is not None:
            return False
        if not editor['multiline']:
            text_value = (
                text_value.replace('\r', '')
                .replace('\n', '')
                .replace('\t', '')
            )
            if not text_value:
                return True
        elif text_value == '\t':
            return True
        editor['bundle']['caret'].on_text(text_value)
        self._sync_editor_change()
        self.request_redraw()
        return True

    def on_text_motion(self, motion: int) -> bool:
        """Route cursor navigation exclusively to the focused Caret"""
        editor = self.focused_editor
        if editor is None or self.open_menu is not None:
            return False
        if motion in (common.MOTION_COPY, common.MOTION_PASTE):
            return True
        on_step = editor.get('on_step')
        doc = editor['bundle']['doc']
        caret = editor['bundle']['caret']
        if on_step is not None:
            if motion in (common.MOTION_UP, common.MOTION_DOWN):
                on_step(1 if motion == common.MOTION_UP else -1)
                self.request_redraw()
                return True
            if (
                motion == common.MOTION_RIGHT
                and caret.mark is None
                and caret.position >= len(doc.text)
                and on_step(0)
            ):
                self.request_redraw()
                return True
        before = doc.text
        caret.on_text_motion(motion)
        if doc.text != before:
            self._sync_editor_change()
        self.request_redraw()
        return True

    def on_text_motion_select(self, motion: int) -> bool:
        """Route selection motions exclusively to the focused Caret"""
        editor = self.focused_editor
        if editor is None or self.open_menu is not None:
            return False
        editor['bundle']['caret'].on_text_motion_select(motion)
        self.request_redraw()
        return True

    def register_drop_zone(self) -> None:
        """Mark this UI as having drop zones and enable OS drops"""
        self._has_drop_zones = True
        hook = self.hooks.get('enable_drops')
        if hook is not None:
            hook()

    def consume_drop(
        self,
        rect: Rect | None,
        widget_id: Any = None,
    ) -> list[str]:
        """Return and consume dropped OS file paths if inside rect"""
        self.register_drop_zone()
        if not self.dropped_files or self._drop_pos is None:
            return []
        if self.disabled or self.open_menu is not None:
            return []
        if self.open_popup is not None and not self.in_overlay:
            return []
        if rect is not None:
            dx, dy = self._drop_pos
            if not self.point_in_rect(rect, dx, dy):
                return []
            if widget_id is not None:
                clip = self.rect_clips.get(widget_id)
                if clip is not None and not self.point_in_rect(clip, dx, dy):
                    return []
        files = list(self.dropped_files)
        self.dropped_files = []
        self._drop_pos = None
        return files

    def on_file_drop(
        self, x: float, y: float, paths: list[str],
    ) -> bool:
        """Deliver OS file drop paths and update pointer coordinates"""
        self.mouse_x = float(x)
        self.mouse_y = self.win_height - float(y)
        if not paths:
            return False
        drop_hook = self.hooks.get('file_drop')
        if drop_hook is None and not self._has_drop_zones:
            return False
        clean = list(paths)
        self.dropped_files = clean
        self._drop_pos = (self.mouse_x, self.mouse_y)
        if drop_hook is not None:
            drop_hook(list(clean))
        self.request_redraw()
        return True

    def delete(self) -> None:
        """Release all timers and Pyglet GPU resources."""
        self.set_mouse_lock(False)
        self._stop_caret_timer()
        self._cancel_tooltip()
        self.cache.delete_all()


class App:
    """Event-driven Pyglet 2.x window hosting a pyggy UI (0% idle CPU)."""

    def __init__(
        self,
        draw_fn: DrawFunc,
        title: str = 'pyggy',
        width: int = 800,
        height: int = 600,
        resizable: bool = True,
        theme: dict[str, Any] | None = None,
        icon: str | Path | Any | None = None,
        on_file_drop: FileDropFunc | None = None,
        file_drops: bool = True,
    ) -> None:
        import pyglet
        from pyglet import clock, event, gl
        from pyglet.window import key as pg_key

        # X11 maps Shift+Tab to XK_ISO_Left_Tab (0xFE20), which Pyglet's Xlib
        # backend mangles into user_key(keycode) unless present in _key_names.
        pg_key._key_names.setdefault(common.KEY_ISO_LEFT_TAB, 'ISO_LEFT_TAB')

        self._pyglet = pyglet
        self._clock = clock
        self._event = event
        self._gl = gl
        self.draw_fn = draw_fn
        self._redraw_scheduled = False
        self._in_draw = False
        self._closed = False
        self._cursors: dict[str, Any] = {}
        self._lock_pos: tuple[int, int] | None = None
        self._lock_skip_warp = False
        enable_drops = bool(file_drops or on_file_drop is not None)
        self.window = pyglet.window.Window(
            width=width,
            height=height,
            caption=title,
            resizable=resizable,
            file_drops=enable_drops,
        )
        if enable_drops:
            _patch_xlib_xdnd(self.window)
        self._orig_window_close = self.window.close
        setattr(self.window, 'close', self._safe_window_close)
        if icon is not None:
            self.set_icon(icon)
        self.ui = UiContext(
            width=width,
            height=height,
            theme=theme,
            hooks={
                'redraw': self._schedule_redraw,
                'clipboard_get': self._pyglet_clipboard_get,
                'clipboard_set': self._pyglet_clipboard_set,
                'cursor': self._apply_cursor,
                'mouse_lock': self._apply_mouse_lock,
                'file_drop': on_file_drop,
            },
        )
        self.ui.pixel_ratio = (
            float(self.window.get_pixel_ratio()) * self.ui.ui_scale()
        )
        self._bind_events()

    def set_icon(self, icon: str | Path | Any) -> None:
        """Set the window/taskbar icon from a file path or Pyglet image."""
        img = (
            self._pyglet.image.load(str(icon))
            if isinstance(icon, (str, Path))
            else icon
        )
        self.window.set_icon(img)

    def _bind_events(self) -> None:
        win = self.window
        gl = self._gl
        event = self._event
        clock = self._clock

        @win.event
        def on_draw() -> None:
            if self._closed or win.context is None:
                return
            self._in_draw = True
            try:
                self.ui.needs_redraw = False
                s = self.ui.ui_scale()
                self.ui.raw_width = float(win.width)
                self.ui.raw_height = float(win.height)
                self.ui.pixel_ratio = float(win.get_pixel_ratio()) * s
                self.ui.cache.render_scale = s
                r, g, b, a = self.ui.theme['window_bg']
                gl.glClearColor(float(r), float(g), float(b), float(a))
                win.clear()
                self.ui.build(self.draw_fn)
                if not self._closed and win.context is not None:
                    self.ui.batch.draw()
            finally:
                self._in_draw = False

        @win.event
        def on_resize(width: int, height: int) -> None:
            self.ui.pixel_ratio = (
                float(win.get_pixel_ratio()) * self.ui.ui_scale()
            )
            self.ui.on_resize(width, height)

        @win.event
        def on_expose() -> None:
            self.ui.request_redraw()

        @win.event
        def on_show() -> None:
            self.ui.request_redraw()

        @win.event
        def on_mouse_motion(x: float, y: float, dx: float, dy: float) -> None:
            s = self.ui.ui_scale()
            self.ui.on_mouse_motion(x / s, y / s, dx / s, dy / s)

        @win.event
        def on_mouse_leave(_x: float, _y: float) -> None:
            if not self.ui._mouse_locked:
                self.ui.on_mouse_leave()

        @win.event
        def on_deactivate() -> None:
            self.ui.set_mouse_lock(False)
            if self.ui.focused_id is not None:
                self.ui.clear_focus(commit=True)

        @win.event
        def on_mouse_press(
            x: float, y: float, button: int, modifiers: int,
        ) -> None:
            s = self.ui.ui_scale()
            self.ui.on_mouse_press(x / s, y / s, button, modifiers)

        @win.event
        def on_mouse_drag(
            x: float,
            y: float,
            dx: float,
            dy: float,
            buttons: int,
            modifiers: int,
        ) -> None:
            if self._lock_skip_warp:
                cx = win.width * 0.5
                cy = win.height * 0.5
                if abs(x - cx) <= 2.0 and abs(y - cy) <= 2.0:
                    self._lock_skip_warp = False
                    if abs(dx) > 10.0 or abs(dy) > 10.0:
                        return
            s = self.ui.ui_scale()
            self.ui.on_mouse_drag(
                x / s, y / s, dx / s, dy / s, buttons, modifiers,
            )

        @win.event
        def on_mouse_release(
            x: float, y: float, button: int, modifiers: int,
        ) -> None:
            s = self.ui.ui_scale()
            self.ui.on_mouse_release(x / s, y / s, button, modifiers)

        @win.event
        def on_mouse_scroll(
            x: float, y: float, scroll_x: float, scroll_y: float,
        ) -> None:
            s = self.ui.ui_scale()
            self.ui.on_mouse_scroll(x / s, y / s, scroll_x, scroll_y)

        @win.event
        def on_key_press(symbol: int, modifiers: int) -> object:
            if self.ui.on_key_press(symbol, modifiers):
                return event.EVENT_HANDLED
            if symbol == common.KEY_ESCAPE:
                return event.EVENT_HANDLED
            return event.EVENT_UNHANDLED

        @win.event
        def on_key_release(symbol: int, modifiers: int) -> None:
            if symbol in (common.KEY_TAB, common.KEY_ISO_LEFT_TAB):
                pressed = getattr(win, 'pressed_keys', None)
                if isinstance(pressed, set):
                    pressed.discard(common.KEY_TAB)
                    pressed.discard(common.KEY_ISO_LEFT_TAB)
            self.ui.on_key_release(symbol, modifiers)

        @win.event
        def on_text(text_value: str) -> object:
            if self.ui.on_text(text_value):
                return event.EVENT_HANDLED
            return event.EVENT_UNHANDLED

        @win.event
        def on_text_motion(motion: int) -> object:
            if self.ui.on_text_motion(motion):
                return event.EVENT_HANDLED
            return event.EVENT_UNHANDLED

        @win.event
        def on_text_motion_select(motion: int) -> object:
            if self.ui.on_text_motion_select(motion):
                return event.EVENT_HANDLED
            return event.EVENT_UNHANDLED

        @win.event
        def on_file_drop(x: int, y: int, paths: list[str]) -> None:
            s = self.ui.ui_scale()
            self.ui.on_file_drop(x / s, y / s, paths)

        @win.event
        def on_close() -> None:
            self._closed = True
            clock.unschedule(self._do_redraw)
            self.ui.delete()

    def _safe_window_close(self) -> None:
        if self._in_draw:
            self.close()
            return
        self._closed = True
        self._clock.unschedule(self._do_redraw)
        self.ui.delete()
        if self.window.context is not None:
            self._orig_window_close()

    def _finish_close(self, _dt: float) -> None:
        self._clock.unschedule(self._do_redraw)
        self.ui.delete()
        if self.window.context is not None:
            self._orig_window_close()

    def close(self) -> None:
        """Safely close the window (including from inside draw_ui)."""
        if self._closed:
            return
        self._closed = True
        self._clock.unschedule(self._do_redraw)
        if self._in_draw:
            self._clock.schedule_once(self._finish_close, 0)
        else:
            self._finish_close(0.0)

    def _pyglet_clipboard_get(self) -> str:
        if not self._closed and self.window.context is not None:
            getter = getattr(self.window, 'get_clipboard_text', None)
            if callable(getter):
                try:
                    text = getter()
                    if isinstance(text, str):
                        return text
                except Exception:
                    pass
        return clipboard_get()

    def _pyglet_clipboard_set(self, value: str) -> None:
        _CLIPBOARD_FALLBACK[0] = value
        if not self._closed and self.window.context is not None:
            setter = getattr(self.window, 'set_clipboard_text', None)
            if callable(setter):
                try:
                    setter(value)
                    return
                except Exception:
                    pass
        clipboard_set(value)

    def _apply_mouse_lock(self, locked: bool) -> None:
        if self._closed or self.window.context is None:
            return
        if locked:
            s = self.ui.ui_scale()
            self._lock_pos = (
                int(round(self.ui.mouse_x * s)),
                int(round((self.ui.win_height - self.ui.mouse_y) * s)),
            )
            self._lock_skip_warp = True
            self.window.set_exclusive_mouse(True)
        else:
            self._lock_skip_warp = False
            self.window.set_exclusive_mouse(False)
            if self._lock_pos is not None:
                lx, ly = self._lock_pos
                self._lock_pos = None
                try:
                    self.window.set_mouse_position(lx, ly)
                except Exception:
                    pass
            self._apply_cursor(self.ui.cursor)

    def _apply_cursor(self, name: str) -> None:
        if (
            self._closed
            or self.window.context is None
            or self.ui._mouse_locked
        ):
            return
        if name == 'default':
            self.window.set_mouse_cursor(None)
            return
        cursor = self._cursors.get(name)
        if cursor is None:
            win_cls = self._pyglet.window.Window
            mapping = {
                'text': win_cls.CURSOR_TEXT,
                'size_ew': win_cls.CURSOR_SIZE_LEFT_RIGHT,
                'size_ns': win_cls.CURSOR_SIZE_UP_DOWN,
                'move': win_cls.CURSOR_SIZE,
                'hand': win_cls.CURSOR_HAND,
            }
            const = mapping.get(name)
            if const is None:
                self.window.set_mouse_cursor(None)
                return
            try:
                cursor = self.window.get_system_mouse_cursor(const)
            except Exception:
                return
            self._cursors[name] = cursor
        self.window.set_mouse_cursor(cursor)

    def _schedule_redraw(self) -> None:
        if self._closed or self._redraw_scheduled:
            return
        self._redraw_scheduled = True
        self._clock.schedule_once(self._do_redraw, 0)

    def _do_redraw(self, dt: float) -> None:
        self._redraw_scheduled = False
        if (
            self._closed
            or not self.ui.needs_redraw
            or self.window.context is None
        ):
            return
        self.window.draw(dt)

    @property
    def theme(self) -> dict[str, Any]:
        """Return the live theme dict bound to this window."""
        return self.ui.theme

    def ui_scale(self) -> float:
        """Return the clamped global UI scale factor from theme['ui_scale']"""
        return self.ui.ui_scale()

    def set_theme(self, theme: dict[str, Any]) -> None:
        """Replace the active theme dict and redraw the window."""
        self.ui.set_theme(theme)

    def refresh(self) -> None:
        """Request a redraw after mutating app_data outside pyggy."""
        self.ui.request_redraw()

    def invalidate(self) -> None:
        """Resynchronize UI widgets after replacing or reloading app_data."""
        self.ui.invalidate()

    def run(self) -> None:
        """Start the event-driven Pyglet main loop (no 60 FPS polling)."""
        self.ui.request_redraw()
        self._pyglet.app.run(interval=None)


def _patch_xlib_xdnd(win: Any) -> None:
    """Fix Pyglet Xlib XDND bugs (inline <=3 MIME types and XdndFinished)"""
    if not (hasattr(win, '_xdnd_atoms') and hasattr(win, '_event_drag_enter')):
        return
    from ctypes import POINTER, byref, cast, create_string_buffer, memmove
    from pyglet.window import xlib as pg_xlib

    xlib = pg_xlib.xlib

    def _event_drag_enter(ev: Any) -> None:
        win._xdnd_source = ev.xclient.data.l[0]
        win._xdnd_version = ev.xclient.data.l[1] >> 24
        win._xdnd_format = None
        if win._xdnd_version > pg_xlib.XDND_VERSION:
            return
        uri_atom = win._xdnd_atoms['text/uri-list']
        if ev.xclient.data.l[1] & 1:
            raw, count, _ = win.get_single_property(
                win._xdnd_source,
                win._xdnd_atoms['XdndTypeList'],
                pg_xlib.XA_ATOM,
            )
            if raw:
                atoms = cast(raw, POINTER(xlib.Atom))
                for i in range(count):
                    if atoms[i] == uri_atom:
                        win._xdnd_format = uri_atom
                        break
                xlib.XFree(raw)
        else:
            for i in range(2, 5):
                if ev.xclient.data.l[i] == uri_atom:
                    win._xdnd_format = uri_atom
                    break

    def _send_xdnd_finished(accepted: bool) -> None:
        e = xlib.XEvent()
        e.xclient.type = xlib.ClientMessage
        e.xclient.message_type = win._xdnd_atoms['XdndFinished']
        e.xclient.display = cast(win._x_display, POINTER(xlib.Display))
        e.xclient.window = win._xdnd_source
        e.xclient.format = 32
        e.xclient.data.l[0] = win._window
        e.xclient.data.l[1] = 1 if accepted else 0
        e.xclient.data.l[2] = (
            win._xdnd_atoms['XdndActionCopy'] if accepted else 0
        )
        xlib.XSendEvent(
            win._x_display,
            win._xdnd_source,
            False,
            xlib.NoEventMask,
            byref(e),
        )
        xlib.XFlush(win._x_display)

    def _event_drag_drop(ev: Any) -> None:
        if win._xdnd_version > pg_xlib.XDND_VERSION:
            return
        time_val = (
            ev.xclient.data.l[2]
            if win._xdnd_version >= 1
            else xlib.CurrentTime
        )
        if win._xdnd_format:
            xlib.XConvertSelection(
                win._x_display,
                win._xdnd_atoms['XdndSelection'],
                win._xdnd_format,
                win._xdnd_atoms['XdndSelection'],
                win._window,
                time_val,
            )
            xlib.XFlush(win._x_display)
        elif win._xdnd_version >= 2:
            _send_xdnd_finished(False)

    def _event_selection_notification(ev: Any) -> None:
        if (
            ev.xselection.property == 0
            or ev.xselection.selection != win._xdnd_atoms['XdndSelection']
            or not win._xdnd_format
        ):
            return
        raw, count, _ = win.get_single_property(
            ev.xselection.requestor,
            ev.xselection.property,
            ev.xselection.target,
        )
        paths: list[str] = []
        if raw:
            if count > 0:
                buf = create_string_buffer(count)
                memmove(buf, raw, count)
                text = buf.raw[:count].rstrip(b'\x00').decode(
                    'utf-8', errors='replace',
                )
                lines = [
                    ln for ln in text.splitlines()
                    if ln and not ln.startswith('#')
                ]
                paths = win.parse_filenames('\n'.join(lines))
            xlib.XFree(raw)
        _send_xdnd_finished(bool(paths))
        if paths:
            win.dispatch_event(
                'on_file_drop',
                win._xdnd_position[0],
                win._height - win._xdnd_position[1],
                paths,
            )

    win._event_drag_enter = _event_drag_enter
    win._event_drag_drop = _event_drag_drop
    win._event_selection_notification = _event_selection_notification
    handlers = getattr(win, '_event_handlers', None)
    if isinstance(handlers, dict):
        handlers[xlib.SelectionNotify] = _event_selection_notification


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
) -> None:
    """Create and run an event-driven pyggy application window."""
    app = App(
        draw_fn,
        title=title,
        width=width,
        height=height,
        resizable=resizable,
        theme=theme,
        icon=icon,
        on_file_drop=on_file_drop,
        file_drops=file_drops,
    )
    app.run()
