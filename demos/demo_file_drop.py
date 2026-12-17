"""Drop local files or folders from the OS onto the window (Pyglet or --qt)"""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def _format_size(path: Path) -> str:
    if path.is_dir():
        return 'folder'
    try:
        size = float(path.stat().st_size)
    except OSError:
        return 'missing'
    for unit in ('B', 'KB', 'MB', 'GB'):
        if size < 1024.0 or unit == 'GB':
            fmt = f'{size:.0f}' if unit == 'B' else f'{size:.1f}'
            return f'{fmt} {unit}'
        size /= 1024.0
    return ''


def main() -> None:
    """Launch the OS file drag-and-drop demo"""
    use_qt = '--qt' in sys.argv[1:]
    ui_ref: list[Any] = []
    state: dict[str, Any] = {
        'items': [],
        'active': None,
        'drop_pos': None,
        'status': 'drag and drop files or folders anywhere on this window',
    }

    def handle_drop(paths: list[str]) -> None:
        if ui_ref:
            ui = ui_ref[0]
            state['drop_pos'] = (
                int(round(ui.mouse_x)),
                int(round(ui.mouse_y)),
            )
        existing = {item['path'] for item in state['items']}
        added = 0
        for raw in paths:
            p = Path(raw)
            key = str(p)
            if key in existing:
                continue
            existing.add(key)
            state['items'].append({
                'label': p.name or key,
                'path': key,
                'icon': 'folder' if p.is_dir() else 'file',
                'info': _format_size(p),
            })
            added += 1
        if state['items'] and state['active'] is None:
            state['active'] = 0
        state['status'] = f'dropped {len(paths)} item(s) ({added} added)'

    def draw_ui(layout: pyggy.Layout) -> None:
        items: list[dict[str, Any]] = state['items']
        top = layout.row(align=True)
        info = f'{len(items)} item(s)'
        if state['drop_pos'] is not None:
            dx, dy = state['drop_pos']
            info = f'{info}  -  drop: ({dx}, {dy})'
        top.label(info, muted=True)
        top.stretch()

        if top.button('copy', icon='copy', enabled=bool(items)):
            layout.ui._clipboard_set('\n'.join(it['path'] for it in items))
            state['status'] = f'copied {len(items)} path(s) to clipboard'

        idx = state['active']
        has_sel = isinstance(idx, int) and 0 <= idx < len(items)
        if (
            top.button('remove', icon='minus', enabled=has_sel)
            or (has_sel and layout.shortcut('delete'))
        ):
            removed = items.pop(idx)
            state['active'] = min(idx, len(items) - 1) if items else None
            state['status'] = f"removed '{removed['label']}'"

        if top.button('clear', icon='trash', enabled=bool(items)):
            items.clear()
            state['active'] = None
            state['drop_pos'] = None
            state['status'] = 'cleared'

        if items:
            layout.list_view(
                items, state, 'active', height=None, icon_key='icon',
            )
        else:
            zone = layout.frame(border=True, height=None)
            zone.stretch()
            row = zone.row()
            row.stretch()
            row.button(
                'drop files or folders here', icon='import', enabled=False,
            )
            row.stretch()
            zone.stretch()

        idx = state['active']
        if isinstance(idx, int) and 0 <= idx < len(items):
            sel = items[idx]
            footer = f"{sel['path']}  ({sel['info']})"
        else:
            footer = state['status']
        layout.label(footer, muted=True)

    if use_qt:
        from pyggy.qt import PyggyWidget, QtWidgets

        qt_app = (
            QtWidgets.QApplication.instance()
            or QtWidgets.QApplication([])
        )
        win = QtWidgets.QMainWindow()
        win.setWindowTitle('pyggy - file drop (Qt)')
        win.resize(520, 380)
        view = PyggyWidget(draw_ui, on_file_drop=handle_drop)
        ui_ref.append(view.ui)
        win.setCentralWidget(view)
        win.show()
        qt_app.exec()
        return

    app = pyggy.App(
        draw_ui,
        title='pyggy - file drop',
        width=520,
        height=380,
        on_file_drop=handle_drop,
    )
    ui_ref.append(app.ui)
    app.run()


if __name__ == '__main__':
    main()
