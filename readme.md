# pyggy

![pyggy icon](assets/pyggy_icon.svg)

Lightweight, 100% Python immediate-mode UI library - zero compilation, no signals/slots, no widget-owned state.

Run the exact same `draw_ui(layout)` code in two first-class backends:

- **Standalone desktop windows** via **Pyglet 2.1+** (`pyggy.run` / `pyggy.App`) or **PySide6 / PySide2** (`pyggy.qt.run`)
- **Embedded Qt widgets** via pure-`QPainter` **PySide6 / PySide2** (`pyggy.qt.PyggyWidget`) - zero OpenGL and zero `pyglet` required (ideal for Nuke, Maya, Houdini, and existing Qt apps)

![pyggy data-driven multi-view showcase](assets/multiview_showcase.gif)

## Philosophy

`pyggy` keeps your application logic plain Python by separating data, layout, and rendering:

- **Data-driven (`prop`)**: Widgets never store values. `layout.prop(data, 'key', ...)` reads and mutates plain `dict`s or Python objects directly. Keep `app_data` 100% JSON-serializable, call `refresh()` after external edits, and `invalidate()` after reloading from disk.
- **Single-pass layout (`layout`)**: Top-Left `(0, 0)` coordinates supporting flat sub-layouts (`col = p.column(align=True)`) and optional `with` blocks, weighted and resizable multi-pane `row` / `column` splits, flexible `stretch()` spacers, and joined borders/corners.
- **Event-driven & fast (`ui` / `qt`)**: **0% idle CPU**, on-demand cached redraws, nested clipping, contextual mouse cursors, `Tab` / `Shift+Tab` focus navigation, and `layout.shortcut(...)`.

## Installation

Requires Python 3.10+:

```bash
pip install pyggy-gui
```

To embed inside a DCC (Nuke, Maya, Houdini) that already ships PySide6 or PySide2 without installing `pyglet`:

```bash
pip install --no-deps pyggy-gui
```

## Quick start

### Standalone window (Pyglet)

```python
import pyggy

app_data = {
    'title': 'My Project',
    'speed': 1.5,
    'enabled': True,
    'mode': 'linear',
    'notes': '',
}

def draw_ui(layout: pyggy.Layout) -> None:
    p = layout.panel('Settings')
    p.prop(app_data, 'title', label='Name', placeholder='Untitled...')

    col = p.column(align=True)
    col.prop(app_data, 'speed', widget='slider', min_val=0.0, max_val=10.0)
    col.prop(app_data, 'enabled', label='Active', widget='checkbox')

    p.prop(
        app_data,
        'mode',
        widget='enum',
        items=['linear', 'bezier', 'step'],
        expand=True,
    )
    p.prop(
        app_data,
        'notes',
        label='Notes',
        widget='text_area',
        height=100,
        placeholder='Write notes here...',
    )

    layout.stretch()
    bar = layout.row(align=True)
    bar.stretch()
    if bar.button('Reset'):
        app_data['speed'] = 1.0
    if bar.button('Apply') or layout.shortcut('ctrl+s'):
        print(app_data)

pyggy.run(
    draw_ui,
    title='pyggy',
    width=460,
    height=420,
    icon='assets/pyggy_icon.png',
    on_file_drop=lambda paths: print('Dropped:', paths),
)
```

### Embedded in Qt / PySide6 / PySide2 (`pyggy.qt`)

Use the exact same `draw_ui(layout)` inside any `QMainWindow`, dock, or DCC panel with pure `QPainter` rendering (zero OpenGL, zero `pyglet`), or launch a standalone Qt window via `pyggy.qt.run(draw_ui, ...)` (set `QT_BINDING=PySide2` or `PySide6` to force a specific binding):

```python
from PySide6 import QtWidgets
from pyggy.qt import PyggyWidget

qt_app = QtWidgets.QApplication([])
win = QtWidgets.QMainWindow()
view = PyggyWidget(draw_ui, on_file_drop=lambda paths: print('Dropped:', paths))
win.setCentralWidget(view)
win.show()
qt_app.exec()
```

## Widgets & features

### Containers & layout

- `column(spacing=None, align=False, weights=None, resizable=False, collapsible=False, panes_open=None, height=None, enabled=True)`
- `row(spacing=None, columns=None, align=False, weights=None, resizable=False, collapsible=False, panes_open=None, enabled=True)`
- `split(factor=0.4, spacing=None, align=False, resizable=False, collapsible=False, panes_open=None, enabled=True)` - two-column shortcut to `row`
- `box(padding=None, enabled=True)` & collapsible `panel(title, default_open=True, enabled=True)`
- `frame(x=None, y=None, width=None, height=None, scrollable=False, border=True, padding=None, enabled=True)` & `scroll_area(...)`
- `menu_bar(enabled=True)` + `.menu(title, items, enabled=True)` - hover-switching, `'---'` separators
- `tabs(data, key, items, expand=False, on_close=None, enabled=True)` - compact Qt-style tabs by default, full-width with `expand=True`, optional close cross via `on_close(value)`
- `separator(height=None, line=True)` & `stretch(weight=1.0)` - flexible vertical or horizontal spacer
- `id_scope(scope_id)` - transparent ID scope preserving scroll, fold, and focus state across dynamic lists or conditional widgets

