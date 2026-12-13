"""Table widget demo: sortable, resizable multi-column render queue."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def make_default_data() -> dict[str, Any]:
    """Return a 100% JSON-serializable shot render queue dataset."""
    return {
        'selected_shot': 0,
        'next_num': 90,
        'shots': [
            {
                'shot': 'sh010',
                'seq': 'intro',
                'frames': 120,
                'status': 'done',
                'artist': 'alice',
                'samples': 128,
                'ok': True,
            },
            {
                'shot': 'sh020',
                'seq': 'intro',
                'frames': 85,
                'status': 'rendering',
                'artist': 'bob',
                'samples': 64,
                'ok': False,
            },
            {
                'shot': 'sh030',
                'seq': 'chase',
                'frames': 240,
                'status': 'queued',
                'artist': 'chloe',
                'samples': 256,
                'ok': False,
            },
            {
                'shot': 'sh040',
                'seq': 'chase',
                'frames': 64,
                'status': 'error',
                'artist': 'alice',
                'samples': 64,
                'ok': False,
            },
            {
                'shot': 'sh050',
                'seq': 'chase',
                'frames': 180,
                'status': 'done',
                'artist': 'david',
                'samples': 128,
                'ok': True,
            },
            {
                'shot': 'sh060',
                'seq': 'outro',
                'frames': 96,
                'status': 'queued',
                'artist': 'bob',
                'samples': 96,
                'ok': False,
            },
            {
                'shot': 'sh070',
                'seq': 'outro',
                'frames': 150,
                'status': 'done',
                'artist': 'chloe',
                'samples': 128,
                'ok': True,
            },
            {
                'shot': 'sh080',
                'seq': 'outro',
                'frames': 48,
                'status': 'rendering',
                'artist': 'david',
                'samples': 64,
                'ok': False,
            },
        ],
    }


def main() -> None:
    """Launch the interactive multi-column table demo."""
    app_data = make_default_data()
    ui_state: dict[str, Any] = {
        'status': (
            'arrows: move cell | double-click/f2: edit | '
            'ctrl+click: deselect | esc: unfocus'
        ),
    }

    def draw_ui(layout: pyggy.Layout) -> None:
        shots: list[dict[str, Any]] = app_data['shots']

        p = layout.panel('render queue')
        p.table(
            columns=[
                ('ok', 'ok', 'center'),
                ('shot', 'shot'),
                ('seq', 'sequence'),
                ('frames', 'frames', 'right'),
                ('samples', 'samples', 'right'),
                ('status', 'status'),
                ('artist', 'artist'),
            ],
            rows=shots,
            data=app_data,
            active_index_key='selected_shot',
            weights=[0.55, 1.1, 1.2, 1.0, 1.0, 1.3, 1.1],
            resizable=True,
            sortable=True,
            editable=True,
            height=210.0,
        )
        p.tooltip('double-click or press enter to edit a cell inline')

        action = p.context_menu(['duplicate shot', 'mark done', 'delete shot'])
        raw_idx = app_data['selected_shot']
        idx: int | None = (
            max(0, min(int(raw_idx), len(shots) - 1))
            if raw_idx is not None and shots
            else None
        )
        app_data['selected_shot'] = idx
        if action == 'duplicate shot' and idx is not None:
            copy_row = dict(shots[idx])
            copy_row['shot'] = f"sh{app_data['next_num']:03d}"
            app_data['next_num'] += 10
            shots.append(copy_row)
            app_data['selected_shot'] = len(shots) - 1
            ui_state['status'] = f"duplicated as {copy_row['shot']}"
        elif action == 'mark done' and idx is not None:
            shots[idx]['status'] = 'done'
            ui_state['status'] = f"marked {shots[idx]['shot']} done"
        elif action == 'delete shot' and idx is not None and len(shots) > 1:
            removed = shots.pop(idx)
            app_data['selected_shot'] = min(idx, len(shots) - 1)
            ui_state['status'] = f"deleted {removed['shot']}"

        bar = p.row(align=True)
        if bar.button('+ add shot'):
            num = int(app_data['next_num'])
            app_data['next_num'] = num + 10
            shots.append({
                'shot': f'sh{num:03d}',
                'seq': 'extra',
                'frames': 100,
                'status': 'queued',
                'artist': 'alice',
                'samples': 64,
                'ok': False,
            })
            app_data['selected_shot'] = len(shots) - 1
            ui_state['status'] = f'added sh{num:03d}'
        can_remove = idx is not None and len(shots) > 1
        if bar.button('remove', enabled=can_remove) and idx is not None:
            removed = shots.pop(idx)
            app_data['selected_shot'] = min(idx, len(shots) - 1)
            ui_state['status'] = f"removed {removed['shot']}"
        if bar.button('reset'):
            app_data.clear()
            app_data.update(make_default_data())
            ui_state['status'] = 'reset queue'

        raw_idx = app_data['selected_shot']
        idx = (
            max(0, min(int(raw_idx), len(shots) - 1))
            if raw_idx is not None and shots
            else None
        )
        app_data['selected_shot'] = idx

        if p2 := layout.panel('selected shot'):
            if idx is None:
                p2.label(
                    'no shot selected (click a row or press down)',
                    muted=True,
                )
            else:
                sel = shots[idx]
                top = p2.row()
                top.prop(sel, 'shot')
                top.prop(sel, 'seq', label='sequence')
                top.prop(sel, 'artist')
                mid = p2.row()
                mid.prop(sel, 'frames', min_val=1, max_val=2000, step=1)
                mid.prop(sel, 'samples', min_val=1, max_val=4096, step=8)
                mid.prop(sel, 'ok', label='approved', widget='checkbox')
                p2.prop(
                    sel,
                    'status',
                    widget='enum',
                    items=['queued', 'rendering', 'done', 'error'],
                    expand=True,
                )

        layout.stretch()
        layout.box().label(str(ui_state['status']), muted=True)

    pyggy.run(
        draw_ui,
        title='pyggy - table',
        width=720,
        height=480,
    )


if __name__ == '__main__':
    main()
