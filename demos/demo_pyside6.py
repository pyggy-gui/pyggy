"""Pure-QPainter PySide6 integration demo using pyggy.qt.PyggyWidget.

Requires only PySide6 (or PySide2) — zero OpenGL and zero pyglet required!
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

    app_data: dict[str, Any] = {
        "shot": "SH010",
        "speed": 2.5,
        "enabled": True,
        "locked": False,
        "mode": "BEZIER",
        "notes": "Pure QPainter pyggy UI inside PySide6!\nZero OpenGL needed.",
    }

    qt_status = QtWidgets.QLabel()

    def sync_qt_label() -> None:
        qt_status.setText(
            f"PySide6 sees -> shot={app_data['shot']!r} | "
            f"speed={app_data['speed']:.2f} | mode={app_data['mode']}",
        )

    def draw_ui(layout: pyggy.Layout) -> None:
        ws = layout.row(weights=[0.52, 0.48], resizable=True)
        side = ws.frame(scrollable=True)

        p = side.panel("pyggy Panel (QPainter QWidget)")
        p.prop(app_data, "locked", label="Lock Controls", widget="checkbox")
        col = p.column()
        col.enabled = not app_data["locked"]
        col.prop(app_data, "shot", label="Shot")
        col.prop(app_data, "speed", widget="slider", min_val=0.0, max_val=10.0)
        col.prop(app_data, "enabled", label="Active", widget="checkbox")
        col.prop(
            app_data,
            "mode",
            widget="enum",
            items=["LINEAR", "BEZIER", "STEP"],
            expand=True,
        )
        col.prop(
            app_data, "notes", label="Notes", widget="text_area", height=84,
        )

        cv = ws.canvas(pan_zoom=True)
        cv.draw_grid(step=32.0)
        cv.draw_rect(
            "n1", 30.0, 40.0, 110.0, 54.0,
            (54, 54, 54, 255), border_color=(110, 110, 110, 255),
            border=1.0, radius=4.0,
        )
        cv.draw_text("t1", str(app_data["shot"]), 85.0, 67.0, align="center")
        cv.draw_rect(
            "n2", 210.0, 130.0, 110.0, 54.0,
            (54, 54, 54, 255), border_color=(208, 208, 208, 255),
            border=1.0, radius=4.0,
        )
        cv.draw_text("t2", str(app_data["mode"]), 265.0, 157.0, align="center")
        cv.draw_bezier(
            "w1", 140.0, 67.0, 210.0, 157.0, (208, 208, 208, 255),
        )
        cv.draw_circle("p1", 140.0, 67.0, 4.5, (234, 158, 176, 255))
        cv.draw_circle("p2", 210.0, 157.0, 4.5, (234, 158, 176, 255))
        sync_qt_label()

    win = QtWidgets.QMainWindow()
    win.setWindowTitle("pyggy.qt - Pure QPainter PySide6 Integration")
    win.resize(820, 440)

    pyggy_view = PyggyWidget(draw_ui)

    # Native PySide6 toolbar mutating the exact same app_data dict
    btn_boost = QtWidgets.QPushButton("Qt Button: +1.0 Speed")
    btn_reset = QtWidgets.QPushButton("Qt Button: Reset")

    def on_boost() -> None:
        app_data["speed"] = min(10.0, float(app_data["speed"]) + 1.0)
        sync_qt_label()
        pyggy_view.refresh()

    def on_reset() -> None:
        app_data["shot"] = "SH010"
        app_data["speed"] = 2.5
        app_data["mode"] = "BEZIER"
        app_data["locked"] = False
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


if __name__ == "__main__":
    main()
