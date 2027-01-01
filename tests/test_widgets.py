"""Headless unit tests for menu_bar, tabs, tree_view, and image widgets."""

import json
import os
import unittest
from pathlib import Path
from typing import Any

import pyglet

import pyggy

pyglet.options['shadow_window'] = False

from pyglet.window import mouse  # noqa: E402

from tests.test_core import click_at, make_headless_ui  # noqa: E402


class FakeImage:
    """Minimal image object carrying width/height for headless tests."""

    def __init__(self, width: int = 100, height: int = 50) -> None:
        self.width = width
        self.height = height


class TestNavigationAndWidgets(unittest.TestCase):
    """Verify menu_bar, tabs, tree_view, image, disabled, and stretching."""

    def test_menu_bar_open_hover_switch_and_separators(self) -> None:
        ctx, _ = make_headless_ui(600.0, 400.0)
        actions: list[str] = []

        def draw_ui(layout: Any) -> None:
            mb = layout.menu_bar()
            if act := mb.menu('File', ['New', '---', 'Save']):
                actions.append(f'file:{act}')
            if act := mb.menu('Edit', ['Undo', 'Redo']):
                actions.append(f'edit:{act}')

        ctx.build(draw_ui)
        file_rect = [
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'File' in k
        ][0]
        edit_rect = [
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'Edit' in k
        ][0]

        # Click File to open menu
        ctx.on_mouse_press(
            file_rect[0] + 10.0, ctx.win_height - 12.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(
            file_rect[0] + 10.0, ctx.win_height - 12.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        self.assertEqual(ctx.open_menu['kind'], 'menu_bar')
        self.assertIn('File', ctx.open_menu['id'])

        # Hover over Edit switches menu seamlessly without clicking
        ctx.on_mouse_motion(
            edit_rect[0] + 10.0, ctx.win_height - 12.0, 0.0, 0.0,
        )
        ctx.build(draw_ui)
        self.assertIn('Edit', ctx.open_menu['id'])

        # Click second item ("Redo") in Edit menu: y_tl = 26 + 1 + 2 + 24 + 12
        ctx.on_mouse_press(
            edit_rect[0] + 20.0, ctx.win_height - 65.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.build(draw_ui)
        self.assertEqual(actions, ['edit:Redo'])
        self.assertIsNone(ctx.open_menu)

    def test_tabs_switching(self) -> None:
        ctx, _ = make_headless_ui(400.0, 300.0)
        data = {'tab': 'General'}
        active_seen: list[str] = []

        def draw_ui(layout: Any) -> None:
            cur = layout.tabs(data, 'tab', ['General', 'Materials', 'Export'])
            active_seen.append(cur)

        ctx.build(draw_ui)
        self.assertEqual(active_seen[-1], 'General')

        # Compact tabs do not stretch across the whole 400px width
        tab2_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and len(k) == 3 and k[1:] == ('tab', 2)
        )
        t2x, t2y, t2w, t2h = ctx.rects[tab2_id]
        self.assertLess(t2x + t2w, 360.0)
        click_at(ctx, draw_ui, t2x + t2w * 0.5, t2y + t2h * 0.5)
        self.assertEqual(data['tab'], 'Export')
        self.assertEqual(active_seen[-1], 'Export')

    def test_tree_view_collapse_and_selection(self) -> None:
        ctx, _ = make_headless_ui(400.0, 400.0)
        data: dict[str, Any] = {
            'selected': 'root',
            'tree': [
                {
                    'name': 'root',
                    'label': 'Root',
                    'children': [
                        {'name': 'c1', 'label': 'Child 1', 'children': []},
                        {'name': 'c2', 'label': 'Child 2', 'children': []},
                    ],
                },
            ],
        }

        def draw_ui(layout: Any) -> None:
            layout.tree_view(data, 'selected', data['tree'], height=160)

        ctx.build(draw_ui)
        # Click Child 1 (row 1: y_tl = 8 + 2 + 24 + 12 = 46, x = 80)
        ctx.on_mouse_press(80.0, ctx.win_height - 46.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(80.0, ctx.win_height - 46.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['selected'], 'c1')

        # Click Root chevron (row 0: y_tl = 20, x = 18) -> collapses Root
        ctx.on_mouse_press(18.0, ctx.win_height - 20.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(18.0, ctx.win_height - 20.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        tree_id = next(iter(ctx.tree_states))
        self.assertFalse(ctx.tree_states[tree_id]['root'])
        # Ensure app_data stayed 100% JSON serializable (no UI flags injected)
        self.assertEqual(json.loads(json.dumps(data)), data)

    def test_image_widget_and_canvas_draw_image(self) -> None:
        ctx, fake = make_headless_ui(600.0, 400.0)
        img = FakeImage(200, 100)

        def draw_ui(layout: Any) -> None:
            layout.image(img, height=100, fit='contain', opacity=0.5)
            cv = layout.canvas(x=20, y=140, width=300, height=200)
            cv.draw_image(
                'spr', img, 10.0, 20.0, 100.0, 50.0, opacity=0.25,
            )

        ctx.build(draw_ui)
        sprites = [
            e for e in fake.entries.values() if e['kind'] == 'sprite'
        ]
        self.assertEqual(len(sprites), 2)
        self.assertAlmostEqual(sprites[0]['state']['opacity'], 0.5)
        self.assertAlmostEqual(sprites[1]['state']['opacity'], 0.25)
        # Contain fit of 200x100 inside ~580x96 => preserves 2:1 aspect ratio
        w_rect = sprites[0]['state']['rect']
        self.assertAlmostEqual(w_rect[2] / w_rect[3], 2.0, places=2)

    def test_rects_pruned_per_frame_and_bezier_single_polyline(self) -> None:
        ctx, fake = make_headless_ui(600.0, 400.0)
        state = {'show': True}

        def draw_ui(layout: Any) -> None:
            if state['show']:
                layout.button('Transient')
            cv = layout.canvas(x=10, y=50, width=300, height=200)
            cv.draw_bezier(
                'w1', 0.0, 0.0, 100.0, 50.0, (0.78, 0.78, 0.78, 1.0),
            )

        ctx.build(draw_ui)
        self.assertTrue(
            any('Transient' in k for k in ctx.rects if isinstance(k, tuple)),
        )
        # Single batched polyline entry per Bezier curve (not 20 lines)
        polys = [e for e in fake.entries.values() if e['kind'] == 'polyline']
        self.assertEqual(len(polys), 1)

        # Hiding widget immediately removes its stale entry from ctx.rects
        state['show'] = False
        ctx.build(draw_ui)
        self.assertFalse(
            any('Transient' in k for k in ctx.rects if isinstance(k, tuple)),
        )

    def test_disabled_container_widgets_and_tooltip(self) -> None:
        ctx, fake = make_headless_ui(600.0, 500.0)
        data: dict[str, Any] = {
            'flag': False,
            'val': 2.0,
            'tab': 'a',
            'item_idx': 0,
            'can_edit': False,
        }
        clicks: list[str] = []
        alphas: dict[str, float] = {}
        orig_upsert = fake._upsert

        def spy_upsert(kind: str, key_id: Any, state: dict[str, Any]) -> Any:
            if isinstance(key_id, tuple) and kind == 'bordered_rect':
                alphas[str(key_id)] = getattr(fake, 'alpha_scale', 1.0)
            return orig_upsert(kind, key_id, state)

        fake._upsert = spy_upsert  # type: ignore[method-assign]

        def draw_ui(layout: Any) -> None:
            col = layout.column()
            col.enabled = data['can_edit']
            if col.button('Blocked'):
                clicks.append('blocked')
            col.tooltip('Enable editing first')
            col.prop(data, 'flag', widget='checkbox')
            col.prop(
                data, 'val', widget='slider', min_val=0.0, max_val=10.0,
            )
            col.tabs(data, 'tab', ['a', 'b'])
            col.list_view(data, 'item_idx', ['One', 'Two'], height=60.0)

            if layout.button('Locked', enabled=False):
                clicks.append('locked')
            if layout.button('Active'):
                clicks.append('active')

        ctx.build(draw_ui)
        blocked_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'Blocked' in k
        )
        locked_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'Locked' in k
        )
        active_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'Active' in k
        )
        flag_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'flag' in k
        )
        tab_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'tabs' in k
        )

        # Disabled alpha applied to blocked/locked and restored for active
        expected_a = float(ctx.theme['disabled_alpha'])
        self.assertAlmostEqual(
            alphas[str((blocked_id, 'bg'))], expected_a, places=2,
        )
        self.assertAlmostEqual(
            alphas[str((locked_id, 'bg'))], expected_a, places=2,
        )
        self.assertAlmostEqual(alphas[str((active_id, 'bg'))], 1.0, places=2)

        # Clicks on disabled button, checkbox, and tabs are ignored
        bx, by, bw, bh = ctx.rects[blocked_id]
        click_at(ctx, draw_ui, bx + bw * 0.5, by + bh * 0.5)
        self.assertEqual(clicks, [])

        # Tooltip still triggers when hovering the disabled button
        ctx.on_mouse_motion(
            bx + bw * 0.5, ctx.win_height - (by + bh * 0.5), 0.0, 0.0,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.tooltip_text, 'Enable editing first')

        fx, fy, fw, fh = ctx.rects[flag_id]
        click_at(ctx, draw_ui, fx + 10.0, fy + fh * 0.5)
        self.assertFalse(data['flag'])

        tx, ty, tw, th = ctx.rects[tab_id]
        click_at(ctx, draw_ui, tx + tw * 0.75, ty + th * 0.5)
        self.assertEqual(data['tab'], 'a')

        lx, ly, lw, lh = ctx.rects[locked_id]
        click_at(ctx, draw_ui, lx + lw * 0.5, ly + lh * 0.5)
        self.assertEqual(clicks, [])

        # Enabled sibling still receives clicks normally
        ax, ay, aw, ah = ctx.rects[active_id]
        click_at(ctx, draw_ui, ax + aw * 0.5, ay + ah * 0.5)
        self.assertEqual(clicks, ['active'])

    def test_disabling_focused_text_input_releases_focus(self) -> None:
        ctx, _ = make_headless_ui(500.0, 300.0)
        data = {'name': 'Alice', 'editable': True}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'name', label='Name', enabled=data['editable'],
            )

        ctx.build(draw_ui)
        str_id = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'name' in k
        )
        sx, sy, sw, sh = ctx.rects[str_id]
        # Focus the text field while enabled
        click_at(ctx, draw_ui, sx + sw * 0.75, sy + sh * 0.5)
        self.assertEqual(ctx.focused_id, str_id)

        # Disabling the field releases focus immediately
        data['editable'] = False
        ctx.build(draw_ui)
        self.assertIsNone(ctx.focused_id)
        ctx.on_text('Z')
        self.assertEqual(data['name'], 'Alice')

    def test_flow_frame_and_canvas_stretch_to_bottom(self) -> None:
        ctx, _ = make_headless_ui(800.0, 500.0)

        def draw_ui(layout: Any) -> None:
            layout.label('Header 1')
            layout.label('Header 2')
            sp = layout.split(factor=0.35)
            side = sp.frame(scrollable=True)
            side.button('Inside')
            sp.canvas()

        ctx.build(draw_ui)
        frame_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'frame' in k
        )
        canvas_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'canvas' in k
        )
        pad = float(ctx.theme['padding'])
        fx, fy, fw, fh = ctx.rects[frame_id]
        cx, cy, cw, ch = ctx.rects[canvas_id]
        # Both start below the two header labels and stretch to window bottom
        self.assertGreater(fy, 50.0)
        self.assertAlmostEqual(fy + fh, 500.0 - pad, places=1)
        self.assertAlmostEqual(cy + ch, 500.0 - pad, places=1)
        self.assertGreater(cw, fw)

    def test_weighted_and_resizable_row_and_column(self) -> None:
        ctx, _ = make_headless_ui(800.0, 600.0)

        def draw_ui(layout: Any) -> None:
            # Blender-style workspace: (Tools | Canvas | Props) / Timeline
            root_col = layout.column(weights=[0.7, 0.3], resizable=True)
            top_row = root_col.row(
                weights=[0.2, 0.55, 0.25], resizable=True,
            )
            f_tools = top_row.frame(scrollable=True)
            f_tools.label('Tools')
            top_row.canvas()
            f_props = top_row.frame(scrollable=True)
            f_props.label('Props')
            f_time = root_col.frame(scrollable=True)
            f_time.label('Timeline')

        # First two frames initialize rects and verify initial weights
        ctx.build(draw_ui)
        ctx.build(draw_ui)

        frames = [
            (k, r) for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'frame' in k
        ]
        self.assertEqual(len(frames), 3)
        canvas_rect = next(
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'canvas' in k
        )
        tools_r = frames[0][1]
        props_r = frames[1][1]
        time_r = frames[2][1]

        # Top panes share the exact 70% top row height, never overlapping
        self.assertAlmostEqual(tools_r[3], canvas_rect[3], places=1)
        self.assertAlmostEqual(props_r[3], canvas_rect[3], places=1)
        self.assertGreater(tools_r[3], time_r[3] * 2.0)
        self.assertLessEqual(tools_r[1] + tools_r[3], time_r[1])

        # Drag first horizontal divider right by +80 px
        gap = float(ctx.theme['spacing'])
        hx = tools_r[0] + tools_r[2] + gap * 0.5
        hy = tools_r[1] + tools_r[3] * 0.5
        gl_y = ctx.win_height - hy
        ctx.on_mouse_press(hx, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(hx + 80.0, gl_y, 80.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(hx + 80.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)

        new_tools_r = ctx.rects[frames[0][0]]
        new_props_r = ctx.rects[frames[1][0]]
        self.assertGreater(new_tools_r[2], tools_r[2] + 60.0)
        # Third pane width stays unchanged when dragging divider 0
        self.assertAlmostEqual(new_props_r[2], props_r[2], places=1)

        # Drag vertical divider down by +50 px (grows top, shrinks timeline)
        vx = time_r[0] + time_r[2] * 0.5
        vy = time_r[1] - gap * 0.5
        ctx.on_mouse_press(vx, ctx.win_height - vy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            vx, ctx.win_height - (vy + 50.0), 0.0, -50.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(vx, ctx.win_height - (vy + 50.0), mouse.LEFT, 0)
        ctx.build(draw_ui)

        new_time_r = ctx.rects[frames[2][0]]
        self.assertLess(new_time_r[3], time_r[3] - 40.0)

    def test_qt_qpainter_cache_and_caret_without_opengl(self) -> None:
        try:
            from PySide6 import QtGui, QtWidgets
        except ImportError:
            self.skipTest('PySide6 not installed')

        if not os.environ.get('DISPLAY') and not os.environ.get(
            'WAYLAND_DISPLAY',
        ):
            os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        # QApplication rather than QGuiApplication, so later tests can create
        # widgets in the same process
        qt_app = QtWidgets.QApplication.instance()
        if qt_app is None:
            qt_app = QtWidgets.QApplication([])

        from pyggy import qt as qt_mod
        from pyggy.ui import UiContext

        cache = qt_mod.QtPainterCache()
        ctx = UiContext(
            width=400.0,
            height=300.0,
            cache=cache,
            hooks={
                'schedule_once': lambda _fn, _d: None,
                'schedule_interval': lambda _fn, _i: None,
                'unschedule': lambda _fn: None,
            },
        )
        data: dict[str, Any] = {
            'name': 'Alice',
            'speed': 5.0,
            'flag': True,
            'mode': 'B',
        }

        def draw_ui(layout: Any) -> None:
            p = layout.panel('Qt')
            p.prop(data, 'name', label='Name')
            p.prop(
                data, 'speed', widget='slider', min_val=0.0, max_val=10.0,
            )
            p.prop(data, 'flag', widget='checkbox')
            p.prop(
                data, 'mode', widget='enum', items=['A', 'B'], expand=True,
            )

        ctx.build(draw_ui)
        str_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'name' in k
        )
        sx, sy, sw, sh = ctx.rects[str_id]
        click_at(ctx, draw_ui, sx + sw * 0.8, sy + sh * 0.5)
        self.assertEqual(ctx.focused_id, str_id)
        ctx.on_text('!')
        self.assertEqual(data['name'], 'Alice!')

        # Paint into an offscreen QImage via QPainter (zero OpenGL)
        fmt = qt_mod._enum(QtGui.QImage, 'Format', 'Format_ARGB32')
        img = QtGui.QImage(400, 300, fmt)
        painter = QtGui.QPainter(img)
        try:
            cache.paint(painter, 300.0)
        finally:
            painter.end()
        self.assertIsNotNone(qt_app)

    def test_stretch_pins_dialog_footer_bottom_and_right(self) -> None:
        ctx, _ = make_headless_ui(420.0, 320.0)
        data = {'path': '/tmp/out.exr', 'fps': 24}

        def draw_ui(layout: Any) -> None:
            p = layout.panel('Export')
            p.prop(data, 'path', label='Path')
            p.prop(data, 'fps', label='FPS')
            layout.stretch()
            bar = layout.row(align=True)
            bar.stretch()
            bar.button('Cancel')
            bar.button('OK')

        ctx.build(draw_ui)
        pad = float(ctx.theme['padding'])
        cancel_r = next(
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'Cancel' in k
        )
        ok_r = next(
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'OK' in k
        )
        # Footer buttons pinned cleanly to bottom edge and right edge
        self.assertAlmostEqual(
            ok_r[1] + ok_r[3], 320.0 - pad, places=1,
        )
        self.assertAlmostEqual(
            cancel_r[1] + cancel_r[3], 320.0 - pad, places=1,
        )
        self.assertAlmostEqual(
            ok_r[0] + ok_r[2], 420.0 - pad, places=1,
        )
        self.assertGreater(cancel_r[0], 200.0)

    def test_contextual_cursors_and_dirty_hook(self) -> None:
        changes: list[str] = []
        ctx, _ = make_headless_ui(600.0, 400.0)
        ctx.hooks['cursor'] = changes.append
        data = {'name': 'Alice', 'speed': 5.0}

        def draw_ui(layout: Any) -> None:
            col = layout.column(weights=[0.6, 0.4], resizable=True)
            top = col.row(weights=[0.5, 0.5], resizable=True)
            f1 = top.frame(scrollable=True)
            f1.prop(data, 'name', label='Name')
            f1.prop(data, 'speed', widget='slider', min_val=0.0, max_val=10.0)
            f2 = top.frame(scrollable=True)
            f2.button('Ok')
            bot = col.frame(scrollable=True)
            bot.label('Bottom')

        ctx.build(draw_ui)
        ctx.build(draw_ui)
        self.assertEqual(ctx.cursor, 'default')

        # Hover text input -> "text"
        name_r = next(
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'name' in k
        )
        ctx.on_mouse_motion(
            name_r[0] + name_r[2] * 0.8,
            ctx.win_height - (name_r[1] + name_r[3] * 0.5),
            0.0,
            0.0,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.cursor, 'text')

        # Hover slider -> "size_ew"
        spd_r = next(
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'speed' in k
        )
        ctx.on_mouse_motion(
            spd_r[0] + spd_r[2] * 0.5,
            ctx.win_height - (spd_r[1] + spd_r[3] * 0.5),
            0.0,
            0.0,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.cursor, 'size_ew')

        # Hover vertical splitter divider -> "size_ns"
        frames = [
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'frame' in k
        ]
        bot_r = frames[2]
        gap = float(ctx.theme['spacing'])
        ctx.on_mouse_motion(
            bot_r[0] + bot_r[2] * 0.5,
            ctx.win_height - (bot_r[1] - gap * 0.5),
            0.0,
            0.0,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.cursor, 'size_ns')

        # Repeated frame at same position does not re-fire cursor_hook
        prev_len = len(changes)
        ctx.build(draw_ui)
        self.assertEqual(len(changes), prev_len)
        self.assertEqual(changes, ['text', 'size_ew', 'size_ns'])

    def test_placeholder_shown_only_when_empty(self) -> None:
        ctx, fake = make_headless_ui(400.0, 260.0)
        data = {'query': '', 'notes': ''}

        def draw_ui(layout: Any) -> None:
            layout.prop(data, 'query', label='Search', placeholder='Filter...')
            layout.prop(
                data,
                'notes',
                label='Notes',
                widget='text_area',
                height=80,
                placeholder='Type notes...',
            )

        ctx.build(draw_ui)
        ph_entries = [
            e for k, e in fake.entries.items()
            if isinstance(k, tuple) and len(k) == 2 and k[1] == 'ph'
        ]
        self.assertEqual(len(ph_entries), 2)
        self.assertTrue(all(e['visible'] for e in ph_entries))
        self.assertEqual(
            {e['state']['text'] for e in ph_entries},
            {'Filter...', 'Type notes...'},
        )

        # Filling query hides its placeholder while notes keeps its own
        data['query'] = 'hero'
        ctx.build(draw_ui)
        vis_ph = [
            e['state']['text']
            for k, e in fake.entries.items()
            if isinstance(k, tuple)
            and len(k) == 2
            and k[1] == 'ph'
            and e['visible']
        ]
        self.assertEqual(vis_ph, ['Type notes...'])

    def test_tab_focus_cycling_and_shortcuts(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(420.0, 300.0)
        data: dict[str, Any] = {
            'first': 'A',
            'locked': 'Skip',
            'count': 10,
        }
        events: list[str] = []

        def draw_ui(layout: Any) -> None:
            layout.prop(data, 'first', label='First')
            layout.prop(data, 'locked', label='Locked', enabled=False)
            layout.prop(data, 'count', label='Count')
            if layout.shortcut('ctrl+s'):
                events.append('save')
            if layout.shortcut('delete'):
                events.append('delete')
            col = layout.column(enabled=False)
            if col.shortcut('ctrl+d'):
                events.append('disabled')

        ctx.build(draw_ui)
        first_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'first' in k
        )
        count_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'count' in k
        )

        # Plain Delete fires when not typing
        ctx.on_key_press(common.KEY_DELETE, 0)
        ctx.build(draw_ui)
        self.assertEqual(events, ['delete'])

        # Disabled container suppresses shortcuts
        ctx.on_key_press(ord('d'), common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(events, ['delete'])

        # Tab focuses first enabled field, skips disabled field, hits count
        self.assertTrue(ctx.on_key_press(common.KEY_TAB, 0))
        ctx.build(draw_ui)
        self.assertEqual(ctx.focused_id, first_id)

        # Plain Delete is ignored while typing, but Ctrl+S still fires
        ctx.on_key_press(common.KEY_DELETE, 0)
        ctx.on_key_press(ord('s'), common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(events, ['delete', 'save'])

        # Next Tab jumps over disabled 'locked' directly to numeric 'count'
        self.assertTrue(ctx.on_key_press(common.KEY_TAB, 0))
        ctx.build(draw_ui)
        self.assertEqual(ctx.focused_id, count_id)
        ctx.on_text('42')
        # Shift+Tab (including X11 ISO_Left_Tab 0xFE20) commits and goes back
        self.assertTrue(
            ctx.on_key_press(common.KEY_ISO_LEFT_TAB, common.MOD_SHIFT),
        )
        ctx.build(draw_ui)
        self.assertEqual(data['count'], 42)
        self.assertEqual(ctx.focused_id, first_id)

    def test_enum_tab_focus_arrows_and_dropdown_space(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(420.0, 260.0)
        data = {'radio': 'EXR', 'drop': 'A'}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'radio', widget='enum',
                items=['EXR', 'PNG', 'MP4'], expand=True,
            )
            layout.prop(
                data, 'drop', widget='enum', items=['A', 'B', 'C'],
            )

        ctx.build(draw_ui)
        radio_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'radio' in k
        )
        drop_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'drop' in k
        )

        # Tab focuses radio enum; Right arrow moves EXR -> PNG
        ctx.on_key_press(common.KEY_TAB, 0)
        ctx.build(draw_ui)
        self.assertEqual(ctx.focused_id, radio_id)
        ctx.on_key_press(common.KEY_RIGHT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['radio'], 'PNG')

        # Next Tab focuses dropdown enum; Left wraps A -> C, Space opens menu
        ctx.on_key_press(common.KEY_TAB, 0)
        ctx.build(draw_ui)
        self.assertEqual(ctx.focused_id, drop_id)
        ctx.on_key_press(common.KEY_LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['drop'], 'C')

        ctx.on_key_press(common.KEY_SPACE, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        self.assertEqual(ctx.open_menu['id'], drop_id)

    def test_checkbox_tab_focus_and_space_toggle(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(400.0, 200.0)
        data = {'checked': False}

        def draw_ui(layout: Any) -> None:
            layout.prop(data, 'checked', label='Active', widget='checkbox')

        ctx.build(draw_ui)
        cb_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'checked' in k
        )
        ctx.on_key_press(common.KEY_TAB, 0)
        ctx.build(draw_ui)
        self.assertEqual(ctx.focused_id, cb_id)

        ctx.on_key_press(common.KEY_SPACE, 0)
        ctx.build(draw_ui)
        self.assertTrue(data['checked'])

    def test_table_selection_sorting_and_column_resize(self) -> None:
        cursors: list[str] = []
        ctx, _ = make_headless_ui(460.0, 280.0)
        ctx.hooks['cursor'] = cursors.append

        data: dict[str, Any] = {
            'active': 0,
            'rows': [
                {'shot': 'sh020', 'frames': 120, 'status': 'done'},
                {'shot': 'sh010', 'frames': 40, 'status': 'queued'},
                {'shot': 'sh030', 'frames': None, 'status': 'error'},
            ],
        }
        changed_log: list[bool] = []

        def draw_ui(layout: Any) -> None:
            changed_log.append(
                layout.table(
                    data,
                    'active',
                    columns=[
                        'shot',
                        ('frames', 'len', 'right'),
                        'status',
                    ],
                    rows=data['rows'],
                    weights=[1.0, 1.0, 1.0],
                    height=180.0,
                ),
            )

        ctx.build(draw_ui)
        tbl_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tbl_id]
        hdr_h = float(ctx.theme['panel_header_height'])
        row_h = float(ctx.theme['row_height'])
        pad = 2.0

        # Click second visual row (orig index 1 -> sh010)
        click_at(ctx, draw_ui, tx + 30.0, ty + pad + hdr_h + row_h * 1.5)
        self.assertEqual(data['active'], 1)
        self.assertTrue(any(changed_log))

        # Click 'frames' header (col 1) -> ascending sort (40, 120, None)
        mid_x = tx + pad + (tw - 2.0 * pad) * 0.5
        click_at(ctx, draw_ui, mid_x, ty + pad + hdr_h * 0.5)
        self.assertEqual(ctx.get_table_sort(tbl_id), (1, False))
        # Original rows list must never be mutated
        self.assertEqual(data['rows'][0]['shot'], 'sh020')

        # Click 'frames' header again -> descending sort (None, 120, 40)
        click_at(ctx, draw_ui, mid_x, ty + pad + hdr_h * 0.5)
        self.assertEqual(ctx.get_table_sort(tbl_id), (1, True))

        # First visual row in desc sort is orig index 2 (None sorts last/first)
        click_at(ctx, draw_ui, tx + 30.0, ty + pad + hdr_h + row_h * 0.5)
        self.assertEqual(data['active'], 2)

        # Third click resets sort to unsorted
        click_at(ctx, draw_ui, mid_x, ty + pad + hdr_h * 0.5)
        self.assertEqual(ctx.get_table_sort(tbl_id), (None, False))

        # Drag divider between column 0 and column 1
        item_w = tw - 2.0 * pad
        div_x = tx + pad + item_w / 3.0
        div_y = ty + pad + hdr_h * 0.5
        gl_y = ctx.win_height - div_y
        w_before = list(ctx.split_states[(tbl_id, 't_cols')])
        ctx.on_mouse_press(div_x, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(div_x + 40.0, gl_y, 40.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(div_x + 40.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        w_after = ctx.split_states[(tbl_id, 't_cols')]
        self.assertGreater(w_after[0], w_before[0])
        self.assertLess(w_after[1], w_before[1])
        self.assertIn('size_ew', cursors)
        # Dragging a divider must not trigger column sorting
        self.assertEqual(ctx.get_table_sort(tbl_id), (None, False))

    def test_table_keyboard_navigation_and_inline_cell_editing(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(460.0, 260.0)
        data: dict[str, Any] = {
            'active': 0,
            'rows': [
                {'shot': 'sh010', 'frames': 120, 'approved': False},
                {'shot': 'sh020', 'frames': 80, 'approved': True},
                {'shot': 'sh030', 'frames': 200, 'approved': False},
            ],
        }

        def draw_ui(layout: Any) -> None:
            layout.table(
                data,
                'active',
                columns=['shot', 'frames', 'approved'],
                rows=data['rows'],
                editable=True,
                height=160.0,
            )

        ctx.build(draw_ui)
        tbl_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tbl_id]
        hdr_h = float(ctx.theme['panel_header_height'])
        row_h = float(ctx.theme['row_height'])
        pad = 2.0

        # Click first row -> focuses table; Down/Up/End/Home navigate rows
        row0_y = ty + pad + hdr_h + row_h * 0.5
        click_at(ctx, draw_ui, tx + 30.0, row0_y)
        self.assertEqual(ctx.focused_id, tbl_id)

        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['active'], 1)

        ctx.on_key_press(common.KEY_END, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['active'], 2)

        ctx.on_key_press(common.KEY_HOME, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['active'], 0)

        # Double-click 'frames' cell on row 0 -> edits int inline
        item_w = tw - 2.0 * pad
        col1_x = tx + pad + item_w * 0.5
        click_at(ctx, draw_ui, col1_x, row0_y)
        click_at(ctx, draw_ui, col1_x, row0_y)
        self.assertIsNotNone(ctx.focused_editor)
        ctx.on_text('256')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['rows'][0]['frames'], 256)
        self.assertIsInstance(data['rows'][0]['frames'], int)
        # Focus returns to table after Enter so arrows keep working
        self.assertEqual(ctx.focused_id, tbl_id)

        # Enter opens active column ('shot' -> col 0); Escape cancels edit
        ctx.on_key_press(common.KEY_LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(ctx.get_table_col(tbl_id, 3), 0)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.focused_editor)
        ctx.on_text('canceled_val')
        ctx.on_key_press(common.KEY_ESCAPE, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['rows'][0]['shot'], 'sh010')
        self.assertEqual(ctx.focused_id, tbl_id)

        # Right arrow moves active column to col 1 ('frames'); F2 edits it
        ctx.on_key_press(common.KEY_RIGHT, 0)
        ctx.build(draw_ui)
        self.assertEqual(ctx.get_table_col(tbl_id, 3), 1)
        ctx.on_key_press(common.KEY_F1 + 1, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.focused_editor)
        ctx.on_text('300')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['rows'][0]['frames'], 300)

        # Single-click on bool checkbox ('approved') toggles immediately
        cb_x = tx + pad + (item_w * 2.0 / 3.0) + 12.0
        click_at(ctx, draw_ui, cb_x, row0_y)
        self.assertTrue(data['rows'][0]['approved'])

        # Space toggles active bool cell back to False
        ctx.on_key_press(common.KEY_SPACE, 0)
        ctx.build(draw_ui)
        self.assertFalse(data['rows'][0]['approved'])

        # Ctrl+Click on selected row deselects it (sets active to None)
        gl_row0 = ctx.win_height - row0_y
        ctx.on_mouse_press(tx + 30.0, gl_row0, mouse.LEFT, common.MOD_ACCEL)
        ctx.build(draw_ui)
        ctx.on_mouse_release(tx + 30.0, gl_row0, mouse.LEFT, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertIsNone(data['active'])

        # Pressing Down when None selects first row (0)
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['active'], 0)

        # Clicking empty space below rows also deselects (sets None)
        empty_y = ty + pad + hdr_h + row_h * 4.5
        click_at(ctx, draw_ui, tx + 30.0, empty_y)
        self.assertIsNone(data['active'])

    def test_table_data_driven_enum_column_static_and_per_row(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(480.0, 260.0)
        data: dict[str, Any] = {
            'active': 0,
            'rows': [
                {
                    'shot': 'sh010',
                    'status': 'queued',
                    'version': 'v001',
                    'versions': ['v001', 'v002'],
                },
                {
                    'shot': 'sh020',
                    'status': 'done',
                    'version': 'v003',
                    'versions': ['v001', 'v002', 'v003'],
                },
            ],
        }

        def draw_ui(layout: Any) -> None:
            layout.table(
                data,
                'active',
                columns=[
                    'shot',
                    {'key': 'status', 'items': ['queued', 'done', 'error']},
                    {'key': 'version', 'items': lambda r: r['versions']},
                ],
                rows=data['rows'],
                editable=True,
                height=160.0,
            )

        ctx.build(draw_ui)
        tbl_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tbl_id]
        hdr_h = float(ctx.theme['panel_header_height'])
        row_h = float(ctx.theme['row_height'])
        pad = 2.0
        item_w = tw - 2.0 * pad

        # Click chevron on row 0 'status' (col 1) -> opens static dropdown
        col1_chev_x = tx + pad + (item_w * 2.0 / 3.0) - 8.0
        row0_y = ty + pad + hdr_h + row_h * 0.5
        click_at(ctx, draw_ui, col1_chev_x, row0_y)
        self.assertIsNotNone(ctx.open_menu)
        self.assertEqual(
            [v for v, _, _ in ctx.open_menu['items']],
            ['queued', 'done', 'error'],
        )
        ctx.close_menu()
        ctx.build(draw_ui)

        # Move to row 1 col 2 ('version') via keys, Space opens row 1's list
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_RIGHT, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_SPACE, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        self.assertEqual(
            [v for v, _, _ in ctx.open_menu['items']],
            ['v001', 'v002', 'v003'],
        )

        # Up/Down navigate inside open enum dropdown (do NOT change table row)
        ctx.on_key_press(common.KEY_UP, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['active'], 1)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertIsNone(ctx.open_menu)
        self.assertEqual(data['rows'][1]['version'], 'v002')
        self.assertEqual(data['active'], 1)

    def test_table_slider_and_button_columns(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(520.0, 240.0)
        clicked_rows: list[str] = []
        data: dict[str, Any] = {
            'active': 0,
            'rows': [
                {'shot': 'sh010', 'exposure': 0.0},
                {'shot': 'sh020', 'exposure': 1.0},
            ],
        }

        def draw_ui(layout: Any) -> None:
            layout.table(
                data,
                'active',
                columns=[
                    'shot',
                    {
                        'key': 'exposure',
                        'widget': 'slider',
                        'min_val': -2.0,
                        'max_val': 2.0,
                    },
                    {
                        'key': 'action',
                        'widget': 'button',
                        'text': 'reset',
                        'on_click': lambda r: (
                            r.__setitem__('exposure', 0.0),
                            clicked_rows.append(str(r['shot'])),
                        ),
                    },
                ],
                rows=data['rows'],
                editable=True,
                height=160.0,
            )

        ctx.build(draw_ui)
        tbl_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tbl_id]
        hdr_h = float(ctx.theme['panel_header_height'])
        row_h = float(ctx.theme['row_height'])
        pad = 2.0
        item_w = tw - 2.0 * pad
        col_w = item_w / 3.0

        # Drag slider in row 0 (col 1) toward right edge -> exposure > 1.0
        row0_y = ty + pad + hdr_h + row_h * 0.5
        gl_row0 = ctx.win_height - row0_y
        sl_start = tx + pad + col_w + col_w * 0.5
        sl_end = tx + pad + col_w + col_w * 0.9
        ctx.on_mouse_press(sl_start, gl_row0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(sl_end, gl_row0, sl_end - sl_start, 0.0,
                          mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(sl_end, gl_row0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertGreater(data['rows'][0]['exposure'], 1.0)

        # Click 'reset' button in row 0 (col 2) -> invokes on_click(row)
        btn_x = tx + pad + col_w * 2.5
        click_at(ctx, draw_ui, btn_x, row0_y)
        self.assertEqual(clicked_rows, ['sh010'])
        self.assertEqual(data['rows'][0]['exposure'], 0.0)

        # Move to row 1 button via Down key, Enter invokes on_click(row 1)
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(clicked_rows, ['sh010', 'sh020'])
        self.assertEqual(data['rows'][1]['exposure'], 0.0)

    def test_offset_wheel_round_trip_keeps_mixed_signs(self) -> None:
        from pyggy import widgets

        ctx, _ = make_headless_ui()
        colors = [
            (-0.1, 0.0, 0.05),
            (0.3, 0.3, 0.3),
            (2.0, -1.0, 0.5),
            (0.0, 0.0, 0.0),
        ]
        for color in colors:
            h, s, v = widgets._wheel_state(ctx, 'w', color, 'offset')
            rgb = widgets._wheel_rgb('offset', h, s, v)
            for got, expected in zip(rgb, color):
                self.assertAlmostEqual(got, expected, places=6)

    def test_offset_wheel_value_bar_goes_negative(self) -> None:
        from pyggy import widgets

        ctx, cache = make_headless_ui(300.0, 260.0)
        data: dict[str, Any] = {'add': [0.1, -0.05, 0.0]}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'add', label='add', widget='color', expand=True,
                wheel='offset',
            )

        ctx.build(draw_ui)
        vbar_entry = next(
            e['state'] for k, e in cache.entries.items()
            if isinstance(k, tuple) and k[-1] == 'vbar_bg'
        )
        # Neutral offset around 0.0 shows mid-grey gradient, not pure black
        self.assertGreater(vbar_entry['top_color'][0], 0.45)
        rect = next(r for k, r in ctx.rects.items() if "'add'" in str(k))
        _, _, vbar, _, _ = widgets._color_picker_rects(
            rect, 3, 'add', ctx.theme['row_height'],
            ctx.theme['border_width'],
        )
        x = vbar[0] + vbar[2] * 0.5
        y = vbar[1] + vbar[3] * 0.5
        shift = [c - sum(data['add']) / 3.0 for c in data['add']]
        ctx.on_mouse_press(x, ctx.win_height - y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        # Drag 30 px down: the mean goes 0.3 lower
        ctx.on_mouse_drag(x, ctx.win_height - y - 30.0, 0.0, -30.0,
                          mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(x, ctx.win_height - y - 30.0, mouse.LEFT, 0)
        ctx.build(draw_ui)

        mean = sum(data['add']) / 3.0
        self.assertAlmostEqual(mean, 0.05 / 3.0 - 0.3, places=3)
        self.assertTrue(all(c < 0.0 for c in data['add']))
        # The color shift around the mean is kept
        for c, expected in zip(data['add'], shift):
            self.assertAlmostEqual(c - mean, expected, places=3)

    def test_color_prop_rejects_unknown_wheel(self) -> None:
        ctx, _ = make_headless_ui()
        data = {'tint': [0.5, 0.5, 0.5]}

        def draw_ui(layout: Any) -> None:
            layout.prop(data, 'tint', widget='color', wheel='balance')

        with self.assertRaises(ValueError):
            ctx.build(draw_ui)

    def test_joined_buttons_highlight_only_one(self) -> None:
        ctx, cache = make_headless_ui(200.0, 200.0)
        clicks: list[str] = []

        def draw_ui(layout: Any) -> None:
            col = layout.column(align=True)
            for name in ('top', 'bottom'):
                if col.button(name):
                    clicks.append(name)

        ctx.build(draw_ui)
        top = next(r for k, r in ctx.rects.items() if "'top'" in str(k))
        # Pointer on the border shared by both buttons
        x = top[0] + top[2] * 0.5
        y = top[1] + top[3] - 0.5
        ctx.on_mouse_motion(x, ctx.win_height - y, 0.0, 0.0)
        ctx.build(draw_ui)

        hot = [
            key for key, entry in cache.entries.items()
            if entry['kind'] == 'bordered_rect'
            and entry['state']['color'] == ctx.theme['widget_hot']
        ]
        self.assertEqual(len(hot), 1)
        self.assertIn("'bottom'", str(hot[0]))

        click_at(ctx, draw_ui, x, y)
        self.assertEqual(clicks, ['bottom'])

    def test_closable_tabs_call_on_close(self) -> None:
        from pyggy import widgets

        ctx, _ = make_headless_ui(400.0, 120.0)
        data: dict[str, Any] = {'tab': 'a'}
        tabs = ['a', 'b', 'c']
        closed: list[str] = []

        def draw_ui(layout: Any) -> None:
            layout.tabs(data, 'tab', list(tabs), on_close=closed.append)

        ctx.build(draw_ui)
        rect = next(r for k, r in ctx.rects.items() if "'tabs'" in str(k))
        from pyggy import overlays

        norm = overlays.normalize_items(tabs)
        tab_b = widgets._tab_rects(ctx, rect, norm, False, True)[1]

        # Click on the cross closes the tab without selecting it
        cx, cy, cw, ch = widgets._tab_close_rect(tab_b)
        click_at(ctx, draw_ui, cx + cw * 0.5, cy + ch * 0.5)
        self.assertEqual(closed, ['b'])
        self.assertEqual(data['tab'], 'a')

        # Click on the label selects the tab
        click_at(ctx, draw_ui, tab_b[0] + 8.0, tab_b[1] + tab_b[3] * 0.5)
        self.assertEqual(closed, ['b'])
        self.assertEqual(data['tab'], 'b')

    def test_selected_button_outline(self) -> None:
        ctx, cache = make_headless_ui(300.0, 100.0)

        def draw_ui(layout: Any) -> None:
            col = layout.column(align=True)
            col.button('one')
            col.button('two', selected=True)

        ctx.build(draw_ui)
        boxes = {
            text: entry['state']
            for key, entry in cache.entries.items()
            for text in ('one', 'two')
            if entry['kind'] == 'bordered_rect' and f"'{text}'" in str(key)
        }
        self.assertEqual(boxes['one']['border_color'], ctx.theme['border'])
        self.assertEqual(boxes['two']['border_color'], ctx.theme['text'])
        self.assertGreater(boxes['two']['order'], boxes['one']['order'])

    def test_button_builtin_line_icons(self) -> None:
        ctx, cache = make_headless_ui(300.0, 220.0)
        data = {
            'sel': 0,
            'tree_sel': (0,),
            'mode': 'add',
        }

        def draw_ui(layout: Any) -> None:
            row = layout.row(align=True)
            row.button(icon='plus', width=28)
            row.button(icon='left', width=28)
            layout.list_view(
                data, 'sel', [{'label': 'add', 'icon': 'plus'}], height=36,
            )
            layout.tree_view(
                data, 'tree_sel',
                [{'label': 'next', 'icon': 'right'}], height=36,
            )
            layout.prop(
                data, 'mode', widget='enum',
                items=[('add', 'add', 'plus')],
            )

        ctx.build(draw_ui)
        lines = [
            entry['state'] for entry in cache.entries.values()
            if entry['kind'] == 'polyline'
        ]
        # 2 buttons + list + tree + dropdown = 5 built-in glyphs (2 strokes ea)
        self.assertEqual([len(line['pts']) for line in lines], [2] * 10)

        # Every built-in glyph name renders at least one valid polyline
        from pyggy import icons

        ctx_all, cache_all = make_headless_ui(400.0, 400.0)

        def draw_all(layout: Any) -> None:
            for name in icons.glyph_names:
                layout.button(icon=name, width=28)

        ctx_all.build(draw_all)
        self.assertGreaterEqual(
            len([
                e for e in cache_all.entries.values()
                if e['kind'] == 'polyline'
            ]),
            len(icons.glyph_names),
        )

    def test_button_color_and_text_color(self) -> None:
        ctx, cache = make_headless_ui(480.0, 120.0)

        def draw_ui(layout: Any) -> None:
            row = layout.row()
            row.button('plain')
            row.button('dark', color=(0.0, 0.0, 0.4))
            row.button('bright', color=(0.9, 0.95, 0.0))
            row.button('custom', color=(0.5, 0.1, 0.1), text_color=(1, 1, 0))

        ctx.build(draw_ui)

        def find(kind: str, text: str) -> dict[str, Any]:
            for key, entry in cache.entries.items():
                if entry['kind'] == kind and text in str(key):
                    return entry['state']
            raise AssertionError(f'no {kind} for {text}')

        theme = ctx.theme
        self.assertEqual(find('bordered_rect', 'plain')['color'],
                         theme['widget_bg'])
        self.assertEqual(find('label', 'plain')['color'], theme['text'])
        self.assertEqual(find('bordered_rect', 'dark')['color'],
                         (0.0, 0.0, 0.4))
        self.assertEqual(find('label', 'dark')['color'], (1.0, 1.0, 1.0, 1.0))
        self.assertEqual(find('label', 'bright')['color'],
                         (0.0, 0.0, 0.0, 1.0))
        self.assertEqual(find('label', 'custom')['color'], (1, 1, 0))

    def test_icons_on_buttons_list_tree_tabs_enum_and_menus(self) -> None:
        ctx, cache = make_headless_ui(640.0, 520.0)
        ico_a = FakeImage(32, 32)
        ico_b = FakeImage(16, 16)
        clicks: list[str] = []
        data: dict[str, Any] = {
            'tab': 'files',
            'mode': 'grid',
            'kind': 'exr',
            'active_list': 0,
            'active_tree': 'root',
            'list_items': [
                {'label': 'shot_010.exr', 'icon': ico_a},
                {'label': 'shot_020.mov', 'icon': ico_b},
            ],
            'tree': [
                {
                    'name': 'root',
                    'label': 'sequence',
                    'icon': ico_a,
                    'children': [
                        {'name': 'leaf', 'label': 'shot_010', 'icon': ico_b},
                    ],
                },
            ],
        }

        def draw_ui(layout: Any) -> None:
            mb = layout.menu_bar()
            mb.menu('file', [
                ('open', 'open', ico_a),
                '---',
                {'value': 'save', 'label': 'save', 'icon': ico_b},
            ])
            layout.tabs(data, 'tab', [
                ('files', 'files', ico_a),
                ('view', '', ico_b),
            ])
            row = layout.row()
            if row.button('save', icon=ico_a):
                clicks.append('save')
            if row.button(icon=ico_b):
                clicks.append('icon_only')
            layout.prop(
                data, 'mode', label='mode', widget='enum', expand=True,
                items=[('grid', 'grid', ico_a), ('list', 'list', ico_b)],
            )
            layout.prop(
                data, 'kind', label='format', widget='enum',
                items=[('exr', 'exr', ico_a), ('mov', 'mov', ico_b)],
            )
            layout.list_view(
                data, 'active_list', data['list_items'], height=72.0,
            )
            layout.context_menu([('del', 'delete', ico_b)])
            layout.tree_view(
                data, 'active_tree', data['tree'], height=72.0,
            )

        ctx.build(draw_ui)
        sprites = [
            k for k, e in cache.entries.items()
            if e['kind'] == 'sprite' and e['visible']
        ]
        # 2 tabs + 2 buttons + 2 radios + 1 dropdown + 2 list + 2 tree = 11
        self.assertEqual(len(sprites), 11)

        # Icon-only button should be clickable and have compact hint width
        btn_keys = [
            k for k in ctx.rects
            if isinstance(k, tuple) and 'btn' in k
        ]
        self.assertEqual(len(btn_keys), 2)
        icon_only_rect = ctx.rects[btn_keys[1]]
        click_at(
            ctx, draw_ui,
            icon_only_rect[0] + icon_only_rect[2] * 0.5,
            icon_only_rect[1] + icon_only_rect[3] * 0.5,
        )
        self.assertEqual(clicks, ['icon_only'])

        # Right-clicking list_view opens context menu with icon sprite
        lv_key = next(
            k for k in ctx.rects
            if isinstance(k, tuple) and 'list' in k
        )
        lx, ly, lw, lh = ctx.rects[lv_key]
        ctx.on_mouse_press(
            lx + 10.0, ctx.win_height - (ly + 10.0), mouse.RIGHT, 0,
        )
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        ov_sprites = [
            k for k, e in cache.entries.items()
            if e['kind'] == 'sprite'
            and e['visible']
            and isinstance(k, tuple)
            and 'ov_ico' in k
        ]
        self.assertEqual(len(ov_sprites), 1)

    def test_qt_svg_and_qicon_resolution(self) -> None:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide6/PySide2 not installed')

        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            qt_mod.QtWidgets.QApplication([])

        cache = qt_mod.QtPainterCache()
        png_path = Path('assets/pyggy_icon.png')
        svg_path = Path('assets/pyggy_icon.svg')

        pix_png = cache.resolve_image(png_path)
        self.assertIsNotNone(pix_png)
        self.assertGreater(pix_png.width(), 0)

        qico = qt_mod.QtGui.QIcon(str(png_path))
        pix_ico = cache.resolve_image(qico)
        self.assertIsNotNone(pix_ico)
        self.assertGreater(pix_ico.width(), 0)

        pix_svg = cache.resolve_image(svg_path)
        self.assertIsNotNone(pix_svg)
        self.assertGreater(pix_svg.width(), 0)

        # make_icon & make_pixmap render built-in glyphs for standard Qt use
        ico_ref = qt_mod.make_icon('refresh', size=16)
        self.assertFalse(ico_ref.isNull())
        pix_ref = qt_mod.make_pixmap('save', size=20, color='#ffffff')
        self.assertEqual(pix_ref.width(), 40)  # 2x HiDPI
        with self.assertRaises(ValueError):
            qt_mod.make_icon('does_not_exist')

    def test_qt_text_double_click_selects_word(self) -> None:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide6/PySide2 not installed')

        # Keep a reference, Qt needs the application alive for widgets
        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])

        data = {'s': 'hello big_world foo'}
        widget = qt_mod.PyggyWidget(lambda layout: layout.prop(data, 's'))
        widget.resize(400, 60)
        widget.grab()
        rect = next(
            r for k, r in widget.ui.rects.items() if 'prop' in str(k)
        )
        x = rect[0] + rect[2] / 2
        y = widget.height() - (rect[1] + rect[3] / 2)

        def click(cx: float = x) -> None:
            widget.ui.on_mouse_press(cx, y, mouse.LEFT, 0)
            widget.ui.on_mouse_release(cx, y, mouse.LEFT, 0)
            widget.grab()

        def selection() -> str:
            caret = widget.ui.focused_editor['bundle']['caret']
            start, end = sorted((caret.mark, caret.position))
            return data['s'][start:end]

        # The first click gives focus, then put the caret inside big_world
        click()
        caret = widget.ui.focused_editor['bundle']['caret']
        caret._hit_index = lambda _x, _y: 8
        click()
        self.assertEqual(selection(), 'big_world')
        click()
        self.assertEqual(selection(), 'hello big_world foo')

        # Two quick clicks far apart should not select a word
        click(x - 40.0)
        click(x + 40.0)
        self.assertIsNone(caret.mark)

    def test_list_and_tree_keyboard_nav_activate_and_deselect(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(600.0, 460.0)
        activated: list[tuple[str, Any]] = []
        items = [f'item_{i}' for i in range(12)]
        tree = [
            {
                'name': 'grp1',
                'label': 'group 1',
                'children': [
                    {'name': 'a', 'label': 'alpha'},
                    {'name': 'b', 'label': 'beta'},
                ],
            },
            {'name': 'grp2', 'label': 'group 2', 'children': []},
        ]
        data: dict[str, Any] = {'list_idx': 0, 'tree_id': 'grp1'}

        def draw_ui(layout: Any) -> None:
            layout.list_view(
                data,
                'list_idx',
                items,
                height=100.0,
                on_activate=lambda i, it: activated.append(('list', (i, it))),
            )
            layout.tree_view(
                data,
                'tree_id',
                tree,
                height=140.0,
                on_activate=lambda nid, _n: activated.append(('tree', nid)),
            )

        ctx.build(draw_ui)
        lv_key = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'list' in k
        )
        tv_key = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'tree' in k
        )
        lx, ly, _lw, _lh = ctx.rects[lv_key]
        row_h = float(ctx.theme['row_height'])

        # Click item 0 to focus list_view, then navigate with keys + Enter
        click_at(ctx, draw_ui, lx + 12.0, ly + 10.0)
        self.assertEqual(ctx.focused_id, lv_key)
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['list_idx'], 1)
        ctx.on_key_press(common.KEY_END, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['list_idx'], 11)
        self.assertGreater(ctx.get_scroll(lv_key)[1], 0.0)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(activated[-1], ('list', (11, 'item_11')))
        ctx.on_key_press(common.KEY_HOME, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['list_idx'], 0)
        self.assertEqual(ctx.get_scroll(lv_key)[1], 0.0)

        # Ctrl+click active item deselects to None
        gl_y0 = ctx.win_height - (ly + 10.0)
        ctx.on_mouse_press(lx + 12.0, gl_y0, mouse.LEFT, common.MOD_CTRL)
        ctx.build(draw_ui)
        ctx.on_mouse_release(lx + 12.0, gl_y0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertIsNone(data['list_idx'])

        # Click tree root -> focus tree_view, Left collapses, Right expands
        tx, ty, _tw, _th = ctx.rects[tv_key]
        click_at(ctx, draw_ui, tx + 32.0, ty + 10.0)
        self.assertEqual(ctx.focused_id, tv_key)
        self.assertEqual(data['tree_id'], 'grp1')
        self.assertTrue(ctx.get_tree_open(tv_key, 'grp1', True))

        ctx.on_key_press(common.KEY_LEFT, 0)
        ctx.build(draw_ui)
        self.assertFalse(ctx.get_tree_open(tv_key, 'grp1', True))

        ctx.on_key_press(common.KEY_RIGHT, 0)
        ctx.build(draw_ui)
        self.assertTrue(ctx.get_tree_open(tv_key, 'grp1', True))

        # Right on expanded node enters first child ('a')
        ctx.on_key_press(common.KEY_RIGHT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['tree_id'], 'a')

        # Down moves to 'b', Enter triggers on_activate
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['tree_id'], 'b')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(activated[-1], ('tree', 'b'))

        # Left on leaf jumps back to parent ('grp1')
        ctx.on_key_press(common.KEY_LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['tree_id'], 'grp1')

        # Click empty area below last row deselects tree_view
        click_at(ctx, draw_ui, tx + 32.0, ty + row_h * 5.0)
        self.assertIsNone(data['tree_id'])

    def test_tree_view_checkboxes_and_space_toggle(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(320.0, 220.0)
        nodes = [
            {
                'label': '2026',
                'children': [
                    {'label': 'best', 'checked': True},
                    {'label': 'best', 'checked': False},
                ],
            },
        ]
        data: dict[str, Any] = {'active': (0, 0)}

        def draw_ui(layout: Any) -> None:
            layout.tree_view(data, 'active', nodes, height=160.0)

        ctx.build(draw_ui)
        tv_key = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'tree' in k
        )
        tx, ty, _tw, _th = ctx.rects[tv_key]
        row_h = ctx.theme['row_height']

        # Click checkbox of row 2 (second 'best', depth=1 -> distinct (0, 1))
        click_at(ctx, draw_ui, tx + 44.0, ty + 2.0 + row_h * 2.5)
        self.assertTrue(nodes[0]['children'][1]['checked'])
        self.assertEqual(data['active'], (0, 1))

        # Press Space toggles only (0, 1) back off; (0, 0) stays checked
        ctx.on_key_press(common.KEY_SPACE, 0)
        ctx.build(draw_ui)
        self.assertFalse(nodes[0]['children'][1]['checked'])
        self.assertTrue(nodes[0]['children'][0]['checked'])

    def test_tree_view_columns_header_resize_and_selection(self) -> None:
        ctx, fake = make_headless_ui(420.0, 260.0)
        nodes = [
            {
                'name': 'grp',
                'label': 'MainLights',
                'children': [
                    {
                        'name': 'key', 'label': 'KeyLight',
                        'checked': True, 'mode': 'white',
                    },
                    {
                        'name': 'gobo', 'label': 'GoboLight',
                        'checked': False, 'mode': 'color',
                    },
                ],
            },
        ]
        data: dict[str, Any] = {'active': 'grp'}

        def draw_ui(layout: Any) -> None:
            layout.tree_view(
                data,
                'active',
                nodes,
                height=180.0,
                columns=[
                    ('label', 'light'),
                    ('mode', 'mode', 'right'),
                ],
                weights=[0.7, 0.3],
                resizable=True,
                header=True,
            )

        ctx.build(draw_ui)
        tv_key = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'tree' in k
        )
        tx, ty, tw, _th = ctx.rects[tv_key]
        hdr_h = float(ctx.theme['panel_header_height'])
        row_h = float(ctx.theme['row_height'])

        # Right-aligned second column renders leaf values ('white', 'color')
        col_texts = [
            e['state']['text']
            for k, e in fake.entries.items()
            if isinstance(k, tuple) and len(k) >= 2 and k[1] == 'tb_cell'
        ]
        self.assertIn('white', col_texts)
        self.assertIn('color', col_texts)
        right_aligned = [
            e['state']['anchor'][0]
            for k, e in fake.entries.items()
            if isinstance(k, tuple) and len(k) >= 2 and k[1] == 'tb_cell'
        ]
        self.assertTrue(all(a == 'right' for a in right_aligned))

        # Clicking row 1 in column 1 selects 'key' (offset by header height)
        click_at(ctx, draw_ui, tx + tw * 0.85, ty + 2.0 + hdr_h + row_h * 1.5)
        self.assertEqual(data['active'], 'key')

        # Dragging header divider updates column weights
        before_weights = list(
            ctx.get_split_weights((tv_key, 't_cols'), [0.7, 0.3]),
        )
        div_x = tx + 2.0 + (tw - 4.0) * before_weights[0]
        div_y = ty + 2.0 + hdr_h * 0.5
        gl_y = ctx.win_height - div_y
        ctx.on_mouse_press(div_x, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(div_x - 40.0, gl_y, -40.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(div_x - 40.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        after_weights = ctx.get_split_weights((tv_key, 't_cols'), [0.7, 0.3])
        self.assertLess(after_weights[0], before_weights[0] - 0.05)

    def test_trailing_footer_reserved_under_fill_height(self) -> None:
        ctx, _ = make_headless_ui(400.0, 300.0)
        data = {'active': 0}

        def draw_ui(layout: Any) -> None:
            layout.list_view(data, 'active', ['a', 'b'], height=None)
            layout.button('footer')

        ctx.build(draw_ui)
        btn_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'btn' in k
        )
        _bx, by, _bw, bh = ctx.rects[btn_id]
        # Footer stays cleanly inside the 300px window above bottom padding
        self.assertLessEqual(by + bh, 300.0)
        self.assertGreater(by, 240.0)

    def test_on_file_drop_core(self) -> None:
        dropped: list[list[str]] = []
        ctx, _ = make_headless_ui(400.0, 300.0)

        # No hook registered
        ctx.needs_redraw = False
        self.assertFalse(ctx.on_file_drop(120.0, 80.0, ['/tmp/a.png']))
        self.assertEqual((ctx.mouse_x, ctx.mouse_y), (120.0, 220.0))
        self.assertFalse(ctx.needs_redraw)

        # Hook registered, empty paths ignored
        ctx.hooks['file_drop'] = dropped.append
        self.assertFalse(ctx.on_file_drop(50.0, 60.0, []))
        self.assertEqual(dropped, [])

        # Hook receives a copy of paths and triggers a redraw
        src = ['/tmp/a.png', '/tmp/b.jpg']
        self.assertTrue(ctx.on_file_drop(50.0, 60.0, src))
        self.assertEqual(dropped, [['/tmp/a.png', '/tmp/b.jpg']])
        self.assertIsNot(dropped[0], src)
        self.assertEqual((ctx.mouse_x, ctx.mouse_y), (50.0, 240.0))
        self.assertTrue(ctx.needs_redraw)

    def test_qt_file_drop(self) -> None:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide6/PySide2 not installed')

        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])

        QtCore = qt_mod.QtCore
        QtGui = qt_mod.QtGui
        copy_act = qt_mod._enum(QtCore.Qt, 'DropAction', 'CopyAction')
        no_btn = qt_mod._enum(QtCore.Qt, 'MouseButton', 'NoButton')
        no_mod = qt_mod._enum(QtCore.Qt, 'KeyboardModifier', 'NoModifier')

        dropped: list[list[str]] = []
        plain = qt_mod.PyggyWidget(lambda _l: None)
        self.assertFalse(plain.acceptDrops())
        plain.set_on_file_drop(dropped.append)
        self.assertTrue(plain.acceptDrops())
        plain.set_on_file_drop(None)
        self.assertFalse(plain.acceptDrops())

        widget = qt_mod.PyggyWidget(
            lambda _l: None, on_file_drop=dropped.append,
        )
        widget.resize(400, 300)
        widget.grab()
        self.assertTrue(widget.acceptDrops())

        # Non-local URLs should be ignored
        web_mime = QtCore.QMimeData()
        web_mime.setUrls([QtCore.QUrl('https://example.com/a.png')])
        # Enter and move events take a QPoint, the drop event a QPointF
        pt = QtCore.QPoint(100, 75)
        enter_web = QtGui.QDragEnterEvent(
            pt, copy_act, web_mime, no_btn, no_mod,
        )
        widget.dragEnterEvent(enter_web)
        self.assertFalse(enter_web.isAccepted())

        # Local files accepted on enter, move, and drop
        file_mime = QtCore.QMimeData()
        file_mime.setUrls([
            QtCore.QUrl.fromLocalFile('/tmp/one.png'),
            QtCore.QUrl('https://example.com/ignored'),
            QtCore.QUrl.fromLocalFile('/tmp/two.jpg'),
        ])
        enter_ok = QtGui.QDragEnterEvent(
            pt, copy_act, file_mime, no_btn, no_mod,
        )
        widget.dragEnterEvent(enter_ok)
        self.assertTrue(enter_ok.isAccepted())

        move_ok = QtGui.QDragMoveEvent(
            pt, copy_act, file_mime, no_btn, no_mod,
        )
        widget.dragMoveEvent(move_ok)
        self.assertTrue(move_ok.isAccepted())

        drop_ev = QtGui.QDropEvent(
            QtCore.QPointF(pt), copy_act, file_mime, no_btn, no_mod,
        )
        widget.dropEvent(drop_ev)
        self.assertTrue(drop_ev.isAccepted())
        self.assertEqual(dropped, [['/tmp/one.png', '/tmp/two.jpg']])
        self.assertEqual((widget.ui.mouse_x, widget.ui.mouse_y), (100.0, 75.0))
        self.assertIsNotNone(app)

    def test_xlib_xdnd_inline_atoms_patch(self) -> None:
        import ctypes
        from types import SimpleNamespace
        from pyggy import ui as ui_mod

        try:
            from pyglet.window import xlib as pg_xlib  # noqa: F401
        except Exception:
            self.skipTest('pyglet xlib not available')

        win = SimpleNamespace(
            _xdnd_atoms={
                'text/uri-list': 42,
                'XdndTypeList': 43,
                'XdndFinished': 44,
                'XdndActionCopy': 45,
                'XdndSelection': 46,
            },
            _xdnd_source=0,
            _xdnd_version=0,
            _xdnd_format=None,
            _event_drag_enter=lambda _ev: None,
            _event_handlers={},
        )
        ui_mod._patch_xlib_xdnd(win)

        arr = (ctypes.c_long * 5)(999, 5 << 24, 11, 42, 0)
        ev = SimpleNamespace(
            xclient=SimpleNamespace(data=SimpleNamespace(l=arr)),
        )
        win._event_drag_enter(ev)
        self.assertEqual(win._xdnd_source, 999)
        self.assertEqual(win._xdnd_version, 5)
        self.assertEqual(win._xdnd_format, 42)

    def test_multi_selection_list_view(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(320.0, 260.0)
        items = [f'item_{i}' for i in range(6)]
        state: dict[str, Any] = {'selected': []}

        def draw_ui(layout: Any) -> None:
            layout.list_view(state, 'selected', items, height=220.0)

        ctx.build(draw_ui)
        lv_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'list' in k
        )
        lx, ly, _lw, _lh = ctx.rects[lv_id]
        row_h = float(ctx.theme['row_height'])

        def click_row(idx: int, mods: int = 0) -> None:
            ry = ly + 2.0 + (idx + 0.5) * row_h
            gl_y = ctx.win_height - ry
            ctx.on_mouse_press(lx + 20.0, gl_y, mouse.LEFT, mods)
            ctx.build(draw_ui)
            ctx.on_mouse_release(lx + 20.0, gl_y, mouse.LEFT, mods)
            ctx.build(draw_ui)

        # Plain click -> [1]; Ctrl+Click -> toggle add/remove
        click_row(1)
        self.assertEqual(state['selected'], [1])
        click_row(3, common.MOD_ACCEL)
        self.assertEqual(state['selected'], [1, 3])
        click_row(1, common.MOD_ACCEL)
        self.assertEqual(state['selected'], [3])

        # Shift+Click selects range from anchor (3) in both directions
        click_row(5, common.MOD_SHIFT)
        self.assertEqual(state['selected'], [3, 4, 5])
        click_row(1, common.MOD_SHIFT)
        self.assertEqual(state['selected'], [1, 2, 3])

        # Ctrl+Shift+Click unions new range (3..4) with existing [1, 2, 3]
        click_row(4, common.MOD_ACCEL | common.MOD_SHIFT)
        self.assertEqual(state['selected'], [1, 2, 3, 4])

        # Shift+Down extends from anchor (3) to 5; Shift+Up shrinks back to 4
        ctx.on_key_press(common.KEY_DOWN, common.MOD_SHIFT)
        ctx.build(draw_ui)
        self.assertEqual(state['selected'], [3, 4, 5])
        ctx.on_key_press(common.KEY_UP, common.MOD_SHIFT)
        ctx.build(draw_ui)
        self.assertEqual(state['selected'], [3, 4])

        # Ctrl+A selects all items
        ctx.on_key_press(common.KEY_A, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(state['selected'], [0, 1, 2, 3, 4, 5])

        # Plain Down collapses selection to single item
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        self.assertEqual(state['selected'], [5])

        # Clicking empty space below rows clears selection
        click_row(7)
        self.assertEqual(state['selected'], [])

        # Dual mode with set preserves set type and syncs active cursor
        dual: dict[str, Any] = {'active': None, 'sel': set()}

        def draw_dual(layout: Any) -> None:
            layout.list_view(
                dual, 'active', items, height=220.0, selection_key='sel',
            )

        ctx.build(draw_dual)
        lv2 = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'list' in k
        )
        lx2, ly2, _, _ = ctx.rects[lv2]
        for idx, mods in ((0, 0), (2, common.MOD_SHIFT)):
            gl_y = ctx.win_height - (ly2 + 2.0 + (idx + 0.5) * row_h)
            ctx.on_mouse_press(lx2 + 20.0, gl_y, mouse.LEFT, mods)
            ctx.build(draw_dual)
            ctx.on_mouse_release(lx2 + 20.0, gl_y, mouse.LEFT, mods)
            ctx.build(draw_dual)
        self.assertIsInstance(dual['sel'], set)
        self.assertEqual(dual['sel'], {0, 1, 2})
        self.assertEqual(dual['active'], 2)

    def test_multi_selection_grid_table_and_tree(self) -> None:
        from pyggy import common

        # 1. grid_view: Ctrl+Click, Shift+Right, Ctrl+A
        ctx, _ = make_headless_ui(460.0, 260.0)
        g_items = [{'label': f'g{i}', 'color': (0.3, 0.5, 0.7, 1.0)}
                   for i in range(6)]
        g_state: dict[str, Any] = {'sel': []}

        def draw_grid(layout: Any) -> None:
            layout.grid_view(
                g_state, 'sel', g_items, item_size=(120.0, 70.0), height=220.0,
            )

        ctx.build(draw_grid)
        gv_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'grid' in k
        )
        gx, gy, _, _ = ctx.rects[gv_id]
        click_at(ctx, draw_grid, gx + 30.0, gy + 30.0)
        self.assertEqual(g_state['sel'], [0])
        ctx.on_key_press(common.KEY_RIGHT, common.MOD_SHIFT)
        ctx.build(draw_grid)
        self.assertEqual(g_state['sel'], [0, 1])
        ctx.on_key_press(common.KEY_A, common.MOD_ACCEL)
        ctx.build(draw_grid)
        self.assertEqual(g_state['sel'], [0, 1, 2, 3, 4, 5])

        # 2. table: sorted visual range selection + Ctrl+Click skips bool edit
        t_ctx, _ = make_headless_ui(460.0, 260.0)
        t_rows = [
            {'shot': 'sh020', 'ok': False},
            {'shot': 'sh010', 'ok': False},
            {'shot': 'sh030', 'ok': False},
        ]
        t_state: dict[str, Any] = {'sel': []}

        def draw_table(layout: Any) -> None:
            layout.table(
                t_state,
                'sel',
                columns=['shot', 'ok'],
                rows=t_rows,
                editable=True,
                height=180.0,
            )

        t_ctx.build(draw_table)
        tb_id = next(
            k for k in t_ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = t_ctx.rects[tb_id]
        hdr_h = float(t_ctx.theme['panel_header_height'])
        row_h = float(t_ctx.theme['row_height'])
        # Sort by 'shot' ascending -> visual order: [1 (sh010), 0 (sh020), 2]
        click_at(t_ctx, draw_table, tx + 30.0, ty + 2.0 + hdr_h * 0.5)
        self.assertEqual(t_ctx.get_table_sort(tb_id), (0, False))

        # Click visual row 0 (orig 1), then Shift+Down -> visual [1, 0]
        click_at(
            t_ctx, draw_table, tx + 30.0, ty + 2.0 + hdr_h + row_h * 0.5,
        )
        self.assertEqual(t_state['sel'], [1])
        t_ctx.on_key_press(common.KEY_DOWN, common.MOD_SHIFT)
        t_ctx.build(draw_table)
        self.assertEqual(t_state['sel'], [1, 0])

        # Ctrl+Click on checkbox col of visual row 2 (orig 2) selects without
        # toggling bool
        cb_x = tx + tw * 0.75
        cb_y = ty + 2.0 + hdr_h + row_h * 2.5
        gl_y = t_ctx.win_height - cb_y
        t_ctx.on_mouse_press(cb_x, gl_y, mouse.LEFT, common.MOD_ACCEL)
        t_ctx.build(draw_table)
        t_ctx.on_mouse_release(cb_x, gl_y, mouse.LEFT, common.MOD_ACCEL)
        t_ctx.build(draw_table)
        self.assertEqual(t_state['sel'], [1, 0, 2])
        self.assertFalse(t_rows[2]['ok'])

        # 3. tree_view: Shift+Down range and Ctrl+A across visible rows
        tr_ctx, _ = make_headless_ui(320.0, 240.0)
        nodes = [
            {
                'name': 'root',
                'label': 'root',
                'children': [
                    {'name': 'a', 'label': 'a'},
                    {'name': 'b', 'label': 'b'},
                ],
            },
        ]
        tr_state: dict[str, Any] = {'sel': []}

        def draw_tree(layout: Any) -> None:
            layout.tree_view(tr_state, 'sel', nodes, height=180.0)

        tr_ctx.build(draw_tree)
        tv_id = next(
            k for k in tr_ctx.rects if isinstance(k, tuple) and 'tree' in k
        )
        rx, ry, _, _ = tr_ctx.rects[tv_id]
        click_at(tr_ctx, draw_tree, rx + 40.0, ry + 2.0 + row_h * 0.5)
        self.assertEqual(tr_state['sel'], ['root'])
        tr_ctx.on_key_press(common.KEY_DOWN, common.MOD_SHIFT)
        tr_ctx.build(draw_tree)
        self.assertEqual(tr_state['sel'], ['root', 'a'])
        tr_ctx.on_key_press(common.KEY_A, common.MOD_ACCEL)
        tr_ctx.build(draw_tree)
        self.assertEqual(tr_state['sel'], ['root', 'a', 'b'])

    def test_per_widget_dropped_files_zones_and_canvas(self) -> None:
        ctx, _ = make_headless_ui(440.0, 300.0)
        got: dict[str, list[str]] = {'left': [], 'right': [], 'cv': []}
        disabled_flag = {'right': False}

        def draw_ui(layout: Any) -> None:
            row = layout.row(weights=[0.5, 0.5])
            left = row.frame(border=True, height=120.0)
            left.label('left')
            got['left'].extend(row.dropped_files())

            right = row.frame(
                border=True, height=120.0, enabled=not disabled_flag['right'],
            )
            right.label('right')
            got['right'].extend(row.dropped_files())

            cv = layout.canvas(height=110.0, pan_zoom=False)
            got['cv'].extend(cv.dropped_files())

        # First build registers drop zones and caches widget rects
        ctx.build(draw_ui)
        self.assertTrue(ctx._has_drop_zones)

        frames = [
            (k, r) for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'frame' in k
        ]
        self.assertEqual(len(frames), 2)
        left_r, right_r = frames[0][1], frames[1][1]
        cv_r = next(
            r for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'canvas' in k
        )

        # Drop inside left frame -> delivered only to left, cleared next frame
        lx = left_r[0] + left_r[2] * 0.5
        ly = ctx.win_height - (left_r[1] + left_r[3] * 0.5)
        self.assertTrue(ctx.on_file_drop(lx, ly, ['/tmp/left.png']))
        ctx.build(draw_ui)
        self.assertEqual(got['left'], ['/tmp/left.png'])
        self.assertEqual(got['right'], [])
        self.assertEqual(got['cv'], [])

        # Subsequent frame does not replay the drop
        ctx.build(draw_ui)
        self.assertEqual(got['left'], ['/tmp/left.png'])

        # Drop inside canvas -> delivered only to canvas
        cx = cv_r[0] + cv_r[2] * 0.5
        cy = ctx.win_height - (cv_r[1] + cv_r[3] * 0.5)
        self.assertTrue(ctx.on_file_drop(cx, cy, ['/tmp/clip.mp4']))
        ctx.build(draw_ui)
        self.assertEqual(got['cv'], ['/tmp/clip.mp4'])
        self.assertEqual(got['right'], [])

        # Disabled drop zone ignores drops
        disabled_flag['right'] = True
        ctx.build(draw_ui)
        rx = right_r[0] + right_r[2] * 0.5
        ry = ctx.win_height - (right_r[1] + right_r[3] * 0.5)
        self.assertTrue(ctx.on_file_drop(rx, ry, ['/tmp/blocked.png']))
        ctx.build(draw_ui)
        self.assertEqual(got['right'], [])

    def test_qt_auto_enables_drops_for_dropped_files_zone(self) -> None:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide6/PySide2 not installed')

        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])

        received: list[str] = []

        def draw_zone(layout: Any) -> None:
            box = layout.frame(border=True, height=None)
            box.label('drop')
            received.extend(layout.dropped_files())

        w = qt_mod.PyggyWidget(draw_zone)
        self.assertFalse(w.acceptDrops())
        w.resize(300, 200)
        w.grab()
        self.assertTrue(w.acceptDrops())

        QtCore = qt_mod.QtCore
        QtGui = qt_mod.QtGui
        copy_act = qt_mod._enum(QtCore.Qt, 'DropAction', 'CopyAction')
        no_btn = qt_mod._enum(QtCore.Qt, 'MouseButton', 'NoButton')
        no_mod = qt_mod._enum(QtCore.Qt, 'KeyboardModifier', 'NoModifier')
        mime = QtCore.QMimeData()
        mime.setUrls([QtCore.QUrl.fromLocalFile('/tmp/zone.png')])
        drop_ev = QtGui.QDropEvent(
            QtCore.QPointF(150.0, 100.0), copy_act, mime, no_btn, no_mod,
        )
        w.dropEvent(drop_ev)
        w.grab()
        self.assertTrue(drop_ev.isAccepted())
        self.assertEqual(received, ['/tmp/zone.png'])

        # Explicit file_drops=False prevents auto-enabling
        opt_out = qt_mod.PyggyWidget(draw_zone, file_drops=False)
        opt_out.resize(300, 200)
        opt_out.grab()
        self.assertFalse(opt_out.acceptDrops())
        self.assertIsNotNone(app)

    def test_native_file_dialogs_filters_cli_and_qt_dispatch(self) -> None:
        from unittest import mock
        import pyggy
        from pyggy import dialogs

        # Filter normalization handles strings, space-separated, and lists
        self.assertEqual(
            dialogs._normalize_filters('*.json'), [('Files', ['*.json'])],
        )
        self.assertEqual(
            dialogs._normalize_filters([
                ('Videos', ['.mp4', 'mov', '*.mkv']),
                ('All', '*.*'),
            ]),
            [('Videos', ['*.mp4', '*.mov', '*.mkv']), ('All', ['*'])],
        )

        # Zenity open (single + multiple), save, dir, and cancel
        calls: list[list[str]] = []

        def fake_cli(cmd: list[str]) -> tuple[int, str]:
            calls.append(cmd)
            if '--multiple' in cmd:
                return (0, '/tmp/a.mp4\n/tmp/b.mp4\n')
            if '--directory' in cmd:
                return (0, '/tmp/folder\n')
            if '--save' in cmd:
                return (0, '/tmp/out.json\n')
            return (0, '/tmp/one.mp4\n')

        def only_zenity(name: str) -> str | None:
            return '/usr/bin/zenity' if name == 'zenity' else None

        with self.assertRaises(ValueError):
            pyggy.file_dialog('invalid')

        with (
            mock.patch.object(dialogs, '_custom_backend', None),
            mock.patch.object(
                dialogs.shutil, 'which', side_effect=only_zenity,
            ),
            mock.patch.object(dialogs, '_run_cli', side_effect=fake_cli),
            mock.patch.object(dialogs.sys, 'platform', 'linux'),
        ):
            self.assertEqual(
                pyggy.file_dialog(
                    'open', title='Pick', directory='/tmp', filters='*.mp4',
                ),
                '/tmp/one.mp4',
            )
            self.assertIn('--file-filter=Files | *.mp4', calls[-1])
            self.assertEqual(
                pyggy.file_dialog('open', title='Pick', multiple=True),
                ['/tmp/a.mp4', '/tmp/b.mp4'],
            )
            self.assertEqual(
                pyggy.file_dialog(
                    'save', title='Save', directory='/tmp',
                    default_name='a.json',
                ),
                '/tmp/out.json',
            )
            self.assertIn('--filename=/tmp/a.json', calls[-1])
            self.assertEqual(
                pyggy.file_dialog('dir', title='Dir', directory='/tmp'),
                '/tmp/folder',
            )

        # Cancelled returns None (single) or [] (multiple)
        with (
            mock.patch.object(dialogs, '_custom_backend', None),
            mock.patch.object(
                dialogs.shutil, 'which', side_effect=only_zenity,
            ),
            mock.patch.object(dialogs, '_run_cli', return_value=(1, '')),
            mock.patch.object(dialogs.sys, 'platform', 'linux'),
        ):
            self.assertIsNone(pyggy.file_dialog('open'))
            self.assertEqual(pyggy.file_dialog('open', multiple=True), [])
            self.assertIsNone(pyggy.file_dialog('save'))
            self.assertIsNone(pyggy.file_dialog('dir'))

        # Qt QFileDialog used automatically when QApplication is active
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            return
        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])
        with mock.patch.object(
            qt_mod.QtWidgets.QFileDialog,
            'getOpenFileName',
            return_value=('/tmp/qt.png', 'Images (*.png)'),
        ) as m_open:
            self.assertEqual(
                pyggy.file_dialog(
                    'open', title='Pick', filters=[('Images', ['.png'])],
                ),
                '/tmp/qt.png',
            )
            self.assertEqual(
                m_open.call_args.args[3], 'Images (*.png);;All files (*)',
            )
        self.assertIsNotNone(app)

    def test_searchable_and_scrollable_enum_dropdown(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(420.0, 360.0)
        items = [
            f'sq{seq:03d}_sh{sh:03d}'
            for seq in (10, 20, 30)
            for sh in range(10, 160, 10)
        ]
        data = {'shot': 'sq010_sh010'}
        fired: list[str] = []

        def draw_ui(layout: Any) -> None:
            if layout.shortcut('f'):
                fired.append('f')
            if layout.shortcut('space'):
                fired.append('space')
            layout.prop(
                data, 'shot', label='shot', widget='enum',
                items=items, searchable=True,
            )

        ctx.build(draw_ui)
        dd_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'shot' in k
        )
        dx, dy, dw, dh = ctx.rects[dd_id]
        # Click dropdown control (right side past label)
        click_at(ctx, draw_ui, dx + dw * 0.75, dy + dh * 0.5)
        self.assertIsNotNone(ctx.open_menu)
        self.assertTrue(ctx.open_menu['searchable'])

        # Dropdown height is bounded and scrollable (45 items -> capped)
        self.assertIsNotNone(ctx.overlay_rect)
        self.assertLessEqual(ctx.overlay_rect[3], 310.0)

        # Mouse wheel scrolls the dropdown list
        ox, oy, ow, oh = ctx.overlay_rect
        ctx.on_mouse_scroll(
            ox + ow * 0.5, ctx.win_height - (oy + oh * 0.5), 0.0, -2.0,
        )
        ctx.build(draw_ui)
        wheel_scroll = ctx.open_menu['scroll']
        self.assertGreater(wheel_scroll, 0.0)

        # Clicking & dragging the dropdown scrollbar track/thumb updates scroll
        sb_x = ox + ow - 6.0
        sb_y = oy + oh - 24.0
        gl_sb = ctx.win_height - sb_y
        ctx.on_mouse_press(sb_x, gl_sb, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        self.assertGreater(ctx.open_menu['scroll'], wheel_scroll)
        ctx.on_mouse_release(sb_x, gl_sb, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)

        # Typing multi-word filter resets scroll and does not fire shortcuts
        ctx.on_key_press(ord('f'), 0)
        ctx.on_text('sq030')
        ctx.on_key_press(common.KEY_SPACE, 0)
        ctx.on_text(' 040')
        ctx.build(draw_ui)
        self.assertEqual(fired, [])
        self.assertEqual(ctx.open_menu['query'], 'sq030 040')
        self.assertEqual(ctx.open_menu['scroll'], 0.0)

        # Enter confirms the filtered match ('sq030_sh040') and closes menu
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertIsNone(ctx.open_menu)
        self.assertEqual(data['shot'], 'sq030_sh040')

        # Re-open, type non-matching text, Backspace back, verify no crash
        click_at(ctx, draw_ui, dx + dw * 0.75, dy + dh * 0.5)
        self.assertIsNotNone(ctx.open_menu)
        ctx.on_text('zzzz')
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertIsNone(ctx.open_menu)
        self.assertEqual(data['shot'], 'sq030_sh040')

        # Re-open, test Backspace & Ctrl+Backspace clearing
        click_at(ctx, draw_ui, dx + dw * 0.75, dy + dh * 0.5)
        ctx.on_text('sq020')
        ctx.on_key_press(common.KEY_BACKSPACE, 0)
        self.assertEqual(ctx.open_menu['query'], 'sq02')
        ctx.on_key_press(common.KEY_BACKSPACE, common.MOD_ACCEL)
        self.assertEqual(ctx.open_menu['query'], '')

    def test_editable_enum_combobox(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(420.0, 260.0)
        data = {'preset': 'acescg'}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'preset', label='preset', widget='enum',
                items=['acescg', 'srgb', 'rec709'], editable=True,
            )

        ctx.build(draw_ui)
        dd_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'preset' in k
        )
        btn_id = (dd_id, 'dd_btn')
        dx, dy, dw, dh = ctx.rects[dd_id]
        bx, by, bw, bh = ctx.rects[btn_id]

        # Click text portion -> focuses inline editor and types custom value
        click_at(ctx, draw_ui, dx + dw * 0.65, dy + dh * 0.5)
        self.assertEqual(ctx.focused_id, dd_id)
        self.assertIsNotNone(ctx.focused_editor)
        ctx.on_key_press(common.KEY_A, common.MOD_ACCEL)
        ctx.on_text('custom_lut')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['preset'], 'custom_lut')

        # Click chevron button -> opens dropdown and picks a preset
        click_at(ctx, draw_ui, bx + bw * 0.5, by + bh * 0.5)
        self.assertIsNotNone(ctx.open_menu)
        # Clicking chevron again toggles dropdown closed
        click_at(ctx, draw_ui, bx + bw * 0.5, by + bh * 0.5)
        self.assertIsNone(ctx.open_menu)
        # Re-open and pick via Enter
        click_at(ctx, draw_ui, bx + bw * 0.5, by + bh * 0.5)
        self.assertIsNotNone(ctx.open_menu)
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertIsNone(ctx.open_menu)
        self.assertEqual(data['preset'], 'srgb')

        # Editable combobox still renders and edits when items=[]
        empty_data = {'val': 'init'}

        def draw_empty(layout: Any) -> None:
            layout.prop(
                empty_data, 'val', label='val', widget='enum',
                items=[], editable=True,
            )

        ctx.build(draw_empty)
        eid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'val' in k
        )
        ex, ey, ew, eh = ctx.rects[eid]
        click_at(ctx, draw_empty, ex + ew * 0.65, ey + eh * 0.5)
        ctx.on_key_press(common.KEY_A, common.MOD_ACCEL)
        ctx.on_text('typed')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_empty)
        self.assertEqual(empty_data['val'], 'typed')

    def test_prop_modified_flags_and_table_list_enum(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(460.0, 320.0)
        data = {'mode': 'a', 'gain': 1.0, 'row': 0}
        rows = [['shot_01', 'low', 0.5]]
        cols = [
            {'key': 0, 'label': 'name'},
            {'key': 1, 'label': 'prio', 'items': ['low', 'high']},
            {
                'key': 2, 'label': 'val', 'widget': 'slider',
                'min_val': 0.0, 'max_val': 1.0,
            },
        ]
        events: list[str] = []

        def draw_ui(layout: Any) -> None:
            if layout.prop(
                data, 'mode', label='mode', widget='enum', items=['a', 'b'],
            ):
                events.append('enum')
            if layout.prop(data, 'gain', label='gain', min_val=0.0):
                events.append('float')
            if layout.table(
                data, 'row', cols, rows, editable=True, height=120.0,
            ):
                events.append('table')

        ctx.build(draw_ui)
        events.clear()

        # Dropdown selection sets modified flag on the next frame
        mid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'mode' in k
        )
        mx, my, mw, mh = ctx.rects[mid]
        click_at(ctx, draw_ui, mx + mw * 0.75, my + mh * 0.5)
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        ctx.build(draw_ui)
        self.assertEqual(data['mode'], 'b')
        self.assertIn('enum', events)

        # Typed number commit sets modified flag on the next frame
        events.clear()
        fid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'gain' in k
        )
        fx, fy, fw, fh = ctx.rects[fid]
        click_at(ctx, draw_ui, fx + fw * 0.5, fy + fh * 0.5)
        ctx.on_text('3.5')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['gain'], 3.5)
        self.assertIn('float', events)

        # List-backed table row enum dropdown works cleanly (no TypeError)
        tid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _th = ctx.rects[tid]
        row_y = ty + 2.0 + ctx.theme['panel_header_height'] + 12.0
        col1_chev_x = tx + tw * 0.64
        click_at(ctx, draw_ui, col1_chev_x, row_y)
        self.assertIsNotNone(ctx.open_menu)
        ctx.on_key_press(common.KEY_DOWN, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(rows[0][1], 'high')

        # Table slider inline edit clamps typed number to [min_val, max_val]
        ctx.table_edit_pending = (tid, 0, 2)
        ctx.build(draw_ui)
        ctx.on_text('9.5')
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(rows[0][2], 1.0)

    def test_dialogs_error_fallback_chain(self) -> None:
        from unittest import mock
        from pyggy import dialogs

        with (
            mock.patch.object(dialogs, '_custom_backend', None),
            mock.patch.object(dialogs.sys, 'platform', 'linux'),
            mock.patch.dict(dialogs.os.environ, {'XDG_CURRENT_DESKTOP': ''}),
            mock.patch.object(
                dialogs.shutil, 'which',
                side_effect=lambda name: '/usr/bin/zenity'
                if name == 'zenity' else None,
            ),
            mock.patch.object(dialogs, '_run_cli', return_value=(255, '')),
            mock.patch.object(
                dialogs, '_tkinter_dialog', return_value='/tmp/fallback.txt',
            ) as m_tk,
        ):
            res = dialogs.file_dialog(mode='open')
            self.assertEqual(res, '/tmp/fallback.txt')
            m_tk.assert_called_once()

    def test_table_on_activate_double_click_and_enter(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(420.0, 260.0)
        state: dict[str, Any] = {'active': 0}
        rows = [
            {'shot': 'sh010', 'note': 'ok'},
            {'shot': 'sh020', 'note': 'wip'},
        ]
        activated: list[tuple[int, str]] = []

        def draw_ui(layout: Any) -> None:
            layout.table(
                state,
                'active',
                columns=['shot', 'note'],
                rows=rows,
                editable=['note'],
                height=140.0,
                on_activate=lambda i, r: activated.append((i, str(r['shot']))),
            )

        ctx.build(draw_ui)
        tid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tid]
        row1_y = ty + 2.0 + ctx.theme['panel_header_height'] + 24.0 + 12.0
        # Double-click read-only col 0 -> triggers on_activate
        click_at(ctx, draw_ui, tx + tw * 0.25, row1_y)
        click_at(ctx, draw_ui, tx + tw * 0.25, row1_y)
        self.assertEqual(activated, [(1, 'sh020')])

        # Enter on focused read-only col 0 -> triggers on_activate
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(activated, [(1, 'sh020'), (1, 'sh020')])

        # Move to editable col 1 and press Enter -> edits, no on_activate
        ctx.on_key_press(common.KEY_RIGHT, 0)
        ctx.build(draw_ui)
        ctx.on_key_press(common.KEY_ENTER, 0)
        ctx.build(draw_ui)
        self.assertEqual(len(activated), 2)
        self.assertIsNotNone(ctx.focused_editor)

    def test_mouse_lock_infinite_drag_and_nuke_decimal_arrows(self) -> None:
        from pyggy import common, widgets

        ctx, _ = make_headless_ui(460.0, 360.0)
        locks: list[bool] = []
        ctx.hooks['mouse_lock'] = locks.append
        data: dict[str, Any] = {
            'val': 1.25,
            'sl': 0.5,
            'col': [0.8, 0.2, 0.2, 1.0],
        }

        def draw_ui(layout: Any) -> None:
            layout.prop(data, 'val', label='val', step=0.1)
            layout.prop(
                data, 'sl', label='sl', widget='slider',
                min_val=0.0, max_val=1.0,
            )
            layout.prop(
                data, 'col', label='col', widget='color',
                expand=True, height=130.0,
            )

        ctx.build(draw_ui)
        vid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'val' in k
        )
        vx, vy, vw, vh = ctx.rects[vid]
        gl_y = ctx.win_height - (vy + vh * 0.5)

        # Drag spinbox -> engages mouse lock and accumulates infinite dx
        ctx.on_mouse_press(vx + 20.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(vx + 30.0, gl_y, 10.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(locks, [True])
        # While locked, repeated dx steps accumulate even with frozen x
        ctx.on_mouse_drag(vx + 30.0, gl_y, 100.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(vx + 30.0, gl_y, 100.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(vx + 30.0, gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(locks, [True, False])
        # 210px total * (0.25 * step=0.1) = +5.25 -> 1.25 + 5.25 = 6.5
        self.assertAlmostEqual(data['val'], 6.5)

        # Clamped int spinbox has zero overshoot dead-zone when reversing
        bounded: dict[str, Any] = {'font_size': 10}

        def draw_bounded(layout: Any) -> None:
            layout.prop(
                bounded, 'font_size', label='font_size',
                min_val=7, max_val=20, step=1, precision=0,
            )

        locks.clear()
        ctx.build(draw_bounded)
        fid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'font_size' in k
        )
        fx, fy, fw, fh = ctx.rects[fid]
        f_gl_y = ctx.win_height - (fy + fh * 0.5)
        ctx.on_mouse_press(fx + 20.0, f_gl_y, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        # Drag far right past max_val (20), then immediately left -8px -> 18
        ctx.on_mouse_drag(fx + 24.0, f_gl_y, 4.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        ctx.on_mouse_drag(fx + 24.0, f_gl_y, 400.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        self.assertEqual(bounded['font_size'], 20)
        ctx.on_mouse_drag(fx + 24.0, f_gl_y, -8.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        self.assertEqual(bounded['font_size'], 18)
        # Drag far left past min_val (7), then immediately right +8px -> 9
        ctx.on_mouse_drag(fx + 24.0, f_gl_y, -400.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        self.assertEqual(bounded['font_size'], 7)
        ctx.on_mouse_drag(fx + 24.0, f_gl_y, 8.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        self.assertEqual(bounded['font_size'], 9)
        ctx.on_mouse_release(fx + 24.0, f_gl_y, mouse.LEFT, 0)
        ctx.build(draw_bounded)
        self.assertEqual(locks, [True, False])
        ctx.build(draw_ui)

        # Colorwheel vbar -> engages mouse lock and accumulates infinite -dy
        locks.clear()
        cid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'col' in k
        )
        col_rect = ctx.rects[cid]
        _, _, vbar_rect, _, _ = widgets._color_picker_rects(
            col_rect, 4, 'col', ctx.theme['row_height'],
            ctx.theme['border_width'], wheel_h=130.0,
        )
        bx, by, bw, bh = vbar_rect
        b_gl_y = ctx.win_height - (by + bh * 0.5)
        ctx.on_mouse_press(bx + bw * 0.5, b_gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        # Move up by 10px (unlocked -> locks), then 100px more with frozen y
        ctx.on_mouse_drag(
            bx + bw * 0.5, b_gl_y + 10.0, 0.0, 10.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True])
        ctx.on_mouse_drag(
            bx + bw * 0.5, b_gl_y + 10.0, 0.0, 100.0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(bx + bw * 0.5, b_gl_y + 10.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(locks, [True, False])
        # Started at v=0.8, +110px * 0.01 = +1.1 -> v=1.9 (HDR)
        self.assertAlmostEqual(max(data['col'][:3]), 1.9, places=3)

        # Horizontal slider does not engage mouse lock
        locks.clear()
        sid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'sl' in k
        )
        sx, sy, sw, sh = ctx.rects[sid]
        s_gl_y = ctx.win_height - (sy + sh * 0.5)
        ctx.on_mouse_press(sx + 20.0, s_gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(sx + 60.0, s_gl_y, 40.0, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(sx + 60.0, s_gl_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(locks, [])

        # Click spinbox to edit -> Nuke-style Up/Down nudges decimal live
        data['val'] = 1.25
        ctx.build(draw_ui)
        click_at(ctx, draw_ui, vx + vw * 0.5, vy + vh * 0.5)
        self.assertEqual(ctx.focused_id, vid)
        # Up at end of '1.25|' -> adds next decimal -> '1.25|1' live
        self.assertTrue(ctx.on_key_press(common.KEY_UP, 0))
        ctx.on_text_motion(common.MOTION_UP)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['val'], 1.251)
        self.assertEqual(ctx.focused_editor['bundle']['doc'].text, '1.251')
        # Move left twice to '1.|251' -> Up nudges tenths -> '1.|351' live
        ctx.on_text_motion(common.MOTION_LEFT)
        ctx.on_text_motion(common.MOTION_LEFT)
        ctx.on_text_motion(common.MOTION_UP)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['val'], 1.351)
        self.assertEqual(ctx.focused_editor['bundle']['doc'].text, '1.351')
        # Right to end ('1.351|'), then Right -> adds '0' -> Up -> 1.35101
        ctx.on_text_motion(common.MOTION_RIGHT)
        ctx.on_text_motion(common.MOTION_RIGHT)
        ctx.on_text_motion(common.MOTION_RIGHT)
        ctx.on_text_motion(common.MOTION_RIGHT)
        self.assertEqual(ctx.focused_editor['bundle']['doc'].text, '1.3510')
        ctx.on_text_motion(common.MOTION_UP)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['val'], 1.35101)
        self.assertEqual(ctx.focused_editor['bundle']['doc'].text, '1.35101')

        # Table inline numeric cell also supports Up/Down decimal nudging
        rows = [{'n': 2.5}]
        sel: dict[str, Any] = {'row': None}
        cols = [{'key': 'n', 'label': 'N', 'editable': True}]

        def draw_tbl(layout: Any) -> None:
            layout.table(sel, 'row', cols, rows, editable=True, height=120)

        ctx.clear_focus(commit=True)
        ctx.build(draw_tbl)
        tid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tid]
        # Double-click first data row to start inline editing
        row_y = ty + ctx.theme['row_height'] + ctx.theme['row_height'] * 0.5
        click_at(ctx, draw_tbl, tx + tw * 0.5, row_y)
        ctx.double_clicked = True
        ctx.on_mouse_press(
            tx + tw * 0.5, ctx.win_height - row_y, mouse.LEFT, 0,
        )
        ctx.build(draw_tbl)
        ctx.on_mouse_release(
            tx + tw * 0.5, ctx.win_height - row_y, mouse.LEFT, 0,
        )
        ctx.build(draw_tbl)
        self.assertIsNotNone(ctx.focused_editor)
        ctx.on_text_motion(common.MOTION_UP)
        ctx.build(draw_tbl)
        self.assertAlmostEqual(rows[0]['n'], 2.51)

    def test_qt_mouse_lock_coalesced_warp(self) -> None:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide6/PySide2 not installed')

        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])

        QtCore = qt_mod.QtCore
        left_btn = qt_mod._enum(QtCore.Qt, 'MouseButton', 'LeftButton')
        no_mod = qt_mod._enum(QtCore.Qt, 'KeyboardModifier', 'NoModifier')
        widget = qt_mod.PyggyWidget(lambda _l: None)
        widget.resize(400, 300)

        deltas: list[tuple[float, float]] = []
        orig_drag = widget.ui.on_mouse_drag

        def capture_drag(
            x: float, y: float, dx: float, dy: float,
            btns: int, mods: int,
        ) -> None:
            deltas.append((dx, dy))
            orig_drag(x, y, dx, dy, btns, mods)

        widget.ui.on_mouse_drag = capture_drag  # type: ignore[method-assign]
        widget._lock_active = True
        widget._lock_bounds = QtCore.QRect(0, 0, 1000, 800)
        widget._lock_anchor = QtCore.QPoint(500, 400)
        widget._lock_last = (960.0, 400.0)
        widget._lock_warping = False

        class FakeMoveEvent:
            def __init__(self, gx: float, gy: float) -> None:
                self._pt = QtCore.QPointF(gx, gy)

            def globalPosition(self) -> Any:  # noqa: N802
                return self._pt

            def buttons(self) -> Any:
                return left_btn

            def modifiers(self) -> Any:
                return no_mod

        # Normal move +10px -> reaches 970 (within 24px of right edge -> warps)
        widget.mouseMoveEvent(FakeMoveEvent(970.0, 400.0))
        # Approach right edge further (980 -> triggers warp to 500)
        widget.mouseMoveEvent(FakeMoveEvent(980.0, 400.0))
        self.assertTrue(widget._lock_warping)
        # In-flight pre-warp event at 985 -> +5px (still warping)
        widget.mouseMoveEvent(FakeMoveEvent(985.0, 400.0))
        self.assertTrue(widget._lock_warping)
        # Coalesced warp (500) + next user move (+6px) arrives at 506
        widget.mouseMoveEvent(FakeMoveEvent(506.0, 400.0))
        self.assertFalse(widget._lock_warping)
        # Subsequent normal move at 516 -> +10px
        widget.mouseMoveEvent(FakeMoveEvent(516.0, 400.0))
        self.assertEqual(
            deltas,
            [
                (10.0, 0.0), (10.0, 0.0), (5.0, 0.0),
                (6.0, 0.0), (10.0, 0.0),
            ],
        )

    def test_color_wheel_shift_relative_and_ctrl_axis_lock(self) -> None:
        from pyggy import common, widgets

        ctx, _ = make_headless_ui(400.0, 320.0)
        locks: list[bool] = []
        ctx.hooks['mouse_lock'] = locks.append
        # Red with s=0.5, v=1.0 (hue=0.0)
        data: dict[str, Any] = {'col': [1.0, 0.5, 0.5, 1.0]}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'col', label='col', widget='color',
                expand=True, height=130.0,
            )

        ctx.build(draw_ui)
        cid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'col' in k
        )
        _, wheel_rect, _, _, _ = widgets._color_picker_rects(
            ctx.rects[cid], 4, 'col', ctx.theme['row_height'],
            ctx.theme['border_width'], wheel_h=130.0,
        )
        wx, wy, wd, wh = wheel_rect
        cx = wx + wd * 0.5
        cy = wy + wh * 0.5

        # 1. Shift+click locks pointer and must NOT jump the color
        start_x = cx - 30.0
        start_y = cy - 20.0
        ctx.on_mouse_press(
            start_x, ctx.win_height - start_y, mouse.LEFT, common.MOD_SHIFT,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True])
        self.assertEqual(data['col'], [1.0, 0.5, 0.5, 1.0])

        # Drag +20px right with Shift (frozen cursor) -> subtle relative shift
        ctx.on_mouse_drag(
            start_x, ctx.win_height - start_y, 20.0, 0.0,
            mouse.LEFT, common.MOD_SHIFT,
        )
        ctx.build(draw_ui)
        h1, s1, _ = widgets._rgb_to_hsv_state(ctx, cid, data['col'])
        self.assertAlmostEqual(h1, 0.0, places=3)
        self.assertGreater(s1, 0.5)
        self.assertLess(s1, 0.6)
        ctx.on_mouse_release(
            start_x, ctx.win_height - start_y, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True, False])

        # 2. Ctrl+click + radial drag -> locks pointer + Hue, only changes Sat
        locks.clear()
        data['col'] = [1.0, 0.5, 0.5, 1.0]
        ctx.build(draw_ui)
        rx = cx + 25.0
        ry = cy
        ctx.on_mouse_press(
            rx, ctx.win_height - ry, mouse.LEFT, common.MOD_ACCEL,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True])
        self.assertEqual(data['col'], [1.0, 0.5, 0.5, 1.0])
        ctx.on_mouse_drag(
            rx, ctx.win_height - ry, 20.0, 3.0,
            mouse.LEFT, common.MOD_ACCEL,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.drag_state['ctrl_mode'], 'sat')
        h2, s2, _ = widgets._rgb_to_hsv_state(ctx, cid, data['col'])
        self.assertAlmostEqual(h2, 0.0, places=4)
        self.assertGreater(s2, 0.7)
        ctx.on_mouse_release(
            rx, ctx.win_height - ry, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True, False])

        # 3. Ctrl+click + tangential drag -> locks pointer + Sat, changes Hue
        locks.clear()
        data['col'] = [1.0, 0.5, 0.5, 1.0]
        ctx.build(draw_ui)
        ctx.on_mouse_press(
            rx, ctx.win_height - ry, mouse.LEFT, common.MOD_ACCEL,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True])
        ctx.on_mouse_drag(
            rx, ctx.win_height - ry, 0.0, 25.0,
            mouse.LEFT, common.MOD_ACCEL,
        )
        ctx.build(draw_ui)
        self.assertEqual(ctx.drag_state['ctrl_mode'], 'hue')
        h3, s3, _ = widgets._rgb_to_hsv_state(ctx, cid, data['col'])
        self.assertAlmostEqual(s3, 0.5, places=3)
        self.assertGreater(h3, 0.08)
        ctx.on_mouse_release(
            rx, ctx.win_height - ry, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertEqual(locks, [True, False])

    def test_text_area_height_none_fills_remaining_space(self) -> None:
        ctx, _ = make_headless_ui(400.0, 500.0)
        data = {'a': 'hello', 'b': 'world'}

        def draw_ui(layout: Any) -> None:
            layout.label('Header')
            layout.prop(data, 'a', label='', widget='text_area', height=None)

        ctx.build(draw_ui)
        aid = next(k for k in ctx.rects if isinstance(k, tuple) and 'a' in k)
        # Should stretch far past the default 110px to fill the 500px window
        self.assertGreater(ctx.rects[aid][3], 400.0)

        # Default (omitted height) keeps 110px natural height
        def draw_default(layout: Any) -> None:
            layout.prop(data, 'b', label='', widget='text_area')

        ctx.build(draw_default)
        bid = next(k for k in ctx.rects if isinstance(k, tuple) and 'b' in k)
        self.assertAlmostEqual(ctx.rects[bid][3], 110.0)

    def test_hover_ctrl_c_ctrl_v_copy_paste_on_props(self) -> None:
        from pyggy import common

        ctx, _ = make_headless_ui(420.0, 360.0)
        clip = {'text': ''}
        ctx.hooks['clipboard_get'] = lambda: clip['text']
        ctx.hooks['clipboard_set'] = lambda s: clip.__setitem__('text', s)

        data: dict[str, Any] = {
            'c1': (0.2, 0.4, 0.8, 0.9),
            'c2': (0.0, 0.0, 0.0, 1.0),
            'n1': 42,
            'n2': 5,
            'v1': [1.0, 2.0, 3.0],
            'v2': [0.0, 0.0, 0.0],
            'mode': 'lin',
            'flag': True,
        }
        changed_keys: list[str] = []

        def draw_ui(layout: Any) -> None:
            changed_keys.clear()
            if layout.prop(data, 'c1', widget='color'):
                changed_keys.append('c1')
            if layout.prop(data, 'c2', widget='color'):
                changed_keys.append('c2')
            if layout.prop(data, 'n1', min_val=0, max_val=100):
                changed_keys.append('n1')
            if layout.prop(data, 'n2', min_val=0, max_val=30):
                changed_keys.append('n2')
            if layout.prop(data, 'v1'):
                changed_keys.append('v1')
            if layout.prop(data, 'v2'):
                changed_keys.append('v2')
            if layout.prop(
                data, 'mode', widget='enum',
                items=[('lin', 'Linear'), ('bez', 'Bezier')],
            ):
                changed_keys.append('mode')
            if layout.prop(data, 'flag', widget='checkbox'):
                changed_keys.append('flag')

        ctx.build(draw_ui)

        def hover_key(kname: str) -> None:
            wid = next(
                k for k in ctx.rects if isinstance(k, tuple) and kname in k
            )
            rx, ry, rw, rh = ctx.rects[wid]
            ctx.on_mouse_motion(
                rx + rw * 0.5, ctx.win_height - (ry + rh * 0.5), 0.0, 0.0,
            )

        # Copy c1 -> paste onto c2 (preserves tuple!)
        hover_key('c1')
        ctx.on_key_press(common.KEY_C, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(clip['text'], '[0.2, 0.4, 0.8, 0.9]')
        hover_key('c2')
        ctx.on_key_press(common.KEY_V, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(data['c2'], (0.2, 0.4, 0.8, 0.9))
        self.assertEqual(changed_keys, ['c2'])

        # Paste CSS #hex from external clipboard onto c2
        clip['text'] = '#00ff00'
        hover_key('c2')
        ctx.on_key_press(common.KEY_V, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(data['c2'], (0.0, 1.0, 0.0, 0.9))

        # Copy n1 (42) -> paste onto n2 (clamped to max_val=30)
        hover_key('n1')
        ctx.on_key_press(common.KEY_C, common.MOD_ACCEL)
        ctx.build(draw_ui)
        hover_key('n2')
        ctx.on_key_press(common.KEY_V, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(data['n2'], 30)

        # Copy v1 -> paste onto v2
        hover_key('v1')
        ctx.on_key_press(common.KEY_C, common.MOD_ACCEL)
        ctx.build(draw_ui)
        hover_key('v2')
        ctx.on_key_press(common.KEY_V, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(data['v2'], [1.0, 2.0, 3.0])

        # Paste enum display label + bool string
        clip['text'] = 'Bezier'
        hover_key('mode')
        ctx.on_key_press(common.KEY_V, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertEqual(data['mode'], 'bez')

        clip['text'] = 'false'
        hover_key('flag')
        ctx.on_key_press(common.KEY_V, common.MOD_ACCEL)
        ctx.build(draw_ui)
        self.assertFalse(data['flag'])

    def test_global_ui_scale_headless_and_qt(self) -> None:
        from pyggy import theme as theme_mod

        th = theme_mod.make_theme({'ui_scale': 1.5})
        ctx, _ = make_headless_ui(600.0, 450.0, theme=th)
        self.assertAlmostEqual(ctx.win_width, 400.0)
        self.assertAlmostEqual(ctx.win_height, 300.0)

        # Clamped to [0.5, 3.0]
        th['ui_scale'] = 0.1
        self.assertAlmostEqual(ctx.ui_scale(), 0.5)
        th['ui_scale'] = 10.0
        self.assertAlmostEqual(ctx.ui_scale(), 3.0)

        # Live change during build schedules redraw and updates logical size
        th['ui_scale'] = 2.0
        ctx.build(lambda _l: None)
        self.assertAlmostEqual(ctx.win_width, 300.0)
        self.assertAlmostEqual(ctx.win_height, 225.0)
        ctx.on_resize(800, 600)
        self.assertAlmostEqual(ctx.win_width, 400.0)
        self.assertAlmostEqual(ctx.win_height, 300.0)

        # Qt backend scales paintEvent and mouse hit coordinates
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            return

        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])

        clicks = [0]

        def draw_qt(layout: Any) -> None:
            if layout.button('Go'):
                clicks[0] += 1

        qt_theme = theme_mod.make_theme({'ui_scale': 1.5})
        widget = qt_mod.PyggyWidget(draw_qt, theme=qt_theme)
        widget.resize(600, 450)
        widget.grab()
        self.assertAlmostEqual(widget.ui.win_width, 400.0)
        self.assertAlmostEqual(widget.ui.win_height, 300.0)
        bid = next(
            k for k in widget.ui.rects if isinstance(k, tuple) and 'Go' in k
        )
        bx, by, bw, bh = widget.ui.rects[bid]
        # Physical widget coords are logical coords * 1.5
        px = (bx + bw * 0.5) * 1.5
        py = (by + bh * 0.5) * 1.5
        QtCore = qt_mod.QtCore
        left_btn = qt_mod._enum(QtCore.Qt, 'MouseButton', 'LeftButton')
        no_mod = qt_mod._enum(QtCore.Qt, 'KeyboardModifier', 'NoModifier')

        class FakeEvt:
            def __init__(self, x: float, y: float) -> None:
                self._pt = QtCore.QPointF(x, y)

            def position(self) -> Any:
                return self._pt

            def globalPosition(self) -> Any:  # noqa: N802
                return self._pt

            def button(self) -> Any:
                return left_btn

            def modifiers(self) -> Any:
                return no_mod

        widget.mousePressEvent(FakeEvt(px, py))
        widget.grab()
        widget.mouseReleaseEvent(FakeEvt(px, py))
        widget.grab()
        self.assertEqual(clicks[0], 1)

    def test_layout_props_batch_helper(self) -> None:
        ctx, _ = make_headless_ui(420.0, 360.0)
        data: dict[str, Any] = {
            'name': 'Shot',
            'speed': 0.5,
            'active': False,
            'tint': [0.2, 0.5, 0.8, 1.0],
            'nested': {'ignored': True},
            'skip_me': 123,
        }
        changed = [False]

        def draw_ui(layout: Any) -> None:
            changed[0] = layout.props(
                data,
                specs={
                    'speed': {
                        'widget': 'slider', 'min_val': 0.0, 'max_val': 1.0,
                    },
                    'active': 'checkbox',
                    'tint': 'color',
                },
                exclude=('skip_me',),
            )

        ctx.build(draw_ui)
        prop_keys = {
            k[-1] for k in ctx.rects
            if isinstance(k, tuple) and 'prop' in k
        }
        self.assertEqual(prop_keys, {'name', 'speed', 'active', 'tint'})

        # Clicking checkbox toggles data['active'] and props() returns True
        aid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'active' in k
        )
        ax, ay, aw, ah = ctx.rects[aid]
        click_at(ctx, draw_ui, ax + aw * 0.5, ay + ah * 0.5)
        self.assertTrue(data['active'])
        self.assertTrue(changed[0])

        # Also works with plain Python objects and explicit keys subset
        class Obj:
            def __init__(self) -> None:
                self.a = 1
                self.b = 2.0
                self._priv = 99

        obj = Obj()
        ctx.build(lambda layout: layout.props(obj))
        obj_keys = {
            k[-1] for k in ctx.rects
            if isinstance(k, tuple) and 'prop' in k
        }
        self.assertEqual(obj_keys, {'a', 'b'})

    def test_canvas_embedded_widgets_pan_zoom_and_click_blocking(
        self,
    ) -> None:
        ctx, _ = make_headless_ui(500.0, 400.0)
        node = {'val': 0.5, 'flag': False}
        canvas_clicks = [0]
        btn_clicks = [0]
        cv_ref: dict[str, Any] = {'cv': None}

        def draw_ui(layout: Any) -> None:
            cv = layout.canvas(
                x=20.0, y=20.0, width=460.0, height=360.0, pan_zoom=True,
            )
            cv_ref['cv'] = cv
            if cv.left_pressed:
                canvas_clicks[0] += 1
            with cv.layout('n1', 40.0, 50.0, 140.0, order=24) as nl:
                nl.prop(node, 'flag', label='Active', widget='checkbox')
                if nl.button('Run'):
                    btn_clicks[0] += 1

        ctx.build(draw_ui)
        fid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'flag' in k
        )
        bid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'Run' in k
        )
        fx, fy, fw, fh = ctx.rects[fid]
        # Positioned at canvas (20, 20) + world (40, 50) = (60, 70)
        self.assertAlmostEqual(fx, 60.0)
        self.assertAlmostEqual(fy, 70.0)
        self.assertAlmostEqual(fw, 140.0)

        # Clicking embedded checkbox toggles value and blocks canvas press
        click_at(ctx, draw_ui, fx + fw * 0.5, fy + fh * 0.5)
        self.assertTrue(node['flag'])
        self.assertEqual(canvas_clicks[0], 0)

        # Clicking embedded button fires button and blocks canvas.left_pressed
        bx, by, bw, bh = ctx.rects[bid]
        click_at(ctx, draw_ui, bx + bw * 0.5, by + bh * 0.5)
        self.assertEqual(btn_clicks[0], 1)
        self.assertEqual(canvas_clicks[0], 0)

        # Clicking empty canvas area outside node widgets fires left_pressed
        click_at(ctx, draw_ui, 350.0, 300.0)
        self.assertEqual(canvas_clicks[0], 1)

        # Pan + zoom shifts and scales embedded widget rect
        cv_ref['cv'].pan_x = 30.0
        cv_ref['cv'].pan_y = 10.0
        cv_ref['cv'].zoom = 1.5
        ctx.build(draw_ui)
        fx2, fy2, fw2, fh2 = ctx.rects[fid]
        self.assertAlmostEqual(fx2, 20.0 + 40.0 * 1.5 + 30.0)
        self.assertAlmostEqual(fy2, 20.0 + 50.0 * 1.5 + 10.0)
        self.assertAlmostEqual(fw2, 140.0 * 1.5)
        self.assertGreater(fh2, fh * 1.3)

        # Zoom below min_zoom (0.4) suppresses embedded widgets cleanly
        cv_ref['cv'].zoom = 0.25
        ctx.build(draw_ui)
        self.assertNotIn(fid, ctx.rects)

        # Qt offscreen smoke render with embedded canvas widgets
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            return
        app = qt_mod.QtWidgets.QApplication.instance()
        if app is None:
            app = qt_mod.QtWidgets.QApplication([])
        w = qt_mod.PyggyWidget(draw_ui)
        w.resize(500, 400)
        w.grab()
        self.assertTrue(
            any(isinstance(k, tuple) and 'flag' in k for k in w.ui.rects),
        )

    def test_canvas_zoomed_table_and_color_wheel(self) -> None:
        """Zoomed canvas table row clicks and color wheel scale accurately"""
        ctx, _ = make_headless_ui(800.0, 600.0)
        state: dict[str, Any] = {
            'sel': 0,
            'rows': [
                {'name': 'sh010'},
                {'name': 'sh020'},
                {'name': 'sh030'},
            ],
            'gain': [1.0, 1.0, 1.0],
        }
        cv_ref: dict[str, Any] = {}

        def draw_ui(layout: pyggy.Layout) -> None:
            cv = layout.canvas(x=10, y=10, width=760, height=560)
            cv_ref['cv'] = cv
            with cv.layout('tbl_card', 20, 20, 260, order=20) as nl:
                nl.table(
                    state, 'sel', columns=['name'], rows=state['rows'],
                    height=160.0,
                )
            with cv.layout('wheel_card', 300, 20, 180, order=20) as nl:
                nl.prop(
                    state, 'gain', label='gain', widget='color',
                    expand=True, height=110,
                )

        ctx.build(draw_ui)
        cv_ref['cv'].zoom = 1.5
        ctx.build(draw_ui)

        tid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tid]
        row_h = ctx.rect_themes[tid]['row_height']
        self.assertAlmostEqual(row_h, ctx.theme['row_height'] * 1.5)
        # Click row index 2 (below scaled header + rows 0 and 1)
        pad = 2.0
        click_y = ty + pad + row_h + 2.5 * row_h
        click_at(ctx, draw_ui, tx + tw * 0.5, click_y)
        self.assertEqual(state['sel'], 2)

        wid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'gain' in k
        )
        _, _, _, wh = ctx.rects[wid]
        self.assertGreater(wh, 180.0)

    def test_scissor_sub_unit_scale_and_live_ui_scale_sync(self) -> None:
        """to_gl_scissor supports <1x scale and live ui_scale syncs pointer"""
        from pyggy import common as c_mod

        sx, sy, sw, sh = c_mod.to_gl_scissor(
            (100.0, 40.0, 200.0, 80.0), 400.0, 0.75,
        )
        self.assertEqual((sx, sy, sw, sh), (75, 210, 150, 60))

        ctx, _ = make_headless_ui(400.0, 300.0)
        ctx.theme['ui_scale'] = 0.75
        ctx.on_mouse_motion(100.0, 50.0, 0.0, 0.0)
        self.assertAlmostEqual(ctx.win_height, 300.0 / 0.75)
        self.assertAlmostEqual(ctx.mouse_y, ctx.win_height - 50.0)

    def test_escape_cancels_mouse_locked_drag(self) -> None:
        """Pressing Escape unlocks the pointer and clears active drag state"""
        from pyggy import common as c_mod

        ctx, _ = make_headless_ui(400.0, 300.0)
        ctx.set_mouse_lock(True)
        ctx.drag_state = {'id': 'd1', 'kind': 'num'}
        ctx.active_id = 'd1'
        handled = ctx.on_key_press(c_mod.KEY_ESCAPE, 0)
        self.assertTrue(handled)
        self.assertFalse(ctx._mouse_locked)
        self.assertIsNone(ctx.drag_state)
        self.assertIsNone(ctx.active_id)

    def test_props_slots_enum_separator_paste_and_dir_exports(self) -> None:
        """Layout.props handles __slots__, paste skips '---', dir lists API"""
        from dataclasses import dataclass
        import pyggy
        from pyggy import prop as p_mod

        self.assertIn('App', dir(pyggy))
        self.assertIn('Canvas', dir(pyggy))

        ok_sep, _ = p_mod.parse_prop_clipboard(
            '---', 'enum', 'a', items=['a', '---', 'b'],
        )
        self.assertFalse(ok_sep)

        @dataclass(slots=True)
        class SlotItem:
            name: str = 'hero'
            gain: float = 1.5

        ctx, _ = make_headless_ui(400.0, 300.0)
        slot_obj = SlotItem()
        ctx.build(lambda layout: layout.props(slot_obj))
        self.assertTrue(
            any(isinstance(k, tuple) and 'gain' in k for k in ctx.rects),
        )

    def test_table_dropdown_toggle_and_tree_divider_keyboard_nav(self) -> None:
        """Table dropdown toggles closed and tree divider hover keeps keys"""
        from pyggy import common as c_mod

        ctx, _ = make_headless_ui(420.0, 260.0)
        tstate: dict[str, Any] = {
            'sel': 0,
            'rows': [{'status': 'queued'}, {'status': 'done'}],
        }
        tcols = [{'key': 'status', 'items': ['queued', 'done']}]

        def draw_tbl(layout: Any) -> None:
            layout.table(
                tstate, 'sel', columns=tcols, rows=tstate['rows'],
                editable=True, height=160.0,
            )

        ctx.build(draw_tbl)
        tid = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'table' in k
        )
        tx, ty, tw, _ = ctx.rects[tid]
        row_h = ctx.theme['row_height']
        cx, cy = tx + tw - 12.0, ty + 2.0 + row_h + row_h * 0.5
        click_at(ctx, draw_tbl, cx, cy)
        self.assertIsNotNone(ctx.open_menu)
        click_at(ctx, draw_tbl, cx, cy)
        self.assertIsNone(ctx.open_menu)

        ctx2, _ = make_headless_ui(420.0, 260.0)
        tr_state: dict[str, Any] = {'sel': 'a'}
        nodes = [
            {'name': 'a', 'label': 'A', 'info': '1'},
            {'name': 'b', 'label': 'B', 'info': '2'},
        ]
        tr_cols = [('label', 'Name'), ('info', 'Info')]

        def draw_tr(layout: Any) -> None:
            layout.tree_view(
                tr_state, 'sel', nodes, columns=tr_cols,
                weights=[0.5, 0.5], height=160.0,
            )

        ctx2.build(draw_tr)
        tr_id = next(
            k for k in ctx2.rects if isinstance(k, tuple) and 'tree' in k
        )
        rx, ry, rw, _ = ctx2.rects[tr_id]
        ctx2.focused_id = tr_id
        ctx2.on_mouse_motion(
            rx + rw * 0.5, ctx2.win_height - (ry + 12.0), 0.0, 0.0,
        )
        ctx2.on_key_press(c_mod.KEY_DOWN, 0)
        ctx2.build(draw_tr)
        self.assertEqual(tr_state['sel'], 'b')


