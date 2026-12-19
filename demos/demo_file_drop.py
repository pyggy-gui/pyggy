"""Per-zone OS file drag-and-drop demo (Pyglet or --qt)"""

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


def _append_paths(zone: dict[str, Any], paths: list[str]) -> int:
    existing = {item['path'] for item in zone['items']}
    added = 0
    for raw in paths:
        p = Path(raw)
        key = str(p)
        if key in existing:
            continue
        existing.add(key)
        zone['items'].append({
            'label': p.name or key,
            'path': key,
            'icon': 'folder' if p.is_dir() else 'file',
            'info': _format_size(p),
        })
        added += 1
    if zone['items'] and zone['active'] is None:
        zone['active'] = 0
    return added


def main() -> None:
    """Launch the two-zone OS file drag-and-drop demo"""
    use_qt = '--qt' in sys.argv[1:]
    state: dict[str, Any] = {
        'left': {'title': 'zone A', 'items': [], 'active': None},
        'right': {'title': 'zone B', 'items': [], 'active': None},
        'status': 'drag and drop files onto zone A or zone B',
    }

    def draw_zone(
        parent: pyggy.Layout,
        key: str,
    ) -> None:
        zone = state[key]
        items: list[dict[str, Any]] = zone['items']
        frame = parent.frame(border=True, height=None)

        hdr = frame.row(align=True)
        hdr.label(f"{zone['title']} ({len(items)})")
        hdr.stretch()
        if hdr.button(icon='copy', enabled=bool(items)):
            parent.ui._clipboard_set('\n'.join(it['path'] for it in items))
            state['status'] = (
                f"copied {len(items)} path(s) from {zone['title']}"
            )
        hdr.tooltip('copy paths')
        if hdr.button(icon='trash', enabled=bool(items)):
            items.clear()
            zone['active'] = None
            state['status'] = f"cleared {zone['title']}"
        hdr.tooltip('clear zone')

        if items:
            frame.list_view(
                items, zone, 'active', height=None, icon_key='icon',
            )
        else:
            frame.stretch()
            row = frame.row()
            row.stretch()
            row.button(
                f"drop onto {zone['title']}", icon='import', enabled=False,
            )
            row.stretch()
            frame.stretch()

        dropped = parent.dropped_files()
        if dropped:
            added = _append_paths(zone, dropped)
            dx = int(round(parent.ui.mouse_x))
            dy = int(round(parent.ui.mouse_y))
            state['status'] = (
                f"{zone['title']}: +{added} file(s) at ({dx}, {dy})"
            )

    def draw_ui(layout: pyggy.Layout) -> None:
        cols = layout.row(weights=[0.5, 0.5], resizable=True)
        draw_zone(cols, 'left')
        draw_zone(cols, 'right')

        footer = state['status']
        for key in ('left', 'right'):
            zone = state[key]
            idx = zone['active']
            if isinstance(idx, int) and 0 <= idx < len(zone['items']):
                sel = zone['items'][idx]
                footer = f"{state['status']}  |  {sel['path']} ({sel['info']})"
                break
        layout.label(footer, muted=True)

    if use_qt:
        from pyggy.qt import PyggyWidget, QtWidgets

        qt_app = (
            QtWidgets.QApplication.instance()
            or QtWidgets.QApplication([])
        )
        win = QtWidgets.QMainWindow()
        win.setWindowTitle('pyggy - file drop zones (Qt)')
        win.resize(620, 400)
        win.setCentralWidget(PyggyWidget(draw_ui))
        win.show()
        qt_app.exec()
        return

    pyggy.run(
        draw_ui,
        title='pyggy - file drop zones',
        width=620,
        height=400,
    )


if __name__ == '__main__':
    main()
