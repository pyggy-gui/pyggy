"""Batch properties demo: render whole dicts or objects via layout.props()

Launch with Pyglet (default) or PySide6/PySide2 (`--qt`):

    PYTHONPATH=. python3 demos/demo_props.py
    PYTHONPATH=. python3 demos/demo_props.py --qt
"""

import json
import sys
from typing import Any

import pyggy

ICON_PNG = 'assets/pyggy_icon.png'


class Camera:
    """Plain Python object whose public attributes bind via layout.props()"""

    def __init__(self) -> None:
        self.focal_mm = 50.0
        self.f_stop = 2.8
        self.dof = True
        self.offset = [0.0, 0.0, 0.0]
        self._internal = 'hidden'


def _default_settings() -> dict[str, Any]:
    return {
        'title': 'Shot_010',
        'fps': 24,
        'exposure': 0.0,
        'codec': 'prores',
        'tint': [0.85, 0.52, 0.36, 1.0],
        'overwrite': True,
        'notes': 'Auto-generated form from a plain dict.',
        'internal_id': 42,
        'meta': {'skipped': 'nested dict is ignored automatically'},
    }


def main() -> None:
    use_qt = '--qt' in sys.argv
    settings = _default_settings()
    cam = Camera()
    ui_state = {
        'status': 'Hover + Ctrl+C/V copy/paste, Del/Backspace reset',
    }

    render_specs: dict[str, Any] = {
        'title': {'default': 'Shot_010'},
        'fps': {'min_val': 1, 'max_val': 120, 'step': 1, 'default': 24},
        'exposure': {
            'widget': 'slider', 'min_val': -4.0, 'max_val': 4.0,
            'step': 0.05, 'precision': 2, 'default': 0.0,
        },
        'codec': {
            'widget': 'enum',
            'items': [
                ('prores', 'Apple ProRes'),
                ('h264', 'H.264 MP4'),
                ('exr', 'OpenEXR Sequence'),
            ],
            'default': 'prores',
        },
        'tint': {'widget': 'color', 'default': [0.85, 0.52, 0.36, 1.0]},
        'overwrite': {'widget': 'checkbox', 'default': True},
        'notes': {
            'widget': 'text_area', 'height': 64,
            'default': 'Auto-generated form from a plain dict.',
        },
    }
    cam_specs: dict[str, Any] = {
        'focal_mm': {
            'widget': 'slider', 'min_val': 14.0, 'max_val': 200.0,
            'step': 1.0, 'precision': 1, 'default': 50.0,
        },
        'f_stop': {
            'min_val': 1.2, 'max_val': 22.0, 'step': 0.1, 'default': 2.8,
        },
        'dof': {'widget': 'checkbox', 'default': True},
        'offset': {'step': 0.1, 'default': [0.0, 0.0, 0.0]},
    }

    def draw_ui(layout: pyggy.Layout) -> None:
        sc = layout.scroll_area(height=None)

        p1 = sc.panel('Render Settings (dict)')
        if p1 and p1.props(
            settings, specs=render_specs, exclude=('internal_id',),
        ):
            ui_state['status'] = 'Render settings modified'

        p2 = sc.panel('Camera (plain Python object)')
        if p2 and p2.props(cam, specs=cam_specs):
            ui_state['status'] = 'Camera modified'

        p3 = sc.panel('Quick Subset (keys=[...])', default_open=False)
        if p3 and p3.props(
            settings,
            keys=['title', 'fps', 'exposure', 'tint'],
            specs=render_specs,
        ):
            ui_state['status'] = 'Quick subset modified'

        bar = layout.row(weights=[1.6, 0.5, 0.6], spacing=6)
        bar.label(ui_state['status'], muted=True)
        if bar.button('Reset', icon='refresh'):
            settings.clear()
            settings.update(_default_settings())
            cam.__init__()
            ui_state['status'] = 'Reset to defaults'
            layout.ui.invalidate()
        if bar.button('Copy JSON', icon='copy'):
            payload = {
                'settings': settings,
                'camera': {
                    k: v for k, v in vars(cam).items()
                    if not k.startswith('_')
                },
            }
            layout.ui.set_clipboard(json.dumps(payload, indent=2))
            ui_state['status'] = 'Copied state JSON to clipboard'

    title = 'pyggy - layout.props() demo'
    if use_qt:
        from pyggy import qt as pyggy_qt
        pyggy_qt.run(
            draw_ui, title=f'{title} (Qt)', width=460, height=580,
            icon=ICON_PNG,
        )
    else:
        pyggy.run(
            draw_ui, title=title, width=460, height=580, icon=ICON_PNG,
        )


if __name__ == '__main__':
    main()
