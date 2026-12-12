"""Optional PySide integration (PySide6 and PySide2).

Importing ``pyggy.qt`` is strictly optional: core ``pyggy`` keeps zero Qt
dependencies. Supports standalone PySide apps as well as DCC hosts (Nuke,
Maya, Houdini) via ``QOpenGLWidget``.
"""

from collections.abc import Callable
from typing import Any

import pyglet

# Disable Pyglet's hidden shadow window if Qt is imported before pyglet.gl.
pyglet.options["shadow_window"] = False

from pyglet import clock, gl, math as pg_math  # noqa: E402
from pyglet.gl import base as gl_base  # noqa: E402
from pyglet.graphics import shader  # noqa: E402
from pyglet.window import key as pg_key, mouse as pg_mouse  # noqa: E402

from pyggy.layout import Layout  # noqa: E402
from pyggy.ui import UiContext  # noqa: E402

try:
    from PySide6 import QtCore, QtGui, QtOpenGLWidgets, QtWidgets

    QT_BINDING = "PySide6"
    _q_opengl_widget: Any = QtOpenGLWidgets.QOpenGLWidget
except ImportError:
    try:
        from PySide2 import QtCore, QtGui, QtWidgets  # type: ignore[no-redef]

        QT_BINDING = "PySide2"
        _q_opengl_widget = QtWidgets.QOpenGLWidget
    except ImportError as exc:
        raise ImportError(
            "pyggy.qt requires PySide6 or PySide2.",
        ) from exc


def _enum(container: Any, group: str, name: str) -> Any:
    """Resolve a Qt6 scoped enum with automatic Qt5 flat fallback."""
    sub = getattr(container, group, None)
    if sub is not None and hasattr(sub, name):
        return getattr(sub, name)
    return getattr(container, name)


_SHIFT_MOD = _enum(QtCore.Qt, "KeyboardModifier", "ShiftModifier")
_CTRL_MOD = _enum(QtCore.Qt, "KeyboardModifier", "ControlModifier")
_ALT_MOD = _enum(QtCore.Qt, "KeyboardModifier", "AltModifier")

_LEFT_BTN = _enum(QtCore.Qt, "MouseButton", "LeftButton")
_RIGHT_BTN = _enum(QtCore.Qt, "MouseButton", "RightButton")
_MID_BTN = _enum(QtCore.Qt, "MouseButton", "MiddleButton")

_STRONG_FOCUS = _enum(QtCore.Qt, "FocusPolicy", "StrongFocus")

_QT_KEY_TO_MOTION = {
    _enum(QtCore.Qt, "Key", "Key_Left"): pg_key.MOTION_LEFT,
    _enum(QtCore.Qt, "Key", "Key_Right"): pg_key.MOTION_RIGHT,
    _enum(QtCore.Qt, "Key", "Key_Up"): pg_key.MOTION_UP,
    _enum(QtCore.Qt, "Key", "Key_Down"): pg_key.MOTION_DOWN,
    _enum(QtCore.Qt, "Key", "Key_Home"): pg_key.MOTION_BEGINNING_OF_LINE,
    _enum(QtCore.Qt, "Key", "Key_End"): pg_key.MOTION_END_OF_LINE,
    _enum(QtCore.Qt, "Key", "Key_Backspace"): pg_key.MOTION_BACKSPACE,
    _enum(QtCore.Qt, "Key", "Key_Delete"): pg_key.MOTION_DELETE,
}

_QT_KEY_TO_SYMBOL = {
    _enum(QtCore.Qt, "Key", "Key_Return"): pg_key.ENTER,
    _enum(QtCore.Qt, "Key", "Key_Enter"): pg_key.ENTER,
    _enum(QtCore.Qt, "Key", "Key_Escape"): pg_key.ESCAPE,
    _enum(QtCore.Qt, "Key", "Key_Tab"): pg_key.TAB,
    _enum(QtCore.Qt, "Key", "Key_A"): pg_key.A,
    _enum(QtCore.Qt, "Key", "Key_C"): pg_key.C,
    _enum(QtCore.Qt, "Key", "Key_V"): pg_key.V,
    _enum(QtCore.Qt, "Key", "Key_X"): pg_key.X,
    _enum(QtCore.Qt, "Key", "Key_Shift"): pg_key.LSHIFT,
    _enum(QtCore.Qt, "Key", "Key_Alt"): pg_key.LALT,
    _enum(QtCore.Qt, "Key", "Key_Control"): pg_key.LCTRL,
}

_WINDOW_VERT = """#version 150 core
in vec2 position;
uniform WindowBlock {
    mat4 projection;
    mat4 view;
} window;
void main() {
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
}
"""

