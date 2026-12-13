"""Interactive 1D timeline demo built purely on pyggy.Canvas."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

DEFAULT_STRIP_COLOR = (0.70, 0.20, 1.00, 0.35)


def main() -> None:
    """Launch a zoomable, scrubbable frame timeline with colored intervals."""
    app_data: dict[str, Any] = {
        'start': 1,
        'end': 300,
        'current': 95,
        'ranges': [
            {'range': [10, 80], 'color': (0.70, 0.20, 1.00, 0.35),
             'name': 'anim'},
            {'range': [65, 160], 'color': (0.10, 0.90, 0.50, 0.35),
             'name': 'fx'},
            {'range': [185, 275], 'color': (0.85, 0.25, 0.25, 0.35),
             'name': 'lighting'},
        ],
    }
    view: dict[str, float] = {'zoom': 1.0, 'pan': 0.0}
    theme = pyggy.make_theme()

    def draw_ui(layout: pyggy.Layout) -> None:
        if app_data['end'] <= app_data['start']:
            app_data['end'] = app_data['start'] + 1
        s_val = int(app_data['start'])
        e_val = int(app_data['end'])
        app_data['current'] = max(s_val, min(e_val, int(app_data['current'])))

        # Keyboard frame stepping
        if layout.shortcut('left'):
            app_data['current'] = max(s_val, app_data['current'] - 1)
        if layout.shortcut('right'):
            app_data['current'] = min(e_val, app_data['current'] + 1)
        if layout.shortcut('home'):
            app_data['current'] = s_val
        if layout.shortcut('end'):
            app_data['current'] = e_val
        if layout.shortcut('f'):
            view['zoom'] = 1.0
            view['pan'] = 0.0

        # Synchronized start / current / end controls
        top = layout.row(align=True)
        top.prop(app_data, 'start', label='start', min_val=0, max_val=999999)
        top.prop(
            app_data, 'current', label='current',
            min_val=s_val, max_val=e_val,
        )
        top.prop(
            app_data, 'end', label='end', min_val=s_val + 1, max_val=999999,
        )

        # Interactive 1D timeline canvas
        cv = layout.canvas(height=120, pan_zoom=False)
        pad_x = 18.0
        span = max(1, e_val - s_val)
        base_w = max(1.0, cv.width - 2.0 * pad_x)
        tl_w = base_w * view['zoom']

        def frame_to_x(frame: float) -> float:
            return pad_x + ((frame - s_val) / span) * tl_w - view['pan']

        def x_to_frame(lx: float) -> int:
            ratio = (lx + view['pan'] - pad_x) / max(1.0, tl_w)
            return max(s_val, min(e_val, int(round(s_val + ratio * span))))

        # Horizontal zoom on wheel (anchored on current frame)
        if cv.hovered and cv.scroll_y != 0.0:
            factor = 1.2 if cv.scroll_y > 0.0 else 1.0 / 1.2
            new_zoom = max(0.5, min(8.0, view['zoom'] * factor))
            if new_zoom != view['zoom']:
                cur_ratio = (app_data['current'] - s_val) / span
                view['zoom'] = new_zoom
                tl_w = base_w * view['zoom']
                cur_pos = pad_x + cur_ratio * tl_w
                max_pan = max(0.0, tl_w - base_w)
                view['pan'] = max(
                    0.0, min(max_pan, cur_pos - cv.width * 0.5),
                )

        # Middle-drag horizontal pan
        if cv.hovered and cv.ui.middle_down and cv.delta_local[0] != 0.0:
            max_pan = max(0.0, tl_w - base_w)
            view['pan'] = max(
                0.0, min(max_pan, view['pan'] - cv.delta_local[0]),
            )

        # Left-click or drag to scrub current frame
        if cv.left_pressed or cv.left_dragging:
            app_data['current'] = x_to_frame(cv.mouse_local[0])

        tl_y = cv.height * 0.54
        strip_h = 22.0
        muted = theme['text_muted']

        # Baseline + ticks
        cv.draw_line(
            'axis', frame_to_x(s_val), tl_y, frame_to_x(e_val), tl_y,
            color=theme['separator'], thickness=1.0, order=5, space='local',
        )
        num_ticks = max(4, min(40, int(tl_w / 72.0)))
        for idx in range(num_ticks + 1):
            frac = idx / num_ticks
            tick_f = int(round(s_val + frac * span))
            tx = frame_to_x(tick_f)
            if tx < -20.0 or tx > cv.width + 20.0:
                continue
            cv.draw_line(
                ('tk', idx), tx, tl_y - 5.0, tx, tl_y + 5.0,
                color=muted, thickness=1.0, order=6, space='local',
            )
            cv.draw_text(
                ('tkl', idx), str(tick_f), tx, tl_y + 18.0,
                color=muted, align='center', size=8.0, order=8, space='local',
            )

        # Colored interval strips
        for idx, item in enumerate(app_data['ranges']):
            r0, r1 = item['range']
            if r1 <= r0:
                continue
            x0, x1 = frame_to_x(r0), frame_to_x(r1)
            col = item.get('color') or DEFAULT_STRIP_COLOR
            cv.draw_rect(
                ('strip', idx), x0, tl_y - strip_h * 0.5,
                max(2.0, x1 - x0), strip_h,
                color=col, radius=3.0, order=12, space='local',
            )
            name = item.get('name') or ''
            if name:
                lbl_col = (
                    min(1.0, col[0] * 1.6),
                    min(1.0, col[1] * 1.6),
                    min(1.0, col[2] * 1.6),
                    1.0,
                )
                cv.draw_text(
                    ('sn', idx), name, x0 + 4.0, tl_y - strip_h * 0.5 - 9.0,
                    color=lbl_col, align='left', size=8.5, order=14,
                    space='local',
                )

        # Current frame playhead
        cur_x = frame_to_x(app_data['current'])
        cv.draw_line(
            'playhead', cur_x, tl_y - 20.0, cur_x, tl_y + 20.0,
            color=theme['text_active'], thickness=2.0, order=20, space='local',
        )
        cv.draw_text(
            'cur_lbl', str(app_data['current']), cur_x, tl_y - 31.0,
            color=theme['text_active'], align='center', size=9.0, order=22,
            space='local',
        )

        # Footer controls
        layout.stretch()
        bar = layout.row(align=True)
        bar.label(
            f"zoom {int(round(view['zoom'] * 100))}%  -  "
            'wheel: zoom, drag: scrub, arrows: step, f: reset',
            muted=True,
        )
        bar.stretch()
        if bar.button('add range'):
            c = app_data['current']
            app_data['ranges'].append({
                'range': [c, min(e_val, c + 25)],
                'color': (0.30, 0.65, 0.95, 0.35),
                'name': f"r{len(app_data['ranges']) + 1}",
            })
        if bar.button('clear'):
            app_data['ranges'].clear()
        if bar.button('reset view'):
            view['zoom'] = 1.0
            view['pan'] = 0.0

    pyggy.run(
        draw_ui,
        title='pyggy - timeline',
        width=760,
        height=200,
        theme=theme,
    )


if __name__ == '__main__':
    main()
