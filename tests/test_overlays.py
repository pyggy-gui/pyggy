"""Headless unit tests for scrolling frames, text_area, and overlays."""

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

from pyggy import common, prop  # noqa: E402
from tests.test_core import click_at, make_headless_ui  # noqa: E402


class TestOverlaysAndScroll(unittest.TestCase):
    """Verify frame scrolling, text_area, vec/color, list_view, overlays."""

    def test_frame_scroll_clipping_blocks_offscreen_clicks(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)
        clicked: list[int] = []

        def draw_ui(layout: Any) -> None:
            f = layout.frame(
                x=10, y=10, width=200, height=90, scrollable=True,
            )
            for idx in range(10):
                if f.button(f'Btn {idx}'):
                    clicked.append(idx)

        ctx.build(draw_ui)
        self.assertGreater(len(fake.scissors), 0)

        # Button 8 is scrolled way below y=100; clicking at y=150 must not fire
        click_at(ctx, draw_ui, 50.0, 150.0)
        self.assertEqual(clicked, [])

        # Scroll down inside frame (x=50, y_tl=50 -> gl_y=250)
        ctx.on_mouse_scroll(50.0, 250.0, 0.0, -3.0)
        ctx.build(draw_ui)
        scroll_vals = list(ctx.scroll_states.values())
        self.assertTrue(any(s[1] > 0.0 for s in scroll_vals))

    def test_text_area_multiline_and_json_invalidate(self) -> None:
        ctx, fake = make_headless_ui(400.0, 300.0)
        data: dict[str, Any] = {'notes': 'Line 1'}

        def draw_ui(layout: Any) -> None:
            f = layout.scroll_area(x=10, y=10, width=300, height=200)
            f.prop(data, 'notes', label='', widget='text_area', height=120)

        ctx.build(draw_ui)
        # Click inside text_area (x=50, y_tl=40 -> gl_y=260)
        click_at(ctx, draw_ui, 50.0, 40.0)
        self.assertIsNotNone(ctx.focused_id)

        # Pressing Enter in multiline text_area keeps focus and inserts \n
        self.assertFalse(ctx.on_key_press(key.RETURN, 0))
        ctx.on_text('\nLine 2')
        self.assertEqual(data['notes'], 'Line 1\nLine 2')
        self.assertIsNotNone(ctx.focused_id)

        # Save to JSON, edit, reload, and call invalidate()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'state.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            data['notes'] = 'Unsaved'
            data.update(json.loads(path.read_text(encoding='utf-8')))
            ctx.invalidate()

        self.assertIsNone(ctx.focused_id)
        ctx.build(draw_ui)
        docs = [
            e['obj']['doc'].text
            for e in fake.entries.values()
            if e['kind'] == 'text_input'
        ]
        self.assertIn('Line 1\nLine 2', docs)

    def test_vec_and_color_props(self) -> None:
        ctx, _ = make_headless_ui(400.0, 400.0)
        data: dict[str, Any] = {
            'pos': [1.0, 2.0, 3.0],
            'uv': (0.2, 0.8),
            'tint': [0.5, 0.25, 0.75, 1.0],
        }
        self.assertEqual(prop.resolve_widget(data['pos']), 'vec')
        self.assertEqual(prop.resolve_widget(data['uv']), 'vec')

        def draw_ui(layout: Any) -> None:
            layout.prop(data, 'pos', label='')
            layout.prop(data, 'uv', label='')
            layout.prop(data, 'tint', label='', widget='color')

        ctx.build(draw_ui)
        # Drag first component of pos (row 0: y_tl=20, x in [8..136])
        gl_y = ctx.win_height - 20.0
        ctx.on_mouse_press(40.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(90.0, gl_y, 50.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(90.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertGreater(data['pos'][0], 1.5)
        self.assertIsInstance(data['pos'], list)

        # Click color swatch (row 2: y_tl=80) to open color popup
        click_at(ctx, draw_ui, 50.0, 80.0)
        self.assertIsNotNone(ctx.open_popup)
        # Escape closes popup
        self.assertTrue(ctx.on_key_press(key.ESCAPE, 0))
        self.assertIsNone(ctx.open_popup)

    def test_color_wheel_and_infinite_hdr_value_bar(self) -> None:
        ctx, fake = make_headless_ui(320.0, 320.0)
        data: dict[str, Any] = {'col': [0.5, 0.5, 0.5]}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'col', label='', widget='color',
                expand=True, height=120.0,
            )

        ctx.build(draw_ui)
        wheel_entry = next(
            e for e in fake.entries.values() if e['kind'] == 'color_wheel'
        )
        vbar_entry = next(
            e for e in fake.entries.values() if e['kind'] == 'v_gradient_rect'
        )
        wx, wgy, wd, wh = wheel_entry['state']['rect']
        wy_tl = ctx.win_height - wgy - wh
        vx, vgy, vw, vh = vbar_entry['state']['rect']
        vy_tl = ctx.win_height - vgy - vh

        # Click right rim of wheel (hue=0 -> red, sat~1) at v=0.5
        click_at(ctx, draw_ui, wx + wd * 0.9, wy_tl + wh * 0.5)
        self.assertGreater(data['col'][0], 0.45)
        self.assertLess(data['col'][1], 0.15)
        self.assertLess(data['col'][2], 0.15)

        # Drag infinite value bar UP 150px -> HDR value > 1.5
        v_cx = vx + vw * 0.5
        v_cy = vy_tl + vh * 0.5
        ctx.on_mouse_press(v_cx, ctx.win_height - v_cy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            v_cx, ctx.win_height - (v_cy - 150.0), 0.0, 150.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.cursor, 'size_ns')
        ctx.on_mouse_release(
            v_cx, ctx.win_height - (v_cy - 150.0), mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertGreater(data['col'][0], 1.5)

        # Drag value down to 0 and back up -> hue/sat preserved (still red)
        ctx.on_mouse_press(v_cx, ctx.win_height - v_cy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            v_cx, ctx.win_height - (v_cy + 300.0), 0.0, -300.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertAlmostEqual(max(data['col']), 0.0, places=3)
        ctx.on_mouse_drag(
            v_cx, ctx.win_height - (v_cy + 200.0), 0.0, 100.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(
            v_cx, ctx.win_height - (v_cy + 200.0), mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertGreater(data['col'][0], 0.8)
        self.assertLess(data['col'][1], 0.25)

        # Double-click value bar resets value cleanly to 1.0
        ctx.on_mouse_press(v_cx, ctx.win_height - v_cy, mouse.LEFT, 0)
        ctx.on_mouse_release(v_cx, ctx.win_height - v_cy, mouse.LEFT, 0)
        ctx.on_mouse_press(v_cx, ctx.win_height - v_cy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(v_cx, ctx.win_height - v_cy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(max(data['col']), 1.0, places=2)

    def test_list_view_selection_and_context_menu(self) -> None:
        ctx, _ = make_headless_ui(400.0, 400.0)
        data: dict[str, Any] = {
            'active': 0,
            'items': ['Alpha', 'Beta', 'Gamma'],
        }
        chosen: list[str] = []

        def draw_ui(layout: Any) -> None:
            layout.list_view(data, 'active', data['items'], height=120)
            act = layout.context_menu(['Rename', 'Delete'])
            if act is not None:
                chosen.append(act)

        ctx.build(draw_ui)
        # Click row 1 ("Beta"): y_tl = 8 (pad) + 2 + 24 + 12 = 46
        ctx.on_mouse_press(50.0, ctx.win_height - 46.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(50.0, ctx.win_height - 46.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['active'], 1)

        # Right-click inside list_view opens context menu
        ctx.on_mouse_press(50.0, ctx.win_height - 46.0, mouse.RIGHT, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        self.assertEqual(ctx.open_menu['kind'], 'context')

        # Click item 1 ("Delete"): menu_y=46, item 0 [48..72], item 1 [72..96]
        ctx.on_mouse_press(60.0, ctx.win_height - 84.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.build(draw_ui)
        self.assertEqual(chosen, ['Delete'])
        self.assertIsNone(ctx.open_menu)

    def test_popup_blocks_background_and_tooltip_renders(self) -> None:
        ctx, fake = make_headless_ui(400.0, 400.0)
        ctx.theme['tooltip_delay'] = 0.0
        state = {'bg': 0, 'pop': 0}

        def draw_ui(layout: Any) -> None:
            if layout.button('Open'):
                layout.open_popup('p1', pos=(20.0, 60.0))
            layout.tooltip('Opens popup')
            if layout.button('Behind'):
                state['bg'] += 1
            if pop := layout.popup('p1', width=180.0):
                if pop.button('Inside'):
                    state['pop'] += 1

        ctx.build(draw_ui)
        # Hover over "Open" (y_tl=20) -> tooltip appears (delay=0.0)
        ctx.on_mouse_motion(40.0, ctx.win_height - 20.0, 0.0, 0.0)
        ctx.build(draw_ui)
        self.assertTrue(ctx.tooltip_ready)
        self.assertIn(('tooltip', 'bg'), fake.entries)

        # Click "Open" -> popup opens at (20, 60)
        click_at(ctx, draw_ui, 40.0, 20.0)
        self.assertTrue(ctx.is_popup_open('p1'))

        # Click "Inside" (y_tl = 60 + 8 + 12 = 80) -> fires Inside, not Behind
        click_at(ctx, draw_ui, 60.0, 80.0)
        self.assertEqual(state['pop'], 1)
        self.assertEqual(state['bg'], 0)

        # Click outside popup (x=350, y_tl=350) -> closes popup
        click_at(ctx, draw_ui, 350.0, 350.0)
        self.assertFalse(ctx.is_popup_open('p1'))

    def test_popup_centered_backdrop_and_shortcuts(self) -> None:
        ctx, fake = make_headless_ui(500.0, 400.0)
        state = {'bg_sc': 0, 'pop_sc': 0}

        def draw_ui(layout: Any) -> None:
            if layout.button('Open'):
                layout.open_popup('dlg')
            if layout.shortcut('ctrl+s'):
                state['bg_sc'] += 1
            if pop := layout.popup(
                'dlg',
                width=300.0,
                centered=True,
                backdrop=True,
            ):
                pop.label('are you sure?')
                if pop.shortcut('enter'):
                    state['pop_sc'] += 1

        ctx.build(draw_ui)
        click_at(ctx, draw_ui, 40.0, 20.0)
        self.assertTrue(ctx.is_popup_open('dlg'))
        self.assertIn(('dlg', 'backdrop'), fake.entries)

        # Popup is centered horizontally: x = (500 - 300) / 2 = 100
        rect = ctx.open_popup['rect']
        self.assertIsNotNone(rect)
        self.assertAlmostEqual(rect[0], 100.0, delta=1.0)
        self.assertAlmostEqual(
            rect[1], (400.0 - rect[3]) * 0.5, delta=1.0,
        )

        # Backdrop defaults dismiss_on_outside=False: outside click stays open
        click_at(ctx, draw_ui, 10.0, 10.0)
        self.assertTrue(ctx.is_popup_open('dlg'))

        # Background shortcuts are blocked while popup is open
        ctx.on_key_press(key.S, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(state['bg_sc'], 0)

        # Shortcuts inside the popup work
        ctx.on_key_press(key.ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(state['pop_sc'], 1)

        # Escape closes the popup
        ctx.on_key_press(key.ESCAPE, 0)
        ctx.build(draw_ui)
        self.assertFalse(ctx.is_popup_open('dlg'))

    def test_grid_view_selection_keys_and_list_mode(self) -> None:
        ctx, fake = make_headless_ui(420.0, 320.0)
        items: list[Any] = [
            {'color': (0.8, 0.3, 0.2), 'label': 'red'},
            {'color': (0.2, 0.7, 0.4), 'label': 'green'},
            {'label': 'preset_a', 'subtitle': '4k'},
            'plain_card',
            {'image': None, 'label': 'pending'},
        ]
        state: dict[str, Any] = {'idx': None, 'mode': 'grid'}
        activated: list[int] = []

        def draw_ui(layout: Any) -> None:
            layout.grid_view(
                state,
                'idx',
                items,
                item_size=(120.0, 80.0),
                spacing=6.0,
                mode=state['mode'],
                show_label='below',
                on_activate=lambda i, _it: activated.append(i),
                height=260.0,
            )

        ctx.build(draw_ui)
        # Click first tile (pad=6, origin ~(8, 8) -> tile 0 center ~(74, 54))
        click_at(ctx, draw_ui, 74.0, 54.0)
        self.assertEqual(state['idx'], 0)
        self.assertIn((next(
            k for k in ctx.rects if isinstance(k, tuple) and 'grid' in k
        ), 'g_col', 0), fake.entries)

        # Arrow navigation: Right -> 1, Down -> 4 (3 cols in 404px width)
        ctx.on_key_press(key.RIGHT, 0)
        ctx.build(draw_ui)
        self.assertEqual(state['idx'], 1)
        ctx.on_key_press(key.DOWN, 0)
        ctx.build(draw_ui)
        self.assertEqual(state['idx'], 4)

        # Enter triggers on_activate
        ctx.on_key_press(key.ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(activated, [4])

        # Ctrl+click on selected tile deselects to None
        state['idx'] = 0
        ctx.build(draw_ui)
        ctx.on_mouse_press(
            74.0, ctx.win_height - 54.0, mouse.LEFT, common.MOD_ACCEL,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(
            74.0, ctx.win_height - 54.0, mouse.LEFT, common.MOD_ACCEL,
        )
        ctx.build(draw_ui)
        self.assertIsNone(state['idx'])

        # Switch to list mode and verify rendering + Home key selection
        state['mode'] = 'list'
        ctx.build(draw_ui)
        click_at(ctx, draw_ui, 60.0, 30.0)
        self.assertEqual(state['idx'], 0)
        ctx.on_key_press(key.END, 0)
        ctx.build(draw_ui)
        self.assertEqual(state['idx'], 4)


if __name__ == '__main__':
    unittest.main()
