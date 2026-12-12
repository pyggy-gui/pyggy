"""Minimal PySide6 integration demo using pyggy.qt.PyggyWidget.

Requires PySide6 (or PySide2) in addition to pyglet.
"""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6 import QtWidgets  # noqa: E402

import pyggy  # noqa: E402
from pyggy.qt import PyggyWidget, configure_opengl  # noqa: E402


def main() -> None:
    """Launch a PySide6 QMainWindow embedding a live PyggyWidget."""
    configure_opengl()
    qt_app = QtWidgets.QApplication(sys.argv)

    app_data: dict[str, Any] = {
        "shot": "SH010",
        "speed": 2.5,
        "enabled": True,
        "mode": "BEZIER",
        "notes": "Live pyggy UI inside a PySide6 QOpenGLWidget!",
    }

    qt_status = QtWidgets.QLabel()

    def sync_qt_label() -> None:
        qt_status.setText(
            f"PySide6 sees -> shot={app_data['shot']!r} | "
            f"speed={app_data['speed']:.2f} | mode={app_data['mode']}",
        )

    def draw_ui(layout: pyggy.Layout) -> None:
        p = layout.panel("pyggy Panel (inside pyggy.qt.PyggyWidget)")
        p.prop(app_data, "shot", label="Shot")
        p.prop(app_data, "speed", widget="slider", min_val=0.0, max_val=10.0)
        p.prop(app_data, "enabled", label="Active", widget="checkbox")
        p.prop(
            app_data,
            "mode",
            widget="enum",
            items=["LINEAR", "BEZIER", "STEP"],
            expand=True,
        )
        p.prop(app_data, "notes", label="Notes", widget="text_area", height=90)
        sync_qt_label()

    win = QtWidgets.QMainWindow()
    win.setWindowTitle("pyggy.qt - PySide6 Integration")
    win.resize(620, 420)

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
