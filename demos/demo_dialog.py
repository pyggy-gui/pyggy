"""Dialog layout demo showcasing layout.stretch(), weights, and enabled."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def main() -> None:
    """Launch a dialog-style window with bottom-right pinned action bar."""
    app_data: dict[str, Any] = {
        'output_path': '/shows/sh010/render/sh010_v001.exr',
        'format': 'exr',
        'fps': 24,
        'quality': 90,
        'use_range': True,
        'frame_start': 1001,
        'frame_end': 1120,
        'overwrite': False,
        'notes': '',
    }
    ui_state: dict[str, Any] = {
        'status': 'resize window or fold panels: footer stays pinned',
    }
    app_ref: dict[str, pyggy.App | None] = {'app': None}

    def draw_ui(layout: pyggy.Layout) -> None:
        p = layout.panel('export settings')
        path_row = p.row(weights=[4, 1], align=True)
        path_row.prop(
            app_data,
            'output_path',
            label='',
            placeholder='output file path...',
        )
        if path_row.button('reset'):
            app_data['output_path'] = '/shows/sh010/render/sh010_v001.exr'
            ui_state['status'] = 'reset output path.'

        p.prop(
            app_data,
            'format',
            widget='enum',
            items=['exr', 'png', 'mp4'],
            expand=True,
        )
        p.prop(
            app_data,
            'quality',
            widget='slider',
            min_val=10,
            max_val=100,
            step=1,
            enabled=app_data['format'] != 'exr',
        )
        if app_data['format'] == 'exr':
            p.tooltip(
                'exr is lossless; quality only applies to png/mp4',
            )

        p2 = layout.panel('frame range')
        p2.prop(
            app_data, 'use_range', label='custom frame range',
            widget='checkbox',
        )
        rng = p2.row(align=True, enabled=bool(app_data['use_range']))
        rng.prop(app_data, 'frame_start', label='start', step=1)
        rng.prop(app_data, 'frame_end', label='end', step=1)
        p2.prop(app_data, 'fps', min_val=1, max_val=120, step=1)

        p3 = layout.panel('options', default_open=False)
        p3.prop(
            app_data, 'overwrite', label='overwrite existing',
            widget='checkbox',
        )
        p3.prop(
            app_data,
            'notes',
            widget='text_area',
            height=64,
            placeholder='optional render notes...',
        )

        # Push footer cleanly to the bottom of the window
        layout.stretch()
        layout.separator()

        bar = layout.row(align=True)
        bar.label(str(ui_state['status']), muted=True)
        bar.stretch()
        if bar.button('cancel') and app_ref['app'] is not None:
            app_ref['app'].close()
        can_export = bool(str(app_data['output_path']).strip())
        if (
            bar.button('export', enabled=can_export)
            or layout.shortcut('ctrl+s', enabled=can_export)
        ):
            ui_state['status'] = (
                f"exported {app_data['format']} "
                f"({app_data['frame_start']}-{app_data['frame_end']})"
            )
            print('export:', app_data)
        if not can_export:
            bar.tooltip('enter an output path first')
        else:
            bar.tooltip('export (ctrl+s) - press tab to move between fields')

    app = pyggy.App(
        draw_ui,
        title='pyggy - export dialog',
        width=520,
        height=400,
    )
    app_ref['app'] = app
    app.run()


if __name__ == '__main__':
    main()
