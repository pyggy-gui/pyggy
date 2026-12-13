"""Headless unit tests for custom clipped 2D Canvas."""

import sys
import unittest
from pathlib import Path
from typing import Any

import pyglet

pyglet.options['shadow_window'] = False

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyglet.window import key, mouse  # noqa: E402

from tests.test_core import make_headless_ui  # noqa: E402


class TestCanvas(unittest.TestCase):
    """Verify Canvas transforms, pan/zoom, clipping, events, and draw ops."""

    def test_canvas_pan_zoom_and_cursor_anchoring(self) -> None:
        ctx, fake = make_headless_ui(800.0, 600.0)
        captured: dict[str, Any] = {}

        def draw_ui(layout: Any) -> None:
            with layout.canvas(x=100, y=50, width=500, height=400) as cv:
                captured['cv'] = cv
                cv.draw_grid(step=40.0)
                cv.draw_rect(
                    'box', 10.0, 20.0, 80.0, 40.0, (0.35, 0.35, 0.35, 1.0),
                )
                cv.draw_circle('dot', 50.0, 40.0, 6.0, (0.86, 0.86, 0.86, 1.0))
                cv.draw_bezier(
                    'curve', 0.0, 0.0, 120.0, 80.0, (0.78, 0.78, 0.78, 1.0),
                )
                cv.draw_text('lbl', 'Node', 20.0, 30.0)

        ctx.build(draw_ui)
        cv = captured['cv']
        self.assertEqual(cv.rect, (100.0, 50.0, 500.0, 400.0))
        self.assertAlmostEqual(cv.zoom, 1.0)
        self.assertGreater(len(fake.scissors), 0)
        self.assertGreater(len(fake.entries), 10)

        # Middle-mouse drag inside canvas pans by (+30, +20) Top-Left
        mx, my_tl = 250.0, 200.0
        my_gl = ctx.win_height - my_tl
        ctx.on_mouse_press(mx, my_gl, mouse.MIDDLE, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            mx + 30.0, my_gl - 20.0, 30.0, -20.0, mouse.MIDDLE, 0,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(mx + 30.0, my_gl - 20.0, mouse.MIDDLE, 0)
        ctx.build(draw_ui)

        cv = captured['cv']
        self.assertAlmostEqual(cv.pan_x, 30.0)
        self.assertAlmostEqual(cv.pan_y, 20.0)

        # Zoom centered on cursor keeps world point under cursor fixed
        lx, ly = 180.0, 170.0
        wx_before, wy_before = cv.local_to_world(lx, ly)
        ctx.on_mouse_scroll(
            100.0 + lx, ctx.win_height - (50.0 + ly), 0.0, 2.0,
        )
        ctx.build(draw_ui)
        cv = captured['cv']
        self.assertGreater(cv.zoom, 1.2)
        wx_after, wy_after = cv.local_to_world(lx, ly)
        self.assertAlmostEqual(wx_before, wx_after, places=4)
        self.assertAlmostEqual(wy_before, wy_after, places=4)

        # Reset view restores defaults
        cv.reset_view()
        self.assertAlmostEqual(cv.pan_x, 0.0)
        self.assertAlmostEqual(cv.pan_y, 0.0)
        self.assertAlmostEqual(cv.zoom, 1.0)

    def test_canvas_filtered_events_and_overlay_blocking(self) -> None:
        ctx, _ = make_headless_ui(600.0, 500.0)
        node = {'x': 20.0, 'y': 30.0, 'dragging': False}
        events: list[str] = []

        def draw_ui(layout: Any) -> None:
            cv = layout.canvas(x=100, y=50, width=400, height=300)
            if cv.left_pressed and cv.hit_world_rect(
                node['x'], node['y'], 100.0, 60.0,
            ):
                node['dragging'] = True
                events.append('press')
            if cv.left_dragging and node['dragging']:
                dx, dy = cv.delta_world
                node['x'] += dx
                node['y'] += dy
            if cv.left_released and node['dragging']:
                node['dragging'] = False
                events.append('release')
            if cv.right_pressed:
                events.append('right')
            layout.context_menu(['Add'])

        ctx.build(draw_ui)
        # Click outside canvas (x=20, y_tl=20) must NOT trigger press
        ctx.on_mouse_press(20.0, ctx.win_height - 20.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(20.0, ctx.win_height - 20.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(events, [])

        # Drag node inside canvas by (+40, +15)
        sx, sy_tl = 140.0, 100.0
        sy_gl = ctx.win_height - sy_tl
        ctx.on_mouse_press(sx, sy_gl, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(sx + 40.0, sy_gl - 15.0, 40.0, -15.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        ctx.on_mouse_release(sx + 40.0, sy_gl - 15.0, mouse.LEFT, 0)
        ctx.build(draw_ui)
        self.assertEqual(events, ['press', 'release'])
        self.assertAlmostEqual(node['x'], 60.0)
        self.assertAlmostEqual(node['y'], 45.0)

        # Alt+Left drag pans without triggering node drag
        ctx.on_mouse_press(sx, sy_gl, mouse.LEFT, key.MOD_ALT)
        ctx.build(draw_ui)
        ctx.on_mouse_drag(
            sx + 20.0, sy_gl, 20.0, 0.0, mouse.LEFT, key.MOD_ALT,
        )
        ctx.build(draw_ui)
        ctx.on_mouse_release(sx + 20.0, sy_gl, mouse.LEFT, key.MOD_ALT)
        ctx.build(draw_ui)
        self.assertEqual(events, ['press', 'release'])

        # Right-click opens context menu and blocks canvas hover while open
        ctx.on_mouse_press(200.0, ctx.win_height - 150.0, mouse.RIGHT, 0)
        ctx.build(draw_ui)
        self.assertIsNotNone(ctx.open_menu)
        self.assertIn('right', events)


if __name__ == '__main__':
    unittest.main()
