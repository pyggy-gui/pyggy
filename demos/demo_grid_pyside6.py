"""PySide6 grid_view demo using QPixmap thumbnails and pyggy.qt (no OpenGL)."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

import pyggy  # noqa: E402
from pyggy.qt import PyggyWidget  # noqa: E402


def _make_qpixmap_thumb(
    top_rgb: tuple[int, int, int],
    bot_rgb: tuple[int, int, int],
    tag: str,
) -> QtGui.QPixmap:
    """Create a procedural QPixmap thumbnail to test native Qt images."""
    pix = QtGui.QPixmap(240, 150)
    painter = QtGui.QPainter(pix)
    grad = QtGui.QLinearGradient(0.0, 0.0, 240.0, 150.0)
    grad.setColorAt(0.0, QtGui.QColor(*top_rgb))
    grad.setColorAt(1.0, QtGui.QColor(*bot_rgb))
    painter.fillRect(0, 0, 240, 150, grad)
    painter.setPen(QtGui.QColor(245, 245, 245, 210))
    font = QtGui.QFont()
    font.setPointSize(16)
    painter.setFont(font)
    painter.drawText(
        QtCore.QRect(0, 0, 240, 150), QtCore.Qt.AlignmentFlag.AlignCenter, tag,
    )
    painter.end()
    return pix


def main() -> None:
    """Launch a PySide6 asset browser with QPixmap tiles, sliders, popup."""
    qt_app = QtWidgets.QApplication(sys.argv)
    icon_path = str(ROOT / 'assets' / 'pyggy_icon.png')

    items: list[dict[str, Any]] = [
        {'image': _make_qpixmap_thumb((48, 86, 128), (22, 34, 52), 'sh010'),
         'label': 'sh010_comp', 'subtitle': '1920x1080 exr'},
        {'image': _make_qpixmap_thumb((142, 74, 52), (56, 26, 22), 'sh020'),
         'label': 'sh020_light', 'subtitle': '2048x1152 exr'},
        {'image': _make_qpixmap_thumb((56, 118, 78), (20, 44, 30), 'sh030'),
         'label': 'sh030_fx', 'subtitle': '1920x1080 exr'},
        {'image': icon_path, 'label': 'pyggy_icon', 'subtitle': 'png 512x512'},
        {'color': (0.82, 0.36, 0.28), 'label': 'terracotta',
         'subtitle': 'clay shader'},
        {'color': (0.28, 0.56, 0.72), 'label': 'slate_blue',
         'subtitle': 'metal preset'},
        {'label': 'outdoor_hdri', 'subtitle': '4k dome light'},
        {'image': None, 'label': 'sh040_render', 'subtitle': 'loading...'},
    ]
    state: dict[str, Any] = {
        'selected': 0,
        'preview': None,
        'mode': 'grid',
        'size': 156.0,
        'spacing': 8.0,
        'show_label': 'hover',
        'status': 'double-click or enter to inspect (pure qpainter, no gl)',
    }

    def draw_ui(layout: pyggy.Layout) -> None:
        def on_activate(idx: int, item: dict[str, Any]) -> None:
            state['preview'] = item
            state['status'] = f"opened #{idx}: {item.get('label', '')}"
            layout.open_popup('preview')

        bar = layout.row(weights=[1.2, 1.5, 1.0, 1.2])
        bar.prop(
            state, 'mode', label='', widget='enum',
            items=['grid', 'list'], expand=True,
        )
        bar.prop(
            state, 'size', label='size', widget='slider',
            min_val=72.0, max_val=240.0, precision=0,
        )
        bar.prop(
            state, 'spacing', label='gap', widget='slider',
            min_val=0.0, max_val=24.0, precision=0,
        )
        bar.prop(
            state, 'show_label', label='label', widget='enum',
            items=['hover', 'below', 'always', 'none'],
        )

        sel = state['selected']
        sel_txt = (
            f"selected: {items[sel]['label']}"
            if sel is not None and 0 <= sel < len(items)
            else 'selected: none'
        )
        info = layout.row()
        info.label(sel_txt)
        info.label(str(state['status']), align='right', muted=True)

        w = float(state['size'])
        layout.grid_view(
            state,
            'selected',
            items,
            item_size=(w, round(w * 0.65)),
            spacing=float(state['spacing']),
            mode=str(state['mode']),
            show_label=str(state['show_label']),
            on_activate=on_activate,
            height=None,
        )

        item = state['preview']
        if item is not None and (
            pop := layout.popup(
                'preview', width=360, centered=True, backdrop=True,
                dismiss_on_outside=True,
            )
        ):
            pop.label(str(item.get('label', '')))
            if item.get('subtitle'):
                pop.label(str(item['subtitle']), muted=True)
            pop.separator()
            if item.get('image') is not None:
                pop.image(item['image'], height=200)
            elif 'color' in item:
                pop.prop(item, 'color', label='', widget='color', expand=True)
            else:
                pop.label('text card item', muted=True)
            pop.separator()
            btns = pop.row(align=True)
            btns.stretch()
            if btns.button('close'):
                layout.close_popup()

    win = QtWidgets.QMainWindow()
    win.setWindowTitle('pyggy.qt - grid_view (pyside6)')
    win.resize(740, 480)
    win.setCentralWidget(PyggyWidget(draw_ui))
    win.show()
    sys.exit(qt_app.exec())


if __name__ == '__main__':
    main()
