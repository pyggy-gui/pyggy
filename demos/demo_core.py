"""Core widgets demo showcasing pyggy's flat immediate-mode layout API."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


class RenderConfig:
    """Plain Python object to demonstrate agnostic prop binding."""

    def __init__(self) -> None:
        self.samples = 64
        self.exposure = 1.0
        self.gamma = 2.2
        self.denoise = True
        self.engine = 'raytrace'


def make_default_data() -> dict[str, object]:
    """Return a fresh, 100% JSON-serializable application state dict."""
    return {
        'title': 'untitled project',
        'speed': 1.5,
        'frames': 120,
        'progress': 0.42,
        'enabled': True,
        'auto_save': False,
        'mode': 'linear',
        'quality': 'high',
    }


def main() -> None:
    """Launch the core widgets demo with an externally editable theme."""
    app_data = make_default_data()
    render_cfg = RenderConfig()
    theme = pyggy.make_theme()
    status = {'message': 'ready (0% idle cpu event-driven loop)'}
    app_ref: dict[str, pyggy.App | None] = {'app': None}

    def set_preset(
        accent: tuple[int, int, int, int],
        accent_hot: tuple[int, int, int, int],
        fill: tuple[int, int, int, int],
        fg: tuple[int, int, int, int],
        name: str,
    ) -> None:
        theme.update({
            'accent': accent,
            'accent_hot': accent_hot,
            'overlay_hot': accent,
            'focus_border': accent,
            'slider_fill': fill,
            'progress_fill': fill,
            'text_on_accent': fg,
        })
        status['message'] = f'switched live theme preset to {name}.'

    def draw_ui(layout: pyggy.Layout) -> None:
        cols = layout.row()
        left, right = cols.column(), cols.column()

        # --- Left column: dict-bound application data ---
        if p := left.panel('project settings'):
            p.prop(app_data, 'title', label='name')

            col = p.column(align=True)
            col.prop(
                app_data, 'speed', widget='slider', min_val=0.0, max_val=10.0,
            )
            col.prop(
                app_data, 'frames', label='frame count',
                min_val=1, max_val=1000, step=1,
            )

            p.separator()
            row = p.row()
            row.prop(app_data, 'enabled')
            row.prop(app_data, 'auto_save', widget='checkbox')

            p.separator()
            p.prop(
                app_data, 'mode', label='interpolation', widget='enum',
                items=['linear', 'bezier', 'step'], expand=True,
            )
            p.prop(
                app_data, 'quality', widget='enum',
                items=['low', 'medium', 'high', 'ultra'],
            )

        if p := left.panel('progress & actions'):
            col = p.column(align=True)
            col.prop(
                app_data, 'progress', label='completion',
                widget='slider', min_val=0.0, max_val=1.0,
            )
            col.progress_bar(float(app_data['progress']))

            p.separator()
            bar = p.row(align=True)
            if bar.button('step +10%'):
                cur = float(app_data['progress'])
                app_data['progress'] = min(1.0, cur + 0.1)
                status['message'] = 'incremented progress by 10%.'
            if bar.button('reset'):
                app_data.clear()
                app_data.update(make_default_data())
                if app_ref['app'] is not None:
                    app_ref['app'].invalidate()
                status['message'] = 'reset app_data to defaults.'
            if bar.button('print json'):
                encoded = json.dumps(app_data, indent=2)
                print(encoded)
                status['message'] = (
                    f'serialized {len(encoded)} bytes to stdout.'
                )

        if p := left.panel('external theme (live)'):
            p.prop(
                theme, 'corner_radius', label='corner radius',
                widget='slider', min_val=0.0, max_val=8.0, precision=1,
            )
            bar = p.row(align=True)
            if bar.button('mono'):
                set_preset(
                    (208, 208, 208, 255), (228, 228, 228, 255),
                    (120, 120, 120, 255), (24, 24, 24, 255), 'monochrome',
                )
            if bar.button('slate'):
                set_preset(
                    (92, 132, 184, 255), (110, 150, 204, 255),
                    (74, 108, 154, 255), (250, 250, 250, 255), 'slate blue',
                )
            if bar.button('amber'):
                set_preset(
                    (212, 162, 86, 255), (228, 180, 104, 255),
                    (154, 118, 64, 255), (24, 24, 24, 255), 'warm amber',
                )

        # --- Right column: object-bound properties, split, boxes ---
        if p := right.panel('object binding (render config)'):
            p.label('bound directly to a plain python object:', muted=True)
            col = p.column(align=True)
            col.prop(render_cfg, 'samples', min_val=1, max_val=4096, step=4)
            col.prop(
                render_cfg, 'exposure', widget='slider',
                min_val=-4.0, max_val=4.0,
            )
            col.prop(render_cfg, 'gamma', min_val=0.1, max_val=5.0)
            p.prop(render_cfg, 'denoise', widget='checkbox')
            p.prop(
                render_cfg, 'engine', widget='enum',
                items=['raster', 'raytrace', 'wireframe'],
            )

        if p := right.panel('split & box demo'):
            s1 = p.split(factor=0.35)
            s1.label('active mode', align='right', muted=True)
            s1.label(str(app_data['mode']))

            s2 = p.split(factor=0.35)
            s2.label('quality', align='right', muted=True)
            s2.label(str(app_data['quality']))

            box = p.box()
            box.label('live json snapshot', muted=True)
            box.label(
                f"title={app_data['title']!r}  speed={app_data['speed']:.2f}",
            )
            box.label(
                f"frames={app_data['frames']}  "
                f"enabled={app_data['enabled']}  engine={render_cfg.engine}",
            )

        if p := right.panel('collapsed panel', default_open=False):
            p.label('hidden primitives use zero recreation cost.')
            p.button('nested action')

        right.box().label(status['message'], muted=True)

    app = pyggy.App(
        draw_ui,
        title='pyggy - core widgets',
        width=840,
        height=580,
        theme=theme,
    )
    app_ref['app'] = app
    app.run()


if __name__ == '__main__':
    main()
