"""Minimal demo of checkable tree_view nodes (label-only, no id needed)."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

nodes: list[dict[str, Any]] = [
    {
        'label': '2026',
        'children': [
            {'label': 'alps winter (12)', 'checked': True},
            {'label': 'best', 'checked': False},
        ],
    },
    {
        'label': '2025',
        'children': [
            {'label': 'brittany', 'checked': True},
            {'label': 'best', 'checked': False},  # same label, no collision
            {'label': 'portraits', 'checked': False},
        ],
    },
]


def main() -> None:
    """Launch a minimal checkable tree_view demo."""
    state: dict[str, Any] = {'active': (0, 0)}

    def draw_ui(layout: pyggy.Layout) -> None:
        layout.tree_view(state, 'active', nodes, height=200.0)
        checked = [
            f"{folder['label']}/{child['label']}"
            for folder in nodes
            for child in folder['children']
            if child['checked']
        ]
        layout.label(f"checked: {', '.join(checked) or 'none'}", muted=True)

    pyggy.App(draw_ui, title='tree check', width=340, height=260).run()


if __name__ == '__main__':
    main()
