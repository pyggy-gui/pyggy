"""Pure-QPainter PySide6 integration demo using pyggy.qt.PyggyWidget.

Requires only PySide6 (or PySide2) - zero OpenGL and zero pyglet required!
"""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6 import QtWidgets  # noqa: E402

import pyggy  # noqa: E402
from pyggy.qt import PyggyWidget  # noqa: E402


def main() -> None:
    """Launch a PySide6 QMainWindow embedding a pure-QPainter PyggyWidget."""
    qt_app = QtWidgets.QApplication(sys.argv)

    svg_icon = str(ROOT / 'assets' / 'pyggy_icon.svg')
    reload_icon = qt_app.style().standardIcon(
        QtWidgets.QStyle.StandardPixmap.SP_BrowserReload,
    )

    app_data: dict[str, Any] = {
        'shot': 'sh010',
        'speed': 2.5,
        'enabled': True,
        'locked': False,
        'mode': 'bezier',
        'accent': [0.92, 0.62, 0.69],
        'notes': 'pure qpainter pyggy ui inside pyside6\nno opengl needed',
    }

    qt_status = QtWidgets.QLabel()

    def sync_qt_label() -> None:
        qt_status.setText(
            f"pyside6 sees -> shot={app_data['shot']!r} | "
            f"speed={app_data['speed']:.2f} | mode={app_data['mode']}",
        )

    def draw_ui(layout: pyggy.Layout) -> None:
        ws = layout.row(weights=[0.52, 0.48], resizable=True)
        side = ws.frame(scrollable=True)

        p = side.panel('pyggy panel (qpainter)')
        p.prop(app_data, 'locked', label='lock controls', widget='checkbox')
        col = p.column()
        col.enabled = not app_data['locked']
        col.prop(app_data, 'shot')
        col.prop(app_data, 'speed', widget='slider', min_val=0.0, max_val=10.0)
        col.prop(app_data, 'enabled', label='active', widget='checkbox')
        col.prop(
            app_data,
            'mode',
            widget='enum',
            items=['linear', 'bezier', 'step'],
            expand=True,
        )
        col.prop(
            app_data, 'accent', label='node color', widget='color',
            expand=True, height=112,
        )
        col.prop(
            app_data, 'notes', widget='text_area', height=64,
        )
        btns = col.row()
        if btns.button('pyggy svg', icon=svg_icon):
            app_data['shot'] = 'pyggy_svg'
        if btns.button('reset', icon=reload_icon):
            app_data['shot'] = 'sh010'
            app_data['speed'] = 2.5
            app_data['mode'] = 'bezier'
            app_data['accent'] = [0.92, 0.62, 0.69]

        cv = ws.canvas(pan_zoom=True)
        cv.draw_grid(step=32.0)
        accent = app_data['accent']
        cv.draw_rect(
            'n1', 30.0, 40.0, 110.0, 54.0,
            (0.21, 0.21, 0.21, 1.0), border_color=(0.43, 0.43, 0.43, 1.0),
            border=1.0, radius=4.0,
        )
        cv.draw_text('t1', str(app_data['shot']), 85.0, 67.0, align='center')
        cv.draw_rect(
            'n2', 210.0, 130.0, 110.0, 54.0,
            (0.21, 0.21, 0.21, 1.0), border_color=accent,
            border=1.5, radius=4.0,
        )
        cv.draw_text('t2', str(app_data['mode']), 265.0, 157.0, align='center')
        cv.draw_bezier('w1', 140.0, 67.0, 210.0, 157.0, accent)
        cv.draw_circle('p1', 140.0, 67.0, 4.5, accent)
        cv.draw_circle('p2', 210.0, 157.0, 4.5, accent)
        sync_qt_label()

    win = QtWidgets.QMainWindow()
    win.setWindowTitle('pyggy.qt - pyside6 integration')
    win.resize(840, 560)

    pyggy_view = PyggyWidget(draw_ui)

    # Native PySide6 toolbar mutating the exact same app_data dict
    btn_boost = QtWidgets.QPushButton('qt button: +1.0 speed')
    btn_reset = QtWidgets.QPushButton('qt button: reset')

    def on_boost() -> None:
        app_data['speed'] = min(10.0, float(app_data['speed']) + 1.0)
        sync_qt_label()
        pyggy_view.refresh()

    def on_reset() -> None:
        app_data['shot'] = 'sh010'
        app_data['speed'] = 2.5
        app_data['mode'] = 'bezier'
        app_data['accent'] = [0.92, 0.62, 0.69]
        app_data['locked'] = False
        sync_qt_label()
        pyggy_view.invalidate()

    btn_boost.clicked.connect(on_boost)
    btn_reset.clicked.connect(on_reset)
    sync_qt_label()

    top_bar = QtWidgets.QHBoxLayout()
    top_bar.addWidget(btn_boost)
    top_bar.addWidget(btn_reset)
    top_bar.addStretch(1)

    root_layout = QtWidgets.QVBoxLayout()
    root_layout.addLayout(top_bar)
    root_layout.addWidget(pyggy_view, stretch=1)
    root_layout.addWidget(qt_status)

    container = QtWidgets.QWidget()
    container.setLayout(root_layout)
    win.setCentralWidget(container)
    win.show()

    sys.exit(qt_app.exec())


if __name__ == '__main__':
    main()
