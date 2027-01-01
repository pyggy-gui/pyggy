# pyggy guide & API reference

Complete reference of all containers, widgets, overlays, custom `Canvas` drawing, disabling, JSON persistence, and live theming in **pyggy**.

---

## Table of contents

1. [Core concepts](#1-core-concepts)
2. [Launching an application](#2-launching-an-application)
3. [Containers & layout](#3-containers--layout)
4. [Disabling widgets & containers (`enabled`)](#4-disabling-widgets--containers-enabled)
5. [Data-bound properties (`layout.prop`)](#5-data-bound-properties-layoutprop)
6. [Display, navigation & data views](#6-display-navigation--data-views)
7. [Overlays (`tooltip`, `context_menu`, `popup`)](#7-overlays-tooltip-context_menu-popup)
8. [Custom 2D `Canvas`](#8-custom-2d-canvas)
9. [JSON save / load, `refresh()` & `invalidate()`](#9-json-save--load-refresh--invalidate)
10. [Live themes](#10-live-themes)
11. [Embedding in Qt / PySide (`pyggy.qt`)](#11-embedding-in-qt--pyside-pyggyqt)
12. [Best practices](#12-best-practices)

---

## 1. Core concepts

`pyggy` separates your application into three independent layers so the same `draw_ui(layout)` function runs identically in standalone windows (**Pyglet 2.1+**) and embedded Qt panels (**PySide6 / PySide2** via pure `QPainter`):

- **`prop` (Data)**: Widgets never own values. `layout.prop(data, 'key')` reads and writes directly into plain Python `dict`s or objects (`getattr` / `setattr`). Keep business state (`app_data`) 100% JSON-serializable, and keep transient UI state (`ui_state`) separate.
- **`layout` (Geometry)**: Pure Top-Left `(0, 0)` (Y downward) single-pass layout tree. Supports both flat sub-layout handles (`col = p.column()`) and optional `with` blocks (`with p.column():`).
- **`ui` & Backends (Rendering & Events)**: Event-driven rendering (0% idle CPU) with cached primitives, nested clipping, contextual mouse cursors, and keyboard focus management - backed either by **Pyglet 2.1+** (`pyggy.App`) or pure-`QPainter` **PySide6 / PySide2** (`pyggy.qt.PyggyWidget`, zero OpenGL and zero `pyglet` required).

---

## 2. Launching an application

Write your UI once as a `draw_ui(layout: pyggy.Layout) -> None` function, then host it in either backend.

### Standalone window - `pyggy.run()` / `pyggy.App` (Pyglet)

```python
import pyggy

app_data = {'count': 0}

def draw_ui(layout: pyggy.Layout) -> None:
    layout.label(f"Count: {app_data['count']}")
    if layout.button('Increment'):
        app_data['count'] += 1

pyggy.run(
    draw_ui,
    title='Counter',
    width=400,
    height=200,
    resizable=True,
    icon='assets/pyggy_icon.png',  # optional PNG/ICO path or image object
    on_file_drop=lambda paths: print('Dropped:', paths),
)
```

Use `pyggy.App` when you need `app.refresh()`, `app.invalidate()`, `app.close()`, `app.set_theme(...)`, `app.set_icon(...)`, or `app.window`:

```python
theme = pyggy.make_theme({'corner_radius': 4.0})
app = pyggy.App(
    draw_ui,
    title='My Tool',
    width=960,
    height=600,
    resizable=True,
    theme=theme,
    icon='assets/pyggy_icon.png',
    on_file_drop=lambda paths: print('Dropped:', paths),
)
app.run()
```

Pass `on_file_drop=callback` (receiving `list[str]` of local OS paths) to handle drops globally across the window/widget, or call `layout.dropped_files()` (attached to the previous widget or container, just like `tooltip()` / `context_menu()`) or `cv.dropped_files()` on a `Canvas` for per-zone drops:

```python
left = cols.frame(border=True, height=None)
left.label('Drop images here')
for path in cols.dropped_files():
    add_image(path)
```

Both Pyglet and `pyggy.qt` enable OS drops automatically when `layout.dropped_files()` / `cv.dropped_files()` is used (pass `file_drops=False` to disable explicitly). Before callbacks run, `ui.mouse_x` and `ui.mouse_y` are updated to the drop location and a redraw is scheduled automatically.

### Embedded in Qt / PySide6 / PySide2 - `pyggy.qt.PyggyWidget`

Use the exact same `draw_ui` inside any `QMainWindow`, dock widget, or VFX DCC (Nuke, Maya, Houdini) with zero OpenGL and zero `pyglet` dependency:

```python
from PySide6 import QtWidgets
from pyggy.qt import PyggyWidget

qt_app = QtWidgets.QApplication([])
win = QtWidgets.QMainWindow()
view = PyggyWidget(draw_ui)
win.setCentralWidget(view)
win.show()
qt_app.exec()
```

See [Section 11](#11-embedding-in-qt--pyside-pyggyqt) for bidirectional Qt integration, `view.refresh()`, `view.invalidate()`, and multi-view hosting.

---

## 3. Containers & layout

Every container supports **flat style** (recommended for concise code) and **`with` blocks** (optional):

```python
# Flat style (less indentation)
col = layout.column(align=True)
col.button('One')
col.button('Two')

# Equivalent with-block style
with layout.column(align=True):
    layout.button('One')
    layout.button('Two')
```

### `column` and `row`

```python
col = layout.column(
    spacing=None, align=False, enabled=True,
    weights=None, resizable=False, collapsible=False, panes_open=None,
    height=None,
)
row = layout.row(
    spacing=None, columns=None, align=False, enabled=True,
    weights=None, resizable=False, collapsible=False, panes_open=None,
)
```

- `column`: Stacks children vertically (natural heights by default; trailing fixed-height footers after a `height=None` widget are automatically reserved).
- `row`: Splits available width equally across children (`columns=N` reserves N equal slots even if fewer items are added).
- `align=True`: Joins touching items with shared 1 px borders and automatically flattens internal rounded corners while keeping outer corners rounded.
- `weights=[...]`: Proportional ratios across children (e.g. `weights=[3, 1]` for a wide field + small button, or `weights=[0.18, 0.57, 0.25]` for a 3-pane layout).
- `resizable=True`: Makes dividers between children draggable with the mouse (works on both `row` and `column`, and can be nested arbitrarily).
- `collapsible`: Pass `True` (all panes) or a per-pane bool list (e.g. `[True, False, True]`) so dragging a divider past the edge snaps that pane shut; drag back or click the edge handle to restore its previous size.
- `panes_open`: Optional mutable `list[bool]` synced two-way with collapsible panes (toggle programmatically with shortcuts/buttons without resetting sibling pane widths).

```python
# Joined button bar
bar = layout.row(align=True)
bar.button('Cut')
bar.button('Copy')
bar.button('Paste')

# Proportional form row (75% input + 25% button)
r = layout.row(weights=[3, 1])
r.prop(app_data, 'path', label='')
r.button('Browse')

# Multi-pane resizable workspace with auto-collapsing outer sidebars
panes = [True, True, True]
root = layout.column(weights=[0.72, 0.28], resizable=True)
top = root.row(
    weights=[0.18, 0.57, 0.25],
    resizable=True,
    collapsible=[True, False, True],
    panes_open=panes,
)
tools = top.frame(scrollable=True)
cv = top.canvas()
props = top.frame(scrollable=True)
timeline = root.frame(scrollable=True)
```

### `split`

Two-column shortcut for `row(weights=[factor, 1.0 - factor], resizable=..., collapsible=..., panes_open=...)`:

```python
sp = layout.split(
    factor=0.35, spacing=None, align=False, enabled=True,
    resizable=False, collapsible=False, panes_open=None,
)
sp.label('Output', muted=True)
sp.prop(app_data, 'output_path', label='')
```

### `box`

Bordered rounded group container for visually grouping related controls:

```python
b = layout.box(padding=None, enabled=True)
b.label('Summary', muted=True)
b.progress_bar(0.75)
```

### `panel`

Collapsible section with clickable header and fold chevron. Its open/closed state is stored in UI state (never in `app_data`):

```python
# Simple flat style (children are automatically skipped when collapsed)
p = layout.panel('Transform', default_open=True, enabled=True)
p.prop(app_data, 'pos', label='Position')

# Optional truthy check to skip expensive work when collapsed
if p := layout.panel('Heavy Stats', default_open=False):
    stats = compute_expensive_stats()
    p.label(stats)
```

### `frame` and `scroll_area`

Clipped containers with optional vertical scrollbar (mouse wheel + thumb drag):

```python
# Absolute-positioned side panel stretching to bottom of window (height=None)
side = layout.frame(
    x=12,
    y=12,
    width=320,
    height=None,
    scrollable=True,
    border=True,
    padding=None,
    enabled=True,
)

# Flow-positioned scrollable region (no x/y)
area = side.scroll_area(height=180)
for i in range(30):
    area.label(f'Row {i}')
```

- Pass `x` and/or `y` for absolute window placement. Leaving `width=None` or `height=None` auto-stretches to the window edge minus padding.
- `scroll_area(...)` is a direct alias to `frame(scrollable=True, border=False)`.

### `stretch` and `separator`

- `stretch(weight=1.0)`: Flexible empty spacer absorbing remaining space vertically inside a `column` (or root) or horizontally inside a `row`.
- `separator(height=None, line=True)`: Fixed vertical spacing with an optional horizontal divider line.

```python
layout.separator()  # default height with thin line
layout.separator(height=16, line=False)  # pure vertical spacer

# Classic dialog: settings on top, Cancel / OK pinned to bottom-right
p = layout.panel('Export Settings')
p.prop(app_data, 'path', label='Output')
layout.stretch()

bar = layout.row(align=True)
bar.stretch()
bar.button('Cancel')
bar.button('OK')
```

### Stable IDs for dynamic lists (`id_scope`)

Widgets get automatic IDs from their position inside their parent container. When items are inserted, removed, or reordered dynamically (or a conditional banner appears above a scrollable view), wrap each dynamic block in `id_scope(key)` to keep panel fold state, scroll offsets, and text focus stable:

```python
for shot in shots:
    with layout.id_scope(shot['id']):
        if p := layout.panel(shot['name']):
            p.prop(shot, 'note')
```

---

## 4. Disabling widgets & containers (`enabled`)

`enabled` is a plain Python boolean evaluated every frame - nothing is injected into `app_data`. You can derive it from business data, a computed condition, or transient UI state.

### Disable an entire container

```python
p.prop(item, 'locked', label='Lock Item', widget='checkbox')

fields = p.column()
fields.enabled = not item['locked']
fields.prop(item, 'name', label='Name')
fields.prop(item, 'pos', label='Position')
fields.prop(item, 'visible', label='Visible', widget='checkbox')
```

You can also pass `enabled=` directly to any container (`column`, `row`, `split`, `box`, `panel`, `frame`, `scroll_area`, `menu_bar`):

```python
row = p.row(align=True, enabled=can_edit)
row.button('Apply')
row.button('Reset')
```

### Disable a single widget

Every interactive widget (`button`, `prop`, `tabs`, `list_view`, `grid_view`, `table`, `tree_view`, `canvas`, `shortcut`, `menu`, `label`, `progress_bar`, `image`) accepts `enabled=`:

```python
can_reset = not item['locked'] and any(v != 0.0 for v in item['pos'])
if p.button('Reset Position', enabled=can_reset):
    item['pos'] = [0.0, 0.0, 0.0]
if not can_reset:
    p.tooltip('Unlock item or move it away from (0, 0, 0)')
```

### Disabled behavior

- Dimmed uniformly using `theme['disabled_alpha']` (default `0.42`).
- Blocks clicks, drags, hover highlights, wheel scrolling, and context menus.
- Immediately releases focus if an active text or numeric field becomes disabled.
- **`tooltip(...)` still triggers on hover** so you can explain why a control is disabled.

---

## 5. Data-bound properties (`layout.prop`)

```python
changed = layout.prop(
    data,
    key,
    label=None,  # defaults to key with '_' as spaces; pass '' for no label
    widget=None,  # auto-detected from value type if None
    min_val=None,
    max_val=None,
    step=None,
    precision=2,
    items=None,  # for widget='enum'
    expand=False,  # radio buttons for enum; inline wheel + HDR bar for color
    height=...,  # auto by default; pass None on text_area to fill height
    enabled=True,
    placeholder='',  # hint shown when str, text_area, or editable enum is empty
    wheel='hsv',  # 'hsv' or 'offset' for widget='color'
    searchable=False,  # live substring filter on enum dropdowns
    editable=False,  # freeform combobox editing on enum dropdowns
    default=...,  # optional value restored on hover + Delete/Backspace
)
```

`layout.prop(...)` returns `True` on the frame the user modifies the value. Hovering any `prop` widget and pressing `Ctrl+C` / `Ctrl+V` copies or pastes its value via the OS clipboard (Blender-style; colors accept both `[r, g, b(, a)]` and `#hex`).

### `str` - Single-line text & multiline `text_area`

```python
# Single-line text input (auto-detected from str) with optional placeholder
layout.prop(app_data, 'title', label='Name', placeholder='Untitled...')

# Multiline text editor with Caret, scrolling, and OS clipboard (Ctrl+A/C/X/V)
# Pass height=None to stretch and fill remaining vertical space
layout.prop(
    app_data, 'notes', label='Notes', widget='text_area',
    height=120, placeholder='Write notes here...',
)
```

### `bool` - Toggle button & checkbox

```python
# Toggle button (default for bool)
layout.prop(app_data, 'wireframe', label='Wireframe')

# Checkbox with checkmark
layout.prop(app_data, 'active', label='Active', widget='checkbox')
```

### `int` & `float` - Draggable number & slider

- **Drag horizontally** to adjust value (hold `Shift` for fine precision). On draggable numeric fields and the `color` value bar, the pointer locks while dragging so screen edges never limit travel, and restores to its starting position on release.
- **Single-click** to enter keyboard text-entry mode (`Enter` commits, `Esc` cancels). While editing any numeric field (including `vec`, `color`, and numeric `table` cells), press `Up` / `Down` to nudge the exact decimal place after the cursor live (Nuke-style; at the end of a float it appends the next decimal place), or press `Right` past the end of a float to append a `0` / `.0`.

```python
# Draggable int / float (default)
layout.prop(app_data, 'samples', min_val=1, max_val=256, step=1)
layout.prop(app_data, 'scale', min_val=0.01, max_val=10.0, step=0.05, precision=3)

# Slider bar (requires min_val and max_val)
layout.prop(app_data, 'speed', widget='slider', min_val=0.0, max_val=10.0)
```

### `enum` - Dropdown & joined radio buttons

`items` accepts either plain strings or `(value, display_label)` tuples:

```python
modes = ['linear', 'bezier', 'step']
# or: modes = [('lin', 'Linear'), ('bez', 'Bezier'), ('stp', 'Step')]

# Dropdown menu (default; automatically scrolls when long)
layout.prop(app_data, 'mode', widget='enum', items=modes)

# Searchable dropdown for large lists (live multi-word substring filter)
layout.prop(app_data, 'shot', widget='enum', items=shots, searchable=True)

# Editable combobox (type a custom value or pick from the dropdown chevron)
layout.prop(app_data, 'preset', widget='enum', items=presets, editable=True)

# Joined radio buttons in a row
layout.prop(app_data, 'mode', widget='enum', items=modes, expand=True)
```

### `vec` - 2-4 element vectors

Auto-detected for `list` or `tuple` of 2 to 4 numbers (preserves `list` vs `tuple` on write):

```python
app_data['pos'] = [1.0, 2.5, 0.0]
layout.prop(app_data, 'pos', label='Position', step=0.1, precision=2)
```

### `color` - RGB / RGBA float colors (HSV wheel + infinite HDR value bar)

```python
app_data['tint'] = [0.9, 0.5, 0.6, 1.0]

# Compact color swatch that opens a floating HSV color wheel popup on click
layout.prop(app_data, 'tint', label='tint', widget='color')

# Inline HSV color wheel + infinite vertical HDR value bar + RGB/(A) fields
# (Shift+drag on wheel for relative fine adjustment without jumping,
#  Ctrl+drag to lock Hue on radial motion or Saturation on circular motion;
#  double-click or Delete/Backspace on the wheel resets saturation to 0.0,
#  and on the value bar resets value to 1.0)
layout.prop(
    app_data, 'tint', label='tint', widget='color', expand=True, height=132,
)

# Offset wheel for color grading (add / offset knobs): the wheel shifts the
# color around its rgb mean, the bar moves the mean, values can be negative
# (double-click or Delete/Backspace on the wheel resets the color shift to 0.0,
#  and on the bar resets the mean to 0.0)
layout.prop(
    app_data, 'offset', label='offset', widget='color', expand=True,
    wheel='offset',
)
```

### Binding to plain Python objects

`prop` works identically on custom objects via `getattr` / `setattr`:

```python
class Camera:
    def __init__(self) -> None:
        self.focal_length = 50.0
        self.dof = True

cam = Camera()

def draw_ui(layout: pyggy.Layout) -> None:
    layout.prop(cam, 'focal_length', widget='slider', min_val=12.0, max_val=200.0)
    layout.prop(cam, 'dof', label='Depth of Field', widget='checkbox')
```

### Multi-view sync (same data, multiple widgets)

Because widgets never duplicate state, binding the same key to multiple widgets keeps them in sync automatically with zero glue code:

```python
layout.prop(app_data, 'mode', widget='enum', items=modes)  # dropdown
layout.prop(app_data, 'mode', widget='enum', items=modes, expand=True)  # radio
layout.tabs(app_data, 'mode', modes)  # tabs
```

### Batch properties (`layout.props`)

Render an entire settings `dict` or object in one call (auto-detecting widget types and skipping non-prop values like nested dicts or `None`), with optional per-key `specs` (a kwargs `dict` or a widget kind string shorthand) and `exclude`:

```python
layout.props(
    app_data,
    specs={
        'speed': {'widget': 'slider', 'min_val': 0.0, 'max_val': 10.0},
        'mode': {'widget': 'enum', 'items': ['linear', 'bezier', 'step']},
        'tint': 'color',
        'active': 'checkbox',
    },
    exclude=('internal_id',),
)
```

---

## 6. Display, navigation & data views

### `label`, `button`, `progress_bar`

```python
layout.label('Section Title', align='left')  # align: 'left' | 'center' | 'right'
layout.label('Helper caption', muted=True)

if layout.button('Render', icon='assets/pyggy_icon.png') or layout.shortcut('ctrl+r'):
    start_render()

if layout.button(icon='assets/pyggy_icon.png'):  # compact icon-only toolbar button
    open_settings()

# Custom RGB/RGBA button fill (auto-contrasting text), optional text_color & selected outline
layout.button('Warm', color=(0.85, 0.45, 0.25), selected=True)
layout.button('Custom', color=(0.2, 0.2, 0.2), text_color=(0.9, 0.8, 0.4, 1.0))

if layout.shortcut('delete'):  # ignored automatically while typing
    delete_selected()

layout.progress_bar(0.65)  # displays '65%'
layout.progress_bar(0.65, text='13 / 20 frames')  # custom caption
```

`Tab` and `Shift+Tab` automatically cycle focus across all enabled text, numeric, `bool` (checkbox/toggle), and `enum` fields (use `Space`/`Enter` to toggle a checkbox or open a dropdown, `←`/`→` or `↑`/`↓` to switch enum values, and `Esc` to cancel; disabled widgets and collapsed panels are skipped). `layout.shortcut(combo, when_typing=None, enabled=True)` supports modifiers (`ctrl`/`cmd`, `shift`, `alt`) and keys (`a`-`z`, `0`-`9`, `f1`-`f12`, `space`, `enter`/`return`, `tab`, `delete`/`del`, `insert`/`ins`, `backspace`, `escape`/`esc`, `plus`/`+`, `minus`/`-`, `left`/`right`/`up`/`down`, `home`, `end`, `pageup`, `pagedown`) identically in Pyglet and `pyggy.qt`.

### `image` and icons

Displays a cached image from a file path, `QIcon` / `QPixmap` / `QImage` (Qt backend), or `pyglet.image` object (Pyglet backend). On `pyggy.qt`, `.svg` files render natively through `QtGui.QIcon`; on Pyglet, raster formats (PNG, JPEG, BMP, etc.) load natively and `.svg` paths are safely ignored.

```python
layout.image(
    'assets/pyggy_icon.png',
    height=140,
    fit='contain',  # 'contain' | 'cover' | 'stretch'
    border=True,
    opacity=1.0,  # 0.0..1.0
)
```

Icons work across buttons, lists, trees, tabs, enums (dropdown and radio), menus, context menus, and table enum columns:

```python
# Icon-only or icon + text buttons
layout.button(icon=play_icon)
layout.button('Play', icon=play_icon)

# Built-in line icons, drawn without fonts or images so they look the same
# with every font (see pyggy.glyph_names / pyggy.icons or demos/demo_glyphs.py)
# 'plus', 'minus', 'close', 'check', 'left', 'right', 'up', 'down',
# 'edit', 'trash', 'refresh', 'import', 'export', 'save', 'copy',
# 'undo', 'redo', 'file', 'folder', 'options', 'filter', 'home',
# 'eye', 'eye_off', 'search', 'grid', 'list', 'play', 'pause', 'stop',
# 'lock', 'unlock', 'star', 'info', 'warning', 'expand', 'user',
# 'file_new', 'increment', 'range'
layout.button(icon='plus')

# Register your own vector line icons in normalized [-1, 1] coords (Y downward)
pyggy.register_icon('diamond', [
    [(0.0, -0.85), (0.85, 0.0), (0.0, 0.85), (-0.85, 0.0), (0.0, -0.85)],
])
layout.button('Gem', icon='diamond')

# Use the same icons in standard Qt widgets (QPushButton, QAction, QMenu...)
from pyggy.qt import make_icon
qt_btn = QtWidgets.QPushButton(make_icon('refresh'), 'refresh')

# 3-tuples (value, label, icon) or dicts work in tabs, enum, menu, context_menu
layout.tabs(app_data, 'tab', [
    ('files', 'Files', folder_icon),
    ('view', '', grid_icon),  # icon-only tab
])
layout.prop(
    app_data, 'mode', label='Mode', widget='enum', expand=True,
    items=[('grid', '', grid_icon), ('list', '', list_icon)],
)
```

### `menu_bar` and `menu`

Top horizontal menu bar with hover-switching between menus and `'---'` divider entries:

```python
mb = layout.menu_bar()

file_act = mb.menu('File', ['New', '---', 'Save', 'Load', '---', 'Quit'])
if file_act == 'Save':
    save_file()
elif file_act == 'Quit':
    app.close()

edit_act = mb.menu('Edit', [('undo', 'Undo'), ('redo', 'Redo')])
```

### `tabs`

Horizontal tab strip bound to `data[key]`, returning the current active value. Tabs size compactly to their content on the left by default (`expand=False`, Qt-style); pass `expand=True` for equal full-width tabs:

```python
tab = layout.tabs(
    app_data, 'active_tab', ['General', 'Render', 'Notes'], expand=False,
)
if tab == 'General':
    layout.prop(app_data, 'title')
elif tab == 'Render':
    layout.prop(app_data, 'samples')
elif tab == 'Notes':
    layout.prop(app_data, 'notes', widget='text_area', height=120)
```

Pass `on_close` to show a close cross on each tab. Clicking it calls `on_close(value)` and does not change the active tab, so pick a new one when the active tab is closed:

```python
tab = layout.tabs(app_data, 'active_doc', docs, on_close=docs.remove)
if tab not in docs and docs:
    app_data['active_doc'] = tab = docs[0]
```

### `list_view`

Scrollable selectable list bound to an integer active index:

```python
items = ['Cube', 'Sphere', 'Camera', 'Key Light']
app_data['selected_idx'] = 0

if layout.list_view(app_data, 'selected_idx', items, height=140):
    print('Selected:', items[app_data['selected_idx']])

# Dict items with automatic label and per-row icons (or custom icon_fn):
items = [
    {'label': 'sh010.exr', 'icon': file_icon},
    {'label': 'dailies.mov', 'icon': play_icon},
]
layout.list_view(app_data, 'selected_idx', items, height=140)

# Custom label, icon, and double-click/Enter activation:
layout.list_view(
    app_data,
    'selected_idx',
    objects,
    height=140,  # or None to fill remaining height
    label_fn=lambda obj: f"{obj['name']} ({obj['type']})",
    icon_fn=lambda obj: icon_for_type(obj['type']),
    on_activate=lambda idx, obj: open_item(obj),
)
```

Supports `Up`/`Down`/`PageUp`/`PageDown`/`Home`/`End` keyboard navigation with auto-scroll, `Enter`/double-click activation, and `Ctrl+Click` or empty-space deselection (`None`).

### `grid_view`

Virtualized selectable grid or list of image thumbnails, color swatches, or text/subtitle cards (or any mix of the three):

```python
items = [
    {'image': 'assets/pyggy_icon.png', 'label': 'sh010', 'subtitle': 'v012'},
    {'color': (0.82, 0.36, 0.28), 'label': 'terracotta', 'subtitle': 'clay'},
    {'label': 'outdoor_hdri', 'subtitle': '4k exr'},
]
app_data['selected_idx'] = 0

if layout.grid_view(
    app_data,
    'selected_idx',
    items,
    item_size=(140, 100),  # (w, h) or single float; resizable live
    spacing=6,
    mode='grid',  # 'grid' | 'list'
    fit='contain',  # 'contain' | 'cover' | 'stretch'
    show_label='below',  # 'below' | 'hover' | 'always' | 'none'
    on_activate=lambda idx, item: open_item(item),  # double-click or Enter
    height=None,  # None fills remaining height, or pass fixed pixel height
):
    print('selected:', app_data['selected_idx'])
```

Supports 4-arrow keyboard navigation (`Left`/`Right`/`Up`/`Down`/`Home`/`End` + auto-scroll), `Enter` / double-click activation, `Ctrl+Click` or empty-space deselect (`None`), and right-click `layout.context_menu(...)`.

### `tree_view`

Collapsible Outliner bound to nested dicts/objects. Fold state lives in UI state (never mutates your tree data):

- Nodes only need `'label'` - when `'name'` is omitted, `tree_view` uses the node's index path tuple (e.g. `(0, 1)`) so duplicate labels never collide and folding does not shift selection.
- Add optional `'name'` for a stable string identifier (and optional `'label'` for custom display text).
- Add optional `'checked': True | False` to render native checkboxes on checkable nodes (folders without `'checked'` show only their fold chevron).

```python
# Minimal label-only tree with checkboxes
app_data['active'] = (0, 0)
app_data['tree'] = [
    {
        'label': '2026',
        'children': [
            {'label': 'alps winter', 'checked': True},
            {'label': 'portraits', 'checked': False},
        ],
    },
]

layout.tree_view(
    app_data,
    'active',
    app_data['tree'],
    height=180,  # or None to fill remaining height
    name_key='name',
    label_key='label',
    children_key='children',
    icon_key='icon',
    checked_key='checked',
    default_open=True,
    columns=[('label', 'item'), ('status', 'status', 'right')],  # optional
    weights=[0.7, 0.3],
    resizable=True,
    header=True,
    on_activate=lambda node_id, node: open_node(node),
)
```

Supports `Up`/`Down`/`PageUp`/`PageDown`/`Home`/`End` navigation, `Right` to expand or enter the first child, `Left` to collapse or jump to the parent node, `Space` to toggle a node's checkbox, `Enter`/double-click activation (toggles branch if `on_activate` is omitted), and `Ctrl+Click` or empty-space deselection (`None`). Pass optional `columns` (strings, `(key, label[, align])` tuples, or column dicts, with column 0 rendering the hierarchy) for an Outliner-style multi-column layout with resizable headers.

### `table`

Data-driven, sortable, resizable, scrollable multi-column table bound directly to a list of dicts, objects, or tuples in a single call (zero loops, zero delegates):

- `bool` values render automatically as checkboxes (single-click or `Space`/`Enter`/`F2` to toggle when editable).
- `str`, `int`, and `float` cells edit inline on double-click or `Enter`/`F2` (preserving types). `editable` accepts `True`, `False`, or a list/set of editable column keys (e.g. `editable=['ok', 'status']`).
- Column dict specs also support rich cell widgets directly:
  - **Enum dropdown**: `{'key': 'status', 'items': ['queued', 'done']}` or per-row `{'key': 'version', 'items': lambda row: row['versions']}` (click chevron, double-click, or `Space`/`Enter`/`F2`).
  - **Slider**: `{'key': 'exposure', 'widget': 'slider', 'min_val': -2.0, 'max_val': 2.0}` (drag horizontally or double-click / `F2` to type).
  - **Button**: `{'key': 'action', 'widget': 'button', 'text': 'reset', 'on_click': fn}` (`fn(row)` receives the clicked row; `text` may also be a callable `fn(row)`).
- Supports arrow-key cell navigation (`Up`/`Down`/`Left`/`Right`/`Home`/`End` with auto-scroll), visual-only header sorting (never mutates `rows`), optional `on_activate=lambda idx, row: ...` on read-only double-click / `Enter`, and deselection (`Ctrl+Click` on the active row or click empty area below rows sets `data[key] = None`; `Esc` clears focus).

```python
app_data['selected'] = 0
app_data['shots'] = [
    {'ok': True, 'shot': 'sh010', 'version': 'v002', 'versions': ['v001', 'v002'], 'exposure': 0.0, 'status': 'done'},
    {'ok': False, 'shot': 'sh020', 'version': 'v003', 'versions': ['v001', 'v002', 'v003'], 'exposure': 0.65, 'status': 'rendering'},
]

layout.table(
    app_data,
    'selected',
    columns=[
        ('ok', 'ok', 'center'),
        'shot',
        {'key': 'version', 'items': lambda r: r['versions']},
        {'key': 'exposure', 'widget': 'slider', 'min_val': -2.0, 'max_val': 2.0},
        {'key': 'status', 'items': ['queued', 'rendering', 'done', 'error']},
        {'key': 'action', 'widget': 'button', 'text': 'reset', 'on_click': reset_shot},
    ],
    rows=app_data['shots'],
    weights=[0.45, 0.9, 0.95, 1.45, 1.15, 0.85],
    editable=True,
    height=210,
)
```

### Multi-selection (`list_view`, `grid_view`, `table`, `tree_view`)

All four collection views support multi-selection automatically when the bound value in `data[key]` is initialized as a `list` or `set` (JSON-serializable `list` is preserved as `list`, `set` is preserved as `set`):

```python
state = {'selected': []}  # list[int] (or list of node keys for tree_view)
layout.list_view(state, 'selected', items)
layout.grid_view(state, 'selected', items)
layout.table(state, 'selected', columns, rows)
layout.tree_view(state, 'selected', nodes)
```

If you also want a separate active/cursor item alongside the selection (e.g. for an inspector pane), pass `selection_key='selected'`:

```python
state = {'active': 0, 'selected': [0]}
layout.list_view(state, 'active', items, selection_key='selected')
```

Supported interactions:
- **Click**: select single item and set range anchor.
- **Ctrl+Click** (Cmd+Click on macOS): toggle item in or out of selection.
- **Shift+Click**: select contiguous range from anchor in visual order (even when `table` is sorted).
- **Ctrl+Shift+Click**: add range to existing selection.
- **Shift+Arrows / Shift+Home / Shift+End / Shift+PageUp / Shift+PageDown**: extend or shrink range from anchor.
- **Ctrl+A**: select all visible items.
- **Click empty space**: clear selection.

---

## 7. Overlays (`tooltip`, `context_menu`, `popup`)

### `tooltip`

Attaches a delayed hover bubble to the **immediately preceding widget** (works on disabled widgets too):

```python
layout.button('Bake')
layout.tooltip('Recompute lighting cache')
```

### `context_menu`

Attaches a right-click menu to the **immediately preceding widget**:

```python
layout.list_view(app_data, 'selected_idx', items, height=140)
action = layout.context_menu(['Duplicate', '---', 'Delete'])
if action == 'Duplicate':
    duplicate_selected()
elif action == 'Delete':
    delete_selected()
```

### `popup`, `open_popup`, `close_popup`

Floating popover or centered dialog rendered above the main UI (blocks background clicks and background shortcuts; closes on `Esc` or outside click):

```python
# Lightweight cursor popover (closes on outside click or Esc)
if layout.button('quick options'):
    layout.open_popup('quick_pop')

if pop := layout.popup('quick_pop', width=240):
    pop.prop(app_data, 'format', widget='enum', items=['png', 'exr'])

# Centered dialog with dimmed backdrop
# (dismiss_on_outside defaults to False when backdrop=True)
if layout.button('confirm...'):
    layout.open_popup('confirm_dlg')

if pop := layout.popup(
    'confirm_dlg',
    width=360,
    height=None,  # optional fixed height (enables pop.stretch())
    centered=True,
    backdrop=True,
    dismiss_on_outside=None,  # defaults to not backdrop
):
    pop.label('confirm')
    pop.separator()
    pop.label('delete shot sh010?')
    row = pop.row(align=True)
    row.stretch()
    if row.button('cancel'):
        layout.close_popup()
    if row.button('delete') or pop.shortcut('enter'):
        delete_shot()
        layout.close_popup()
```

### Internal drag-and-drop (`drag_source`, `drop_target`)

Attach `drag_source(payload, kind='item', label=None)` and `drop_target(accept=None)` to the immediately preceding widget (or to a container before adding children, or via `cv.drop_target(accept=None)` on a `Canvas`).

- Dragging activates after 5px of pointer movement so regular clicks on buttons or views still work normally.
- Valid targets highlight automatically on hover, a floating badge follows the pointer, and `Esc` cancels the drag.

```python
# Reorder items in a list
for i, item in enumerate(layers):
    col.button(item['name'])
    col.drag_source(i, kind='layer', label=item['name'])
    src = col.drop_target('layer')
    if src is not None and src != i:
        layers.insert(i, layers.pop(src))

# Drop onto a Canvas at exact world coordinates
if (asset := cv.drop_target('asset')) is not None:
    wx, wy = cv.mouse_world
    spawn_node(asset, wx, wy)
```

---

## 8. Custom 2D `Canvas`

`layout.canvas(...)` creates a clipped 2D viewport for node editors, timelines, curves, or image viewers. All `draw_*` helpers and pointer events work identically on both the Pyglet and `pyggy.qt` backends.

### Creating a canvas

```python
# Absolute placement stretching to window edges
cv = layout.canvas(
    x=340,
    y=12,
    width=None,
    height=None,
    pan_zoom=True,  # Middle-drag or Alt+Left-drag to pan, wheel to zoom
    min_zoom=0.2,
    max_zoom=5.0,
    border=True,
    bg_color=None,  # defaults to theme['canvas_bg']
)

# Or flow-positioned inside a column/panel:
cv = p.canvas(height=200, pan_zoom=False)
```

### Drawing helpers

Every drawing method takes a stable `key` (to cache and reuse shapes across redraws) and `space='world'` (affected by pan/zoom) or `space='local'` (fixed HUD overlay in Top-Left canvas pixels):

```python
cv.draw_grid(step=40.0, major_every=4)

cv.draw_rect(
    'node_1', 40, 60, 160, 80,
    color=(0.20, 0.20, 0.20, 1.0),
    border_color=(0.35, 0.35, 0.35, 1.0),
    border=1.0,
    radius=5.0,
    order=20,
    space='world',
)

cv.draw_circle('port_out', 200, 100, 6.0, color=(0.86, 0.86, 0.86, 1.0), order=25)
cv.draw_line('axis', 0, 0, 200, 0, color=(0.55, 0.55, 0.55, 1.0), thickness=1.5)
cv.draw_bezier('wire_1', 200, 100, 360, 180, color=(0.78, 0.78, 0.78, 1.0), thickness=2.0)
cv.draw_image('thumb', 'assets/pyggy_icon.png', 60, 80, w=64, h=64)
cv.draw_text('title', 'Node A', 52, 74, align='left', size=10.0)

# Fixed HUD badge in local pixel coordinates
cv.draw_text(
    'hud', f'Zoom: {int(cv.zoom * 100)}%',
    12, cv.height - 16,
    color=(0.63, 0.63, 0.63, 1.0),
    space='local',
    order=50,
)
```

### Filtered pointer events & hit testing

Canvas pointer properties automatically respect clipping, active overlays, and pan gestures:

- State: `cv.hovered`, `cv.widget_hovered`, `cv.mouse_local`, `cv.mouse_world`, `cv.delta_local`, `cv.delta_world`, `cv.left_pressed`, `cv.left_down`, `cv.left_dragging`, `cv.left_released`, `cv.right_pressed`, `cv.scroll_y`
- View control: `cv.pan_x`, `cv.pan_y`, `cv.zoom`, `cv.reset_view(pan_x=0.0, pan_y=0.0, zoom=1.0)`
- Hit helpers: `cv.hit_local_rect(x, y, w, h)`, `cv.hit_world_rect(x, y, w, h)`, `cv.hit_world_circle(x, y, r)`
- Coordinate conversion: `cv.world_to_local`, `cv.local_to_world`, `cv.local_to_gl`, `cv.world_to_gl`, `cv.local_rect_to_gl`, `cv.world_rect_to_gl`

```python
if cv.left_pressed and cv.hit_world_rect(node['x'], node['y'], 160, 80):
    ui_state['dragging'] = node['id']
if cv.left_dragging and ui_state['dragging'] == node['id']:
    node['x'] += cv.delta_world[0]
    node['y'] += cv.delta_world[1]
if cv.left_released:
    ui_state['dragging'] = None
```

### Direct Pyglet 2.1+ escape hatch (Pyglet backend only)

When running on the Pyglet backend, you can attach custom shaders, `pyglet.shapes`, or vertex lists directly to the clipped canvas layer:

```python
batch = cv.batch  # global Pyglet Batch
group = cv.layer(order=25)  # Pyglet Group clipped to cv.group (ScissorGroup)
```

### Embedded widgets inside a Canvas (`cv.layout`)

Place standard `pyggy` widgets (sliders, spinboxes, checkboxes, enums, color swatches, buttons) directly inside nodes or overlays on a `Canvas`:

```python
with cv.layout(node['id'], nx + 10, ny + 32, 160, order=24) as nl:
    nl.prop(node, 'gain', widget='slider', min_val=0.0, max_val=2.0)
    nl.prop(node, 'mode', widget='enum', items=['add', 'mul'])
```

- In `space='world'` (default), position and widget metrics follow `cv.pan` and `cv.zoom`, widgets stay clipped to the canvas, and hide automatically below `min_zoom` (`0.4` by default).
- Clicking or dragging an embedded widget automatically blocks `cv.left_pressed` underneath while keeping middle-drag pan and wheel zoom working.
- Pass `space='local'` for fixed screen-space HUD controls pinned over the canvas.

---

## 9. JSON save / load, `refresh()` & `invalidate()`

Because `app_data` stays completely free of backend objects and UI state, persistence is just standard `json`:

```python
import json
from pathlib import Path

SAVE_PATH = Path('project.json')

# Save
SAVE_PATH.write_text(json.dumps(app_data, indent=2), encoding='utf-8')

# Load & resynchronize active widgets (including focused text editors)
app_data.clear()
app_data.update(json.loads(SAVE_PATH.read_text(encoding='utf-8')))
app.invalidate()
```

- Call `app.refresh()` (or `view.refresh()` in `pyggy.qt`) after mutating `app_data` from outside `draw_ui` (threads, timers, Qt callbacks).
- Call `app.invalidate()` (or `view.invalidate()`) after replacing or reloading `app_data` so any focused text editor releases focus and immediately reflects the reloaded values.
- Call `app.close()` to close a standalone window safely (including from inside `draw_ui`).

### Native OS file & folder dialog

Use `pyggy.file_dialog(mode='open'|'save'|'dir', ...)` to open native system dialogs (automatically uses `QFileDialog` inside Qt apps, or `zenity` / `kdialog` / `osascript` / `tkinter` in standalone Pyglet apps):

```python
path = pyggy.file_dialog(
    'open',
    title='Open project',
    directory='.',
    filters=[('JSON', '*.json'), ('Videos', ['.mp4', '.mov'])],
)
paths = pyggy.file_dialog('open', title='Add clips', multiple=True)  # list[str]
out = pyggy.file_dialog(
    'save', default_name='project.json', filters='*.json',
)
folder = pyggy.file_dialog('dir', title='Select media folder')
```

---

## 10. Live themes

Themes are plain JSON-serializable dicts bound in place - all colors use `0.0..1.0` RGBA float tuples (same format as `widget='color'`), and mutating keys updates the UI immediately:

```python
# Create from defaults with overrides
theme = pyggy.make_theme({
    'corner_radius': 4.0,
    'accent': (0.92, 0.62, 0.69, 1.0),
    'disabled_alpha': 0.42,
})

# Save / load external JSON themes
pyggy.save_theme('theme.json', theme)
theme = pyggy.load_theme('theme.json')

# Bind to an App (or replace at runtime)
app = pyggy.App(draw_ui, theme=theme)
# app.set_theme(other_theme)
```

Because `theme` is a plain `dict`, you can even expose live theme controls (including `widget='color'` pickers) right inside your app:

```python
layout.prop(theme, 'corner_radius', widget='slider', min_val=0.0, max_val=10.0)
layout.prop(theme, 'accent', widget='color')
layout.prop(theme, 'disabled_alpha', widget='slider', min_val=0.15, max_val=0.85)
```

### Common theme keys

| Category | Keys |
| --- | --- |
| Surfaces | `window_bg`, `frame_bg`, `panel_bg`, `panel_header`, `panel_header_hot`, `box_bg`, `canvas_bg`, `canvas_grid`, `canvas_grid_major`, `canvas_axis`, `list_row_alt`, `border`, `separator` |
| Widgets | `widget_bg`, `widget_hot`, `widget_active`, `input_bg`, `input_hot`, `focus_border`, `accent`, `accent_hot`, `slider_fill`, `progress_bg`, `progress_fill`, `scrollbar_track`, `scrollbar_thumb`, `scrollbar_thumb_hot` |
| Overlays | `overlay_bg`, `overlay_border`, `overlay_hot`, `overlay_backdrop`, `tooltip_bg`, `tooltip_border`, `tooltip_delay` |
| Text | `text`, `text_muted`, `text_active`, `text_on_accent`, `caret`, `selection_bg`, `selection_text`, `font_name`, `font_size` |
| Metrics | `ui_scale` (`0.5..3.0` global UI scale), `row_height`, `panel_header_height`, `spacing`, `padding`, `box_padding`, `text_padding`, `border_width`, `corner_radius`, `disabled_alpha`, `scrollbar_width`, `separator_height`, `split_factor` |

---

## 11. Embedding in Qt / PySide (`pyggy.qt`)

`pyggy.qt` is an optional **pure-`QPainter`** backend (`QtWidgets.QWidget`) with **zero OpenGL and zero `pyglet` requirement** when used inside PySide6 or PySide2 (ideal for Nuke, Maya, Houdini, and standalone Qt apps). Core `pyggy` still keeps zero Qt dependencies.

```python
from PySide6 import QtWidgets
import pyggy
from pyggy.qt import PyggyWidget

qt_app = QtWidgets.QApplication([])

app_data = {'speed': 2.5, 'active': True}

def draw_ui(layout: pyggy.Layout) -> None:
    p = layout.panel('Controls')
    p.prop(app_data, 'speed', widget='slider', min_val=0.0, max_val=10.0)
    p.prop(app_data, 'active', widget='checkbox')

win = QtWidgets.QMainWindow()
view = PyggyWidget(draw_ui)
win.setCentralWidget(view)
win.show()
qt_app.exec()
```

- For a standalone Qt window with the same signature as `pyggy.run(...)`, use `pyggy.qt.run(draw_ui, title=..., width=..., height=..., theme=..., icon=..., on_file_drop=...)`.
- Set the `QT_BINDING` environment variable (`PySide6` or `PySide2`) to force a specific Qt binding; otherwise `pyggy.qt` prefers an already-imported binding or tries `PySide6` then `PySide2`.
- Call `view.refresh()` after mutating `app_data` from Qt callbacks.
- Call `view.invalidate()` after replacing/reloading `app_data`.
- Pass `on_file_drop=callback` to `PyggyWidget(...)` (or call `view.set_on_file_drop(callback)`), or simply use `layout.dropped_files()` inside `draw_ui` (auto-enables `acceptDrops` on the first frame; pass `file_drops=False` to opt out).
- Multiple `PyggyWidget` instances can coexist freely inside the same Qt window or DCC docks.
- See [demo_pyside6.py](../demos/demo_pyside6.py) for a full bidirectional Qt ↔ `pyggy` example.

---

## 12. Best practices

- **Keep `draw_ui` fast and deterministic**: `draw_ui` runs only on user events (0% idle CPU), and widget IDs are derived from the layout path plus `(id(data), key)`.
- **Keep `app_data` separate from `ui_state`**: Put persistent domain data in `app_data` and ephemeral flags (drag state, status messages, cached textures) in `ui_state`.
- **Prefer flat sub-layouts**: `col = p.column(align=True)` keeps code concise and easy to read; use `if p := layout.panel('...'):` when you want to skip computing data for a collapsed panel.
- **Check the demos**: See [demo_all.py](../demos/demo_all.py), [demo_theme_editor.py](../demos/demo_theme_editor.py), [demo_core.py](../demos/demo_core.py), [demo_props.py](../demos/demo_props.py), [demo_overlays.py](../demos/demo_overlays.py), [demo_canvas.py](../demos/demo_canvas.py), [demo_studio.py](../demos/demo_studio.py), [demo_dialog.py](../demos/demo_dialog.py), [demo_table.py](../demos/demo_table.py), [demo_color.py](../demos/demo_color.py), [demo_timeline.py](../demos/demo_timeline.py), [demo_nla.py](../demos/demo_nla.py), [demo_grid.py](../demos/demo_grid.py), [demo_grid_pyside6.py](../demos/demo_grid_pyside6.py), [demo_icons.py](../demos/demo_icons.py), [demo_glyphs.py](../demos/demo_glyphs.py), [demo_file_drop.py](../demos/demo_file_drop.py), [demo_multiselect.py](../demos/demo_multiselect.py), [demo_tree_check.py](../demos/demo_tree_check.py), [demo_multiview.py](../demos/demo_multiview.py), and [demo_pyside6.py](../demos/demo_pyside6.py) for complete runnable examples.
