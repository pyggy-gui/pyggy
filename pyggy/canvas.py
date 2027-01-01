"""Custom clipped 2D Canvas with local (0, 0) coords, pan/zoom, and Batch."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from pyggy import common as graphics, widgets

if TYPE_CHECKING:
    from pyggy.layout import Layout
    from pyggy.ui import UiContext

Rect = tuple[float, float, float, float]
Color = graphics.Color

_SCALED_THEME_KEYS = (
    'font_size',
    'row_height',
    'panel_header_height',
    'spacing',
    'padding',
    'box_padding',
    'text_padding',
    'border_width',
    'corner_radius',
    'scrollbar_width',
    'separator_height',
)


def _scaled_canvas_theme(
    base: dict[str, Any], scale: float,
) -> dict[str, Any]:
    """Return a shallow copy of theme with layout metrics scaled by scale"""
    out = dict(base)
    for key in _SCALED_THEME_KEYS:
        val = float(base[key]) * scale
        if key == 'font_size':
            val = max(5.0, val)
        elif key in ('row_height', 'panel_header_height'):
            val = max(10.0, val)
        elif key == 'border_width':
            val = max(0.5, val) if float(base[key]) > 0.0 else 0.0
        else:
            val = max(0.0, val)
        out[key] = val
    return out


def _scale_layout_tree(node: dict[str, Any], scale: float) -> None:
    """Scale world-space metric fields stored on a sub-layout node tree"""
    for key in ('height', 'spacing', 'padding', 'hint_w'):
        val = node.get(key)
        if isinstance(val, (int, float)):
            node[key] = float(val) * scale
    for child in node.get('children', ()):
        _scale_layout_tree(child, scale)


class Canvas:
    """Custom drawing area with ScissorGroup clipping, pan/zoom, and events."""

    def __init__(
        self,
        ui: UiContext,
        canvas_id: Any,
        rect: Rect,
        pan_zoom: bool = True,
        min_zoom: float = 0.2,
        max_zoom: float = 5.0,
        border: bool = True,
        bg_color: Color | None = None,
        enabled: bool = True,
        suppressed: bool = False,
    ) -> None:
        self.ui = ui
        self.id = canvas_id
        self.rect: Rect = rect
        self.pan_zoom = pan_zoom
        self.min_zoom = max(0.01, float(min_zoom))
        self.max_zoom = max(self.min_zoom, float(max_zoom))
        self.border = border
        self.bg_color = bg_color
        self._enabled = enabled
        self._suppressed = suppressed
        self._in_overlay = ui.in_overlay
        self._state = ui.get_canvas_state(canvas_id)
        self._draw_ops: list[Callable[[Any], None]] = []
        self._layout_ops: list[tuple[Any, ...]] = []

        # Public Pyglet 2.x Batch and clipped ScissorGroup
        self.batch = ui.batch
        self.group: Any = None
        if not suppressed and rect[2] > 0.0 and rect[3] > 0.0:
            inner = self._inner_rect()
            scissor_px = graphics.to_gl_scissor(
                inner, ui.win_height, ui.pixel_ratio,
            )
            peek = getattr(ui.cache, 'peek_scissor', None)
            prev_sc = peek((canvas_id, 'clip')) if peek is not None else None
            sc_order = (
                prev_sc.order
                if prev_sc is not None
                else ui.layer(graphics.LAYER_WIDGET)
            )
            sc_parent = (
                prev_sc.parent if prev_sc is not None else ui.current_clip
            )
            self.group = ui.cache.get_scissor(
                (canvas_id, 'clip'),
                scissor_px,
                order=sc_order,
                parent=sc_parent,
            )

        # Filtered pointer state (computed once for this frame)
        self.hovered = False
        self.widget_hovered = False
        self.mouse_local: tuple[float, float] = (0.0, 0.0)
        self.mouse_world: tuple[float, float] = (0.0, 0.0)
        self.delta_local: tuple[float, float] = (0.0, 0.0)
        self.delta_world: tuple[float, float] = (0.0, 0.0)
        self.left_pressed = False
        self.left_down = False
        self.left_released = False
        self.left_dragging = False
        self.right_pressed = False
        self.scroll_y = 0.0
        if enabled and not suppressed:
            self._update_events()

    def __enter__(self) -> 'Canvas':
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    @property
    def x(self) -> float:
        return self.rect[0]

    @property
    def y(self) -> float:
        return self.rect[1]

    @property
    def width(self) -> float:
        return self.rect[2]

    @property
    def height(self) -> float:
        return self.rect[3]

    @property
    def pan_x(self) -> float:
        return self._state['pan_x']

    @pan_x.setter
    def pan_x(self, value: float) -> None:
        self._state['pan_x'] = value

    @property
    def pan_y(self) -> float:
        return self._state['pan_y']

    @pan_y.setter
    def pan_y(self, value: float) -> None:
        self._state['pan_y'] = value

    @property
    def zoom(self) -> float:
        return self._state['zoom']

    @zoom.setter
    def zoom(self, value: float) -> None:
        self._state['zoom'] = max(
            self.min_zoom, min(self.max_zoom, value),
        )

    def reset_view(
        self,
        pan_x: float = 0.0,
        pan_y: float = 0.0,
        zoom: float = 1.0,
    ) -> None:
        """Reset pan offset and zoom level."""
        self._state['pan_x'] = pan_x
        self._state['pan_y'] = pan_y
        self.zoom = zoom
        self.ui.request_redraw()

    def _inner_rect(self) -> Rect:
        x, y, w, h = self.rect
        if not self.border:
            return (x, y, max(1.0, w), max(1.0, h))
        return (x + 1.0, y + 1.0, max(1.0, w - 2.0), max(1.0, h - 2.0))

    def _update_events(self) -> None:
        ui = self.ui
        cx, cy, _, _ = self.rect
        self.hovered = ui.hit_test(self.rect, self.id)

        lx = ui.mouse_x - cx
        ly = ui.mouse_y - cy
        self.mouse_local = (lx, ly)

        # Optional middle-mouse or Alt+Left pan and wheel zoom around cursor
        if self.pan_zoom:
            start_pan = self.hovered and (
                ui.middle_pressed or (ui.mouse_pressed and ui.alt_down)
            )
            if start_pan:
                ui.canvas_pan_id = self.id

            if ui.canvas_pan_id == self.id and (
                ui.middle_down or (ui.mouse_down and ui.alt_down)
            ):
                ui.set_cursor('move')
                if ui.mouse_dx != 0.0 or ui.mouse_dy != 0.0:
                    self._state['pan_x'] += ui.mouse_dx
                    self._state['pan_y'] += ui.mouse_dy
                    ui.request_redraw()

            if self.hovered and ui.scroll_dy != 0.0:
                old_zoom = self._state['zoom']
                wx_before = (lx - self._state['pan_x']) / old_zoom
                wy_before = (ly - self._state['pan_y']) / old_zoom
                new_zoom = max(
                    self.min_zoom,
                    min(self.max_zoom, old_zoom * (1.12 ** ui.scroll_dy)),
                )
                self._state['zoom'] = new_zoom
                self._state['pan_x'] = lx - wx_before * new_zoom
                self._state['pan_y'] = ly - wy_before * new_zoom
                ui.scroll_dy = 0.0
                ui.request_redraw()
        elif self.hovered:
            self.scroll_y = ui.scroll_dy
            if ui.scroll_dy != 0.0:
                ui.scroll_dy = 0.0

        z = self._state['zoom']
        self.mouse_world = self.local_to_world(lx, ly)
        self.delta_local = (ui.mouse_dx, ui.mouse_dy)
        self.delta_world = (ui.mouse_dx / z, ui.mouse_dy / z)

        inner = self._inner_rect()
        on_widget = False
        if self.hovered and ui.point_in_rect(inner):
            for wrect in self._state.get('widget_rects', ()):
                if ui.point_in_rect(wrect):
                    on_widget = True
                    break
        self.widget_hovered = on_widget

        panning = ui.canvas_pan_id == self.id
        busy = (
            on_widget
            or ui.active_id is not None
            or ui.drag_state is not None
            or ui.dnd is not None
        )
        if self.hovered and ui.mouse_pressed and not panning and not busy:
            ui.canvas_left_id = self.id
            self.left_pressed = True

        owned_left = ui.canvas_left_id == self.id
        self.left_down = owned_left and ui.mouse_down and not panning
        self.left_released = owned_left and ui.mouse_released
        self.left_dragging = self.left_down and (
            ui.mouse_dx != 0.0 or ui.mouse_dy != 0.0
        )
        self.right_pressed = (
            self.hovered and ui.right_pressed and not on_widget
        )

    def layout(
        self,
        key: Any,
        x: float,
        y: float,
        width: float,
        height: float | None = None,
        space: str = 'world',
        order: int = 30,
        min_zoom: float = 0.4,
        enabled: bool = True,
    ) -> Layout:
        """Return a clipped pyggy Layout positioned on the canvas

        Supports both flat style (nl = cv.layout(...); nl.prop(...)) and with
        blocks. In 'world' space, position and widget metrics follow pan &
        zoom, and widgets hide below min_zoom (returning a suppressed Layout).
        """
        from pyggy import layout as layout_mod

        is_en = self._enabled and enabled
        if (
            self._suppressed
            or (space == 'world' and self.zoom < min_zoom)
        ):
            return layout_mod.Layout(self.ui, suppressed=True, enabled=False)

        lid = (self.id, 'lay', key)
        node: dict[str, Any] = {
            'kind': 'column',
            'id': lid,
            'spacing': self.ui.theme['spacing'],
            'align': False,
            'height': height,
            'enabled': is_en,
            'child_index': 0,
            'children': [],
        }
        sub = layout_mod.Layout(
            self.ui,
            node=node,
            suppressed=False,
            in_overlay=self._in_overlay,
            enabled=is_en,
        )
        self._layout_ops.append(
            (sub, x, y, width, height, space, order, is_en),
        )
        return sub

    def dropped_files(self) -> list[str]:
        """Return OS file paths dropped inside this canvas on this frame"""
        if not self._enabled:
            return []
        return self.ui.consume_drop(self.rect, self.id)

    def drop_target(
        self,
        accept: str | Iterable[str] | None = None,
    ) -> Any:
        """Return an internal drag payload dropped inside this canvas"""
        if not self._enabled:
            return None
        return self.ui.handle_drop_target(self.id, self.rect, accept=accept)

    # --- Coordinate conversions ---

    def world_to_local(self, wx: float, wy: float) -> tuple[float, float]:
        """Convert pan/zoom world coords to Top-Left local canvas pixels."""
        z = self._state['zoom']
        return (wx * z + self._state['pan_x'], wy * z + self._state['pan_y'])

    def local_to_world(self, lx: float, ly: float) -> tuple[float, float]:
        """Convert Top-Left local canvas pixels to pan/zoom world coords."""
        z = self._state['zoom']
        return (
            (lx - self._state['pan_x']) / z,
            (ly - self._state['pan_y']) / z,
        )

    def local_to_gl(self, lx: float, ly: float) -> tuple[float, float]:
        """Convert Top-Left local canvas pixels to OpenGL window coords."""
        return (self.rect[0] + lx, self.ui.win_height - (self.rect[1] + ly))

    def world_to_gl(self, wx: float, wy: float) -> tuple[float, float]:
        """Convert pan/zoom world coords to OpenGL window coords."""
        lx, ly = self.world_to_local(wx, wy)
        return self.local_to_gl(lx, ly)

    def local_rect_to_gl(
        self, lx: float, ly: float, lw: float, lh: float,
    ) -> Rect:
        """Convert a Top-Left local rect to an OpenGL Bottom-Left rect."""
        return graphics.to_gl_rect(
            (self.rect[0] + lx, self.rect[1] + ly, lw, lh),
            self.ui.win_height,
        )

    def world_rect_to_gl(
        self, wx: float, wy: float, ww: float, wh: float,
    ) -> Rect:
        """Convert a world rect to an OpenGL Bottom-Left rect."""
        lx, ly = self.world_to_local(wx, wy)
        z = self._state['zoom']
        return self.local_rect_to_gl(lx, ly, ww * z, wh * z)

    def layer(self, order: int = 0) -> Any:
        """Return a cached Pyglet Group clipped to this canvas."""
        return self.ui.cache.get_group(order, parent=self.group)

    # --- Filtered hit-test helpers ---

    def hit_local_rect(
        self, lx: float, ly: float, lw: float, lh: float,
    ) -> bool:
        """Return True if hovered pointer is inside a local canvas rect."""
        if not self.hovered:
            return False
        mx, my = self.mouse_local
        return lx <= mx <= lx + lw and ly <= my <= ly + lh

    def hit_world_rect(
        self, wx: float, wy: float, ww: float, wh: float,
    ) -> bool:
        """Return True if hovered pointer is inside a world-space rect."""
        if not self.hovered:
            return False
        mx, my = self.mouse_world
        return wx <= mx <= wx + ww and wy <= my <= wy + wh

    def hit_world_circle(self, wx: float, wy: float, radius: float) -> bool:
        """Return True if hovered pointer is inside a world-space circle."""
        if not self.hovered:
            return False
        dx = self.mouse_world[0] - wx
        dy = self.mouse_world[1] - wy
        return dx * dx + dy * dy <= radius * radius

    # --- Cached, dirty-checked drawing helpers ---

    def draw_rect(
        self,
        key: Any,
        x: float,
        y: float,
        w: float,
        h: float,
        color: Color,
        border_color: Color | None = None,
        border: float = 0.0,
        radius: float | tuple[float, float, float, float] = 0.0,
        order: int = 20,
        space: str = 'world',
    ) -> None:
        """Draw a cached rounded rectangle inside the clipped canvas."""
        def op(clip: Any) -> None:
            scale = self._state['zoom'] if space == 'world' else 1.0
            if space == 'world':
                gl_rect = self.world_rect_to_gl(x, y, w, h)
            else:
                gl_rect = self.local_rect_to_gl(x, y, w, h)
            if isinstance(radius, tuple):
                rad = tuple(r * scale for r in radius)
            else:
                rv = radius * scale
                rad = (rv, rv, rv, rv)
            bcol = color if border_color is None else border_color
            self.ui.cache.rounded_box(
                (self.id, 'rect', key),
                gl_rect,
                color,
                bcol,
                border,
                rad,  # type: ignore[arg-type]
                order,
                parent=clip,
            )

        self._draw_ops.append(op)

    def draw_circle(
        self,
        key: Any,
        x: float,
        y: float,
        radius: float,
        color: Color,
        border_color: Color | None = None,
        border: float = 0.0,
        order: int = 25,
        space: str = 'world',
    ) -> None:
        """Draw a cached anti-aliased circle (4-vertex SDF) inside canvas."""
        def op(clip: Any) -> None:
            if space == 'world':
                lx, ly = self.world_to_local(x, y)
                r = max(1.0, radius * self._state['zoom'])
            else:
                lx, ly = x, y
                r = max(1.0, radius)
            gl_rect = self.local_rect_to_gl(lx - r, ly - r, 2.0 * r, 2.0 * r)
            bcol = color if border_color is None else border_color
            self.ui.cache.rounded_box(
                (self.id, 'circ', key),
                gl_rect,
                color,
                bcol,
                border,
                (r, r, r, r),
                order,
                parent=clip,
            )

        self._draw_ops.append(op)

    def draw_line(
        self,
        key: Any,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: Color,
        thickness: float = 1.5,
        order: int = 15,
        space: str = 'world',
    ) -> None:
        """Draw a cached Pyglet 2.x Line inside the clipped canvas."""
        def op(clip: Any) -> None:
            if space == 'world':
                gx1, gy1 = self.world_to_gl(x1, y1)
                gx2, gy2 = self.world_to_gl(x2, y2)
                thick = max(1.0, thickness * self._state['zoom'])
            else:
                gx1, gy1 = self.local_to_gl(x1, y1)
                gx2, gy2 = self.local_to_gl(x2, y2)
                thick = max(1.0, thickness)
            self.ui.cache.line(
                (self.id, 'line', key),
                gx1,
                gy1,
                gx2,
                gy2,
                thick,
                color,
                order,
                parent=clip,
            )

        self._draw_ops.append(op)

    def draw_bezier(
        self,
        key: Any,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: Color,
        thickness: float = 2.0,
        segments: int = 20,
        order: int = 15,
        space: str = 'world',
    ) -> None:
        """Draw a smooth horizontal-tangent cubic Bezier curve."""
        def op(clip: Any) -> None:
            span = max(40.0, abs(x2 - x1) * 0.5)
            cx1, cy1 = x1 + span, y1
            cx2, cy2 = x2 - span, y2
            steps = max(4, segments)
            pts: list[tuple[float, float]] = []
            for idx in range(steps + 1):
                t = idx / steps
                mt = 1.0 - t
                px = (
                    mt * mt * mt * x1
                    + 3.0 * mt * mt * t * cx1
                    + 3.0 * mt * t * t * cx2
                    + t * t * t * x2
                )
                py = (
                    mt * mt * mt * y1
                    + 3.0 * mt * mt * t * cy1
                    + 3.0 * mt * t * t * cy2
                    + t * t * t * y2
                )
                if space == 'world':
                    pts.append(self.world_to_gl(px, py))
                else:
                    pts.append(self.local_to_gl(px, py))

            thick = (
                max(1.0, thickness * self._state['zoom'])
                if space == 'world'
                else max(1.0, thickness)
            )
            self.ui.cache.polyline(
                (self.id, 'bez', key),
                pts,
                thick,
                color,
                order,
                parent=clip,
            )

        self._draw_ops.append(op)

    def draw_image(
        self,
        key: Any,
        source: Any,
        x: float,
        y: float,
        w: float | None = None,
        h: float | None = None,
        opacity: float = 1.0,
        order: int = 18,
        space: str = 'world',
    ) -> None:
        """Draw a cached image/texture sprite inside the clipped canvas."""
        def op(clip: Any) -> None:
            img = self.ui.cache.resolve_image(source)
            if img is None:
                return
            img_w = img.width() if callable(img.width) else img.width
            img_h = img.height() if callable(img.height) else img.height
            iw = img_w if w is None else w
            ih = img_h if h is None else h
            if space == 'world':
                gl_rect = self.world_rect_to_gl(x, y, iw, ih)
            else:
                gl_rect = self.local_rect_to_gl(x, y, iw, ih)
            self.ui.cache.sprite(
                (self.id, 'img', key),
                img,
                gl_rect,
                order,
                parent=clip,
                opacity=opacity,
            )

        self._draw_ops.append(op)

    def draw_text(
        self,
        key: Any,
        content: str,
        x: float,
        y: float,
        color: Color | None = None,
        align: str = 'left',
        anchor_y: str = 'center',
        size: float | None = None,
        order: int = 30,
        space: str = 'world',
    ) -> None:
        """Draw a cached Pyglet Label inside the clipped canvas."""
        def op(clip: Any) -> None:
            theme = self.ui.theme
            base_size = theme['font_size'] if size is None else size
            if space == 'world':
                gx, gy = self.world_to_gl(x, y)
                fsize = max(6.0, round(base_size * self._state['zoom']))
            else:
                gx, gy = self.local_to_gl(x, y)
                fsize = base_size
            self.ui.cache.label(
                (self.id, 'txt', key),
                content,
                gx,
                gy,
                color or theme['text'],
                theme['font_name'],
                fsize,
                align,
                anchor_y,
                order,
                parent=clip,
            )

        self._draw_ops.append(op)

    def draw_grid(
        self,
        step: float = 40.0,
        major_every: int = 4,
        color: Color | None = None,
        major_color: Color | None = None,
        axis_color: Color | None = None,
        order: int = 5,
    ) -> None:
        """Draw an infinite pan/zoom reference grid clipped to the canvas."""
        def op(clip: Any) -> None:
            theme = self.ui.theme
            c_minor = color or theme['canvas_grid']
            c_major = major_color or theme['canvas_grid_major']
            c_axis = axis_color or theme['canvas_axis']

            eff_step = max(1e-3, float(step))
            eff_major = max(2, int(major_every))
            z = max(1e-3, float(self._state['zoom']))
            while eff_step * z < 14.0:
                eff_step *= eff_major

            wx0, wy0 = self.local_to_world(0.0, 0.0)
            wx1, wy1 = self.local_to_world(self.width, self.height)
            start_ix = int(math.floor(wx0 / eff_step))
            end_ix = int(math.ceil(wx1 / eff_step))
            start_iy = int(math.floor(wy0 / eff_step))
            end_iy = int(math.ceil(wy1 / eff_step))

            gx_left, gy_top = self.local_to_gl(0.0, 0.0)
            gx_right, gy_bot = self.local_to_gl(self.width, self.height)

            for seq, ix in enumerate(range(start_ix, end_ix + 1)):
                wx = ix * eff_step
                gx, _ = self.world_to_gl(wx, 0.0)
                if ix == 0:
                    col = c_axis
                elif ix % eff_major == 0:
                    col = c_major
                else:
                    col = c_minor
                self.ui.cache.line(
                    (self.id, 'gx', seq),
                    gx,
                    gy_bot,
                    gx,
                    gy_top,
                    1.0,
                    col,
                    order,
                    parent=clip,
                )

            for seq, iy in enumerate(range(start_iy, end_iy + 1)):
                wy = iy * eff_step
                _, gy = self.world_to_gl(0.0, wy)
                if iy == 0:
                    col = c_axis
                elif iy % eff_major == 0:
                    col = c_major
                else:
                    col = c_minor
                self.ui.cache.line(
                    (self.id, 'gy', seq),
                    gx_left,
                    gy,
                    gx_right,
                    gy,
                    1.0,
                    col,
                    order,
                    parent=clip,
                )

        self._draw_ops.append(op)

    def commit(
        self,
        rect: Rect,
        radii: tuple[float, float, float, float],
        box_depth: int,
    ) -> None:
        """Finalize canvas geometry, ScissorGroup, and execute draw ops."""
        prev_rect = self.rect
        self.rect = rect
        ui = self.ui
        if prev_rect != rect:
            ui.request_redraw()
        theme = ui.theme
        ui.store_rect(self.id, rect)

        bg = self.bg_color or theme['canvas_bg']
        widgets.draw_box_bg(
            ui,
            self.id,
            rect,
            depth=box_depth,
            bg_color=bg,
            border=theme['border_width'] if self.border else 0.0,
            radii=radii,
        )

        inner = self._inner_rect()
        scissor_px = graphics.to_gl_scissor(
            inner, ui.win_height, ui.pixel_ratio,
        )
        clip_order = ui.layer(graphics.LAYER_WIDGET + min(box_depth, 8))
        self.group = ui.cache.get_scissor(
            (self.id, 'clip'),
            scissor_px,
            order=clip_order,
            parent=ui.current_clip,
        )
        for op in self._draw_ops:
            op(self.group)

        widget_rects: list[Rect] = []
        if self._layout_ops:
            from pyggy import layout as layout_mod

            base_theme = ui.theme
            prev_clip = ui.current_clip
            prev_clip_rect = ui.current_clip_rect
            prev_disabled = ui.disabled
            prev_alpha = ui.cache.alpha_scale
            z = self._state['zoom']
            scaled_world_theme = (
                _scaled_canvas_theme(base_theme, z)
                if abs(z - 1.0) > 1e-4
                else base_theme
            )
            for (
                sub, lx_in, ly_in, lw_in, lh_in, space, order, is_en,
            ) in self._layout_ops:
                if space == 'world':
                    sx, sy = self.world_to_local(lx_in, ly_in)
                    sx += self.x
                    sy += self.y
                    sw = max(1.0, lw_in * z)
                    scale = z
                    ui.theme = scaled_world_theme
                else:
                    sx = self.x + lx_in
                    sy = self.y + ly_in
                    sw = max(1.0, lw_in)
                    scale = 1.0
                    ui.theme = base_theme

                if abs(scale - 1.0) > 1e-4 and not sub._node.get('_scaled'):
                    _scale_layout_tree(sub._node, scale)
                    sub._node['_scaled'] = True

                sub_group = ui.cache.get_group(order, parent=self.group)
                ui.current_clip = sub_group
                ui.current_clip_rect = layout_mod._intersect_rects(
                    prev_clip_rect, inner,
                )
                ui.disabled = not is_en
                ui.cache.alpha_scale = (
                    1.0 if is_en else base_theme['disabled_alpha']
                )
                avail_h = (
                    None if lh_in is None else max(1.0, lh_in * scale)
                )
                solved_h = layout_mod.solve_node(
                    sub._node, sx, sy, sw, layout_mod._ALL_CORNERS,
                    1, ui, avail_h=avail_h,
                )
                if is_en and solved_h > 0.0:
                    widget_rects.append((sx, sy, sw, solved_h))

            ui.theme = base_theme
            ui.current_clip = prev_clip
            ui.current_clip_rect = prev_clip_rect
            ui.disabled = prev_disabled
            ui.cache.alpha_scale = prev_alpha
        self._state['widget_rects'] = widget_rects
