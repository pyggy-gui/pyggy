"""Pyglet 2.x primitive cache, SDF rounded boxes, chevrons, and clipping."""

from pathlib import Path
from typing import Any

import pyglet
from pyglet import gl, graphics, image as pg_image, shapes, sprite, text
from pyglet.graphics import shader

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]
Color = tuple[int, int, int, int]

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

_BOX_VERT = """#version 150 core
in vec2 position;
in vec2 local_pos;
in vec2 half_size;
in vec4 radii;
in vec4 fill_color;
in vec4 border_color;
in float border_width;

out vec2 v_local;
out vec2 v_half_size;
out vec4 v_radii;
out vec4 v_fill;
out vec4 v_border_col;
out float v_border_w;

uniform WindowBlock {
    mat4 projection;
    mat4 view;
} window;

void main() {
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
    v_local = local_pos;
    v_half_size = half_size;
    v_radii = radii;
    v_fill = fill_color;
    v_border_col = border_color;
    v_border_w = border_width;
}
"""

_BOX_FRAG = """#version 150 core
in vec2 v_local;
in vec2 v_half_size;
in vec4 v_radii;
in vec4 v_fill;
in vec4 v_border_col;
in float v_border_w;

out vec4 final_color;

float sd_rounded_box(vec2 p, vec2 b, vec4 r) {
    r.xy = (p.x > 0.0) ? r.xy : r.zw;
    r.x  = (p.y > 0.0) ? r.x  : r.y;
    vec2 q = abs(p) - b + r.x;
    return min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - r.x;
}

void main() {
    float dist = sd_rounded_box(v_local, v_half_size, v_radii);
    float outer = 1.0 - smoothstep(-0.5, 0.5, dist);
    if (outer < 0.01) {
        discard;
    }
    vec4 col = v_fill;
    if (v_border_w > 0.0) {
        float inner = 1.0 - smoothstep(-0.5, 0.5, dist + v_border_w);
        col = mix(v_border_col, v_fill, inner);
    }
    final_color = vec4(col.rgb, col.a * outer);
}
"""

_CHEVRON_VERT = """#version 150 core
in vec2 position;
in vec2 local_pos;
in vec4 color;
in vec2 seg_a;
in vec2 seg_b;
in vec2 seg_c;
in float thickness;

out vec2 v_local;
out vec4 v_color;
out vec2 v_a;
out vec2 v_b;
out vec2 v_c;
out float v_thick;

uniform WindowBlock {
    mat4 projection;
    mat4 view;
} window;

void main() {
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
    v_local = local_pos;
    v_color = color;
    v_a = seg_a;
    v_b = seg_b;
    v_c = seg_c;
    v_thick = thickness;
}
"""

_CHEVRON_FRAG = """#version 150 core
in vec2 v_local;
in vec4 v_color;
in vec2 v_a;
in vec2 v_b;
in vec2 v_c;
in float v_thick;

out vec4 final_color;

float sd_segment(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a;
    vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return length(pa - ba * h);
}

void main() {
    float d1 = sd_segment(v_local, v_a, v_b);
    float d2 = sd_segment(v_local, v_b, v_c);
    float d = min(d1, d2);
    float alpha = 1.0 - smoothstep(v_thick - 0.65, v_thick + 0.55, d);
    if (alpha < 0.01) {
        discard;
    }
    final_color = vec4(v_color.rgb, v_color.a * alpha);
}
"""

_POLY_VERT = """#version 150 core
in vec2 position;
in vec4 color;
out vec4 v_color;

uniform WindowBlock {
    mat4 projection;
    mat4 view;
} window;

void main() {
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
    v_color = color;
}
"""

_POLY_FRAG = """#version 150 core
in vec4 v_color;
out vec4 final_color;

void main() {
    if (v_color.a < 0.01) {
        discard;
    }
    final_color = v_color;
}
"""

_STALE_FRAME_LIMIT = 60


