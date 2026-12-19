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
        'shot': 'sq010_sh010',
        'preset': 'acescg',
    }


def main() -> None:
    """Launch the core widgets demo with an externally editable theme."""
    app_data = make_default_data()
    render_cfg = RenderConfig()
    theme = pyggy.make_theme()
    status = {'message': 'ready (0% idle cpu event-driven loop)'}
    docs = {
        'names': ['shot_010', 'shot_020', 'shot_030'],
        'active': 'shot_010',
    }
    shots = [
        f'sq{seq:03d}_sh{sh:03d}'
        for seq in range(10, 50, 10)
        for sh in range(10, 160, 10)
    ]
    app_ref: dict[str, pyggy.App | None] = {'app': None}

    def set_preset(
        accent: tuple[float, float, float, float],
        accent_hot: tuple[float, float, float, float],
        fill: tuple[float, float, float, float],
        fg: tuple[float, float, float, float],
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
            p.prop(
                app_data, 'shot', label='shot (search)', widget='enum',
                items=shots, searchable=True,
            )
            p.prop(
                app_data, 'preset', label='preset (edit)', widget='enum',
                items=['acescg', 'srgb', 'rec709', 'linear'],
                editable=True, placeholder='type or pick...',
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
            p.prop(theme, 'accent', label='accent', widget='color')
            bar = p.row(align=True)
            if bar.button('mono'):
                set_preset(
                    (0.480, 0.480, 0.480, 1.0), (0.550, 0.550, 0.550, 1.0),
                    (0.450, 0.450, 0.450, 1.0), (0.960, 0.960, 0.960, 1.0),
                    'monochrome',
                )
            if bar.button('slate'):
                set_preset(
                    (0.361, 0.518, 0.722, 1.0), (0.431, 0.588, 0.800, 1.0),
                    (0.290, 0.424, 0.604, 1.0), (0.980, 0.980, 0.980, 1.0),
                    'slate blue',
                )
            if bar.button('amber'):
                set_preset(
                    (0.831, 0.635, 0.337, 1.0), (0.894, 0.706, 0.408, 1.0),
                    (0.604, 0.463, 0.251, 1.0), (0.094, 0.094, 0.094, 1.0),
                    'warm amber',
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

        if p := right.panel('closable tabs'):
            names = docs['names']
            if names:
                tab = p.tabs(
                    docs, 'active', names, on_close=names.remove,
                )
            # The tab may have just been closed, maybe the last one
            if not names:
                p.label('all tabs closed', muted=True)
            else:
                if tab not in names:
                    docs['active'] = tab = names[0]
                p.label(f'editing {tab}', muted=True)
            if p.button('+ new tab'):
                name = f'shot_{len(names) * 10 + 10:03d}'
                while name in names:
                    name += '_'
                names.append(name)
                docs['active'] = name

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
