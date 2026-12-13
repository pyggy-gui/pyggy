"""Data-driven table demo: checkbox, text, slider, enum, and button."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def make_default_data() -> dict[str, Any]:
    """Return a plain JSON-serializable shot table dataset."""
    return {
        'selected': 0,
        'shots': [
            {
                'ok': True,
                'shot': 'sh010',
                'version': 'v002',
                'versions': ['v001', 'v002'],
                'exposure': 0.0,
                'status': 'done',
            },
            {
                'ok': False,
                'shot': 'sh020',
                'version': 'v003',
                'versions': ['v001', 'v002', 'v003', 'v004'],
                'exposure': 0.65,
                'status': 'rendering',
            },
            {
                'ok': False,
                'shot': 'sh030',
                'version': 'v001',
                'versions': ['v001', 'v002', 'v003'],
                'exposure': -0.4,
                'status': 'queued',
            },
            {
                'ok': True,
                'shot': 'sh040',
                'version': 'v005',
                'versions': ['v004', 'v005'],
                'exposure': 1.2,
                'status': 'error',
            },
            {
                'ok': True,
                'shot': 'sh050',
                'version': 'v001',
                'versions': ['v001'],
                'exposure': 0.25,
                'status': 'done',
            },
        ],
    }


def main() -> None:
    """Launch a concise data-driven table demo with zero manual loops."""
    app_data = make_default_data()
    ui_state: dict[str, str] = {
        'msg': 'drag sliders, click chevrons/checkboxes, or press arrows + f2',
    }

    def reset_shot(row: dict[str, Any]) -> None:
        row['exposure'] = 0.0
        row['version'] = row['versions'][-1]
        row['status'] = 'queued'
        ui_state['msg'] = f"reset {row['shot']} -> {row['version']}"

    def draw_ui(layout: pyggy.Layout) -> None:
        shots = app_data['shots']

        layout.table(
            columns=[
                ('ok', 'ok', 'center'),
                'shot',
                {'key': 'version', 'items': lambda r: r['versions']},
                {
                    'key': 'exposure',
                    'widget': 'slider',
                    'min_val': -2.0,
                    'max_val': 2.0,
                },
                {
                    'key': 'status',
                    'items': ['queued', 'rendering', 'done', 'error'],
                },
                {
                    'key': 'action',
                    'widget': 'button',
                    'text': 'reset',
                    'on_click': reset_shot,
                },
            ],
            rows=shots,
            data=app_data,
            active_index_key='selected',
            weights=[0.45, 0.9, 0.95, 1.45, 1.15, 0.85],
            editable=True,
            height=210.0,
        )

        layout.stretch()
        sel = app_data['selected']
        sel_txt = (
            f"selected: {shots[sel]['shot']} "
            f"({shots[sel]['version']}, {shots[sel]['exposure']:.2f})"
            if sel is not None and 0 <= sel < len(shots)
            else 'selected: none (ctrl+click or empty space to clear)'
        )
        bar = layout.box().row()
        bar.label(sel_txt, muted=True)
        bar.label(ui_state['msg'], align='right', muted=True)

    pyggy.run(
        draw_ui,
        title='pyggy - table',
        width=720,
        height=290,
    )


if __name__ == '__main__':
    main()