def to_gl_rect(rect: Rect, win_height: float) -> Rect:
    """Convert a Top-Left (x, y, w, h) rect to OpenGL Bottom-Left coords."""
    x, y, w, h = rect
    return (x, win_height - y - h, w, h)


def to_gl_scissor(
    rect: Rect,
    win_height: float,
    pixel_ratio: float = 1.0,
) -> tuple[int, int, int, int]:
    """Convert a Top-Left rect to OpenGL framebuffer scissor pixels."""
    gx, gy, w, h = to_gl_rect(rect, win_height)
    scale = max(1.0, float(pixel_ratio))
    return (
        int(round(gx * scale)),
        int(round(gy * scale)),
        max(0, int(round(w * scale))),
        max(0, int(round(h * scale))),
    )


class ScissorGroup(graphics.Group):
    """Pyglet Group applying nested OpenGL scissor clipping."""

    def __init__(
        self,
        x: int = 0,
        y: int = 0,
        width: int = 0,
        height: int = 0,
        order: int = 0,
        parent: graphics.Group | None = None,
    ) -> None:
        super().__init__(order=order, parent=parent)
        self.scissor_rect: tuple[int, int, int, int] = (x, y, width, height)

    def set_rect(self, x: int, y: int, width: int, height: int) -> None:
        """Update scissor box in OpenGL bottom-left framebuffer pixels."""
        x0, y0 = x, y
        x1, y1 = x + max(0, width), y + max(0, height)
        if isinstance(self.parent, ScissorGroup):
            px, py, pw, ph = self.parent.scissor_rect
            x0 = max(x0, px)
            y0 = max(y0, py)
            x1 = min(x1, px + pw)
            y1 = min(y1, py + ph)
        self.scissor_rect = (x0, y0, max(0, x1 - x0), max(0, y1 - y0))

    def set_state(self) -> None:
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glScissor(*self.scissor_rect)

    def unset_state(self) -> None:
        if isinstance(self.parent, ScissorGroup):
            gl.glScissor(*self.parent.scissor_rect)
        else:
            gl.glDisable(gl.GL_SCISSOR_TEST)

    def __eq__(self, other: object) -> bool:
        return self is other

    def __hash__(self) -> int:
        return id(self)


class _VisibilityGroup(graphics.Group):
    """Unique Group for O(1) Batch visibility toggling on text layouts."""

    def __eq__(self, other: object) -> bool:
        return self is other

    def __hash__(self) -> int:
        return id(self)


class _ShaderGroup(graphics.Group):
    """Shared Group binding a ShaderProgram and standard alpha blending."""

    def __init__(
        self,
        program: shader.ShaderProgram,
        order: int = 0,
        parent: graphics.Group | None = None,
    ) -> None:
        super().__init__(order=order, parent=parent)
        self.program = program

    def set_state(self) -> None:
        self.program.bind()
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

    def unset_state(self) -> None:
        gl.glDisable(gl.GL_BLEND)
        self.program.unbind()

    def __eq__(self, other: object) -> bool:
        return (
            other.__class__ is self.__class__
            and self.program == other.program
            and self.order == other.order
            and self.parent == other.parent
        )

    def __hash__(self) -> int:
        return hash((self.program, self.order, self.parent))


def _quad_positions(
    gl_rect: Rect,
) -> tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
    """Build quad vertices, local pixel coords, and half-size attributes."""
    gx, gy, w, h = gl_rect
    hw = max(0.5, w * 0.5)
    hh = max(0.5, h * 0.5)
    pos = (gx, gy, gx + w, gy, gx + w, gy + h, gx, gy + h)
    loc = (-hw, -hh, hw, -hh, hw, hh, -hw, hh)
    hs = (hw, hh) * 4
    return pos, loc, hs


def _pack_radii(radii: Radii, w: float, h: float) -> tuple[float, ...]:
    """Clamp (tl, tr, br, bl) radii and reorder for GLSL (tr, br, tl, bl)."""
    tl, tr, br, bl = radii
    max_r = max(0.0, min(w, h) * 0.5)
    tl = max(0.0, min(max_r, tl))
    tr = max(0.0, min(max_r, tr))
    br = max(0.0, min(max_r, br))
    bl = max(0.0, min(max_r, bl))
    return (tr, br, tl, bl) * 4


