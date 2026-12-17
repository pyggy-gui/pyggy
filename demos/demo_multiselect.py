"""Multi-selection demo across list_view, grid_view, table, and tree_view"""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def main() -> None:
    """Launch the multi-selection demo (Pyglet, or pass --qt for PySide)"""
    use_qt = '--qt' in sys.argv[1:]

    list_items = [
        {'label': f'shot_{i:03d}.exr', 'icon': 'file'}
        for i in range(1, 15)
    ]
    palette = [
        (0.75, 0.32, 0.32, 1.0),
        (0.32, 0.65, 0.44, 1.0),
        (0.32, 0.50, 0.78, 1.0),
        (0.78, 0.62, 0.28, 1.0),
        (0.58, 0.38, 0.74, 1.0),
        (0.28, 0.64, 0.66, 1.0),
    ]
    grid_items = [
        {
            'label': f'asset_{i:02d}',
            'subtitle': f'{128 * (i + 1)} KB',
            'color': palette[i % len(palette)],
        }
        for i in range(12)
    ]
    table_rows = [
        {
            'shot': f'sh{i * 10:03d}',
            'frames': 60 + (i * 25) % 140,
            'approved': i % 3 == 0,
        }
        for i in range(1, 11)
    ]
    tree_nodes = [
        {
            'name': 'seq010',
            'label': 'seq010',
            'icon': 'folder',
            'children': [
                {'name': 'sh010', 'label': 'sh010', 'icon': 'file'},
                {'name': 'sh020', 'label': 'sh020', 'icon': 'file'},
                {'name': 'sh030', 'label': 'sh030', 'icon': 'file'},
            ],
        },
        {
            'name': 'seq020',
            'label': 'seq020',
            'icon': 'folder',
            'children': [
                {'name': 'sh040', 'label': 'sh040', 'icon': 'file'},
                {'name': 'sh050', 'label': 'sh050', 'icon': 'file'},
            ],
        },
    ]

    # Passing a list or set as the bound value enables multi-selection
    state: dict[str, Any] = {
        'tab': 'list',
        'list_sel': [0, 1],
        'grid_sel': [0],
        'table_sel': [],
        'tree_sel': ['sh010'],
    }

    def draw_ui(layout: pyggy.Layout) -> None:
        layout.tabs(
            state,
            'tab',
            [
                ('list', 'list_view', 'list'),
                ('grid', 'grid_view', 'grid'),
                ('table', 'table', 'filter'),
                ('tree', 'tree_view', 'folder'),
            ],
        )
        tab = state['tab']
        sel_key = f'{tab}_sel'

        bar = layout.row(align=True)
        bar.label(
            'Click, Ctrl+Click, Shift+Click, Shift+Arrows, Ctrl+A',
            muted=True,
        )
        bar.stretch()
        if bar.button('clear', icon='close', enabled=bool(state[sel_key])):
            state[sel_key] = []

        if tab == 'list':
            layout.list_view(list_items, state, 'list_sel', height=None)
        elif tab == 'grid':
            layout.grid_view(
                grid_items, state, 'grid_sel',
                item_size=(120.0, 84.0), height=None,
            )
        elif tab == 'table':
            layout.table(
                columns=['shot', ('frames', 'frames', 'right'), 'approved'],
                rows=table_rows,
                data=state,
                active_index_key='table_sel',
                editable=True,
                height=None,
            )
        else:
            layout.tree_view(tree_nodes, state, 'tree_sel', height=None)

        sel = state[sel_key]
        layout.label(f'selected ({len(sel)}): {sel}', muted=True)

    if use_qt:
        from pyggy.qt import PyggyWidget, QtWidgets

        qt_app = (
            QtWidgets.QApplication.instance()
            or QtWidgets.QApplication([])
        )
        win = QtWidgets.QMainWindow()
        win.setWindowTitle('pyggy - multi-selection (Qt)')
        win.resize(560, 440)
        win.setCentralWidget(PyggyWidget(draw_ui))
        win.show()
        qt_app.exec()
        return

    pyggy.run(draw_ui, title='pyggy - multi-selection', width=560, height=440)


if __name__ == '__main__':
    main()
