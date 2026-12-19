"""Icons demo across buttons, list_view, tree_view, tabs, enum, and menus."""

import sys
from pathlib import Path
from typing import Any

from pyglet import image as pg_image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def _make_glyph(
    rows: tuple[str, ...],
    color: tuple[int, int, int, int] = (210, 210, 210, 255),
) -> Any:
    """Build a crisp 16x16 RGBA ImageData icon from an ASCII bitmap."""
    h = len(rows)
    w = len(rows[0])
    buf = bytearray(w * h * 4)
    r, g, b, a = color
    for y, line in enumerate(rows):
        for x, ch in enumerate(line):
            if ch != '.':
                off = (y * w + x) * 4
                buf[off:off + 4] = bytes((r, g, b, a))
    return pg_image.ImageData(w, h, 'RGBA', bytes(buf), -w * 4)


def _build_icons() -> dict[str, Any]:
    """Create a small set of procedural icons plus the bundled PNG logo."""
    return {
        'logo': str(ROOT / 'assets' / 'pyggy_icon.png'),
        'folder': _make_glyph(
            (
                '................',
                '..#####.........',
                '.#######........',
                '.#############..',
                '.#############..',
                '.#############..',
                '.#############..',
                '.#############..',
                '.#############..',
                '.#############..',
                '.#############..',
                '.#############..',
                '..###########...',
                '................',
                '................',
                '................',
            ),
            (215, 175, 95, 255),
        ),
        'file': _make_glyph(
            (
                '................',
                '...#######......',
                '...########.....',
                '...######.##....',
                '...######..##...',
                '...##########...',
                '...##########...',
                '...##########...',
                '...##########...',
                '...##########...',
                '...##########...',
                '...##########...',
                '...##########...',
                '...##########...',
                '................',
                '................',
            ),
            (180, 195, 210, 255),
        ),
        'play': _make_glyph(
            (
                '................',
                '....##..........',
                '....####........',
                '....######......',
                '....########....',
                '....##########..',
                '....###########.',
                '....###########.',
                '....##########..',
                '....########....',
                '....######......',
                '....####........',
                '....##..........',
                '................',
                '................',
                '................',
            ),
            (130, 200, 145, 255),
        ),
        'plus': _make_glyph(
            (
                '................',
                '................',
                '.......##.......',
                '.......##.......',
                '.......##.......',
                '.......##.......',
                '..############..',
                '..############..',
                '.......##.......',
                '.......##.......',
                '.......##.......',
                '.......##.......',
                '................',
                '................',
                '................',
                '................',
            ),
            (215, 215, 215, 255),
        ),
        'grid': _make_glyph(
            (
                '................',
                '..#####..#####..',
                '..#####..#####..',
                '..#####..#####..',
                '..#####..#####..',
                '..#####..#####..',
                '................',
                '................',
                '..#####..#####..',
                '..#####..#####..',
                '..#####..#####..',
                '..#####..#####..',
                '..#####..#####..',
                '................',
                '................',
                '................',
            ),
            (205, 205, 205, 255),
        ),
        'list': _make_glyph(
            (
                '................',
                '................',
                '..##..########..',
                '..##..########..',
                '................',
                '................',
                '..##..########..',
                '..##..########..',
                '................',
                '................',
                '..##..########..',
                '..##..########..',
                '................',
                '................',
                '................',
                '................',
            ),
            (205, 205, 205, 255),
        ),
    }


