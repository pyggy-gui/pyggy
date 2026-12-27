"""Pyglet 2.x primitive cache, SDF rounded boxes, chevrons, and clipping."""

from collections import OrderedDict
from pathlib import Path
from typing import Any

import pyglet
from pyglet import gl, graphics, image as pg_image, shapes, sprite, text
from pyglet.graphics import shader

from pyggy.common import Color, Radii, Rect, to_rgba_u8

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
in vec2 local_pos;
in float seg_len;
in float half_width;
in vec4 color;

out vec2 v_local;
out float v_seg_len;
out float v_half_w;
out vec4 v_color;

uniform WindowBlock {
    mat4 projection;
    mat4 view;
} window;

void main() {
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
    v_local = local_pos;
    v_seg_len = seg_len;
    v_half_w = half_width;
    v_color = color;
}
"""

_POLY_FRAG = """#version 150 core
in vec2 v_local;
in float v_seg_len;
in float v_half_w;
in vec4 v_color;

out vec4 final_color;

void main() {
    float cx = clamp(v_local.x, 0.0, v_seg_len);
    float d = length(vec2(v_local.x - cx, v_local.y));
    float aa = 1.0 - smoothstep(v_half_w - 0.55, v_half_w + 0.55, d);
    float a = v_color.a * aa;
    if (a < 0.01) {
        discard;
    }
    final_color = vec4(v_color.rgb, a);
}
"""

_WHEEL_VERT = """#version 150 core
in vec2 position;
in vec2 local_pos;
in float radius;
in float val;
in float alpha_val;
in vec4 border_color;
in float border_width;

out vec2 v_local;
out float v_radius;
out float v_val;
out float v_alpha;
out vec4 v_border_col;
out float v_border_w;

uniform WindowBlock {
    mat4 projection;
    mat4 view;
} window;

void main() {
    gl_Position = window.projection * window.view * vec4(position, 0.0, 1.0);
    v_local = local_pos;
    v_radius = radius;
    v_val = val;
    v_alpha = alpha_val;
    v_border_col = border_color;
    v_border_w = border_width;
}
"""

_WHEEL_FRAG = """#version 150 core
in vec2 v_local;
in float v_radius;
in float v_val;
in float v_alpha;
in vec4 v_border_col;
in float v_border_w;

out vec4 final_color;

vec3 hsv_to_rgb(float h, float s, float v) {
    vec3 p = abs(fract(vec3(h) + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return v * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), s);
}