### Data-bound properties (`layout.prop(data, key, ...)`)

- `str`: single-line text input (default) | `widget='text_area'` (multi-line editor with clipboard `Ctrl+A/C/X/V`; pass `height=None` to fill remaining vertical space), both supporting `placeholder='...'`
- `bool`: toggle button (default) | `widget='checkbox'`
- `int` / `float`: pointer-locked infinite horizontal drag (`Shift` for fine precision) + click-to-type with Nuke-style `Up` / `Down` decimal nudging (`Right` at the end of a float appends decimals; also supported in numeric `table` cells) | `widget='slider'`
- `enum`: `widget='enum', items=[...]` scrollable dropdown (default; `searchable=True` for live filtering, `editable=True` for freeform combobox editing) | joined radio buttons (`expand=True`)
- `list` / `tuple` (2-4 numbers): `widget='vec'` (default) | `widget='color'` (swatch + HSV wheel popup, or inline wheel + pointer-locked infinite HDR value bar with `expand=True`; `Shift+drag` on the wheel for relative fine adjustment, `Ctrl+drag` to lock Hue on radial motion or Saturation on circular motion; pass `wheel='offset'` for signed color shifts around `0.0`)
- `props(data, keys=None, specs=None, exclude=(), enabled=True)`: batch-render a `dict` or object in one call (auto-detects supported types, accepts per-key kwargs dicts or widget-kind shorthands like `{'tint': 'color'}`)

### Display, navigation, overlays & canvas

- `label(text, align='left', muted=False)`, `button(text='', icon=None, color=None, text_color=None, selected=False)`, `progress_bar(value)`
- `shortcut('ctrl+s')` - keyboard shortcuts + automatic `Tab` / `Shift+Tab` focus navigation across text, numeric, `bool`, and `enum` fields
- `image(source, height=150, fit='contain'|'cover'|'stretch', opacity=1.0)` - file path (including `.svg` on Qt), `QIcon`/`QPixmap`/`QImage`, or `pyglet.image`
- `list_view(data, key, items, height=140, icon_key='icon', icon_fn=None, on_activate=None, selection_key=None)` - scrollable list with per-item icons, keyboard nav, multi-selection, double-click activation, and deselection
- `grid_view(data, key, items, item_size=(140, 100), spacing=6, mode='grid'|'list', show_label='below'|'hover'|'always'|'none', on_activate=None, height=260, selection_key=None)` - virtualized selectable grid or list of images, color swatches, and text cards with arrow-key navigation and multi-selection
- `table(data, key, columns, rows, weights=None, resizable=True, sortable=True, editable=False, height=180, on_activate=None, selection_key=None)` - data-driven multi-column table with checkboxes, inline text/number editing, enum dropdowns, sliders, buttons, sorting, double-click/Enter activation, multi-selection, and arrow-key navigation
- `tree_view(data, key, nodes, height=180, name_key='name', label_key='label', icon_key='icon', checked_key='checked', on_activate=None, selection_key=None, columns=None, weights=None, resizable=True, header=True)` - collapsible hierarchy on nested dicts (`label`-only nodes work out of the box with index paths, optional `name` for stable IDs, optional bool `checked` for native checkboxes + `Space` toggle, optional multi-column Outliner layout with resizable headers, per-node icons, multi-selection, arrow-key navigation, and double-click activation)
- `popup(popup_id, width=240, height=None, centered=False, backdrop=False, dismiss_on_outside=None)` / `open_popup(popup_id)` / `close_popup()`
- `context_menu(items)`, `tooltip(text)`, `dropped_files()`, & `drag_source(payload, kind='item', label=None)` / `drop_target(accept=None)` - attached to the previous widget/container (`dropped_files()` and `drop_target()` also work on `Canvas`)
- `canvas(x=None, y=None, width=None, height=None, pan_zoom=True)` - clipped 2D viewport with local & world pan/zoom coords, filtered mouse events, embedded widget sub-layouts (`cv.layout(key, x, y, width, ...)`), and cached `draw_grid`, `draw_rect`, `draw_circle`, `draw_line`, `draw_bezier`, `draw_image`, `draw_text` (identical across Pyglet and `pyggy.qt`)

![pyggy interactive canvas showcase](assets/canvas_showcase.gif)

![pyggy interactive timeline showcase](assets/timeline_showcase.gif)

### Interactions & utilities