_WINDOW_FRAG = """#version 150 core
out vec4 final_color;
void main() {
    final_color = vec4(1.0);
}
"""


class _QtPygletContext(gl_base.Context):
    """Lightweight Pyglet GL Context bound to Qt's active QOpenGLWidget."""

    def __init__(self) -> None:
        super().__init__(config=None)  # type: ignore[arg-type]
        self.canvas = object()


def configure_opengl(
    major: int = 3,
    minor: int = 3,
    core: bool = True,
) -> None:
    """Configure Qt's default QSurfaceFormat (call before QApplication)."""
    fmt = QtGui.QSurfaceFormat()
    fmt.setVersion(int(major), int(minor))
    profile_name = "CoreProfile" if core else "CompatibilityProfile"
    profile = _enum(QtGui.QSurfaceFormat, "OpenGLContextProfile", profile_name)
    fmt.setProfile(profile)
    QtGui.QSurfaceFormat.setDefaultFormat(fmt)


def _qt_mods(mods: Any) -> int:
    out = 0
    if mods & _SHIFT_MOD:
        out |= pg_key.MOD_SHIFT
    if mods & _CTRL_MOD:
        out |= pg_key.MOD_CTRL
    if mods & _ALT_MOD:
        out |= pg_key.MOD_ALT
    return out


def _qt_button(btn: Any) -> int:
    if btn == _LEFT_BTN:
        return pg_mouse.LEFT
    if btn == _RIGHT_BTN:
        return pg_mouse.RIGHT
    if btn == _MID_BTN:
        return pg_mouse.MIDDLE
    return 0


def _qt_buttons(btns: Any) -> int:
    out = 0
    if btns & _LEFT_BTN:
        out |= pg_mouse.LEFT
    if btns & _RIGHT_BTN:
        out |= pg_mouse.RIGHT
    if btns & _MID_BTN:
        out |= pg_mouse.MIDDLE
    return out


def _event_xy(event: Any) -> tuple[float, float]:
    """Extract widget-local (x, y) across Qt6 (position) and Qt5 (pos)."""
    if hasattr(event, "position"):
        pt = event.position()
    elif hasattr(event, "localPos"):
        pt = event.localPos()
    else:
        pt = event.pos()
    return (float(pt.x()), float(pt.y()))