void main() {
    float r = length(v_local);
    float dist = r - v_radius;
    float outer = 1.0 - smoothstep(-0.75, 0.75, dist);
    if (outer < 0.01) {
        discard;
    }
    float sat = clamp(r / max(1.0, v_radius - v_border_w), 0.0, 1.0);
    float hue = fract(atan(v_local.y, v_local.x) / 6.28318530718);
    vec3 rgb = hsv_to_rgb(hue, sat, v_val);
    vec4 col = vec4(rgb, v_alpha);
    if (v_border_w > 0.0) {
        float inner = 1.0 - smoothstep(-0.6, 0.6, dist + v_border_w);
        vec4 bcol = vec4(v_border_col.rgb, v_border_col.a * v_alpha);
        col = mix(bcol, col, inner);
    }
    final_color = vec4(col.rgb, col.a * outer);
}
"""

_STALE_FRAME_LIMIT = 60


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

    def _ancestor_scissor(self) -> 'ScissorGroup | None':
        cur = self.parent
        while cur is not None:
            if isinstance(cur, ScissorGroup):
                return cur
            cur = cur.parent
        return None

    def set_rect(self, x: int, y: int, width: int, height: int) -> None:
        """Update scissor box in OpenGL bottom-left framebuffer pixels."""
        x0, y0 = x, y
        x1, y1 = x + max(0, width), y + max(0, height)
        anc = self._ancestor_scissor()
        if anc is not None:
            px, py, pw, ph = anc.scissor_rect
            x0 = max(x0, px)
            y0 = max(y0, py)
            x1 = min(x1, px + pw)
            y1 = min(y1, py + ph)
        self.scissor_rect = (x0, y0, max(0, x1 - x0), max(0, y1 - y0))

    def set_state(self) -> None:
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glScissor(*self.scissor_rect)

    def unset_state(self) -> None:
        anc = self._ancestor_scissor()
        if anc is not None:
            gl.glScissor(*anc.scissor_rect)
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
    if direction == 'down':
        a = (-half, half * 0.45)
        b = (0.0, -half * 0.55)
        c = (half, half * 0.45)
    elif direction == 'up':
        a = (-half, -half * 0.45)
        b = (0.0, half * 0.55)
        c = (half, -half * 0.45)
    elif direction == 'check':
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
) -> tuple[
    list[float], list[float], list[float], list[float], list[int],
]:
    """Build SDF capsule quad vertices and attributes for a 2D polyline"""
    half = max(0.5, thickness * 0.5)
    pad = half + 1.0
    verts: list[float] = []
    locals_: list[float] = []
    seg_lens: list[float] = []
    half_ws: list[float] = []
    indices: list[int] = []
    segs = len(points) - 1
    for i in range(segs):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        dx = x2 - x1
        dy = y2 - y1
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-6:
            tx, ty = 1.0, 0.0
            nx, ny = 0.0, 1.0
        else:
            tx, ty = dx / length, dy / length
            nx, ny = -ty, tx
        px, py = tx * pad, ty * pad
        qx, qy = nx * pad, ny * pad
        verts.extend((
            x1 - px - qx, y1 - py - qy,
            x1 - px + qx, y1 - py + qy,
            x2 + px + qx, y2 + py + qy,
            x2 + px - qx, y2 + py - qy,
        ))
        locals_.extend((
            -pad, -pad,
            -pad, pad,
            length + pad, pad,
            length + pad, -pad,
        ))
        seg_lens.extend((length, length, length, length))
        half_ws.extend((half, half, half, half))
        base = i * 4
        indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))
    return verts, locals_, seg_lens, half_ws, indices


def _delete_entry(entry: dict[str, Any]) -> None:
    """Release Pyglet GPU resources held by a single cache entry."""
    obj = entry['obj']
    if entry['kind'] == 'text_input':
        obj['caret'].delete()
        obj['layout'].delete()
    else:
        obj.delete()


class PrimitiveCache:
    """Dirty-checked cache of Pyglet 2.x SDF shapes, labels, and editors."""

    def __init__(self, batch: graphics.Batch) -> None:
        self.batch = batch
        self.entries: dict[Any, dict[str, Any]] = {}
        self.used_keys: set[Any] = set()
        self.alpha_scale: float = 1.0
        self.render_scale: float = 1.0
        self.groups: dict[tuple[int, graphics.Group | None], graphics.Group]
        self.groups = {}
        self._scissor_groups: dict[Any, ScissorGroup] = {}
        self._used_scissors: set[Any] = set()
        self._scissor_stale: dict[Any, int] = {}
        self._textures: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._image_exts: frozenset[str] | None = None
        self._shader_groups: dict[
            tuple[str, int, graphics.Group | None], _ShaderGroup
        ] = {}
        self._box_program: shader.ShaderProgram | None = None
        self._chevron_program: shader.ShaderProgram | None = None
        self._poly_program: shader.ShaderProgram | None = None
        self._wheel_program: shader.ShaderProgram | None = None
        self._fonts: dict[tuple[Any, float], Any] = {}
        self._text_widths: dict[tuple[Any, float, str], float] = {}

    def text_width(
        self,
        content: str,
        font_name: str | list[str] | None,
        font_size: float,
    ) -> float:
        """Return the rendered width of content in logical pixels."""
        if not content:
            return 0.0
        s = self.render_scale
        scaled_sz = round(font_size * s, 2)
        f_key = (
            tuple(font_name) if isinstance(font_name, list) else font_name
        )
        w_key = (f_key, scaled_sz, content)
        cached = self._text_widths.get(w_key)
        if cached is not None:
            return cached / s
        key = (f_key, scaled_sz)
        font = self._fonts.get(key)
        if font is None:
            if len(self._fonts) >= 64:
                self._fonts.clear()
            font = pyglet.font.load(font_name, scaled_sz)
            self._fonts[key] = font
        glyphs, _ = font.get_glyphs(content)
        width = float(sum(glyph.advance for glyph in glyphs))
        if len(self._text_widths) >= 2048:
            self._text_widths.clear()
        self._text_widths[w_key] = width
        return width / s

    def _get_box_program(self) -> shader.ShaderProgram:
        if self._box_program is None:
            self._box_program = shader.ShaderProgram(
                shader.Shader(_BOX_VERT, 'vertex'),
                shader.Shader(_BOX_FRAG, 'fragment'),
            )
        return self._box_program

    def _get_chevron_program(self) -> shader.ShaderProgram:
        if self._chevron_program is None:
            self._chevron_program = shader.ShaderProgram(
                shader.Shader(_CHEVRON_VERT, 'vertex'),
                shader.Shader(_CHEVRON_FRAG, 'fragment'),
            )
        return self._chevron_program

    def _get_poly_program(self) -> shader.ShaderProgram:
        if self._poly_program is None:
            self._poly_program = shader.ShaderProgram(
                shader.Shader(_POLY_VERT, 'vertex'),
                shader.Shader(_POLY_FRAG, 'fragment'),
            )
        return self._poly_program

    def _get_wheel_program(self) -> shader.ShaderProgram:
        if self._wheel_program is None:
            self._wheel_program = shader.ShaderProgram(
                shader.Shader(_WHEEL_VERT, 'vertex'),
                shader.Shader(_WHEEL_FRAG, 'fragment'),
            )
        return self._wheel_program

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

    def _drop_parent_groups(self, old_parent: graphics.Group) -> None:
        frontier: list[graphics.Group] = [old_parent]
        while frontier:
            cur = frontier.pop()
            stale_g = [k for k in self.groups if k[1] is cur]
            for k in stale_g:
                dropped = self.groups.pop(k, None)
                if dropped is not None:
                    frontier.append(dropped)
            stale_s = [k for k in self._shader_groups if k[2] is cur]
            for k in stale_s:
                self._shader_groups.pop(k, None)

    def peek_scissor(self, key: Any) -> ScissorGroup | None:
        """Return an existing ScissorGroup without mutating it"""
        return self._scissor_groups.get(key)

    def get_scissor(
        self,
        key: Any,
        scissor_rect: tuple[int, int, int, int],
        order: int = 0,
        parent: graphics.Group | None = None,
    ) -> ScissorGroup:
        """Return a persistent ScissorGroup updated in place."""
        self._used_scissors.add(key)
        group = self._scissor_groups.get(key)
        if group is None or group.parent is not parent or group.order != order:
            if group is not None:
                self._drop_parent_groups(group)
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
            if kind == 'box':
                prog = self._get_box_program()
            elif kind == 'poly':
                prog = self._get_poly_program()
            elif kind == 'wheel':
                prog = self._get_wheel_program()
            else:
                prog = self._get_chevron_program()
            group = _ShaderGroup(prog, order=order, parent=parent)
            self._shader_groups[key] = group
        return group

    def begin_frame(self) -> None:
        """Reset per-frame usage tracking."""
        self.used_keys.clear()
        self._used_scissors.clear()

    def end_frame(self) -> None:
        """Hide unused primitives and prune entries stale past threshold."""
        to_delete: list[Any] = []
        for key, entry in self.entries.items():
            if key in self.used_keys:
                entry['stale'] = 0
                continue
            if entry['visible']:
                entry['visible'] = False
                entry['stale'] = 1
                kind = entry['kind']
                obj = entry['obj']
                if kind == 'text_input':
                    obj['vis_group'].visible = False
                    obj['layout'].visible = False
                    obj['caret'].visible = False
                elif kind in (
                    'rounded_box', 'chevron', 'polyline', 'color_wheel',
                ):
                    obj.position[:] = (0.0,) * len(obj.position)
                else:
                    obj.visible = False
            else:
                stale = entry.get('stale', 0) + 1
                entry['stale'] = stale
                if stale >= _STALE_FRAME_LIMIT:
                    to_delete.append(key)
        for key in to_delete:
            _delete_entry(self.entries.pop(key))

        stale_sc: list[Any] = []
        for s_key in self._scissor_groups:
            if s_key in self._used_scissors:
                self._scissor_stale[s_key] = 0
            else:
                cnt = self._scissor_stale.get(s_key, 0) + 1
                self._scissor_stale[s_key] = cnt
                if cnt >= _STALE_FRAME_LIMIT:
                    stale_sc.append(s_key)
        for s_key in stale_sc:
            old_sc = self._scissor_groups.pop(s_key, None)
            self._scissor_stale.pop(s_key, None)
            if old_sc is not None:
                self._drop_parent_groups(old_sc)

    def prune_hidden(self) -> None:
        """Immediately free all currently hidden cache entries."""
        to_delete = [
            key for key, entry in self.entries.items() if not entry['visible']
        ]
        for key in to_delete:
            _delete_entry(self.entries.pop(key))

    def delete_all(self) -> None:
        """Delete every Pyglet primitive and shader owned by this cache."""
        for entry in self.entries.values():
            _delete_entry(entry)
        self.entries.clear()
        self.used_keys.clear()
        self._used_scissors.clear()
        self._scissor_stale.clear()
        self._scissor_groups.clear()
        self.groups.clear()
        self._shader_groups.clear()
        self._textures.clear()
        self._fonts.clear()
        self._text_widths.clear()
        for attr in (
            '_box_program', '_chevron_program',
            '_poly_program', '_wheel_program',
        ):
            prog = getattr(self, attr)
            if prog is not None:
                prog.delete()
                setattr(self, attr, None)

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
        s = self.render_scale
        if s != 1.0:
            gl_rect = (
                gl_rect[0] * s, gl_rect[1] * s,
                gl_rect[2] * s, gl_rect[3] * s,
            )
            border = border * s
            radii = (
                radii[0] * s, radii[1] * s, radii[2] * s, radii[3] * s,
            )
        color_u8 = to_rgba_u8(color, self.alpha_scale)
        border_u8 = to_rgba_u8(border_color, self.alpha_scale)
        group = self._get_shader_group('box', order, parent)
        entry = self.entries.get(key)
        _, _, w, h = gl_rect

        if entry is not None and entry['group'] is not group:
            _delete_entry(entry)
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
                position=('f', pos),
                local_pos=('f', loc),
                half_size=('f', hs),
                radii=('f', rad),
                fill_color=('Bn', color_u8 * 4),
                border_color=('Bn', border_u8 * 4),
                border_width=('f', (border,) * 4),
            )
            self.entries[key] = {
                'kind': 'rounded_box',
                'obj': vlist,
                'visible': True,
                'rect': gl_rect,
                'color': color_u8,
                'border_color': border_u8,
                'border': border,
                'radii': radii,
                'group': group,
            }
            return vlist

        vlist = entry['obj']

        was_hidden = not entry['visible']
        if was_hidden:
            entry['visible'] = True
        if was_hidden or entry['rect'] != gl_rect:
            pos, loc, hs = _quad_positions(gl_rect)
            vlist.position[:] = pos
            vlist.local_pos[:] = loc
            vlist.half_size[:] = hs
            if entry['rect'][2:] != gl_rect[2:]:
                vlist.radii[:] = _pack_radii(radii, w, h)
            entry['rect'] = gl_rect
        if entry['radii'] != radii:
            vlist.radii[:] = _pack_radii(radii, w, h)
            entry['radii'] = radii
        if entry['color'] != color_u8:
            vlist.fill_color[:] = color_u8 * 4
            entry['color'] = color_u8
        if entry['border_color'] != border_u8:
            vlist.border_color[:] = border_u8 * 4
            entry['border_color'] = border_u8
        if entry['border'] != border:
            vlist.border_width[:] = (border,) * 4
            entry['border'] = border
        return vlist

    def v_gradient_rect(
        self,
        key: Any,
        gl_rect: Rect,
        top_color: Color,
        bottom_color: Color,
        border_color: Color,
        border: float,
        radii: Radii,
        order: int,
        parent: graphics.Group | None = None,
    ) -> Any:
        """Create or dirty-update a vertical gradient SDF rounded box."""
        self.used_keys.add(key)
        s = self.render_scale
        if s != 1.0:
            gl_rect = (
                gl_rect[0] * s, gl_rect[1] * s,
                gl_rect[2] * s, gl_rect[3] * s,
            )
            border = border * s
            radii = (
                radii[0] * s, radii[1] * s, radii[2] * s, radii[3] * s,
            )
        top_u8 = to_rgba_u8(top_color, self.alpha_scale)
        bot_u8 = to_rgba_u8(bottom_color, self.alpha_scale)
        border_u8 = to_rgba_u8(border_color, self.alpha_scale)
        grad_u8 = bot_u8 * 2 + top_u8 * 2
        group = self._get_shader_group('box', order, parent)
        entry = self.entries.get(key)
        _, _, w, h = gl_rect

        if entry is not None and entry['group'] is not group:
            _delete_entry(entry)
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
                position=('f', pos),
                local_pos=('f', loc),
                half_size=('f', hs),
                radii=('f', rad),
                fill_color=('Bn', grad_u8),
                border_color=('Bn', border_u8 * 4),
                border_width=('f', (border,) * 4),
            )
            self.entries[key] = {
                'kind': 'rounded_box',
                'obj': vlist,
                'visible': True,
                'rect': gl_rect,
                'color': grad_u8,
                'border_color': border_u8,
                'border': border,
                'radii': radii,
                'group': group,
            }
            return vlist

        vlist = entry['obj']
        was_hidden = not entry['visible']
        if was_hidden:
            entry['visible'] = True
        if was_hidden or entry['rect'] != gl_rect:
            pos, loc, hs = _quad_positions(gl_rect)
            vlist.position[:] = pos
            vlist.local_pos[:] = loc
            vlist.half_size[:] = hs
            if entry['rect'][2:] != gl_rect[2:]:
                vlist.radii[:] = _pack_radii(radii, w, h)
            entry['rect'] = gl_rect
        if entry['radii'] != radii:
            vlist.radii[:] = _pack_radii(radii, w, h)
            entry['radii'] = radii
        if entry['color'] != grad_u8:
            vlist.fill_color[:] = grad_u8
            entry['color'] = grad_u8
        if entry['border_color'] != border_u8:
            vlist.border_color[:] = border_u8 * 4
            entry['border_color'] = border_u8
        if entry['border'] != border:
            vlist.border_width[:] = (border,) * 4
            entry['border'] = border
        return vlist

    def color_wheel(
        self,
        key: Any,
        gl_rect: Rect,
        value: float,
        border_color: Color,
        border: float,
        order: int,
        parent: graphics.Group | None = None,
    ) -> Any:
        """Create or dirty-update a GPU-shaded anti-aliased HSV wheel."""
        self.used_keys.add(key)
        s = self.render_scale
        if s != 1.0:
            gl_rect = (
                gl_rect[0] * s, gl_rect[1] * s,
                gl_rect[2] * s, gl_rect[3] * s,
            )
            border = border * s
        gx, gy, w, h = gl_rect
        rad = max(1.0, min(w, h) * 0.5)
        disp_v = max(0.0, min(1.0, value))
        alpha = max(0.0, min(1.0, self.alpha_scale))
        border_u8 = to_rgba_u8(border_color, 1.0)
        group = self._get_shader_group('wheel', order, parent)
        entry = self.entries.get(key)

        if entry is not None and entry['group'] is not group:
            _delete_entry(entry)
            entry = None

        if entry is None:
            pos, loc, _ = _quad_positions(gl_rect)
            vlist = group.program.vertex_list_indexed(
                4,
                gl.GL_TRIANGLES,
                (0, 1, 2, 0, 2, 3),
                self.batch,
                group,
                position=('f', pos),
                local_pos=('f', loc),
                radius=('f', (rad,) * 4),
                val=('f', (disp_v,) * 4),
                alpha_val=('f', (alpha,) * 4),
                border_color=('Bn', border_u8 * 4),
                border_width=('f', (border,) * 4),
            )
            self.entries[key] = {
                'kind': 'color_wheel',
                'obj': vlist,
                'visible': True,
                'rect': gl_rect,
                'val': disp_v,
                'alpha': alpha,
                'border_color': border_u8,
                'border': border,
                'group': group,
            }
            return vlist

        vlist = entry['obj']
        was_hidden = not entry['visible']
        if was_hidden:
            entry['visible'] = True
        if was_hidden or entry['rect'] != gl_rect:
            pos, loc, _ = _quad_positions(gl_rect)
            vlist.position[:] = pos
            vlist.local_pos[:] = loc
            vlist.radius[:] = (rad,) * 4
            entry['rect'] = gl_rect
        if entry['val'] != disp_v:
            vlist.val[:] = (disp_v,) * 4
            entry['val'] = disp_v
        if entry['alpha'] != alpha:
            vlist.alpha_val[:] = (alpha,) * 4
            entry['alpha'] = alpha
        if entry['border_color'] != border_u8:
            vlist.border_color[:] = border_u8 * 4
            entry['border_color'] = border_u8
        if entry['border'] != border:
            vlist.border_width[:] = (border,) * 4
            entry['border'] = border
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
        s = self.render_scale
        if s != 1.0:
            cx *= s
            cy *= s
            size *= s
            thickness *= s
        color_u8 = to_rgba_u8(color, self.alpha_scale)
        group = self._get_shader_group('chevron', order, parent)
        geom_key = (cx, cy, size, direction, thickness)
        entry = self.entries.get(key)

        if entry is not None and entry['group'] is not group:
            _delete_entry(entry)
            entry = None

        if entry is None:
            pos, loc, sa, sb, sc = _chevron_geometry(cx, cy, size, direction)
            vlist = group.program.vertex_list_indexed(
                4,
                gl.GL_TRIANGLES,
                (0, 1, 2, 0, 2, 3),
                self.batch,
                group,
                position=('f', pos),
                local_pos=('f', loc),
                color=('Bn', color_u8 * 4),
                seg_a=('f', sa),
                seg_b=('f', sb),
                seg_c=('f', sc),
                thickness=('f', (thickness,) * 4),
            )
            self.entries[key] = {
                'kind': 'chevron',
                'obj': vlist,
                'visible': True,
                'geom': geom_key,
                'color': color_u8,
                'group': group,
            }
            return vlist

        vlist = entry['obj']

        was_hidden = not entry['visible']
        if was_hidden:
            entry['visible'] = True
        if was_hidden or entry['geom'] != geom_key:
            pos, loc, sa, sb, sc = _chevron_geometry(cx, cy, size, direction)
            vlist.position[:] = pos
            vlist.local_pos[:] = loc
            vlist.seg_a[:] = sa
            vlist.seg_b[:] = sb
            vlist.seg_c[:] = sc
            vlist.thickness[:] = (thickness,) * 4
            entry['geom'] = geom_key
        if entry['color'] != color_u8:
            vlist.color[:] = color_u8 * 4
            entry['color'] = color_u8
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
        s = self.render_scale
        if s != 1.0:
            x1 *= s
            y1 *= s
            x2 *= s
            y2 *= s
            thickness *= s
        color_u8 = to_rgba_u8(color, self.alpha_scale)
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
                color=color_u8,
                batch=self.batch,
                group=group,
            )
            self.entries[key] = {
                'kind': 'line',
                'obj': obj,
                'visible': True,
                'geom': geom,
                'color': color_u8,
                'group': group,
            }
            return obj

        obj = entry['obj']
        if not entry['visible']:
            obj.visible = True
            entry['visible'] = True
        if entry['geom'] != geom:
            obj.x = x1
            obj.y = y1
            obj.x2 = x2
            obj.y2 = y2
            if entry['geom'][4] != thickness:
                obj.thickness = thickness
            entry['geom'] = geom
        if entry['color'] != color_u8:
            obj.color = color_u8
            entry['color'] = color_u8
        if entry['group'] is not group:
            obj.group = group
            entry['group'] = group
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
        s = self.render_scale
        if s != 1.0:
            points = [(px * s, py * s) for px, py in points]
            thickness *= s
        color_u8 = to_rgba_u8(color, self.alpha_scale)
        group = self._get_shader_group('poly', order, parent)
        pts_key = (tuple(points), thickness)
        vert_count = (len(points) - 1) * 4
        entry = self.entries.get(key)

        if entry is not None and (
            entry['group'] is not group or entry['count'] != vert_count
        ):
            _delete_entry(entry)
            entry = None

        if entry is None:
            verts, locals_, seg_lens, half_ws, indices = _polyline_quads(
                points, thickness,
            )
            vlist = group.program.vertex_list_indexed(
                vert_count,
                gl.GL_TRIANGLES,
                indices,
                self.batch,
                group,
                position=('f', verts),
                local_pos=('f', locals_),
                seg_len=('f', seg_lens),
                half_width=('f', half_ws),
                color=('Bn', color_u8 * vert_count),
            )
            self.entries[key] = {
                'kind': 'polyline',
                'obj': vlist,
                'visible': True,
                'count': vert_count,
                'pts': pts_key,
                'color': color_u8,
                'group': group,
            }
            return vlist

        vlist = entry['obj']
        was_hidden = not entry['visible']
        if was_hidden:
            entry['visible'] = True
        if was_hidden or entry['pts'] != pts_key:
            verts, locals_, seg_lens, half_ws, _ = _polyline_quads(
                points, thickness,
            )
            vlist.position[:] = verts
            vlist.local_pos[:] = locals_
            vlist.seg_len[:] = seg_lens
            vlist.half_width[:] = half_ws
            entry['pts'] = pts_key
        if entry['color'] != color_u8:
            vlist.color[:] = color_u8 * vert_count
            entry['color'] = color_u8
        return vlist

    def supported_image_exts(self) -> frozenset[str]:
        """Return lowercase image file extensions decoded by Pyglet."""
        if self._image_exts is None:
            from pyglet.image import codecs

            self._image_exts = frozenset(
                ext.lower()
                for dec in codecs.get_decoders()
                for ext in dec.get_file_extensions()
            )
        return self._image_exts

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
                self._textures.pop(key, None)
                return None
            cached = self._textures.get(key)
            if cached is not None and cached[0] == mtime:
                self._textures.move_to_end(key)
                return cached[1]
            loaded: Any = None
            if path.suffix.lower() != '.svg':
                try:
                    loaded = pg_image.load(key)
                except Exception:
                    loaded = None
            self._textures[key] = (mtime, loaded)
            self._textures.move_to_end(key)
            while len(self._textures) > 256:
                self._textures.popitem(last=False)
            return loaded
        return source

    def sprite(
        self,
        key: Any,
        source: Any,
        gl_rect: Rect,
        order: int,
        parent: graphics.Group | None = None,
        opacity: float = 1.0,
    ) -> Any:
        """Create or dirty-update a Pyglet 2.x Sprite inside the Batch."""
        img = self.resolve_image(source)
        if img is None:
            return None
        self.used_keys.add(key)
        alpha = max(0.0, min(1.0, float(opacity))) * self.alpha_scale
        op_u8 = max(0, min(255, int(round(alpha * 255.0))))
        s = self.render_scale
        gx, gy, w, h = gl_rect
        if s != 1.0:
            gx *= s
            gy *= s
            w *= s
            h *= s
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
            obj.opacity = op_u8
            self.entries[key] = {
                'kind': 'sprite',
                'obj': obj,
                'visible': True,
                'img': img,
                'geom': geom,
                'opacity': op_u8,
                'group': group,
            }
            return obj

        obj = entry['obj']
        if not entry['visible']:
            obj.visible = True
            entry['visible'] = True
        if entry['img'] is not img:
            obj.image = img
            entry['img'] = img
        if entry['geom'] != geom:
            obj.x = gx
            obj.y = gy
            obj.scale_x = sx
            obj.scale_y = sy
            entry['geom'] = geom
        if entry['opacity'] != op_u8:
            obj.opacity = op_u8
            entry['opacity'] = op_u8
        if entry['group'] is not group:
            obj.group = group
            entry['group'] = group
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
        s = self.render_scale
        x = round(x * s)
        y = round(y * s)
        font_size = round(font_size * s, 2)
        color_u8 = to_rgba_u8(color, self.alpha_scale)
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
                color=color_u8,
                batch=self.batch,
                group=group,
            )
            self.entries[key] = {
                'kind': 'label',
                'obj': obj,
                'visible': True,
                'text': content,
                'pos': (x, y),
                'color': color_u8,
                'font': (font_name, font_size),
                'anchor': (anchor_x, anchor_y),
                'group': group,
            }
            return obj

        obj = entry['obj']
        if not entry['visible']:
            obj.visible = True
            entry['visible'] = True
        if entry['text'] != content:
            obj.text = content
            entry['text'] = content
        pos = (x, y)
        if entry['pos'] != pos:
            if entry['pos'][0] != x:
                obj.x = x
            if entry['pos'][1] != y:
                obj.y = y
            entry['pos'] = pos
        if entry['color'] != color_u8:
            obj.color = color_u8
            entry['color'] = color_u8
        font_key = (font_name, font_size)
        if entry['font'] != font_key:
            obj.font_name = font_name
            obj.font_size = font_size
            entry['font'] = font_key
        anchor = (anchor_x, anchor_y)
        if entry['anchor'] != anchor:
            obj.anchor_x = anchor_x
            obj.anchor_y = anchor_y
            entry['anchor'] = anchor
        if entry['group'] is not group:
            obj.group = group
            entry['group'] = group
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
        s = self.render_scale
        gx, gy, w, h = gl_rect
        gx = round(gx * s)
        gy = round(gy * s)
        int_w = max(1, int(round(w * s)))
        int_h = max(1, int(round(h * s)))
        geom = (gx, gy, int_w, int_h)
        scaled_font_sz = round(theme['font_size'] * s, 2)
        text_col = to_rgba_u8(theme['text'], self.alpha_scale)
        sel_bg = to_rgba_u8(theme['selection_bg'])
        sel_txt = to_rgba_u8(theme['selection_text'])
        caret_col = to_rgba_u8(theme['caret'])
        style_key = (
            theme['font_name'],
            scaled_font_sz,
            text_col,
            sel_bg,
            sel_txt,
            caret_col,
        )
        entry = self.entries.get(key)

        if entry is None:
            vis_group = _VisibilityGroup(order=order, parent=parent)
            doc = pyglet.text.document.UnformattedDocument('')
            doc.set_style(0, 0, {
                'font_name': theme['font_name'],
                'font_size': scaled_font_sz,
                'color': text_col,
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
            txt_layout.content_valign = 'top' if multiline else 'center'
            txt_layout.selection_background_color = sel_bg
            txt_layout.selection_color = sel_txt
            caret = pyglet.text.caret.Caret(
                txt_layout,
                batch=self.batch,
                color=caret_col,
                window=None,
            )
            caret.visible = False
            bundle = {
                'doc': doc,
                'layout': txt_layout,
                'caret': caret,
                'vis_group': vis_group,
                'multiline': multiline,
            }
            self.entries[key] = {
                'kind': 'text_input',
                'obj': bundle,
                'visible': True,
                'geom': geom,
                'style': style_key,
                'parent': parent,
                'order': order,
            }
            return bundle

        bundle = entry['obj']
        txt_layout = bundle['layout']
        if not entry['visible']:
            bundle['vis_group'].visible = True
            txt_layout.visible = True
            entry['visible'] = True
        if entry['geom'] != geom:
            txt_layout.begin_update()
            txt_layout.x = gx
            txt_layout.y = gy
            txt_layout.width = int_w
            txt_layout.height = int_h
            txt_layout.end_update()
            entry['geom'] = geom
        if entry['style'] != style_key:
            bundle['doc'].set_style(0, len(bundle['doc'].text), {
                'font_name': theme['font_name'],
                'font_size': scaled_font_sz,
                'color': text_col,
            })
            txt_layout.selection_background_color = sel_bg
            txt_layout.selection_color = sel_txt
            caret_obj = bundle['caret']
            was_vis = caret_obj.visible
            caret_obj.color = caret_col
            if not was_vis:
                caret_obj.visible = False
            entry['style'] = style_key
        if entry['parent'] is not parent or entry['order'] != order:
            new_group = _VisibilityGroup(order=order, parent=parent)
            old_caret = bundle['caret']
            was_vis = old_caret.visible
            old_pos = old_caret.position
            old_mark = old_caret.mark
            old_caret.delete()
            bundle['vis_group'] = new_group
            txt_layout.group = new_group
            new_caret = pyglet.text.caret.Caret(
                txt_layout,
                batch=self.batch,
                color=caret_col,
                window=None,
            )
            doc_len = len(bundle['doc'].text)
            new_caret.visible = was_vis
            new_caret.position = min(old_pos, doc_len)
            if old_mark is not None:
                new_caret.mark = min(old_mark, doc_len)
            bundle['caret'] = new_caret
            entry['parent'] = parent
            entry['order'] = order
        return bundle
