"""Color wheel demo: inline lift/gamma/gain wheels and popup swatches."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def main() -> None:
    """Launch a color-grading demo with inline wheels and popup swatches."""
    app_data: dict[str, Any] = {
        'offset': [-0.05, 0.0, 0.08],
        'lift': [0.25, 0.35, 0.55],
        'gamma': [0.92, 0.62, 0.45],
        'gain': [1.40, 1.10, 0.85],
        'tint': [0.30, 0.72, 0.88, 0.85],
        'bg': [0.14, 0.14, 0.14, 1.0],
    }

    def draw_ui(layout: pyggy.Layout) -> None:
        if p := layout.panel('color grade (inline wheels)'):
            p.label(
                'drag wheel for hue/sat, drag vertical bar up/down for '
                'infinite hdr value (shift = fine, double-click = reset)',
                muted=True,
            )
            cols = p.row()
            cols.prop(
                app_data, 'offset', label='offset (negative ok)',
                widget='color', expand=True, height=132, wheel='offset',
            )
            cols.prop(
                app_data, 'lift', label='lift', widget='color',
                expand=True, height=132,
            )
            cols.prop(
                app_data, 'gamma', label='gamma', widget='color',
                expand=True, height=132,
            )
            cols.prop(
                app_data, 'gain', label='gain (hdr)', widget='color',
                expand=True, height=132,
            )

        if p := layout.panel('color swatches (click for wheel popup)'):
            p.prop(app_data, 'tint', label='tint rgba', widget='color')
            p.prop(app_data, 'bg', label='background', widget='color')

        if p := layout.panel('colored buttons (text color follows luminance)'):
            btns = p.row()
            btns.button('grade', color=(0.0, 0.0, 0.41))
            btns.button('luminance', color=(0.0, 0.31, 0.0))
            btns.button('mask', color=(0.14, 0.14, 0.14))
            btns.button('bokeh+', color=(0.88, 0.97, 0.0))
            btns.button('tint', color=app_data['tint'][:3])
            btns.button(
                'custom text', color=(0.55, 0.12, 0.12),
                text_color=(1.0, 0.85, 0.3),
            )

        layout.stretch()
        bar = layout.row(align=True)
        bar.stretch()
        if bar.button('reset'):
            app_data['offset'] = [-0.05, 0.0, 0.08]
            app_data['lift'] = [0.25, 0.35, 0.55]
            app_data['gamma'] = [0.92, 0.62, 0.45]
            app_data['gain'] = [1.40, 1.10, 0.85]
            app_data['tint'] = [0.30, 0.72, 0.88, 0.85]

    pyggy.run(
        draw_ui,
        title='pyggy - color wheel',
        width=860,
        height=470,
    )


if __name__ == '__main__':
    main()