class PyggyWidget(_q_opengl_widget):
    """QOpenGLWidget hosting an event-driven pyggy UiContext inside PySide."""

    def __init__(
        self,
        draw_fn: Callable[[Layout], None],
        theme: dict[str, Any] | None = None,
        parent: Any = None,
    ) -> None:
        super().__init__(parent)
        self._draw_fn = draw_fn
        self._theme = theme
        self._gl_ctx: _QtPygletContext | None = None
        self._ubo_prog: shader.ShaderProgram | None = None
        self._ubo: Any = None
        self.ui: UiContext | None = None
        self._last_pos: tuple[float, float] = (0.0, 0.0)
        self.setMouseTracking(True)
        self.setFocusPolicy(_STRONG_FOCUS)

        self._clock_timer = QtCore.QTimer(self)
        self._clock_timer.setSingleShot(True)
        self._clock_timer.timeout.connect(self._tick_pyglet_clock)

    @property
    def theme(self) -> dict[str, Any] | None:
        """Return the active theme dict (or initial theme before GL init)."""
        return self.ui.theme if self.ui is not None else self._theme

    def set_theme(self, theme: dict[str, Any]) -> None:
        """Replace the active theme dict and redraw."""
        self._theme = theme
        if self.ui is not None:
            self.ui.set_theme(theme)

    def set_draw_fn(self, draw_fn: Callable[[Layout], None]) -> None:
        """Replace the draw_ui callback and request a redraw."""
        self._draw_fn = draw_fn
        self.refresh()

    def refresh(self) -> None:
        """Request a redraw after mutating app_data outside pyggy."""
        if self.ui is not None:
            self.ui.request_redraw()

    def invalidate(self) -> None:
        """Release focus and resync all widgets after reloading app_data."""
        if self.ui is not None:
            self.ui.invalidate()

    def _schedule_clock(self) -> None:
        sleep = clock.get_sleep_time(False)
        if sleep is not None:
            self._clock_timer.start(max(16, int(sleep * 1000)))

    def _tick_pyglet_clock(self) -> None:
        clock.tick()
        self._schedule_clock()

    def _on_redraw_requested(self) -> None:
        self.update()
        self._schedule_clock()

    def _update_projection(self, w: int, h: int) -> None:
        if self._ubo is None:
            return
        proj = pg_math.Mat4.orthogonal_projection(
            0, max(w, 1), 0, max(h, 1), -8192, 8192,
        )
        with self._ubo as block:
            block.projection[:] = proj
            block.view[:] = pg_math.Mat4()

    def _cleanup(self) -> None:
        if self.ui is None or self._gl_ctx is None:
            return
        self.makeCurrent()
        self._gl_ctx.set_current()
        self.ui.delete()
        self.ui = None
        self.doneCurrent()

    def initializeGL(self) -> None:  # noqa: N802
        self._gl_ctx = _QtPygletContext()
        self._gl_ctx.set_current()
        self._ubo_prog = shader.ShaderProgram(
            shader.Shader(_WINDOW_VERT, "vertex"),
            shader.Shader(_WINDOW_FRAG, "fragment"),
        )
        self._ubo = self._ubo_prog.uniform_blocks["WindowBlock"].create_ubo()
        self._update_projection(self.width(), self.height())
        self.ui = UiContext(
            width=max(1, self.width()),
            height=max(1, self.height()),
            theme=self._theme,
            redraw_hook=self._on_redraw_requested,
        )
        self.ui.pixel_ratio = float(self.devicePixelRatioF())
        qt_ctx = self.context()
        if qt_ctx is not None:
            qt_ctx.aboutToBeDestroyed.connect(self._cleanup)

    def resizeGL(self, w: int, h: int) -> None:  # noqa: N802
        if self._gl_ctx is None or self.ui is None:
            return
        self._gl_ctx.set_current()
        self._update_projection(w, h)
        self.ui.pixel_ratio = float(self.devicePixelRatioF())
        self.ui.on_resize(max(1, w), max(1, h))

    def paintGL(self) -> None:  # noqa: N802
        if self._gl_ctx is None or self.ui is None or self._ubo is None:
            return
        self._gl_ctx.set_current()
        dpr = float(self.devicePixelRatioF())
        gl.glViewport(
            0,
            0,
            int(round(self.width() * dpr)),
            int(round(self.height() * dpr)),
        )
        self._ubo.bind()
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

        r, g, b, a = self.ui.theme["window_bg"]
        gl.glClearColor(r / 255.0, g / 255.0, b / 255.0, a / 255.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

        self.ui.needs_redraw = False
        self.ui.build(self._draw_fn)
        self.ui.batch.draw()
        self._schedule_clock()

    def _gl_pos(self, event: Any) -> tuple[float, float]:
        x, y = _event_xy(event)
        return (x, float(self.height()) - y)

    def mouseMoveEvent(self, event: Any) -> None:  # noqa: N802
        if self.ui is None:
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
        self.setFocus()
        if self.ui is None:
            return
        gx, gy = self._gl_pos(event)
        self._last_pos = (gx, gy)
        self.ui.on_mouse_press(
            gx, gy, _qt_button(event.button()), _qt_mods(event.modifiers()),
        )

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802
        if self.ui is None:
            return
        gx, gy = self._gl_pos(event)
        self._last_pos = (gx, gy)
        self.ui.on_mouse_release(
            gx, gy, _qt_button(event.button()), _qt_mods(event.modifiers()),
        )

    def wheelEvent(self, event: Any) -> None:  # noqa: N802
        if self.ui is None:
            return
        gx, gy = self._gl_pos(event)
        delta = event.angleDelta()
        self.ui.on_mouse_scroll(gx, gy, delta.x() / 120.0, delta.y() / 120.0)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802
        if self.ui is None:
            return
        qt_k = event.key()
        mods = _qt_mods(event.modifiers())
        if qt_k in _QT_KEY_TO_SYMBOL:
            if self.ui.on_key_press(_QT_KEY_TO_SYMBOL[qt_k], mods):
                return
        if qt_k in _QT_KEY_TO_MOTION:
            motion = _QT_KEY_TO_MOTION[qt_k]
            if mods & pg_key.MOD_SHIFT:
                self.ui.on_text_motion_select(motion)
            else:
                self.ui.on_text_motion(motion)
            return
        txt = event.text()
        if txt and not (mods & pg_key.MOD_CTRL) and ord(txt[0]) >= 32:
            self.ui.on_text(txt)

    def keyReleaseEvent(self, event: Any) -> None:  # noqa: N802
        if self.ui is None:
            return
        qt_k = event.key()
        if qt_k in _QT_KEY_TO_SYMBOL:
            self.ui.on_key_release(
                _QT_KEY_TO_SYMBOL[qt_k], _qt_mods(event.modifiers()),
            )


__all__ = [
    "QT_BINDING",
    "PyggyWidget",
    "configure_opengl",
]