def _chevron_geometry(
    cx: float,
    cy: float,
    size: float,
    direction: str,
) -> tuple[
    tuple[float, ...],
    tuple[float, ...],
    tuple[float, ...],
    tuple[float, ...],
    tuple[float, ...],
]:
    """Compute quad bounds and 3 control points for a crisp SDF chevron."""
    pad = size + 3.0
    x0, y0 = cx - pad, cy - pad
    x1, y1 = cx + pad, cy + pad
    pos = (x0, y0, x1, y0, x1, y1, x0, y1)
    loc = (-pad, -pad, pad, -pad, pad, pad, -pad, pad)
    half = size * 0.5
    if direction == "down":
        a = (-half, half * 0.45)
        b = (0.0, -half * 0.55)
        c = (half, half * 0.45)
    elif direction == "check":
        a = (-half * 0.82, half * 0.02)
        b = (-half * 0.18, -half * 0.68)
        c = (half * 0.88, half * 0.68)
    else:
        a = (-half * 0.45, half)
        b = (half * 0.55, 0.0)
        c = (-half * 0.45, -half)
    return pos, loc, a * 4, b * 4, c * 4


def _polyline_quads(
    points: list[tuple[float, float]],
    thickness: float,
) -> tuple[list[float], list[int]]:
    """Build quad-strip triangle vertices and indices for a 2D polyline."""
    half = max(0.5, thickness * 0.5)
    verts: list[float] = []
    indices: list[int] = []
    segs = len(points) - 1
    for i in range(segs):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        dx = x2 - x1
        dy = y2 - y1
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-6:
            nx, ny = 0.0, half
        else:
            inv = half / length
            nx, ny = -dy * inv, dx * inv
        verts.extend((
            x1 - nx, y1 - ny,
            x1 + nx, y1 + ny,
            x2 + nx, y2 + ny,
            x2 - nx, y2 - ny,
        ))
        base = i * 4
        indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))
    return verts, indices


def _delete_entry(entry: dict[str, Any]) -> None:
    """Release Pyglet GPU resources held by a single cache entry."""
    obj = entry["obj"]
    if entry["kind"] == "text_input":
        obj["caret"].delete()
        obj["layout"].delete()
    else:
        obj.delete()


def _scale_color(color: Color, alpha_scale: float) -> Color:
    """Scale a color's alpha channel when rendering disabled widgets."""
    if alpha_scale >= 0.999:
        return color
    return (
        color[0],
        color[1],
        color[2],
        max(0, min(255, int(round(color[3] * alpha_scale)))),
    )


