"""Headless unit tests for pyggy core (prop, layout, widgets, cache)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import pyglet

pyglet.options['shadow_window'] = False

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyglet.window import key, mouse  # noqa: E402

from pyggy import (  # noqa: E402
    common,
    prop,
    theme as theme_mod,
    ui as ui_mod,
)


class FakeDoc:
    """Lightweight UnformattedDocument stand-in for headless tests."""

    def __init__(self, text: str = '') -> None:
        self.text = text

    def insert_text(self, pos: int, value: str) -> None:
        self.text = self.text[:pos] + value + self.text[pos:]

    def delete_text(self, start: int, end: int) -> None:
        self.text = self.text[:start] + self.text[end:]


class FakeTextLayout:
    """Lightweight IncrementalTextLayout stand-in."""

    def __init__(self) -> None:
        self.visible = True
        self.selection = (0, 0)

    def set_selection(self, start: int, end: int) -> None:
        self.selection = (start, end)


class FakeCaret:
    """Lightweight Caret stand-in tracking position, mark, and text input."""

    def __init__(self, doc: FakeDoc, txt_layout: FakeTextLayout) -> None:
        self._doc = doc
        self._layout = txt_layout
        self.visible = False
        self.position = 0
        self.mark: int | None = None

    def select_all(self) -> None:
        self.mark = 0
        self.position = len(self._doc.text)
        self._layout.set_selection(0, self.position)

    def move_to_point(self, _x: float, _y: float) -> None:
        self.mark = None
        self.position = len(self._doc.text)

    def on_mouse_press(
        self, x: float, y: float, _btn: int, _mods: int,
    ) -> None:
        self.move_to_point(x, y)

    def on_mouse_drag(
        self, _x: float, _y: float, _dx: float, _dy: float,
        _btns: int, _mods: int,
    ) -> None:
        if self.mark is None:
            self.mark = self.position

    def on_text(self, text_value: str) -> None:
        if self.mark is not None:
            start = min(self.mark, self.position)
            end = max(self.mark, self.position)
            self._doc.delete_text(start, end)
            self.position = start
            self.mark = None
        self._doc.insert_text(self.position, text_value)
        self.position += len(text_value)

    def on_text_motion(self, motion: int) -> None:
        if motion == key.MOTION_BACKSPACE and self.position > 0:
            self._doc.delete_text(self.position - 1, self.position)
            self.position -= 1
        elif motion == key.MOTION_LEFT:
            self.mark = None
            self.position = max(0, self.position - 1)
        elif motion == key.MOTION_RIGHT:
            self.mark = None
            self.position = min(len(self._doc.text), self.position + 1)

    def on_text_motion_select(self, _motion: int) -> None:
        if self.mark is None:
            self.mark = self.position


class FakeCache:
    """Headless PrimitiveCache recording geometry and dirty-update counts."""

    def __init__(self) -> None:
        self.entries: dict[Any, dict[str, Any]] = {}
        self.scissors: dict[Any, dict[str, Any]] = {}
        self.used_keys: set[Any] = set()
        self.create_count = 0
        self.update_count = 0

    def text_width(
        self, content: str, _font_name: Any, font_size: float,
    ) -> float:
        # Fixed width per character, enough for headless layout tests
        return len(content) * font_size * 0.62

    def begin_frame(self) -> None:
        self.used_keys.clear()

    def end_frame(self) -> None:
        for k, entry in self.entries.items():
            if k not in self.used_keys and entry['visible']:
                entry['visible'] = False
                if entry['kind'] == 'text_input':
                    entry['obj']['layout'].visible = False
                    entry['obj']['caret'].visible = False

    def delete_all(self) -> None:
        self.entries.clear()
        self.used_keys.clear()

    def _upsert(self, kind: str, key_id: Any, state: dict[str, Any]) -> Any:
        self.used_keys.add(key_id)
        entry = self.entries.get(key_id)
        if entry is None:
            self.create_count += 1
            self.entries[key_id] = {
                'kind': kind,
                'visible': True,
                'state': dict(state),
            }
            return self.entries[key_id]
        if not entry['visible']:
            entry['visible'] = True
            self.update_count += 1
        if entry['state'] != state:
            entry['state'] = dict(state)
            self.update_count += 1
        return entry

    def rect(
        self, key_id: Any, gl_rect: Any, color: Any, order: int,
        parent: Any = None, radii: Any = (0.0, 0.0, 0.0, 0.0),
    ) -> Any:
        return self._upsert('rect', key_id, {
            'rect': gl_rect,
            'color': color,
            'order': order,
            'parent': parent,
            'radii': radii,
        })

    def bordered_rect(
        self, key_id: Any, gl_rect: Any, color: Any, border_color: Any,
        border: float, order: int, parent: Any = None,
        radii: Any = (0.0, 0.0, 0.0, 0.0),
    ) -> Any:
        return self._upsert('bordered_rect', key_id, {
            'rect': gl_rect,
            'color': color,
            'border_color': border_color,
            'border': border,
            'order': order,
            'parent': parent,
            'radii': radii,
        })

    def chevron(
        self, key_id: Any, cx: float, cy: float, size: float,
        direction: str, color: Any, order: int, thickness: float = 0.75,
        parent: Any = None,
    ) -> Any:
        return self._upsert('chevron', key_id, {
            'pos': (cx, cy),
            'size': size,
            'direction': direction,
            'color': color,
            'order': order,
            'thickness': thickness,
            'parent': parent,
        })

    def label(
        self, key_id: Any, content: str, x: float, y: float, color: Any,
        font_name: Any, font_size: float, anchor_x: str, anchor_y: str,
        order: int, parent: Any = None,
    ) -> Any:
        return self._upsert('label', key_id, {
            'text': content,
            'pos': (x, y),
            'color': color,
            'anchor': (anchor_x, anchor_y),
            'order': order,
        })

    def text_input(
        self, key_id: Any, gl_rect: Any, _theme: Any, order: int,
        multiline: bool = False, parent: Any = None,
    ) -> dict[str, Any]:
        self.used_keys.add(key_id)
        entry = self.entries.get(key_id)
        if entry is None:
            self.create_count += 1
            doc = FakeDoc()
            txt_layout = FakeTextLayout()
            caret = FakeCaret(doc, txt_layout)
            bundle = {
                'doc': doc,
                'layout': txt_layout,
                'caret': caret,
                'multiline': multiline,
            }
            self.entries[key_id] = {
                'kind': 'text_input',
                'obj': bundle,
                'visible': True,
                'state': {'rect': gl_rect, 'order': order},
            }
            return bundle
        if not entry['visible']:
            entry['visible'] = True
            entry['obj']['layout'].visible = True
            self.update_count += 1
        state = {'rect': gl_rect, 'order': order}
        if entry['state'] != state:
            entry['state'] = state
            self.update_count += 1
        return entry['obj']

    def get_scissor(
        self,
        key_id: Any,
        scissor_rect: tuple[int, int, int, int],
        order: int = 0,
        parent: Any = None,
    ) -> Any:
        entry = self.scissors.get(key_id)
        if entry is None:
            entry = {
                'rect': scissor_rect,
                'order': order,
                'parent': parent,
            }
            self.scissors[key_id] = entry
        else:
            entry['rect'] = scissor_rect
            entry['order'] = order
            entry['parent'] = parent
        return entry

    def get_group(self, order: int, parent: Any = None) -> Any:
        return ('group', order, parent)

    def rounded_box(
        self,
        key_id: Any,
        gl_rect: Any,
        color: Any,
        border_color: Any,
        border: float,
        radii: Any,
        order: int,
        parent: Any = None,
    ) -> Any:
        return self._upsert('rounded_box', key_id, {
            'rect': gl_rect,
            'color': color,
            'border_color': border_color,
            'border': border,
            'radii': radii,
            'order': order,
            'parent': parent,
        })

    def v_gradient_rect(
        self,
        key_id: Any,
        gl_rect: Any,
        top_color: Any,
        bottom_color: Any,
        border_color: Any,
        border: float,
        radii: Any,
        order: int,
        parent: Any = None,
    ) -> Any:
        return self._upsert('v_gradient_rect', key_id, {
            'rect': gl_rect,
            'top_color': top_color,
            'bottom_color': bottom_color,
            'border_color': border_color,
            'border': border,
            'radii': radii,
            'order': order,
            'parent': parent,
        })

    def color_wheel(
        self,
        key_id: Any,
        gl_rect: Any,
        value: float,
        border_color: Any,
        border: float,
        order: int,
        parent: Any = None,
    ) -> Any:
        return self._upsert('color_wheel', key_id, {
            'rect': gl_rect,
            'value': value,
            'border_color': border_color,
            'border': border,
            'order': order,
            'parent': parent,
        })

    def line(
        self,
        key_id: Any,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        thickness: float,
        color: Any,
        order: int,
        parent: Any = None,
    ) -> Any:
        return self._upsert('line', key_id, {
            'pts': (x1, y1, x2, y2),
            'thickness': thickness,
            'color': color,
            'order': order,
            'parent': parent,
        })

    def polyline(
        self,
        key_id: Any,
        points: list[tuple[float, float]],
        thickness: float,
        color: Any,
        order: int,
        parent: Any = None,
    ) -> Any:
        return self._upsert('polyline', key_id, {
            'pts': tuple(points),
            'thickness': thickness,
            'color': color,
            'order': order,
            'parent': parent,
        })

    def resolve_image(self, source: Any) -> Any | None:
        return source

    def sprite(
        self,
        key_id: Any,
        source: Any,
        gl_rect: Any,
        order: int,
        parent: Any = None,
        opacity: float = 1.0,
    ) -> Any:
        eff_op = max(0.0, min(1.0, float(opacity) * self.alpha_scale))
        return self._upsert('sprite', key_id, {
            'img': source,
            'rect': gl_rect,
            'order': order,
            'parent': parent,
            'opacity': eff_op,
        })


def make_headless_ui(
    width: float = 400.0,
    height: float = 400.0,
    theme: dict[str, Any] | None = None,
) -> tuple[ui_mod.UiContext, FakeCache]:
    """Create a UiContext wired to a headless FakeCache."""
    fake = FakeCache()
    ctx = ui_mod.UiContext(
        width=width, height=height, theme=theme, batch=object(), cache=fake,
    )
    return ctx, fake


def click_at(
    ctx: ui_mod.UiContext,
    draw_fn: Any,
    x_tl: float,
    y_tl: float,
) -> None:
    """Simulate a full Top-Left mouse press + release at (x_tl, y_tl)."""
    gl_y = ctx.win_height - y_tl
    ctx.on_mouse_press(x_tl, gl_y, mouse.LEFT, 0)
    ctx.build(draw_fn)
    ctx.on_mouse_release(x_tl, gl_y, mouse.LEFT, 0)
    ctx.build(draw_fn)


class SampleObject:
    """Simple object for testing agnostic property access."""

    def __init__(self) -> None:
        self.speed = 2.5
        self.enabled = False


class TestPropAndTheme(unittest.TestCase):
    """Verify agnostic prop access, numeric helpers, and external themes."""

    def test_dict_and_object_access(self) -> None:
        data = {'title': 'Alpha', 'count': 3}
        obj = SampleObject()

        self.assertEqual(prop.get_prop(data, 'title'), 'Alpha')
        prop.set_prop(data, 'count', 7)
        self.assertEqual(data['count'], 7)

        self.assertEqual(prop.get_prop(obj, 'speed'), 2.5)
        prop.set_prop(obj, 'enabled', True)
        self.assertTrue(obj.enabled)

    def test_resolve_and_parse(self) -> None:
        self.assertEqual(prop.resolve_widget(True), 'toggle')
        self.assertEqual(prop.resolve_widget(True, 'checkbox'), 'checkbox')
        self.assertEqual(prop.resolve_widget(5), 'int')
        self.assertEqual(prop.resolve_widget(1.2), 'float')
        self.assertEqual(prop.resolve_widget('abc'), 'str')

        self.assertEqual(prop.default_label('auto_save'), 'auto save')
        self.assertEqual(prop.default_label('MyKey'), 'MyKey')
        self.assertEqual(prop.parse_number('42.7', True, 0, 100), 43)
        self.assertEqual(prop.parse_number('15.5', False, 0.0, 10.0), 10.0)
        self.assertIsNone(prop.parse_number('not-a-num', False))

    def test_external_theme_live_binding_and_json_io(self) -> None:
        custom: dict[str, Any] = {'corner_radius': 3.0}
        ctx, _ = make_headless_ui(theme=custom)
        # External dict is bound in place, not copied
        self.assertIs(ctx.theme, custom)
        custom['accent'] = (0.94, 0.94, 0.94, 1.0)
        self.assertEqual(ctx.theme['accent'], (0.94, 0.94, 0.94, 1.0))

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'theme.json'
            theme_mod.save_theme(path, custom)
            loaded = theme_mod.load_theme(path)
            self.assertEqual(loaded['accent'], (0.94, 0.94, 0.94, 1.0))
            self.assertEqual(loaded['corner_radius'], 3.0)

        # RGB 3-tuple and RGBA 4-tuple normalize to [0.0, 1.0] floats & u8
        self.assertEqual(
            theme_mod.normalize_color([0.5, 0.25, 1.0]),
            (0.5, 0.25, 1.0, 1.0),
        )
        self.assertEqual(
            common.to_rgba_u8((1.0, 0.5, 0.0, 0.5), alpha_scale=0.5),
            (255, 128, 0, 64),
        )

    def test_to_gl_rect(self) -> None:
        self.assertEqual(
            common.to_gl_rect((10.0, 20.0, 100.0, 30.0), 500.0),
            (10.0, 450.0, 100.0, 30.0),
        )


class TestLayoutAndWidgets(unittest.TestCase):
    """Verify Top-Left geometry, aligned corners, cache, and widgets."""

    def test_row_and_split_geometry(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)

        def draw_ui(layout: Any) -> None:
            with layout.row():
                layout.button('A')
                layout.button('B')
            with layout.split(0.25):
                layout.label('Left')
                layout.label('Right')

        ctx.build(draw_ui)
        btn_entries = [
            e['state']['rect']
            for k, e in fake.entries.items()
            if isinstance(k, tuple) and k[-1] == 'bg'
        ]
        self.assertEqual(len(btn_entries), 2)
        self.assertAlmostEqual(btn_entries[0][2], 189.0)
        self.assertAlmostEqual(btn_entries[1][2], 189.0)
        self.assertAlmostEqual(
            btn_entries[1][0], btn_entries[0][0] + 189.0 + 6.0,
        )

    def test_aligned_row_and_column_corners(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)
        r = ctx.theme['corner_radius']

        def draw_ui(layout: Any) -> None:
            with layout.row(align=True):
                layout.button('L')
                layout.button('M')
                layout.button('R')
            with layout.column(align=True):
                layout.button('Top')
                layout.button('Mid')
                layout.button('Bot')

        ctx.build(draw_ui)
        bgs = [
            (k, e['state']['radii'], e['state']['rect'])
            for k, e in fake.entries.items()
            if isinstance(k, tuple) and k[-1] == 'bg'
        ]
        self.assertEqual(len(bgs), 6)
        # Aligned row: left=(r,0,0,r), mid=(0,0,0,0), right=(0,r,r,0)
        self.assertEqual(bgs[0][1], (r, 0.0, 0.0, r))
        self.assertEqual(bgs[1][1], (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(bgs[2][1], (0.0, r, r, 0.0))
        # Adjacent aligned buttons share a 1px border (overlap by 1px)
        self.assertAlmostEqual(
            bgs[1][2][0], bgs[0][2][0] + bgs[0][2][2] - 1.0,
        )
        # Aligned column: top=(r,r,0,0), mid=(0,0,0,0), bot=(0,0,r,r)
        self.assertEqual(bgs[3][1], (r, r, 0.0, 0.0))
        self.assertEqual(bgs[4][1], (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(bgs[5][1], (0.0, 0.0, r, r))

    def test_flat_blender_style_and_interleaved_columns(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)
        clicks = {'a': 0, 'b': 0}

        def draw_ui(layout: Any) -> None:
            cols = layout.row()
            left, right = cols.column(), cols.column()
            if left.button('A'):
                clicks['a'] += 1
            if right.button('B'):
                clicks['b'] += 1
            if p := left.panel('Closed', default_open=False):
                p.button('Never')
            # Zero-indent panel call when collapsed is also a safe no-op
            p2 = right.panel('Closed2', default_open=False)
            self.assertFalse(bool(p2))
            self.assertFalse(p2.button('AlsoNever'))

        ctx.build(draw_ui)
        btn_bgs = [
            e['state']['rect']
            for k, e in fake.entries.items()
            if isinstance(k, tuple) and k[-1] == 'bg'
        ]
        # Only A and B buttons exist; both closed panels skipped their children
        self.assertEqual(len(btn_bgs), 2)
        self.assertAlmostEqual(btn_bgs[0][2], 189.0)
        self.assertAlmostEqual(btn_bgs[1][2], 189.0)

        click_at(ctx, draw_ui, 40.0, 20.0)
        click_at(ctx, draw_ui, 260.0, 20.0)
        self.assertEqual(clicks, {'a': 1, 'b': 1})

    def test_dirty_cache_and_panel_collapse(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)
        data = {'name': 'Cube', 'active': True}

        def draw_ui(layout: Any) -> None:
            with layout.panel('Main'):
                layout.prop(data, 'name')
                layout.prop(data, 'active')

        ctx.build(draw_ui)
        created_initial = fake.create_count
        updates_initial = fake.update_count
        self.assertGreater(created_initial, 0)

        ctx.build(draw_ui)
        self.assertEqual(fake.create_count, created_initial)
        self.assertEqual(fake.update_count, updates_initial)

        click_at(ctx, draw_ui, 40.0, 20.0)
        ctx.build(draw_ui)
        hidden = [e for e in fake.entries.values() if not e['visible']]
        self.assertGreater(len(hidden), 0)

        click_at(ctx, draw_ui, 40.0, 20.0)
        ctx.build(draw_ui)
        self.assertEqual(fake.create_count, created_initial)

    def test_bool_and_button_and_enum_interactions(self) -> None:
        ctx, _ = make_headless_ui(400.0, 400.0)
        data = {'flag': False, 'check': True, 'mode': 'LINEAR', 'q': 'LOW'}
        clicked = {'count': 0}

        def draw_ui(layout: Any) -> None:
            if layout.button('Go'):
                clicked['count'] += 1
            layout.prop(data, 'flag', label='Flag')
            layout.prop(data, 'check', label='Check', widget='checkbox')
            layout.prop(
                data,
                'mode',
                label='',
                widget='enum',
                items=['LINEAR', 'BEZIER', 'STEP'],
                expand=True,
            )
            layout.prop(
                data,
                'q',
                label='',
                widget='enum',
                items=['LOW', 'HIGH'],
            )

        ctx.build(draw_ui)
        click_at(ctx, draw_ui, 50.0, 20.0)
        self.assertEqual(clicked['count'], 1)

        click_at(ctx, draw_ui, 50.0, 50.0)
        self.assertTrue(data['flag'])

        click_at(ctx, draw_ui, 20.0, 80.0)
        self.assertFalse(data['check'])

        click_at(ctx, draw_ui, 350.0, 110.0)
        self.assertEqual(data['mode'], 'STEP')

        click_at(ctx, draw_ui, 50.0, 140.0)
        self.assertIsNotNone(ctx.open_menu)
        ctx.on_mouse_press(50.0, ctx.win_height - 190.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['q'], 'HIGH')
        self.assertIsNone(ctx.open_menu)

        self.assertEqual(json.loads(json.dumps(data)), data)

    def test_number_drag_click_edit_and_invalidate(self) -> None:
        ctx, _ = make_headless_ui(400.0, 300.0)
        data: dict[str, Any] = {'speed': 2.0, 'title': 'Hello'}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data,
                'speed',
                label='Speed',
                widget='slider',
                min_val=0.0,
                max_val=10.0,
            )
            layout.prop(data, 'title', label='')

        ctx.build(draw_ui)
        gl_y = ctx.win_height - 20.0
        ctx.on_mouse_press(100.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(200.0, gl_y, 100.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(200.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['speed'], 5.0, places=1)

        click_at(ctx, draw_ui, 200.0, 20.0)
        self.assertIsNotNone(ctx.focused_id)
        ctx.on_text('7.5')
        ctx.on_key_press(key.RETURN, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['speed'], 7.5)
        self.assertIsNone(ctx.focused_id)

        click_at(ctx, draw_ui, 50.0, 50.0)
        self.assertIsNotNone(ctx.focused_id)
        ctx.on_text('!')
        self.assertEqual(data['title'], 'Hello!')

        data['title'] = 'Reloaded'
        ctx.invalidate()
        self.assertIsNone(ctx.focused_id)
        ctx.build(draw_ui)
        txt_entries = [
            e['obj']['doc'].text
            for e in ctx.cache.entries.values()  # type: ignore[attr-defined]
            if e['kind'] == 'text_input'
        ]
        self.assertIn('Reloaded', txt_entries)

    def test_collapsible_split_row_drag_and_restore(self) -> None:
        ctx, _ = make_headless_ui(600.0, 300.0)
        panes = [True, True, True]

        def draw_ui(layout: Any) -> None:
            ws = layout.row(
                weights=[0.20, 0.60, 0.20],
                resizable=True,
                collapsible=[True, False, True],
                panes_open=panes,
            )
            c0 = ws.column()
            if panes[0]:
                c0.button('Left')
            c1 = ws.column()
            c1.button('Center')
            c2 = ws.column()
            if panes[2]:
                c2.button('Right')

        ctx.build(draw_ui)
        self.assertEqual(panes, [True, True, True])

        # Find divider 0 x position (between pane 0 and pane 1)
        row_id = next(iter(ctx.split_states))
        rx, ry, rw, _ = ctx.rects[row_id]
        span = rw - 12.0
        div0_x = rx + span * 0.20 + 3.0
        gl_y = ctx.win_height - (ry + 12.0)

        # Drag divider 0 all the way left -> left pane auto-collapses
        ctx.on_mouse_press(div0_x, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(rx + 2.0, gl_y, -(div0_x - rx), 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(rx + 2.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(panes, [False, True, True])
        self.assertEqual(ctx.split_states[row_id][0], 0.0)

        # Pure click on the collapsed left edge handle restores pane 0
        click_at(ctx, draw_ui, rx + 3.0, ry + 12.0)
        self.assertEqual(panes, [True, True, True])
        self.assertGreater(ctx.split_states[row_id][0], 0.15)

        # Drag divider 1 all the way right -> right pane auto-collapses
        w_sum = ctx.split_states[row_id][0] + ctx.split_states[row_id][1]
        div1_x = rx + span * w_sum + 9.0
        ctx.on_mouse_press(div1_x, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(rx + rw - 2.0, gl_y, 200.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(rx + rw - 2.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(panes, [True, True, False])
        self.assertEqual(ctx.split_states[row_id][2], 0.0)

        # Programmatic toggle via panes_open restores right pane
        panes[2] = True
        ctx.build(draw_ui)
        self.assertGreater(ctx.split_states[row_id][2], 0.15)

    def test_parse_number_theme_rgb_and_ctrl_plus(self) -> None:
        from pyggy import common, prop, theme

        for raw in ('inf', '-inf', 'nan', '1e400'):
            self.assertIsNone(prop.parse_number(raw, True))
            self.assertIsNone(
                prop.parse_number(raw, False, min_val=0.0, max_val=1.0),
            )
        th = theme.make_theme({'window_bg': (0.2, 0.3, 0.4)})
        self.assertEqual(th['window_bg'], (0.2, 0.3, 0.4, 1.0))
        self.assertEqual(
            common.parse_shortcut('ctrl++'),
            (common.KEY_PLUS, common.MOD_ACCEL),
        )
        self.assertEqual(
            common.parse_shortcut('+'), (common.KEY_PLUS, 0),
        )

    def test_ghost_popup_unmounted_editor_and_motion(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(400.0, 300.0)
        state = {'show_popup': True, 'show_input': True, 'text': 'hello'}
        mod_frames: list[bool] = []

        def draw_ui(layout: Any) -> None:
            if state['show_input']:
                mod_frames.append(layout.prop(state, 'text'))
            if state['show_popup']:
                with layout.popup('ghost_pop', width=180.0):
                    layout.label('hi')

        ctx.open_popup_at('ghost_pop', (20.0, 20.0))
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_popup)

        # Stopping drawing the popup auto-clears open_popup (no ghost lock)
        state['show_popup'] = False
        ctx.build(draw_ui)
        self.assertIsNone(ctx.open_popup)

        # Cursor motion alone does not mark text prop modified
        inp_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'text' in k
        )
        ix, iy, iw, ih = ctx.rects[inp_id]
        click_at(ctx, draw_ui, ix + iw * 0.75, iy + ih * 0.5)
        self.assertIsNotNone(ctx.focused_editor)
        mod_frames.clear()
        ctx.on_text_motion(common.MOTION_LEFT)
        ctx.build(draw_ui)
        self.assertEqual(mod_frames, [False])

        # Unmounting the focused input clears focus & stops caret timer
        state['show_input'] = False
        ctx.build(draw_ui)
        self.assertIsNone(ctx.focused_editor)
        self.assertIsNone(ctx.focused_id)

    def test_canvas_safe_grid_and_disabled_suppressed(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)
        calls = {'hover': False}

        def draw_ui(layout: Any) -> None:
            with layout.box():
                cv = layout.canvas(height=120.0)
                cv.draw_grid(step=0.0, major_every=1)
                cv.draw_rect(
                    'r1', 0.0, 0.0, 10.0, 10.0, (1.0, 0.0, 0.0, 1.0),
                )
            cv_dis = layout.canvas(height=60.0, enabled=False)
            calls['hover'] = cv_dis.hovered
            with layout.panel('Hidden', default_open=False):
                layout.canvas(height=60.0)

        ctx.build(draw_ui)
        created = fake.create_count
        ctx.build(draw_ui)
        self.assertEqual(fake.create_count, created)
        self.assertFalse(calls['hover'])

    def test_top_level_exports_icons_module_and_qt_run(self) -> None:
        import pyggy
        from pyggy import icons, ui as ui_mod

        self.assertIs(pyggy.glyph_names, icons.glyph_names)
        self.assertIs(pyggy.clipboard_get, ui_mod.clipboard_get)
        self.assertIs(pyggy.clipboard_set, ui_mod.clipboard_set)
        self.assertFalse(hasattr(pyggy, 'ScissorGroup'))

        import os
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from pyggy import qt as pyggy_qt

        app = (
            pyggy_qt.QtWidgets.QApplication.instance()
            or pyggy_qt.QtWidgets.QApplication([])
        )
        w = pyggy_qt.run(
            lambda layout: layout.label('hello'),
            title='qt run test',
            width=260,
            height=180,
            resizable=False,
            icon='star',
        )
        self.assertIsInstance(w, pyggy_qt.PyggyWidget)
        self.assertEqual(w.windowTitle(), 'qt run test')
        self.assertEqual(w.width(), 260)
        self.assertEqual(w.height(), 180)
        w.close()
        self.assertIsNotNone(app)

        # QT_BINDING env var overrides auto-detection cleanly
        from unittest import mock

        with mock.patch.dict(os.environ, {'QT_BINDING': 'NonExistentQt'}):
            with self.assertRaises(ImportError):
                pyggy_qt._load_qt_binding()
        with mock.patch.dict(os.environ, {'QT_BINDING': 'PySide6'}):
            qc, qg, qw = pyggy_qt._load_qt_binding()
            self.assertIs(qc, pyggy_qt.QtCore)
            self.assertIs(qg, pyggy_qt.QtGui)
            self.assertIs(qw, pyggy_qt.QtWidgets)

    def test_id_scope_preserves_panel_and_scroll_state(self) -> None:
        ctx, _ = make_headless_ui(420.0, 360.0)
        shots = [
            {'id': 'sh010', 'name': 'sh010'},
            {'id': 'sh020', 'name': 'sh020'},
        ]
        state: dict[str, Any] = {'warn': False, 'idx': 0}
        items = [f'item_{i}' for i in range(40)]
        clicks: list[str] = []

        def draw_ui(layout: Any) -> None:
            for s in shots:
                with layout.id_scope(s['id']):
                    if p := layout.panel(s['name']):
                        p.label('body')
            if state['warn']:
                layout.label('Warning banner!')
            with layout.id_scope('main_list'):
                layout.list_view(state, 'idx', items, height=120.0)
            sc = layout.id_scope('disabled_grp')
            sc.enabled = False
            if sc.button('Blocked'):
                clicks.append('blocked')
            if layout.button('Allowed'):
                clicks.append('allowed')

        ctx.build(draw_ui)
        # Collapse sh020 panel by clicking its header
        p20_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'panel' in k and 'sh020' in k
        )
        px, py, pw, ph = ctx.rects[p20_id]
        click_at(ctx, draw_ui, px + pw * 0.5, py + ph * 0.5)
        self.assertFalse(ctx.panel_states[p20_id])

        # Scroll main_list down
        lv_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'list' in k
        )
        lx, ly, lw, lh = ctx.rects[lv_id]
        ctx.on_mouse_scroll(
            lx + lw * 0.5, ctx.win_height - (ly + lh * 0.5), 0.0, -3.0,
        )
        ctx.build(draw_ui)
        saved_scroll = ctx.scroll_states[lv_id][1]
        self.assertGreater(saved_scroll, 0.0)

        # Remove sh010 and toggle warning banner -> sh020 stays collapsed and
        # main_list keeps its exact scroll offset
        shots.pop(0)
        state['warn'] = True
        ctx.build(draw_ui)
        self.assertFalse(ctx.panel_states[p20_id])
        self.assertAlmostEqual(ctx.scroll_states[lv_id][1], saved_scroll)

        # Disabled id_scope blocks its own button but does not disable sibling
        b_blk = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'Blocked' in k
        )
        b_ok = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'Allowed' in k
        )
        bx, by, bw, bh = ctx.rects[b_blk]
        click_at(ctx, draw_ui, bx + bw * 0.5, by + bh * 0.5)
        ax, ay, aw, ah = ctx.rects[b_ok]
        click_at(ctx, draw_ui, ax + aw * 0.5, ay + ah * 0.5)
        self.assertEqual(clicks, ['allowed'])

    def test_nuke_style_nudge_number_text(self) -> None:
        from pyggy import prop

        # Always targets digit after caret (skips '.', appends decimal at end)
        expected = [
            (0, '22.345', 0),
            (1, '13.345', 1),
            (2, '12.445', 3),
            (3, '12.445', 3),
            (4, '12.355', 4),
            (5, '12.346', 5),
            (6, '12.3451', 6),
        ]
        for pos, want_txt, want_pos in expected:
            res = prop.nudge_number_text('12.345', pos, 1, False)
            self.assertIsNotNone(res)
            self.assertEqual(res[0], want_txt)
            self.assertEqual(res[1], want_pos)

        # Float without dot at end appends '.1' with caret before '1'
        self.assertEqual(
            prop.nudge_number_text('5', 1, 1, False), ('5.1', 2, 5.1),
        )

        # Carry and borrow keep caret anchored to the same decimal column
        txt, pos, _ = prop.nudge_number_text('9.9', 0, 1, False)
        self.assertEqual((txt, pos), ('10.9', 1))
        txt, pos, _ = prop.nudge_number_text(txt, pos, -1, False)
        self.assertEqual((txt, pos), ('9.9', 0))

        # Crossing zero preserves decimal column and avoids '-0.00'
        txt, pos, _ = prop.nudge_number_text('0.01', 3, -1, False)
        self.assertEqual((txt, pos), ('0.00', 3))
        txt, pos, _ = prop.nudge_number_text(txt, pos, -1, False)
        self.assertEqual((txt, pos), ('-0.01', 4))
        txt, pos, _ = prop.nudge_number_text(txt, pos, 1, False)
        self.assertEqual((txt, pos), ('0.00', 3))

        # Int nudging and min/max clamping
        self.assertEqual(
            prop.nudge_number_text('64', 0, 1, True), ('74', 0, 74),
        )
        self.assertEqual(
            prop.nudge_number_text('64', 2, 1, True), ('65', 2, 65),
        )
        self.assertEqual(
            prop.nudge_number_text('64', 1, 1, True, max_val=64),
            ('64', 1, 64),
        )

        # Right past the end of a float appends '.0' or '0' (up to max)
        self.assertEqual(
            prop.extend_number_decimal('5', 1, False), ('5.0', 3),
        )
        self.assertEqual(
            prop.extend_number_decimal('1.25', 4, False), ('1.250', 5),
        )
        self.assertIsNone(prop.extend_number_decimal('5', 1, True))
        self.assertIsNone(prop.extend_number_decimal('1.25', 2, False))
        self.assertIsNone(
            prop.extend_number_decimal(
                '1.12345678', 10, False, max_decimals=8,
            ),
        )

    def test_prop_clipboard_format_and_parse(self) -> None:
        from pyggy import prop

        # Numbers & clamping
        self.assertEqual(prop.format_prop_clipboard(42, 'int'), '42')
        self.assertEqual(
            prop.parse_prop_clipboard('99', 10, 'int', min_val=0, max_val=50),
            (True, 50),
        )
        self.assertEqual(
            prop.parse_prop_clipboard('not_a_num', 1.0, 'float'),
            (False, None),
        )
        # Bool
        self.assertEqual(prop.format_prop_clipboard(True, 'checkbox'), 'true')
        self.assertEqual(
            prop.parse_prop_clipboard('false', True, 'toggle'), (True, False),
        )
        # Enum (by value or display label)
        items = [('lin', 'Linear'), ('bez', 'Bezier')]
        self.assertEqual(
            prop.parse_prop_clipboard('Bezier', 'lin', 'enum', items=items),
            (True, 'bez'),
        )
        self.assertEqual(
            prop.parse_prop_clipboard('nope', 'lin', 'enum', items=items),
            (False, None),
        )
        # Vec preserves tuple vs list and int vs float
        self.assertEqual(
            prop.format_prop_clipboard((1, 2.5, 3), 'vec'), '[1, 2.5, 3]',
        )
        self.assertEqual(
            prop.parse_prop_clipboard('4, 5.5, 6', (1, 2.5, 3), 'vec'),
            (True, (4, 5.5, 6)),
        )
        self.assertEqual(
            prop.parse_prop_clipboard('[1, 2]', [1.0, 2.0, 3.0], 'vec'),
            (False, None),
        )
        # Color accepts JSON/HDR/offset and CSS #hex (preserving alpha)
        self.assertEqual(
            prop.format_prop_clipboard((1.5, 0.25, 0.0, 0.8), 'color'),
            '[1.5, 0.25, 0.0, 0.8]',
        )
        ok, col = prop.parse_prop_clipboard(
            '#ff8000', (0.0, 0.0, 0.0, 0.5), 'color',
        )
        self.assertTrue(ok)
        self.assertIsInstance(col, tuple)
        self.assertAlmostEqual(col[0], 1.0, places=3)
        self.assertAlmostEqual(col[1], 128 / 255.0, places=3)
        self.assertAlmostEqual(col[2], 0.0, places=3)
        self.assertAlmostEqual(col[3], 0.5, places=3)
        self.assertEqual(
            prop.parse_prop_clipboard(
                '[-0.2, 0.1, 0.0]', [0.0, 0.0, 0.0], 'color', wheel='offset',
            ),
            (True, [-0.2, 0.1, 0.0]),
        )


if __name__ == '__main__':
    unittest.main()