- **Disabling**: set `col.enabled = False` on any container or pass `enabled=False` to any widget; hover tooltips still trigger on disabled widgets.
- **Hover copy/paste & reset**: hover any `prop` and press `Ctrl+C` / `Ctrl+V` (Blender-style) to copy or paste its value via the OS clipboard (colors accept both `[r, g, b(, a)]` and `#hex`), or pass `default=...` and press `Delete` / `Backspace` while hovering to reset it to its default value.
- **Multi-selection**: initialize the bound selection value as a `list` or `set` (e.g. `state = {'selected': []}`) on `list_view`, `grid_view`, `table`, or `tree_view` (or pass `selection_key='selected'` alongside a single active index) for `Ctrl+Click`, `Shift+Click`, `Ctrl+Shift+Click`, `Shift+Arrows`, and `Ctrl+A`.
- **Icons everywhere**: pass `icon=` to `button(...)`, `icon_key`/`icon_fn` to `list_view`/`tree_view`, or `(value, label, icon)` / `{'value': ..., 'label': ..., 'icon': ...}` items to `tabs`, `enum` (dropdown/radio), `menu_bar.menu`, `context_menu`, and table enum columns. 40 built-in font-independent line icons (`plus`, `minus`, `close`, `check`, `left`, `right`, `up`, `down`, `edit`, `trash`, `refresh`, `import`, `export`, `save`, `copy`, `undo`, `redo`, `file`, `folder`, `options`, `filter`, `home`, `eye`, `eye_off`, `search`, `grid`, `list`, `play`, `pause`, `stop`, `lock`, `unlock`, `star`, `info`, `warning`, `expand`, `user`, `file_new`, `increment`, `range`) work everywhere an icon is accepted, and `pyggy.qt.make_icon(name)` converts them into standard `QIcon`s for native Qt widgets.
- **Native OS file dialog**: `pyggy.file_dialog(mode='open'|'save'|'dir', title=None, directory=None, default_name=None, filters=None, multiple=False)` uses `QFileDialog` when a Qt app is active, or `zenity` / `kdialog` / `osascript` / `tkinter` in standalone Pyglet apps.

## Live JSON themes

Themes are plain JSON-serializable dicts bound in place (use `PYTHONPATH=. python3 demos/demo_theme_editor.py` to edit, preview, load, and save theme JSON files live, with Dark, Neutral Grey, and Light presets):

```python
theme = pyggy.make_theme({'corner_radius': 4.0, 'ui_scale': 1.0})
# pyggy.save_theme('theme.json', theme)
# theme = pyggy.load_theme('theme.json')

app = pyggy.App(draw_ui, theme=theme, icon='assets/pyggy_icon.png')
app.run()
```

![pyggy live theme editor](assets/theme_editor.gif)

## Documentation

- [docs/design.md](docs/design.md) - API philosophy and design guardrails
- [docs/guide.md](docs/guide.md) - full API reference and examples

## Demos & tests

Run from the repository root:

```bash
export PYTHONPATH=.  # Use this checkout, no install needed

python3 demos/demo_all.py  # All-in-one showcase of every feature (Pyglet or --qt)
python3 demos/demo_theme_editor.py  # Live theme editor: edit, preview, load/save JSON (Pyglet or --qt)
python3 demos/demo_core.py  # Core widgets, aligned layouts, live theme
python3 demos/demo_props.py  # Batch forms from dicts & objects via layout.props() (Pyglet or --qt)
python3 demos/demo_overlays.py  # Scrollable frames, text_area, overlays, list_view, Save/Load JSON
python3 demos/demo_canvas.py  # Interactive pan/zoom Canvas: node graph & 2D stage lighting with embedded widgets (Pyglet or --qt)
python3 demos/demo_studio.py  # Studio layout: menu_bar, Outliner tree_view, tabs, disabled, image
python3 demos/demo_multiview.py  # Single dict synced live across 4 different views & widgets
python3 demos/demo_dialog.py  # Centered backdrop popups, cursor popover, stretch() footer, shortcuts
python3 demos/demo_table.py  # Data-driven table: checkboxes, inline editing, sliders, enums, buttons
python3 demos/demo_color.py  # Inline HSV color wheels with infinite HDR value bar + popup swatches
python3 demos/demo_timeline.py  # Interactive 1D frame timeline with zoom, scrub, and colored strips
python3 demos/demo_nla.py  # Mini NLA video player & timeline (requires ffmpeg; Pyglet or --qt)
python3 demos/demo_grid.py  # Virtualized grid_view: images, colors, text cards, grid/list modes
python3 demos/demo_grid_pyside6.py  # PySide6 QPixmap grid_view with sliders and double-click preview
python3 demos/demo_icons.py  # Icons across buttons, list_view, tree_view, tabs, enum, and menus
python3 demos/demo_glyphs.py  # Browse all 40 built-in line icons and copy name to clipboard
python3 demos/demo_file_drop.py  # Per-zone OS file drag-and-drop demo (Pyglet or --qt)
python3 demos/demo_multiselect.py  # Multi-selection across list_view, grid_view, table, tree_view (Pyglet or --qt)
python3 demos/demo_tree_check.py  # Minimal label-only checkable tree_view demo
python3 demos/demo_pyside6.py  # Pure QPainter PySide6 integration (pyggy.qt, zero OpenGL/pyglet)

python3 -m unittest discover -s tests -v
```