class TestErrorRecovery(unittest.TestCase):
    """User code errors must not leave the UI stuck, leaking, or crashing"""

    def test_error_restores_theme_and_clears_input(self) -> None:
        """A raising click fires once and keeps the unscaled theme"""
        ctx, _ = make_headless_ui(400.0, 400.0)
        state = {'sel': None}
        calls: list[int] = []

        def on_activate(idx: int, _item: Any) -> None:
            calls.append(idx)
            raise RuntimeError('boom')

        def draw_ui(layout: Any) -> None:
            cv = layout.canvas(x=0, y=0, width=380, height=380)
            cv.zoom = 2.0
            cv.layout('card', 5, 5, 100).list_view(
                state, 'sel', ['a', 'b'], on_activate=on_activate,
            )

        ctx.build(draw_ui)
        ctx.build(draw_ui)
        theme = ctx.theme
        wid = next(k for k in ctx.rects if 'list' in k)
        x, y, _, _ = ctx.rects[wid]
        ctx.on_mouse_press(x + 20.0, ctx.win_height - (y + 10.0), 1, 0)
        ctx.double_clicked = True
        with self.assertRaises(RuntimeError):
            ctx.build(draw_ui)
        self.assertIs(ctx.theme, theme)
        ctx.build(draw_ui)
        self.assertEqual(calls, [0])

    def test_popup_declared_before_open_call(self) -> None:
        """popup() may come before open_popup(); undeclared ones close"""
        ctx, _ = make_headless_ui(400.0, 300.0)
        state = {'open': True, 'declare': True, 'shown': 0}

        def draw_ui(layout: Any) -> None:
            if state['declare'] and (pop := layout.popup('p')):
                state['shown'] += 1
                pop.label('hello')
            if state['open']:
                state['open'] = False
                layout.open_popup('p')

        for _ in range(3):
            ctx.build(draw_ui)
        self.assertEqual(state['shown'], 2)
        state['declare'] = False
        ctx.build(draw_ui)
        self.assertIsNone(ctx.open_popup)

    def _paint(self, widget: Any) -> None:
        with self.assertRaises(RuntimeError):
            widget.paintEvent(None)

    def _qt_widget(self, draw_ui: Any) -> Any:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide not available')
        self._app = (
            qt_mod.QtWidgets.QApplication.instance()
            or qt_mod.QtWidgets.QApplication([])
        )
        widget = qt_mod.PyggyWidget(draw_ui)
        widget.resize(300, 200)
        widget.grab()
        return widget

    def test_qt_draws_again_after_draw_error(self) -> None:
        """One error in draw_ui does not freeze the Qt widget"""
        state = {'fail': False, 'draws': 0}

        def draw_ui(layout: Any) -> None:
            if state['fail']:
                raise RuntimeError('boom')
            state['draws'] += 1
            layout.label('ok')

        widget = self._qt_widget(draw_ui)
        state['fail'] = True
        self._paint(widget)
        state['fail'] = False
        before = state['draws']
        widget.grab()
        self.assertGreater(state['draws'], before)

    def test_qt_painter_ends_after_paint_error(self) -> None:
        """An error while painting still ends the QPainter"""
        from unittest import mock

        widget = self._qt_widget(lambda layout: layout.label('ok'))
        with mock.patch('pyggy.qt.QtGui.QPainter') as painter_cls:
            with mock.patch.object(
                widget._cache, 'paint', side_effect=RuntimeError('boom'),
            ):
                self._paint(widget)
        painter_cls.return_value.end.assert_called_once_with()


