"""UI context, event routing, clipboard helper, and event-driven App window."""

import shutil
import subprocess
from collections.abc import Callable
from typing import Any

import pyglet
from pyglet import clock, event, gl, graphics as pg_graphics
from pyglet.window import key, mouse

from pyggy import graphics, layout as layout_mod, theme as theme_mod, widgets

Rect = tuple[float, float, float, float]
DrawFunc = Callable[[layout_mod.Layout], None]

_CLIPBOARD_FALLBACK: list[str] = [""]


def clipboard_set(value: str) -> bool:
    """Write text to the OS clipboard with silent fallback."""
    _CLIPBOARD_FALLBACK[0] = value
    commands = (
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
    )
    for cmd in commands:
        if shutil.which(cmd[0]) is None:
            continue
        try:
            subprocess.run(
                cmd,
                input=value.encode("utf-8"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                check=True,
            )
            return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


def clipboard_get() -> str:
    """Read text from the OS clipboard with silent fallback."""
    commands = (
        ["wl-paste", "--no-newline"],
        ["xclip", "-selection", "clipboard", "-o"],
        ["xsel", "--clipboard", "--output"],
    )
    for cmd in commands:
        if shutil.which(cmd[0]) is None:
            continue
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                check=True,
            )
            return proc.stdout.decode("utf-8", errors="replace")
        except (OSError, subprocess.SubprocessError):
            continue
    return _CLIPBOARD_FALLBACK[0]


