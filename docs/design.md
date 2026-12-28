# pyggy design principles

The defining feature of `pyggy` is its simple, direct API. This document states the core rules that keep `pyggy` readable, small, and pleasant to use - and prevent it from growing into a heavy framework.

## 1. Plain data is the model

- Bind widgets directly to plain Python `dict`s, lists, and simple objects (`layout.prop(data, 'key')`).
- No `QAbstractItemModel`, no proxy models, no signal/slot wiring, no observable wrappers, and no widget objects storing duplicate copies of application state.
- Application data should stay directly serializable (e.g. `json.dumps(app_data)`).

## 2. One flat, readable Python API

- A UI is a plain Python function `draw_ui(layout)` read from top to bottom.
- Prefer flat sub-layout calls (`row = p.row(); row.prop(...)`) with optional `with` blocks when scoping helps.
- No custom UI languages, template files, or DSLs (no `.kv`, QML, XML, or CSS layers).
- No widget class hierarchies or subclassing to build ordinary interfaces.

## 3. Convention over configuration

- Value types pick sensible default widgets (`str`, `bool`, `int`, `float`, `list`/`tuple`), with explicit `widget=` overrides when needed.
- High-level views (`list_view`, `grid_view`, `table`, `tree_view`) take plain Python data and declarative column specs in one call - no delegate classes or manual item syncing.
- Themes are plain `dict`s (`make_theme`, `load_theme`, `save_theme`), editable live like any other data.

## 4. Few composable primitives, no bloat

- Before adding a new widget, parameter, or abstraction, check whether existing primitives (`prop`, `row`/`column`, `popup`, `canvas`, `cv.layout`) already express it cleanly.
- Every new API addition should earn its weight across real use cases, not just cover one edge case.
- Keep defaults sensible so the common case stays a one-liner.

## 5. Same user code across backends

- User `draw_ui` code stays backend-agnostic and runs identically on Pyglet and `pyggy.qt` (PySide6 / PySide2).
- Core `pyggy` keeps zero Qt dependency; `pyggy.qt` keeps zero Pyglet/OpenGL dependency.
- Redraws remain event-driven by default (0% idle CPU).

## 6. Simple implementation, not just simple API

- Prefer flat, direct, readable Python over clever frameworks, deep wrapper layers, or speculative abstractions.
- Catch errors only at real external boundaries (OS, I/O, optional bindings), and never hide them.
- Use `try/finally` only to restore state or release resources when an error would leave them broken.
- Optimize where it measurably helps rendering or frame latency, not by adding complexity for its own sake.