class TestInputEdgeCases(unittest.TestCase):
    """Drags, hidden editors, disabled drops, and word editing"""

    def test_slider_keeps_value_when_mouse_leaves(self) -> None:
        """Leaving the window during a drag does not move the slider"""
        ctx, _ = make_headless_ui(400.0, 300.0)
        data = {'v': 50.0}

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'v', widget='slider', min_val=0.0, max_val=100.0,
            )

        ctx.build(draw_ui)
        wid = next(k for k in ctx.rects if 'v' in k)
        x, y, w, h = ctx.rects[wid]
        gy = ctx.win_height - (y + h * 0.5)
        ctx.on_mouse_press(x + w * 0.7, gy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(x + w * 0.8, gy, w * 0.1, 0.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['v'], 80.0, delta=1.0)
        ctx.on_mouse_leave()
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['v'], 80.0, delta=1.0)
        ctx.on_mouse_release(x + w * 0.8, gy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_leave()
        self.assertEqual(ctx.mouse_x, -1.0)

    def test_number_kept_when_field_disappears(self) -> None:
        """A number being typed is committed when its field is hidden"""
        ctx, _ = make_headless_ui(400.0, 300.0)
        data = {'n': 1.0}
        state = {'show': True}

        def draw_ui(layout: Any) -> None:
            if state['show']:
                layout.prop(data, 'n')

        ctx.build(draw_ui)
        wid = next(k for k in ctx.rects if 'n' in k)
        x, y, w, h = ctx.rects[wid]
        click_at(ctx, draw_ui, x + w * 0.5, y + h * 0.5)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.focused_editor)
        ctx.focused_editor['bundle']['doc'].text = '7'
        state['show'] = False
        ctx.build(draw_ui)
        self.assertEqual(data['n'], 7.0)
        self.assertIsNone(ctx.focused_editor)

    def test_disabled_canvas_ignores_drops(self) -> None:
        """Only an enabled canvas receives dropped files"""
        for enabled in (True, False):
            ctx, _ = make_headless_ui(400.0, 300.0)
            got: list[str] = []

            def draw_ui(
                layout: Any,
                enabled: bool = enabled,
                got: list[str] = got,
            ) -> None:
                cv = layout.canvas(
                    x=0, y=0, width=300, height=200, enabled=enabled,
                )
                got.extend(cv.dropped_files())

            ctx.register_drop_zone()
            ctx.build(draw_ui)
            ctx.on_file_drop(50.0, 250.0, ['/tmp/a'])
            ctx.build(draw_ui)
            self.assertEqual(got, ['/tmp/a'] if enabled else [])

    def test_qt_word_editing_shortcuts(self) -> None:
        """Ctrl moves, selects, and deletes by word in Qt text fields"""
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        try:
            from pyggy import qt as qt_mod
        except ImportError:
            self.skipTest('PySide not available')
        self._app = (
            qt_mod.QtWidgets.QApplication.instance()
            or qt_mod.QtWidgets.QApplication([])
        )
        data = {'t': 'one two three'}
        widget = qt_mod.PyggyWidget(lambda layout: layout.prop(data, 't'))
        widget.resize(300, 200)
        widget.grab()
        ui = widget.ui
        wid = next(k for k in ui.rects if 't' in k)
        x, y, w, h = ui.rects[wid]
        gy = ui.win_height - (y + h * 0.5)
        ui.on_mouse_press(x + w - 6.0, gy, mouse.LEFT, 0)
        widget.grab()
        ui.on_mouse_release(x + w - 6.0, gy, mouse.LEFT, 0)
        widget.grab()
        caret = ui.focused_editor['bundle']['caret']
        caret.mark = None
        caret.position = len(data['t'])

        qt = qt_mod.QtCore.Qt
        ctrl = qt.KeyboardModifier.ControlModifier

        def press(name: str, mods: Any = ctrl) -> None:
            widget.keyPressEvent(
                qt_mod.QtGui.QKeyEvent(
                    qt_mod.QtCore.QEvent.Type.KeyPress,
                    getattr(qt.Key, name), mods,
                ),
            )

        press('Key_Left')
        self.assertEqual(caret.position, 8)
        press('Key_Left')
        self.assertEqual(caret.position, 4)
        press('Key_Right')
        self.assertEqual(caret.position, 8)
        press('Key_Backspace')
        self.assertEqual(data['t'], 'one three')
        press('Key_Home')
        self.assertEqual(caret.position, 0)
        press('Key_Delete')
        self.assertEqual(data['t'], 'three')
        press('Key_Right', ctrl | qt.KeyboardModifier.ShiftModifier)
        self.assertEqual((caret.mark, caret.position), (0, 5))
        # Ctrl+Delete at end of text must not delete backwards
        caret.mark = None
        caret.position = len(data['t'])
        press('Key_Delete')
        self.assertEqual(data['t'], 'three')
        # Empty selection (mark == position) still deletes the full word
        caret.mark = caret.position
        press('Key_Backspace')
        self.assertEqual(data['t'], '')

    def test_register_custom_vector_icon(self) -> None:
        """Custom icons registered via register_icon render in widgets"""
        from pyggy import icons

        name = '_test_custom_diamond'
        try:
            pyggy.register_icon(name, [
                [(0.0, -0.8), (0.8, 0.0), (0.0, 0.8), (-0.8, 0.0), (0.0, -0.8)],
            ])
            self.assertIn(name, icons.glyph_names)

            ctx, cache = make_headless_ui(240.0, 120.0)
            ctx.build(lambda layout: layout.button('Gem', icon=name))
            poly_entries = [
                entry for key, entry in cache.entries.items()
                if entry['kind'] == 'polyline' and 'ico' in str(key)
            ]
            self.assertEqual(len(poly_entries), 1)
            self.assertEqual(len(poly_entries[0]['state']['pts']), 5)

            with self.assertRaises(ValueError):
                pyggy.register_icon('', [[(0.0, 0.0), (1.0, 1.0)]])
            with self.assertRaises(ValueError):
                pyggy.register_icon(name, [[(0.0, 0.0)]])
        finally:
            icons._GLYPH_STROKES.pop(name, None)
            icons.glyph_names = tuple(icons._GLYPH_STROKES.keys())

    def test_color_wheel_double_click_and_delete_reset(self) -> None:
        """Double-click and Delete/Backspace reset color wheel and value bar"""
        from pyggy import common, widgets

        ctx, _ = make_headless_ui(320.0, 420.0)
        data: dict[str, Any] = {
            'hsv': [0.8, 0.2, 0.4],
            'off': [0.4, 0.1, 0.1],
            'note': 'keep',
        }
        del_hits: list[bool] = []

        def draw_ui(layout: Any) -> None:
            layout.prop(
                data, 'hsv', label='hsv', widget='color',
                expand=True, height=110.0,
            )
            layout.prop(
                data, 'off', label='off', widget='color',
                expand=True, height=110.0, wheel='offset',
            )
            layout.prop(data, 'note', label='note')
            if layout.shortcut('delete'):
                del_hits.append(True)

        ctx.build(draw_ui)
        row_h = ctx.theme['row_height']
        bw = ctx.theme['border_width']
        hsv_rect = next(r for k, r in ctx.rects.items() if "'hsv'" in str(k))
        off_rect = next(r for k, r in ctx.rects.items() if "'off'" in str(k))
        _, hsv_w, hsv_v, _, _ = widgets._color_picker_rects(
            hsv_rect, 3, 'hsv', row_h, bw, wheel_h=110.0,
        )
        _, off_w, off_v, _, _ = widgets._color_picker_rects(
            off_rect, 3, 'off', row_h, bw, wheel_h=110.0,
        )

        def center(
            r: tuple[float, float, float, float],
        ) -> tuple[float, float]:
            return (r[0] + r[2] * 0.5, r[1] + r[3] * 0.5)

        def dbl_click(x: float, y: float) -> None:
            gy = ctx.win_height - y
            ctx.on_mouse_press(x, gy, mouse.LEFT, 0)
            ctx.build(draw_ui)
            ctx.on_mouse_release(x, gy, mouse.LEFT, 0)
            ctx.build(draw_ui)
            ctx.on_mouse_press(x, gy, mouse.LEFT, 0)
            ctx.build(draw_ui)
            self.assertIsNone(ctx.active_id)
            ctx.on_mouse_release(x, gy, mouse.LEFT, 0)
            ctx.build(draw_ui)

        # Double-click HSV wheel rim resets saturation, preserving v=0.8
        dbl_click(hsv_w[0] + hsv_w[2] * 0.8, hsv_w[1] + hsv_w[3] * 0.5)
        self.assertEqual(data['hsv'], [0.8, 0.8, 0.8])

        # Hover HSV wheel + Delete resets saturation, preserving v
        data['hsv'] = [0.6, 0.15, 0.3]
        ctx.build(draw_ui)
        hx, hy = center(hsv_w)
        ctx.on_mouse_motion(hx, ctx.win_height - hy, 0.0, 0.0)
        ctx.on_key_press(common.KEY_DELETE, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['hsv'], [0.6, 0.6, 0.6])
        self.assertEqual(del_hits, [])

        # Hover HSV value bar + Backspace resets v to 1.0, keeping hue/sat
        data['hsv'] = [0.5, 0.25, 0.1]
        ctx.build(draw_ui)
        vx, vy = center(hsv_v)
        ctx.on_mouse_motion(vx, ctx.win_height - vy, 0.0, 0.0)
        ctx.on_key_press(common.KEY_BACKSPACE, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(data['hsv'][0], 1.0, places=3)
        self.assertAlmostEqual(data['hsv'][1], 0.5, places=3)
        self.assertAlmostEqual(data['hsv'][2], 0.2, places=3)

        # Double-click offset wheel resets shift, keeping master mean (0.2)
        dbl_click(off_w[0] + off_w[2] * 0.8, off_w[1] + off_w[3] * 0.5)
        for ch in data['off']:
            self.assertAlmostEqual(ch, 0.2, places=3)

        # Hover offset wheel + Delete resets shift, keeping mean
        data['off'] = [0.25, -0.05, 0.1]
        ctx.build(draw_ui)
        ox, oy = center(off_w)
        ctx.on_mouse_motion(ox, ctx.win_height - oy, 0.0, 0.0)
        ctx.on_key_press(common.KEY_DELETE, 0)
        ctx.build(draw_ui)
        for ch in data['off']:
            self.assertAlmostEqual(ch, 0.1, places=3)

        # Hover offset value bar + Delete resets mean to 0.0, keeping shift
        data['off'] = [0.3, 0.0, 0.0]
        ctx.build(draw_ui)
        ovx, ovy = center(off_v)
        ctx.on_mouse_motion(ovx, ctx.win_height - ovy, 0.0, 0.0)
        ctx.on_key_press(common.KEY_DELETE, 0)
        ctx.build(draw_ui)
        self.assertAlmostEqual(sum(data['off']) / 3.0, 0.0, places=3)
        self.assertGreater(data['off'][0], 0.15)

        # Outside wheel/bar, Delete passes through to layout.shortcut('delete')
        data['hsv'] = [0.8, 0.2, 0.4]
        ctx.on_mouse_motion(2.0, ctx.win_height - 2.0, 0.0, 0.0)
        ctx.on_key_press(common.KEY_DELETE, 0)
        ctx.build(draw_ui)
        self.assertEqual(data['hsv'], [0.8, 0.2, 0.4])
        self.assertEqual(del_hits, [True])

    def test_prop_default_hover_reset(self) -> None:
        """Hovering a prop with default= resets it on Delete or Backspace"""
        from pyggy import common

        ctx, _ = make_headless_ui(320.0, 320.0)
        default_vec = [0.0, 1.0, 2.0]
        data: dict[str, Any] = {
            'speed': 4.5,
            'active': True,
            'pos': [9.0, 8.0, 7.0],
            'rot': (10.0, 20.0, 30.0),
            'mode': 'step',
            'locked': 5.0,
            'plain': 9.0,
        }
        changed_keys: list[str] = []
        del_hits: list[bool] = []

        def draw_ui(layout: Any) -> None:
            if layout.prop(
                data, 'speed', widget='slider', min_val=0.0, max_val=10.0,
                default=1.0,
            ):
                changed_keys.append('speed')
            if layout.prop(data, 'active', widget='checkbox', default=False):
                changed_keys.append('active')
            if layout.prop(data, 'pos', default=default_vec):
                changed_keys.append('pos')
            if layout.prop(data, 'rot', default=[0.0, 0.0, 0.0]):
                changed_keys.append('rot')
            if layout.props(
                data,
                keys=['mode'],
                specs={
                    'mode': {
                        'widget': 'enum',
                        'items': ['linear', 'bezier', 'step'],
                        'default': 'linear',
                    },
                },
            ):
                changed_keys.append('mode')
            if layout.prop(data, 'locked', default=0.0, enabled=False):
                changed_keys.append('locked')
            layout.prop(data, 'plain')
            if layout.shortcut('delete'):
                del_hits.append(True)

        ctx.build(draw_ui)

        def hover_key(prop_name: str, key_sym: int) -> None:
            rect = next(
                r for k, r in ctx.rects.items()
                if isinstance(k, tuple) and k[-1] == prop_name
            )
            cx = rect[0] + rect[2] * 0.5
            cy = rect[1] + rect[3] * 0.5
            ctx.on_mouse_motion(cx, ctx.win_height - cy, 0.0, 0.0)
            ctx.on_key_press(key_sym, 0)
            ctx.build(draw_ui)

        # Slider resets on Delete
        hover_key('speed', common.KEY_DELETE)
        self.assertEqual(data['speed'], 1.0)
        self.assertEqual(changed_keys, ['speed'])
        self.assertEqual(del_hits, [])

        # Checkbox resets to False on Backspace
        hover_key('active', common.KEY_BACKSPACE)
        self.assertIs(data['active'], False)
        self.assertEqual(changed_keys[-1], 'active')

        # List vec clones default list without aliasing caller's list
        hover_key('pos', common.KEY_DELETE)
        self.assertEqual(data['pos'], [0.0, 1.0, 2.0])
        self.assertIsNot(data['pos'], default_vec)

        # Tuple vec preserves tuple container type
        hover_key('rot', common.KEY_BACKSPACE)
        self.assertEqual(data['rot'], (0.0, 0.0, 0.0))
        self.assertIsInstance(data['rot'], tuple)

        # Works via layout.props(..., specs={'mode': {..., 'default': ...}})
        hover_key('mode', common.KEY_DELETE)
        self.assertEqual(data['mode'], 'linear')
        self.assertEqual(changed_keys[-1], 'mode')

        # Disabled prop does not reset
        hover_key('locked', common.KEY_DELETE)
        self.assertEqual(data['locked'], 5.0)
        self.assertEqual(del_hits, [True])

        # Prop without default leaves Delete unconsumed for shortcuts
        del_hits.clear()
        hover_key('plain', common.KEY_DELETE)
        self.assertEqual(data['plain'], 9.0)
        self.assertEqual(del_hits, [True])

    def test_internal_drag_source_and_drop_target(self) -> None:
        """Internal drag_source and drop_target reorder, filter, and cancel"""
        from pyggy import common

        ctx, cache = make_headless_ui(420.0, 320.0)
        items = ['alpha', 'beta', 'gamma']
        clicks: list[str] = []
        canvas_drops: list[tuple[Any, tuple[float, float]]] = []
        box_drops: list[Any] = []
        dragged_flags: list[str] = []
        btn_ids: list[Any] = []

        def draw_ui(layout: Any) -> None:
            dragged_flags.clear()
            btn_ids.clear()
            cols = layout.row(weights=[0.45, 0.55])
            left = cols.column()
            for idx, name in enumerate(list(items)):
                if left.button(name):
                    clicks.append(name)
                btn_ids.append(left._last_widget_id)
                if left.drag_source(idx, kind='row', label=name):
                    dragged_flags.append(name)
                src = left.drop_target('row')
                if src is not None and src != idx:
                    items.insert(idx, items.pop(src))

            left.button('tag')
            btn_ids.append(left._last_widget_id)
            left.drag_source('tag_payload', kind='tag', label='Tag')

            right = cols.column()
            drop_box = right.box()
            got = drop_box.drop_target(('row', 'tag'))
            if got is not None:
                box_drops.append(got)
            drop_box.label('drop box')

            cv = right.canvas(height=120.0, pan_zoom=True)
            cv_got = cv.drop_target('row')
            if cv_got is not None:
                canvas_drops.append((cv_got, cv.mouse_world))

        ctx.build(draw_ui)

        def rect_center(wid: Any) -> tuple[float, float]:
            r = ctx.rects[wid]
            return (r[0] + r[2] * 0.5, r[1] + r[3] * 0.5)

        # 1. Normal short click (<5px) clicks button without starting DnD
        ax, ay = rect_center(btn_ids[0])
        ctx.on_mouse_press(ax, ctx.win_height - ay, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(ax, ctx.win_height - ay, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(clicks, ['alpha'])
        self.assertEqual(items, ['alpha', 'beta', 'gamma'])
        self.assertIsNone(ctx.dnd)

        # 2. Drag row 0 ('alpha') onto row 2 ('gamma') -> reorders, no click
        clicks.clear()
        gx, gy = rect_center(btn_ids[2])
        ctx.on_mouse_press(ax, ctx.win_height - ay, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            gx, ctx.win_height - gy, gx - ax, ay - gy, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.dnd)
        self.assertEqual(dragged_flags, ['alpha'])
        self.assertEqual(ctx.cursor, 'hand')
        self.assertIn(('dnd', 'target'), cache.entries)
        self.assertIn(('dnd', 'bg'), cache.entries)
        ctx.on_mouse_release(gx, ctx.win_height - gy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(items, ['beta', 'gamma', 'alpha'])
        self.assertEqual(clicks, [])
        self.assertIsNone(ctx.dnd)
        self.assertTrue(ctx.needs_redraw)
        # Follow-up redraw paints the reordered buttons and updates rects
        ctx.build(draw_ui)

        # 3. Drag upward: row 2 ('alpha') back onto row 0 ('beta')
        ax2, ay2 = rect_center(btn_ids[2])
        tx0, ty0 = rect_center(btn_ids[0])
        ctx.on_mouse_press(ax2, ctx.win_height - ay2, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            tx0, ctx.win_height - ty0, tx0 - ax2, ay2 - ty0, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(tx0, ctx.win_height - ty0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(items, ['alpha', 'beta', 'gamma'])

        # 4. Accept filter: 'tag' drops into box (('row', 'tag')) not canvas
        tag_x, tag_y = rect_center(btn_ids[3])
        cv_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'canvas' in k
        )
        cx, cy = rect_center(cv_id)
        ctx.on_mouse_press(tag_x, ctx.win_height - tag_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            cx, ctx.win_height - cy, cx - tag_x, tag_y - cy, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertIsNone(ctx._dnd_hover_rect)
        ctx.on_mouse_release(cx, ctx.win_height - cy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(canvas_drops, [])

        # Drop 'tag' into container drop_box
        box_id = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'box' in k
        )
        bx, by = rect_center(box_id)
        ctx.on_mouse_press(tag_x, ctx.win_height - tag_y, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            bx, ctx.win_height - by, bx - tag_x, tag_y - by, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(bx, ctx.win_height - by, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(box_drops, ['tag_payload'])

        # 5. Drop 'row' onto Canvas delivers payload + world coords
        ctx.on_mouse_press(ax, ctx.win_height - ay, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            cx, ctx.win_height - cy, cx - ax, ay - cy, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertIsNone(ctx.canvas_left_id)
        ctx.on_mouse_release(cx, ctx.win_height - cy, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(len(canvas_drops), 1)
        self.assertEqual(canvas_drops[0][0], 0)

        # 6. Escape cancels active drag before release
        ctx.on_mouse_press(ax, ctx.win_height - ay, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            bx, ctx.win_height - by, bx - ax, ay - by, mouse.LEFT, 0,
        )
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.dnd)
        ctx.on_key_press(common.KEY_ESCAPE, 0)
        ctx.build(draw_ui)
        self.assertIsNone(ctx.dnd)
        ctx.on_mouse_release(bx, ctx.win_height - by, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(box_drops, ['tag_payload'])

    def test_nested_aligned_rows_in_stretch_toolbar(self) -> None:
        ctx, _ = make_headless_ui(800.0, 120.0)

        def draw_ui(layout: Any) -> None:
            bar = layout.row()
            left_group = bar.row(align=True)
            left_group.button('render all', width=90.0)
            left_group.button('re-render', width=85.0)
            bar.stretch()
            right_group = bar.row(align=True)
            right_group.button('open', width=65.0)
            right_group.button('save exr', width=80.0)

        ctx.build(draw_ui)
        rects = {
            k[-1]: r
            for k, r in ctx.rects.items()
            if isinstance(k, tuple) and 'btn' in k
        }
        self.assertAlmostEqual(rects['render all'][2], 90.0, places=1)
        self.assertAlmostEqual(rects['re-render'][2], 85.0, places=1)
        self.assertAlmostEqual(rects['open'][2], 65.0, places=1)
        self.assertAlmostEqual(rects['save exr'][2], 80.0, places=1)
        # Left group sits on the left, right group sits on the right
        self.assertGreater(rects['open'][0], rects['re-render'][0] + 300.0)

    def test_dropdown_expands_popup_and_truncates_long_label(self) -> None:
        ctx, fake = make_headless_ui(600.0, 260.0)
        long_item = 'ACES 2.0 - Reference Gamut Compression'
        data = {'look': long_item}

        def draw_ui(layout: Any) -> None:
            bar = layout.row()
            bar.prop(
                data,
                'look',
                label='',
                widget='enum',
                items=['None', long_item],
                width=100.0,
            )
            bar.stretch()

        ctx.build(draw_ui)
        dd_key = next(
            k for k in ctx.rects if isinstance(k, tuple) and 'prop' in k
        )
        dx, dy, dw, dh = ctx.rects[dd_key]
        self.assertAlmostEqual(dw, 100.0, places=1)
        # Closed button truncates long text instead of overflowing
        lbl_texts = [
            entry['state']['text']
            for k, entry in fake.entries.items()
            if isinstance(k, tuple) and 'dd_lbl' in str(k)
        ]
        self.assertTrue(lbl_texts and lbl_texts[-1].endswith('..'))

        # Opening dropdown widens popup beyond narrow button width
        click_at(ctx, draw_ui, dx + dw * 0.5, dy + dh * 0.5)
        self.assertIsNotNone(ctx.overlay_rect)
        assert ctx.overlay_rect is not None
        self.assertGreater(ctx.overlay_rect[2], dw + 80.0)

        # Without explicit width, enum auto-sizes to its active label; width='max' sizes to longest item
        short_data = {'mode': 'rgb'}
        long_data = {'look': 'None'}
        ctx2, _ = make_headless_ui(600.0, 120.0)

        def draw_auto(layout: Any) -> None:
            bar = layout.row()
            bar.prop(short_data, 'mode', label='', widget='enum', items=['rgb', 'luma'], width='auto')
            bar.prop(long_data, 'look', label='', widget='enum', items=['None', 'AgX - Medium High Contrast'], width='max')
            bar.stretch()

        ctx2.build(draw_auto)
        prop_rects = {
            k[-1]: r for k, r in ctx2.rects.items()
            if isinstance(k, tuple) and 'prop' in k
        }
        self.assertLess(prop_rects['mode'][2], 80.0)
        self.assertGreater(prop_rects['look'][2], 140.0)


if __name__ == '__main__':
    unittest.main()