class UiContext:
    """Holds all transient UI state, Pyglet batch/cache, and input routing."""

    def __init__(
        self,
        width: float = 800.0,
        height: float = 600.0,
        theme: dict[str, Any] | None = None,
        redraw_hook: Callable[[], None] | None = None,
        batch: pg_graphics.Batch | None = None,
    ) -> None:
        self.win_width = float(width)
        self.win_height = float(height)
        self.theme = theme_mod.bind_theme(theme)
        self.batch = batch if batch is not None else pg_graphics.Batch()
        self.cache = graphics.PrimitiveCache(self.batch)
        self.layout = layout_mod.Layout(self)
        self._redraw_hook = redraw_hook

        # Interaction state (never stored in app_data)
        self.hot_id: Any = None
        self.active_id: Any = None
        self.focused_id: Any = None
        self.focused_editor: dict[str, Any] | None = None
        self.open_dropdown: dict[str, Any] | None = None
        self.overlay_rect: Rect | None = None
        self.panel_states: dict[Any, bool] = {}
        self.rects: dict[Any, Rect] = {}
        self._with_stack: list[layout_mod.Layout] = []
        self.drag_state: dict[str, Any] | None = None
        self.current_clip: pg_graphics.Group | None = None

        # Frame and redraw flags
        self.needs_redraw = True
        self.force_sync = False
        self.modified_ids: set[Any] = set()
        self._caret_timer_active = False

        # Pointer and modifier state (Top-Left coordinates)
        self.mouse_x = -1.0
        self.mouse_y = -1.0
        self.mouse_down = False
        self.mouse_pressed = False
        self.mouse_released = False
        self.shift_down = False

    def request_redraw(self) -> None:
        """Mark the UI dirty so the next event-loop tick repaints once."""
        self.needs_redraw = True
        if self._redraw_hook is not None:
            self._redraw_hook()

    def set_theme(self, theme: dict[str, Any]) -> None:
        """Bind a new external theme dict and redraw."""
        self.theme = theme_mod.bind_theme(theme)
        self.request_redraw()

    def invalidate(self) -> None:
        """Release focus and force all widgets to resync from app_data."""
        self.clear_focus(commit=False)
        self.close_dropdown()
        self.active_id = None
        self.drag_state = None
        self.force_sync = True
        self.request_redraw()

    def get_panel_open(self, panel_id: Any, default_open: bool) -> bool:
        """Return whether a collapsible panel is currently expanded."""
        if panel_id not in self.panel_states:
            self.panel_states[panel_id] = default_open
        return self.panel_states[panel_id]

    def mark_modified(self, widget_id: Any) -> None:
        """Record that widget_id mutated data on this frame."""
        self.modified_ids.add(widget_id)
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

    def hit_test(self, rect: Rect) -> bool:
        """Test pointer hover against rect, respecting active overlays."""
        if self.open_dropdown is not None:
            if rect != self.open_dropdown["rect"]:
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

    def close_dropdown(self) -> None:
        """Close any currently open dropdown menu."""
        self.open_dropdown = None
        self.overlay_rect = None
        self.request_redraw()

    def _start_caret_timer(self) -> None:
        if not self._caret_timer_active:
            clock.schedule_interval(self._on_caret_blink, 0.5)
            self._caret_timer_active = True

    def _stop_caret_timer(self) -> None:
        if self._caret_timer_active:
            clock.unschedule(self._on_caret_blink)
            self._caret_timer_active = False

    def _on_caret_blink(self, _dt: float) -> None:
        if self.focused_id is None:
            self._stop_caret_timer()
            return
        self.request_redraw()

    def register_focused_editor(
        self,
        widget_id: Any,
        bundle: dict[str, Any],
        rect: Rect,
        on_change: Callable[[str], None] | None,
        on_commit: Callable[[str], None] | None,
        multiline: bool,
    ) -> None:
        """Refresh the metadata of the currently focused text editor."""
        self.focused_editor = {
            "id": widget_id,
            "bundle": bundle,
            "rect": rect,
            "on_change": on_change,
            "on_commit": on_commit,
            "multiline": multiline,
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
    ) -> None:
        """Give keyboard focus to a text editor and position its Caret."""
        if self.focused_id != widget_id:
            self.clear_focus(commit=True)

        self.focused_id = widget_id
        self.register_focused_editor(
            widget_id, bundle, rect, on_change, on_commit, multiline,
        )
        caret = bundle["caret"]
        caret.visible = True
        if select_all:
            caret.select_all()
        elif click_pos is not None:
            gl_x = click_pos[0]
            gl_y = self.win_height - click_pos[1]
            caret.move_to_point(gl_x, gl_y)
        else:
            caret.position = len(bundle["doc"].text)
        self._start_caret_timer()
        self.request_redraw()

    def clear_focus(self, commit: bool = True) -> None:
        """Release keyboard focus and hide the active Caret."""
        editor = self.focused_editor
        if editor is not None:
            bundle = editor["bundle"]
            if commit and editor["on_commit"] is not None:
                editor["on_commit"](bundle["doc"].text)
                self.mark_modified(editor["id"])
            caret = bundle["caret"]
            caret.mark = None
            bundle["layout"].set_selection(0, 0)
            caret.visible = False
        self.focused_id = None
        self.focused_editor = None
        self._stop_caret_timer()
        self.request_redraw()

    def build(self, draw_fn: DrawFunc) -> None:
        """Execute draw_fn, solve layout in a single pass, and update cache."""
        self.hot_id = None
        self.overlay_rect = None
        self.cache.begin_frame()
        self.layout.reset(self.win_width, self.win_height)
        draw_fn(self.layout)
        self.layout.solve()

        widgets.draw_dropdown_overlay(self)
        self.cache.end_frame()
        if self.mouse_released:
            self.active_id = None
            self.drag_state = None
        self.mouse_pressed = False
        self.mouse_released = False
        self.force_sync = False
        self.modified_ids.clear()

    def _sync_editor_change(self) -> None:
        editor = self.focused_editor
        if editor is None:
            return
        if editor["on_change"] is not None:
            editor["on_change"](editor["bundle"]["doc"].text)
            self.mark_modified(editor["id"])

    def _get_selected_text(self, bundle: dict[str, Any]) -> str:
        caret = bundle["caret"]
        if caret.mark is None:
            return ""
        start = min(caret.position, caret.mark)
        end = max(caret.position, caret.mark)
        return bundle["doc"].text[start:end]

    def _delete_selection(self, bundle: dict[str, Any]) -> bool:
        caret = bundle["caret"]
        if caret.mark is None:
            return False
        start = min(caret.position, caret.mark)
        end = max(caret.position, caret.mark)
        if end > start:
            bundle["doc"].delete_text(start, end)
            caret.position = start
        caret.mark = None
        bundle["layout"].set_selection(0, 0)
        return True

    def on_resize(self, width: int, height: int) -> None:
        """Update viewport dimensions and request a redraw."""
        self.win_width = float(width)
        self.win_height = float(height)
        self.request_redraw()

    def on_mouse_motion(
        self, x: float, y: float, _dx: float, _dy: float,
    ) -> None:
        """Track pointer position in Top-Left coordinates."""
        self.mouse_x = float(x)
        self.mouse_y = self.win_height - float(y)
        self.request_redraw()

    def on_mouse_press(
        self, x: float, y: float, button: int, modifiers: int,
    ) -> None:
        """Handle mouse button press and outside-click unfocus."""
        self.mouse_x = float(x)
        self.mouse_y = self.win_height - float(y)
        self.shift_down = bool(modifiers & key.MOD_SHIFT)
        if button != mouse.LEFT:
            return

        if self.focused_editor is not None:
            if self.point_in_rect(self.focused_editor["rect"]):
                caret = self.focused_editor["bundle"]["caret"]
                caret.on_mouse_press(x, y, button, modifiers)
                self.request_redraw()
                return
            self.clear_focus(commit=True)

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
        """Route drag to focused Caret or active draggable widget."""
        self.mouse_x = float(x)
        self.mouse_y = self.win_height - float(y)
        self.shift_down = bool(modifiers & key.MOD_SHIFT)
        if not (buttons & mouse.LEFT):
            return
        if self.focused_editor is not None and self.active_id is None:
            caret = self.focused_editor["bundle"]["caret"]
            caret.on_mouse_drag(x, y, dx, dy, buttons, modifiers)
            self.request_redraw()
            return
        self.request_redraw()

    def on_mouse_release(
        self, x: float, y: float, button: int, modifiers: int,
    ) -> None:
        """Handle mouse button release."""
        self.mouse_x = float(x)
        self.mouse_y = self.win_height - float(y)
        self.shift_down = bool(modifiers & key.MOD_SHIFT)
        if button != mouse.LEFT:
            return
        self.mouse_down = False
        self.mouse_released = True
        self.request_redraw()

    def on_key_press(self, symbol: int, modifiers: int) -> bool:
        """Handle shortcut keys, focus exit, and clipboard operations."""
        self.shift_down = bool(modifiers & key.MOD_SHIFT)
        if symbol == key.ESCAPE:
            if self.open_dropdown is not None:
                self.close_dropdown()
                return True
            if self.focused_editor is not None:
                self.clear_focus(commit=False)
                return True
            return False

        editor = self.focused_editor
        if editor is None:
            return False

        if symbol in (key.RETURN, key.ENTER) and not editor["multiline"]:
            self.clear_focus(commit=True)
            return True

        ctrl = bool(modifiers & key.MOD_ACCEL)
        if not ctrl:
            return False

        bundle = editor["bundle"]
        caret = bundle["caret"]
        if symbol == key.A:
            caret.select_all()
            self.request_redraw()
            return True
        if symbol == key.C:
            selected = self._get_selected_text(bundle)
            if selected:
                clipboard_set(selected)
            return True
        if symbol == key.X:
            selected = self._get_selected_text(bundle)
            if selected:
                clipboard_set(selected)
                self._delete_selection(bundle)
                self._sync_editor_change()
                self.request_redraw()
            return True
        if symbol == key.V:
            pasted = clipboard_get()
            if not editor["multiline"]:
                pasted = pasted.replace("\r", " ").replace("\n", " ")
            if pasted:
                self._delete_selection(bundle)
                pos = caret.position
                bundle["doc"].insert_text(pos, pasted)
                caret.position = pos + len(pasted)
                self._sync_editor_change()
                self.request_redraw()
            return True
        return False

    def on_key_release(self, _symbol: int, modifiers: int) -> None:
        """Track modifier key release."""
        self.shift_down = bool(modifiers & key.MOD_SHIFT)

    def on_text(self, text_value: str) -> bool:
        """Route typed text exclusively to the focused Caret."""
        editor = self.focused_editor
        if editor is None:
            return False
        if not editor["multiline"]:
            text_value = text_value.replace("\r", "").replace("\n", "")
            if not text_value:
                return True
        editor["bundle"]["caret"].on_text(text_value)
        self._sync_editor_change()
        self.request_redraw()
        return True

    def on_text_motion(self, motion: int) -> bool:
        """Route cursor navigation exclusively to the focused Caret."""
        editor = self.focused_editor
        if editor is None:
            return False
        if motion in (key.MOTION_COPY, key.MOTION_PASTE):
            return True
        editor["bundle"]["caret"].on_text_motion(motion)
        self._sync_editor_change()
        self.request_redraw()
        return True

    def on_text_motion_select(self, motion: int) -> bool:
        """Route selection motions exclusively to the focused Caret."""
        editor = self.focused_editor
        if editor is None:
            return False
        editor["bundle"]["caret"].on_text_motion_select(motion)
        self.request_redraw()
        return True

    def delete(self) -> None:
        """Release all timers and Pyglet GPU resources."""
        self._stop_caret_timer()
        self.cache.delete_all()


