"""Browse all built-in line icons and copy their name on click"""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402
from pyggy import overlays, ui as ui_mod  # noqa: E402


def main() -> None:
    """Launch the built-in line icon browser demo"""
    state: dict[str, Any] = {
        'query': '',
        'size': 32.0,
        'picked': '',
        'status': 'click any icon to copy its name to clipboard',
    }
    all_names = list(overlays.glyph_names)

    def draw_ui(layout: pyggy.Layout) -> None:
        top = layout.row(weights=[0.46, 0.36, 0.18])
        top.prop(state, 'query', label='', placeholder='filter icons...')
        top.prop(
            state, 'size', label='size', widget='slider',
            min_val=20.0, max_val=64.0, precision=0,
        )
        q = state['query'].strip().lower()
        names = [n for n in all_names if not q or q in n]
        top.label(
            f'{len(names)} / {len(all_names)}', align='right', muted=True,
        )

        # Scalable icon-only preview strip
        btn_sz = float(state['size'])
        per_row = max(4, int(460.0 // max(20.0, btn_sz)))
        area = layout.frame(scrollable=True, border=False)
        for start in range(0, len(names), per_row):
            strip = area.row(align=True)
            for name in names[start:start + per_row]:
                if strip.button(
                    icon=name,
                    width=btn_sz,
                    height=btn_sz,
                    selected=state['picked'] == name,
                ):
                    state['picked'] = name
                    ui_mod.clipboard_set(name)
                    state['status'] = f"copied '{name}' to clipboard"
                strip.tooltip(name)
            strip.stretch()

        area.separator()

        # Labeled gallery grid
        cols = 4
        for start in range(0, len(names), cols):
            row = area.row(columns=cols)
            for name in names[start:start + cols]:
                if row.button(
                    name, icon=name, selected=state['picked'] == name,
                ):
                    state['picked'] = name
                    ui_mod.clipboard_set(name)
                    state['status'] = f"copied '{name}' to clipboard"

        layout.label(state['status'], muted=True)

    pyggy.run(
        draw_ui,
        title='pyggy - built-in icons',
        width=500,
        height=520,
    )


if __name__ == '__main__':
    main()
