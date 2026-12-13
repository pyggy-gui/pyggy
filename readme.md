# pyggy

![pyggy icon](assets/pyggy_icon.svg)

Lightweight, 100% Python immediate-mode UI library built on **Pyglet 2.x**.
Zero compilation, zero Qt/Tkinter/HTML — single dependency: `pyglet`.

## Philosophy

`pyggy` combines Blender's data-centric `prop` / `layout` / `ui` model with immediate-mode simplicity — no `register_class`, no signals/slots, no widget-owned state:

- **Data-centric (`prop`)**: Widgets never own data. `layout.prop(data, "key", ...)` reads and mutates plain `dict`s or Python objects directly. Keep `app_data` 100% JSON-serializable, and call `app.invalidate()` after `json.load()`.
- **Flat layout (`layout`)**: Pure Top-Left `(0, 0)` single-pass layout supporting flat sub-layouts (`col = p.column(align=True)`) and optional `with` blocks. Aligned containers automatically flatten touching corners and share 1 px borders.
- **Event-driven rendering (`ui`)**: Single global Pyglet `Batch`, dirty-checked primitive cache, nested `ScissorGroup` clipping, and **0% idle CPU** (`pyglet.app.run(interval=None)`).

## Installation

Requires Python 3.10+ (installs `pyglet >= 2.0` automatically):

```bash
pip install pyggy-gui
```

## Quick Start

```python
import pyggy

app_data = {
    "title": "My Project",
    "speed": 1.5,
    "enabled": True,
    "mode": "LINEAR",
    "notes": "Multi-line notes...",
}

def draw_ui(layout: pyggy.Layout) -> None:
    side = layout.frame(x=12, y=12, width=320, height=None, scrollable=True)

    p = side.panel("Settings")
    p.prop(app_data, "title", label="Name")

    col = p.column(align=True)
    col.prop(app_data, "speed", widget="slider", min_val=0.0, max_val=10.0)
    col.prop(app_data, "enabled", label="Active", widget="checkbox")

    p.prop(
        app_data,
        "mode",
        widget="enum",
        items=["LINEAR", "BEZIER", "STEP"],
        expand=True,
    )

    bar = p.row(align=True)
    if bar.button("Apply"):
        print(app_data)
    if bar.button("Reset"):
        app_data["speed"] = 1.0

    side.prop(app_data, "notes", label="Notes", widget="text_area", height=120)

pyggy.run(
    draw_ui,
    title="pyggy",
    width=800,
    height=520,
    icon="assets/pyggy_icon.png",
)
```

## Widgets

### Containers & Layout

- `column(spacing=None, align=False, weights=None, resizable=False, enabled=True)` / `row(spacing=None, columns=None, align=False, weights=None, resizable=False, enabled=True)`
- `split(factor=0.4, spacing=None, align=False, resizable=False, enabled=True)` (two-column shortcut to `row`)
- `box(padding=None, enabled=True)`
- `panel(title, default_open=True, enabled=True)` (`p = layout.panel("...")`; also truthy when open so `if p := layout.panel("..."):` can skip expensive work)
- `frame(x, y, width, height, scrollable=False, border=True, enabled=True)` & `scroll_area(...)`
- `menu_bar(enabled=True)` + `.menu(title, items, enabled=True)` (hover-switching, `"---"` separators)
- `tabs(data, key, items, enabled=True)`
- `separator(height=None, line=True)` & `stretch(weight=1.0)` (flexible spacer to pin bars to bottom/right)
- **Disabling**: set `col.enabled = False` on any container (Blender style) or pass `enabled=False` to any widget; hover tooltips still work on disabled widgets.

### Data-Bound Properties (`layout.prop(data, key, ...)`)

- `str`: single-line text input (default) | `widget="text_area"` (multi-line with `Caret`, nested clipping & OS clipboard `Ctrl+A/C/X/V`)
- `bool`: toggle button (default) | `widget="checkbox"`
- `int` / `float`: horizontal draggable field + click-to-type (default) | `widget="slider"`
- `enum`: `widget="enum", items=[...]` dropdown (default) | joined radio buttons (`expand=True`)
- `list` / `tuple` (2–4 numbers): `widget="vec"` (default) | `widget="color"` (swatch + RGBA popup, or inline sliders with `expand=True`)

### Display, Lists, Overlays & Canvas

- `label(text, align="left", muted=False)`, `button(text)`, `progress_bar(value)`, `shortcut("ctrl+s")` (plus automatic `Tab` / `Shift+Tab` field navigation)
- `image(source, height=150, fit="contain"|"cover"|"stretch")` (file path or `pyglet.image` texture)
- `list_view(items, data, active_index_key, height=140)`
- `tree_view(nodes, data, active_id_key, height=180)` (collapsible Outliner on nested dicts)
- `popup(popup_id, width=240)` / `open_popup(popup_id)` / `close_popup()`
- `context_menu(items)` (right-click attached to previous widget)
- `tooltip(text)` (delayed hover bubble)
- `canvas(x, y, width, height, pan_zoom=True)` — clipped 2D area with local `(0, 0)` & world pan/zoom coords, filtered mouse events, direct `Batch`/`ScissorGroup` access, and cached `draw_grid`, `draw_rect`, `draw_circle`, `draw_line`, `draw_bezier`, `draw_image`, `draw_text`

## External Live Themes

Themes are plain JSON-serializable dicts bound in place:

```python
theme = pyggy.make_theme({"corner_radius": 4.0})
# pyggy.save_theme("theme.json", theme)
# theme = pyggy.load_theme("theme.json")

app = pyggy.App(draw_ui, theme=theme, icon="assets/pyggy_icon.png")
app.run()
```

## Documentation

See the full API reference and examples in [docs/guide.md](docs/guide.md).

## Demos & Tests

```bash
python3 demos/demo_core.py  # Core widgets, aligned layouts, live theme
python3 demos/demo_overlays.py  # Scrollable frames, text_area, overlays, list_view, Save/Load JSON
python3 demos/demo_canvas.py  # Interactive pan/zoom Canvas node graph
python3 demos/demo_studio.py  # Studio layout: menu_bar, Outliner tree_view, tabs, disabled, image
python3 demos/demo_multiview.py  # Single dict synced live across 4 different views & widgets
python3 demos/demo_dialog.py  # Dialog layout with stretch() footer, weights, and disabled state
python3 demos/demo_pyside6.py  # Pure QPainter PySide6 integration (pyggy.qt, zero OpenGL/pyglet)

python3 -m unittest discover -s tests -v
```