class PrimitiveCache:
    """Dirty-checked cache of Pyglet 2.x SDF shapes, labels, and editors."""

    def __init__(self, batch: graphics.Batch) -> None:
        self.batch = batch
        self.entries: dict[Any, dict[str, Any]] = {}
        self.used_keys: set[Any] = set()
        self.alpha_scale: float = 1.0
        self.groups: dict[tuple[int, graphics.Group | None], graphics.Group]
        self.groups = {}
        self._scissor_groups: dict[Any, ScissorGroup] = {}
        self._textures: dict[str, tuple[float, Any]] = {}
        self._shader_groups: dict[
            tuple[str, int, graphics.Group | None], _ShaderGroup
        ] = {}
        self._box_program: shader.ShaderProgram | None = None
        self._chevron_program: shader.ShaderProgram | None = None
        self._poly_program: shader.ShaderProgram | None = None

    def _get_box_program(self) -> shader.ShaderProgram:
        if self._box_program is None:
            self._box_program = shader.ShaderProgram(
                shader.Shader(_BOX_VERT, "vertex"),
                shader.Shader(_BOX_FRAG, "fragment"),
            )
        return self._box_program

    def _get_chevron_program(self) -> shader.ShaderProgram:
        if self._chevron_program is None:
            self._chevron_program = shader.ShaderProgram(
                shader.Shader(_CHEVRON_VERT, "vertex"),
                shader.Shader(_CHEVRON_FRAG, "fragment"),
            )
        return self._chevron_program

    def _get_poly_program(self) -> shader.ShaderProgram:
        if self._poly_program is None:
            self._poly_program = shader.ShaderProgram(
                shader.Shader(_POLY_VERT, "vertex"),
                shader.Shader(_POLY_FRAG, "fragment"),
            )
        return self._poly_program

    def get_group(
        self,
        order: int,
        parent: graphics.Group | None = None,
    ) -> graphics.Group:
        """Return a cached Group for the given order and optional parent."""
        key = (order, parent)
        group = self.groups.get(key)
        if group is None:
            group = graphics.Group(order=order, parent=parent)
            self.groups[key] = group
        return group

    def get_scissor(
        self,
        key: Any,
        scissor_rect: tuple[int, int, int, int],
        order: int = 0,
        parent: graphics.Group | None = None,
    ) -> ScissorGroup:
        """Return a persistent ScissorGroup updated in place."""
        group = self._scissor_groups.get(key)
        if group is None or group.parent is not parent or group.order != order:
            group = ScissorGroup(order=order, parent=parent)
            self._scissor_groups[key] = group
        group.set_rect(*scissor_rect)
        return group

    def _get_shader_group(
        self,
        kind: str,
        order: int,
        parent: graphics.Group | None = None,
    ) -> _ShaderGroup:
        key = (kind, order, parent)
        group = self._shader_groups.get(key)
        if group is None:
            if kind == "box":
                prog = self._get_box_program()
            elif kind == "poly":
                prog = self._get_poly_program()
            else:
                prog = self._get_chevron_program()
            group = _ShaderGroup(prog, order=order, parent=parent)
            self._shader_groups[key] = group
        return group

    def begin_frame(self) -> None:
        """Reset per-frame usage tracking."""
        self.used_keys.clear()

    def end_frame(self) -> None:
        """Hide unused primitives and prune entries stale past threshold."""
        to_delete: list[Any] = []
        for key, entry in self.entries.items():
            if key in self.used_keys:
                entry["stale"] = 0
                continue
            if entry["visible"]:
                entry["visible"] = False
                entry["stale"] = 1
                kind = entry["kind"]
                obj = entry["obj"]
                if kind == "text_input":
                    obj["vis_group"].visible = False
                    obj["layout"].visible = False
                    obj["caret"].visible = False
                elif kind in ("rounded_box", "chevron", "polyline"):
                    obj.position[:] = (0.0,) * len(obj.position)
                else:
                    obj.visible = False
            else:
                stale = entry.get("stale", 0) + 1
                entry["stale"] = stale
                if stale >= _STALE_FRAME_LIMIT:
                    to_delete.append(key)
        for key in to_delete:
            _delete_entry(self.entries.pop(key))

    def prune_hidden(self) -> None:
        """Immediately free all currently hidden cache entries."""
        to_delete = [
            key for key, entry in self.entries.items() if not entry["visible"]
        ]
        for key in to_delete:
            _delete_entry(self.entries.pop(key))

    def delete_all(self) -> None:
        """Delete every Pyglet primitive owned by this cache."""
        for entry in self.entries.values():
            _delete_entry(entry)
        self.entries.clear()
        self.used_keys.clear()

    def rect(
        self,
        key: Any,
        gl_rect: Rect,
        color: Color,
        order: int,
        parent: graphics.Group | None = None,
        radii: Radii = (0.0, 0.0, 0.0, 0.0),
    ) -> Any:
        """Create or dirty-update a filled (optionally rounded) rectangle."""
        return self.rounded_box(
            key,
            gl_rect,
            color,
            color,
            border=0.0,
            radii=radii,
            order=order,
            parent=parent,
        )

    def bordered_rect(
        self,
        key: Any,
        gl_rect: Rect,
        color: Color,
        border_color: Color,
        border: float,
        order: int,
        parent: graphics.Group | None = None,
        radii: Radii = (0.0, 0.0, 0.0, 0.0),
    ) -> Any:
        """Create or dirty-update an anti-aliased bordered rounded box."""
        return self.rounded_box(
            key,
            gl_rect,
            color,
            border_color,
            border=border,
            radii=radii,
            order=order,
            parent=parent,
        )

    def rounded_box(
        self,
        key: Any,
        gl_rect: Rect,
        color: Color,
        border_color: Color,
        border: float,
        radii: Radii,
        order: int,
        parent: graphics.Group | None = None,
    ) -> Any:
        """Create or dirty-update a 4-vertex SDF rounded box in the Batch."""
        self.used_keys.add(key)
        color = _scale_color(color, self.alpha_scale)
        border_color = _scale_color(border_color, self.alpha_scale)
        group = self._get_shader_group("box", order, parent)
        entry = self.entries.get(key)
        _, _, w, h = gl_rect

        if entry is not None and entry["group"] is not group:
            entry["obj"].delete()
            entry = None

        if entry is None:
            pos, loc, hs = _quad_positions(gl_rect)
            rad = _pack_radii(radii, w, h)
            vlist = group.program.vertex_list_indexed(
                4,
                gl.GL_TRIANGLES,
                (0, 1, 2, 0, 2, 3),
                self.batch,
                group,
                position=("f", pos),
                local_pos=("f", loc),
                half_size=("f", hs),
                radii=("f", rad),
                fill_color=("Bn", color * 4),
                border_color=("Bn", border_color * 4),
                border_width=("f", (border,) * 4),
            )
            self.entries[key] = {
                "kind": "rounded_box",
                "obj": vlist,
                "visible": True,
                "rect": gl_rect,
                "color": color,
                "border_color": border_color,
                "border": border,
                "radii": radii,
                "group": group,
            }
            return vlist

        vlist = entry["obj"]

        was_hidden = not entry["visible"]
        if was_hidden:
            entry["visible"] = True
        if was_hidden or entry["rect"] != gl_rect:
            pos, loc, hs = _quad_positions(gl_rect)
            vlist.position[:] = pos
            vlist.local_pos[:] = loc
            vlist.half_size[:] = hs
            if entry["rect"][2:] != gl_rect[2:]:
                vlist.radii[:] = _pack_radii(radii, w, h)
            entry["rect"] = gl_rect
        if entry["radii"] != radii:
            vlist.radii[:] = _pack_radii(radii, w, h)
            entry["radii"] = radii
        if entry["color"] != color:
            vlist.fill_color[:] = color * 4
            entry["color"] = color
        if entry["border_color"] != border_color:
            vlist.border_color[:] = border_color * 4
            entry["border_color"] = border_color
        if entry["border"] != border:
            vlist.border_width[:] = (border,) * 4
            entry["border"] = border
        return vlist

    def chevron(
        self,
        key: Any,
        cx: float,
        cy: float,
        size: float,
        direction: str,
        color: Color,
        order: int,
        thickness: float = 0.75,
        parent: graphics.Group | None = None,
    ) -> Any:
        """Create or dirty-update a crisp anti-aliased SDF chevron."""
        self.used_keys.add(key)
        color = _scale_color(color, self.alpha_scale)
        group = self._get_shader_group("chevron", order, parent)
        geom_key = (cx, cy, size, direction, thickness)
        entry = self.entries.get(key)

        if entry is not None and entry["group"] is not group:
            entry["obj"].delete()
            entry = None

        if entry is None:
            pos, loc, sa, sb, sc = _chevron_geometry(cx, cy, size, direction)
            vlist = group.program.vertex_list_indexed(
                4,
                gl.GL_TRIANGLES,
                (0, 1, 2, 0, 2, 3),
                self.batch,
                group,
                position=("f", pos),
                local_pos=("f", loc),
                color=("Bn", color * 4),
                seg_a=("f", sa),
                seg_b=("f", sb),
                seg_c=("f", sc),
                thickness=("f", (thickness,) * 4),
            )
            self.entries[key] = {
                "kind": "chevron",
                "obj": vlist,
                "visible": True,
                "geom": geom_key,
                "color": color,
                "group": group,
            }
            return vlist

        vlist = entry["obj"]

        was_hidden = not entry["visible"]
        if was_hidden:
            entry["visible"] = True
        if was_hidden or entry["geom"] != geom_key:
            pos, loc, sa, sb, sc = _chevron_geometry(cx, cy, size, direction)
            vlist.position[:] = pos
            vlist.local_pos[:] = loc
            vlist.seg_a[:] = sa
            vlist.seg_b[:] = sb
            vlist.seg_c[:] = sc
            vlist.thickness[:] = (thickness,) * 4
            entry["geom"] = geom_key
        if entry["color"] != color:
            vlist.color[:] = color * 4
            entry["color"] = color
        return vlist

    def line(
        self,
        key: Any,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        thickness: float,
        color: Color,
        order: int,
        parent: graphics.Group | None = None,
    ) -> shapes.Line:
        """Create or dirty-update a Pyglet 2.x shapes.Line."""
        self.used_keys.add(key)
        color = _scale_color(color, self.alpha_scale)
        group = self.get_group(order, parent)
        geom = (x1, y1, x2, y2, thickness)
        entry = self.entries.get(key)
        if entry is None:
            obj = shapes.Line(
                x1,
                y1,
                x2,
                y2,
                thickness=thickness,
                color=color,
                batch=self.batch,
                group=group,
            )
            self.entries[key] = {
                "kind": "line",
                "obj": obj,
                "visible": True,
                "geom": geom,
                "color": color,
                "group": group,
            }
            return obj

        obj = entry["obj"]
        if not entry["visible"]:
            obj.visible = True
            entry["visible"] = True
        if entry["geom"] != geom:
            obj.x = x1
            obj.y = y1
            obj.x2 = x2
            obj.y2 = y2
            if entry["geom"][4] != thickness:
                obj.thickness = thickness
            entry["geom"] = geom
        if entry["color"] != color:
            obj.color = color
            entry["color"] = color
        if entry["group"] is not group:
            obj.group = group
            entry["group"] = group
        return obj

    def polyline(
        self,
        key: Any,
        points: list[tuple[float, float]],
        thickness: float,
        color: Color,
        order: int,
        parent: graphics.Group | None = None,
    ) -> Any:
        """Create or dirty-update a single batched quad-strip polyline."""
        if len(points) < 2:
            return None
        self.used_keys.add(key)
        color = _scale_color(color, self.alpha_scale)
        group = self._get_shader_group("poly", order, parent)
        pts_key = (tuple(points), thickness)
        vert_count = (len(points) - 1) * 4
        entry = self.entries.get(key)

        if entry is not None and (
            entry["group"] is not group or entry["count"] != vert_count
        ):
            entry["obj"].delete()
            entry = None

        if entry is None:
            verts, indices = _polyline_quads(points, thickness)
            vlist = group.program.vertex_list_indexed(
                vert_count,
                gl.GL_TRIANGLES,
                indices,
                self.batch,
                group,
                position=("f", verts),
                color=("Bn", color * vert_count),
            )
            self.entries[key] = {
                "kind": "polyline",
                "obj": vlist,
                "visible": True,
                "count": vert_count,
                "pts": pts_key,
                "color": color,
                "group": group,
            }
            return vlist

        vlist = entry["obj"]
        was_hidden = not entry["visible"]
        if was_hidden:
            entry["visible"] = True
        if was_hidden or entry["pts"] != pts_key:
            verts, _ = _polyline_quads(points, thickness)
            vlist.position[:] = verts
            entry["pts"] = pts_key
        if entry["color"] != color:
            vlist.color[:] = color * vert_count
            entry["color"] = color
        return vlist

    def resolve_image(self, source: Any) -> Any | None:
        """Resolve a file path or Pyglet image into a cached image object."""
        if source is None:
            return None
        if isinstance(source, (str, Path)):
            path = Path(source)
            key = str(path)
            try:
                mtime = path.stat().st_mtime
            except OSError:
                return None
            cached = self._textures.get(key)
            if cached is not None and cached[0] == mtime:
                return cached[1]
            loaded = pg_image.load(key)
            self._textures[key] = (mtime, loaded)
            return loaded
        return source

    def sprite(
        self,
        key: Any,
        source: Any,
        gl_rect: Rect,
        order: int,
        parent: graphics.Group | None = None,
        opacity: int = 255,
    ) -> Any:
        """Create or dirty-update a Pyglet 2.x Sprite inside the Batch."""
        img = self.resolve_image(source)
        if img is None:
            return None
        self.used_keys.add(key)
        if self.alpha_scale < 0.999:
            opacity = max(0, min(255, int(round(opacity * self.alpha_scale))))
        gx, gy, w, h = gl_rect
        img_w = max(1.0, float(img.width))
        img_h = max(1.0, float(img.height))
        sx = max(0.001, w / img_w)
        sy = max(0.001, h / img_h)
        group = self.get_group(order, parent)
        geom = (gx, gy, sx, sy)
        entry = self.entries.get(key)

        if entry is None:
            obj = sprite.Sprite(
                img, x=gx, y=gy, batch=self.batch, group=group,
            )
            obj.scale_x = sx
            obj.scale_y = sy
            obj.opacity = opacity
            self.entries[key] = {
                "kind": "sprite",
                "obj": obj,
                "visible": True,
                "img": img,
                "geom": geom,
                "opacity": opacity,
                "group": group,
            }
            return obj

        obj = entry["obj"]
        if not entry["visible"]:
            obj.visible = True
            entry["visible"] = True
        if entry["img"] is not img:
            obj.image = img
            entry["img"] = img
        if entry["geom"] != geom:
            obj.x = gx
            obj.y = gy
            obj.scale_x = sx
            obj.scale_y = sy
            entry["geom"] = geom
        if entry["opacity"] != opacity:
            obj.opacity = opacity
            entry["opacity"] = opacity
        if entry["group"] is not group:
            obj.group = group
            entry["group"] = group
        return obj

    def label(
        self,
        key: Any,
        content: str,
        x: float,
        y: float,
        color: Color,
        font_name: str | list[str] | None,
        font_size: float,
        anchor_x: str,
        anchor_y: str,
        order: int,
        parent: graphics.Group | None = None,
    ) -> text.Label:
        """Create or dirty-update a Pyglet text.Label."""
        self.used_keys.add(key)
        color = _scale_color(color, self.alpha_scale)
        group = self.get_group(order, parent)
        entry = self.entries.get(key)
        if entry is None:
            obj = text.Label(
                content,
                x=x,
                y=y,
                anchor_x=anchor_x,
                anchor_y=anchor_y,
                font_name=font_name,
                font_size=font_size,
                color=color,
                batch=self.batch,
                group=group,
            )
            self.entries[key] = {
                "kind": "label",
                "obj": obj,
                "visible": True,
                "text": content,
                "pos": (x, y),
                "color": color,
                "font": (font_name, font_size),
                "anchor": (anchor_x, anchor_y),
                "group": group,
            }
            return obj

        obj = entry["obj"]
        if not entry["visible"]:
            obj.visible = True
            entry["visible"] = True
        if entry["text"] != content:
            obj.text = content
            entry["text"] = content
        pos = (x, y)
        if entry["pos"] != pos:
            obj.x = x
            obj.y = y
            entry["pos"] = pos
        if entry["color"] != color:
            obj.color = color
            entry["color"] = color
        font_key = (font_name, font_size)
        if entry["font"] != font_key:
            obj.font_name = font_name
            obj.font_size = font_size
            entry["font"] = font_key
        anchor = (anchor_x, anchor_y)
        if entry["anchor"] != anchor:
            obj.anchor_x = anchor_x
            obj.anchor_y = anchor_y
            entry["anchor"] = anchor
        if entry["group"] is not group:
            obj.group = group
            entry["group"] = group
        return obj

    def text_input(
        self,
        key: Any,
        gl_rect: Rect,
        theme: dict[str, Any],
        order: int,
        multiline: bool = False,
        parent: graphics.Group | None = None,
    ) -> dict[str, Any]:
        """Return a persistent UnformattedDocument + Layout + Caret bundle."""
        self.used_keys.add(key)
        gx, gy, w, h = gl_rect
        int_w = max(1, int(w))
        int_h = max(1, int(h))
        geom = (gx, gy, int_w, int_h)
        text_col = _scale_color(theme["text"], self.alpha_scale)
        style_key = (
            theme["font_name"],
            theme["font_size"],
            text_col,
            theme["selection_bg"],
            theme["selection_text"],
            theme["caret"],
        )
        entry = self.entries.get(key)

        if entry is None:
            vis_group = _VisibilityGroup(order=order, parent=parent)
            doc = pyglet.text.document.UnformattedDocument("")
            doc.set_style(0, 0, {
                "font_name": theme["font_name"],
                "font_size": theme["font_size"],
                "color": text_col,
            })
            txt_layout = pyglet.text.layout.IncrementalTextLayout(
                doc,
                x=gx,
                y=gy,
                width=int_w,
                height=int_h,
                multiline=multiline,
                batch=self.batch,
                group=vis_group,
                wrap_lines=multiline,
            )
            txt_layout.content_valign = "top" if multiline else "center"
            txt_layout.selection_background_color = theme["selection_bg"]
            txt_layout.selection_color = theme["selection_text"]
            caret = pyglet.text.caret.Caret(
                txt_layout,
                batch=self.batch,
                color=theme["caret"],
                window=None,
            )
            caret.visible = False
            bundle = {
                "doc": doc,
                "layout": txt_layout,
                "caret": caret,
                "vis_group": vis_group,
                "multiline": multiline,
            }
            self.entries[key] = {
                "kind": "text_input",
                "obj": bundle,
                "visible": True,
                "geom": geom,
                "style": style_key,
                "parent": parent,
                "order": order,
            }
            return bundle

        bundle = entry["obj"]
        txt_layout = bundle["layout"]
        if not entry["visible"]:
            bundle["vis_group"].visible = True
            txt_layout.visible = True
            entry["visible"] = True
        if entry["geom"] != geom:
            txt_layout.begin_update()
            txt_layout.x = gx
            txt_layout.y = gy
            txt_layout.width = int_w
            txt_layout.height = int_h
            txt_layout.end_update()
            entry["geom"] = geom
        if entry["style"] != style_key:
            bundle["doc"].set_style(0, len(bundle["doc"].text), {
                "font_name": theme["font_name"],
                "font_size": theme["font_size"],
                "color": text_col,
            })
            txt_layout.selection_background_color = theme["selection_bg"]
            txt_layout.selection_color = theme["selection_text"]
            bundle["caret"].color = theme["caret"]
            entry["style"] = style_key
        if entry["parent"] is not parent or entry["order"] != order:
            new_group = _VisibilityGroup(order=order, parent=parent)
            old_caret = bundle["caret"]
            was_vis = old_caret.visible
            old_pos = old_caret.position
            old_caret.delete()
            bundle["vis_group"] = new_group
            txt_layout.group = new_group
            new_caret = pyglet.text.caret.Caret(
                txt_layout,
                batch=self.batch,
                color=theme["caret"],
                window=None,
            )
            new_caret.visible = was_vis
            new_caret.position = min(old_pos, len(bundle["doc"].text))
            bundle["caret"] = new_caret
            entry["parent"] = parent
            entry["order"] = order
        return bundle