def build_demo() -> tuple[dict[str, Any], Any]:
    """Build shared icon demo state and draw_ui function."""
    ico = _build_icons()
    state: dict[str, Any] = {
        'tab': 'assets',
        'view_mode': 'grid',
        'format': 'exr',
        'list_idx': 0,
        'tree_id': 'sh010',
        'status': 'right-click list items for context menu',
    }
    list_items = [
        {'label': 'sh010_plate_v004.exr', 'icon': ico['file']},
        {'label': 'sh020_comp_v012.exr', 'icon': ico['file']},
        {'label': 'dailies_review.mov', 'icon': ico['play']},
        {'label': 'pyggy_logo.png', 'icon': ico['logo']},
        {'label': 'lookdev_presets', 'icon': ico['folder']},
    ]
    tree_nodes = [
        {
            'name': 'seq010',
            'icon': ico['folder'],
            'children': [
                {'name': 'sh010', 'label': 'sh010_comp', 'icon': ico['file']},
                {'name': 'sh020', 'label': 'sh020_play', 'icon': ico['play']},
            ],
        },
        {
            'name': 'shared',
            'label': 'shared_assets',
            'icon': ico['folder'],
            'children': [
                {'name': 'logo', 'label': 'pyggy_icon', 'icon': ico['logo']},
            ],
        },
    ]

    def draw_ui(layout: pyggy.Layout) -> None:
        mb = layout.menu_bar()
        if act := mb.menu('file', [
            ('new', 'new shot', ico['plus']),
            ('open', 'open folder', ico['folder']),
            '---',
            ('play', 'play review', ico['play']),
        ]):
            state['status'] = f'menu: {act}'

        layout.tabs(state, 'tab', [
            ('assets', 'assets', ico['folder']),
            ('playback', 'playback', ico['play']),
            ('about', 'pyggy', ico['logo']),
        ])

        bar = layout.row()
        if bar.button(icon=ico['plus']):
            state['status'] = 'clicked: add'
        bar.tooltip('add item')
        if bar.button(icon=ico['play']):
            state['status'] = 'clicked: play'
        bar.tooltip('play preview')
        if bar.button('open folder', icon=ico['folder']):
            state['status'] = 'clicked: open folder'
        bar.stretch()
        bar.prop(
            state, 'view_mode', label='', widget='enum', expand=True,
            items=[
                ('grid', '', ico['grid']),
                ('list', '', ico['list']),
            ],
        )

        # Built-in line icons, drawn without fonts or images
        glyphs = layout.row(align=True)
        for name in ('left', 'right', 'up', 'down', 'plus', 'close'):
            if glyphs.button(icon=name, width=28):
                state['status'] = f'clicked: {name}'
            glyphs.tooltip(f"icon='{name}'")
        glyphs.stretch()

        layout.prop(
            state, 'format', label='format', widget='enum',
            items=[
                ('exr', 'openexr', ico['file']),
                ('mov', 'quicktime', ico['play']),
                ('dir', 'sequence folder', ico['folder']),
            ],
        )

        split = layout.split(factor=0.52, resizable=True)
        left = split.column()
        left.label('list view', muted=True)
        if left.list_view(
            state,
            'list_idx',
            list_items,
            height=180.0,
            on_activate=lambda _i, it: state.__setitem__(
                'status', f"opened list: {it['label']}",
            ),
        ):
            idx = state['list_idx']
            state['status'] = (
                'list: none' if idx is None
                else f"list: {list_items[idx]['label']}"
            )
        if act := left.context_menu([
            ('play', 'play item', ico['play']),
            ('reveal', 'reveal in folder', ico['folder']),
            '---',
            ('add', 'duplicate', ico['plus']),
        ]):
            state['status'] = f'context: {act}'

        right = split.column()
        right.label('tree view', muted=True)
        if right.tree_view(
            state,
            'tree_id',
            tree_nodes,
            height=180.0,
            on_activate=lambda nid, _nd: state.__setitem__(
                'status', f'opened tree: {nid}',
            ),
        ):
            state['status'] = f"tree: {state['tree_id']}"

        layout.label(state['status'], muted=True)

    return state, draw_ui


def main() -> None:
    """Run the icons demo."""
    _state, draw_ui = build_demo()
    pyggy.run(
        draw_ui,
        title='pyggy - icons',
        width=680,
        height=420,
    )


if __name__ == '__main__':
    main()