class App:
    """Event-driven Pyglet 2.x window hosting a pyggy UI (0% idle CPU)."""

    def __init__(
        self,
        draw_fn: DrawFunc,
        title: str = "pyggy",
        width: int = 800,
        height: int = 600,
        resizable: bool = True,
        theme: dict[str, Any] | None = None,
    ) -> None:
        self.draw_fn = draw_fn
        self._redraw_scheduled = False
        self._closed = False
        self.window = pyglet.window.Window(
            width=width,
            height=height,
            caption=title,
            resizable=resizable,
        )
        self.ui = UiContext(
            width=width,
            height=height,
            theme=theme,
            redraw_hook=self._schedule_redraw,
        )
        self._bind_events()

    def _bind_events(self) -> None:
        win = self.window

        @win.event
        def on_draw() -> None:
            self.ui.needs_redraw = False
            r, g, b, a = self.ui.theme["window_bg"]
            gl.glClearColor(r / 255.0, g / 255.0, b / 255.0, a / 255.0)
            win.clear()
            self.ui.build(self.draw_fn)
            self.ui.batch.draw()

        @win.event
        def on_resize(width: int, height: int) -> None:
            self.ui.on_resize(width, height)

        @win.event
        def on_expose() -> None:
            self.ui.request_redraw()

        @win.event
        def on_show() -> None:
            self.ui.request_redraw()

        @win.event
        def on_mouse_motion(x: float, y: float, dx: float, dy: float) -> None:
            self.ui.on_mouse_motion(x, y, dx, dy)

        @win.event
        def on_mouse_press(
            x: float, y: float, button: int, modifiers: int,
        ) -> None:
            self.ui.on_mouse_press(x, y, button, modifiers)

        @win.event
        def on_mouse_drag(
            x: float,
            y: float,
            dx: float,
            dy: float,
            buttons: int,
            modifiers: int,
        ) -> None:
            self.ui.on_mouse_drag(x, y, dx, dy, buttons, modifiers)

        @win.event
        def on_mouse_release(
            x: float, y: float, button: int, modifiers: int,
        ) -> None:
            self.ui.on_mouse_release(x, y, button, modifiers)

        @win.event
        def on_key_press(symbol: int, modifiers: int) -> object:
            if self.ui.on_key_press(symbol, modifiers):
                return event.EVENT_HANDLED
            if symbol == key.ESCAPE:
                return event.EVENT_HANDLED
            return event.EVENT_UNHANDLED

        @win.event
        def on_key_release(symbol: int, modifiers: int) -> None:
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
        def on_close() -> None:
            self._closed = True
            clock.unschedule(self._do_redraw)
            self.ui.delete()

    def _schedule_redraw(self) -> None:
        if self._closed or self._redraw_scheduled:
            return
        self._redraw_scheduled = True
        clock.schedule_once(self._do_redraw, 0)

    def _do_redraw(self, dt: float) -> None:
        self._redraw_scheduled = False
        if self._closed or not self.ui.needs_redraw:
            return
        self.window.draw(dt)

    @property
    def theme(self) -> dict[str, Any]:
        """Return the live theme dict bound to this window."""
        return self.ui.theme

    def set_theme(self, theme: dict[str, Any]) -> None:
        """Replace the active theme dict and redraw the window."""
        self.ui.set_theme(theme)

    def invalidate(self) -> None:
        """Resynchronize UI widgets after replacing or reloading app_data."""
        self.ui.invalidate()

    def run(self) -> None:
        """Start the event-driven Pyglet main loop (no 60 FPS polling)."""
        self.ui.request_redraw()
        pyglet.app.run(interval=None)


def run(
    draw_fn: DrawFunc,
    title: str = "pyggy",
    width: int = 800,
    height: int = 600,
    resizable: bool = True,
    theme: dict[str, Any] | None = None,
) -> None:
    """Create and run an event-driven pyggy application window."""
    app = App(
        draw_fn,
        title=title,
        width=width,
        height=height,
        resizable=resizable,
        theme=theme,
    )
    app.run()
