"""Studio demo: menu_bar, tree_view (Outliner), tabs, disabled, image."""

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import pyglet

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / 'pyggy_studio_state.json'


_BASE_W = 256
_BASE_H = 160


def _build_base_channels() -> tuple[bytes, bytes, bytes, bytearray]:
    """Precompute base RGB channel bytes for fast C-level tinting."""
    n = _BASE_W * _BASE_H
    ch_r = bytearray(n)
    ch_g = bytearray(n)
    ch_b = bytearray(n)
    out = bytearray(b'\xff' * (n * 4))
    idx = 0
    for y in range(_BASE_H):
        gy = y / (_BASE_H - 1)
        for x in range(_BASE_W):
            gx = x / (_BASE_W - 1)
            chk = 1.0 if ((x // 16) + (y // 16)) % 2 == 0 else 0.78
            ch_r[idx] = int((0.20 + 0.75 * gx) * chk * 255)
            ch_g[idx] = int((0.20 + 0.75 * gy) * chk * 255)
            ch_b[idx] = int((0.35 + 0.55 * (1.0 - gx)) * chk * 255)
            idx += 1
    return bytes(ch_r), bytes(ch_g), bytes(ch_b), out


_BASE_R, _BASE_G, _BASE_B, _TINT_BUF = _build_base_channels()


def make_procedural_image(
    tint: list[float] | None = None,
) -> pyglet.image.ImageData:
    """Generate a crisp RGBA checkerboard + gradient preview texture."""
    tr, tg, tb = tint[:3] if tint else (0.85, 0.85, 0.85)
    lut_r = bytes(min(255, max(0, int(i * tr))) for i in range(256))
    lut_g = bytes(min(255, max(0, int(i * tg))) for i in range(256))
    lut_b = bytes(min(255, max(0, int(i * tb))) for i in range(256))
    _TINT_BUF[0::4] = _BASE_R.translate(lut_r)
    _TINT_BUF[1::4] = _BASE_G.translate(lut_g)
    _TINT_BUF[2::4] = _BASE_B.translate(lut_b)
    return pyglet.image.ImageData(_BASE_W, _BASE_H, 'RGBA', bytes(_TINT_BUF))


def make_default_data() -> dict[str, Any]:
    """Return 100% JSON-serializable studio state."""
    return {
        'active_tab': 'item',
        'selected_id': 'hero',
        'image_fit': 'contain',
        'opacity': 1.0,
        'tint': [0.9, 0.9, 0.9],
        'notes': 'select nodes in the outliner tree or switch tabs.',
        'next_id': 10,
        'tree': [
            {
                'name': 'scene',
                'label': 'scene collection',
                'visible': True,
                'locked': True,
                'pos': [0.0, 0.0, 0.0],
                'children': [
                    {
                        'name': 'cam',
                        'label': 'main camera',
                        'visible': True,
                        'locked': False,
                        'pos': [0.0, -6.0, 2.5],
                        'children': [],
                    },
                    {
                        'name': 'lights',
                        'label': 'lighting',
                        'visible': True,
                        'locked': False,
                        'pos': [0.0, 0.0, 0.0],
                        'children': [
                            {
                                'name': 'key',
                                'label': 'key light',
                                'visible': True,
                                'locked': False,
                                'pos': [4.0, -2.0, 5.0],
                                'children': [],
                            },
                            {
                                'name': 'rim',
                                'label': 'rim light',
                                'visible': True,
                                'locked': False,
                                'pos': [-3.5, 4.0, 3.0],
                                'children': [],
                            },
                        ],
                    },
                    {
                        'name': 'assets',
                        'visible': True,
                        'locked': False,
                        'pos': [0.0, 0.0, 0.0],
                        'children': [
                            {
                                'name': 'hero',
                                'label': 'hero mesh',
                                'visible': True,
                                'locked': False,
                                'pos': [0.0, 0.0, 1.0],
                                'children': [],
                            },
                            {
                                'name': 'floor',
                                'label': 'floor plane',
                                'visible': True,
                                'locked': True,
                                'pos': [0.0, 0.0, 0.0],
                                'children': [],
                            },
                            {
                                'name': 'card',
                                'label': 'texture card',
                                'visible': True,
                                'locked': False,
                                'pos': [2.0, 1.5, 0.5],
                                'children': [],
                            },
                        ],
                    },
                ],
            },
        ],
    }


def _find_node(
    nodes: list[dict[str, Any]], target_name: str,
) -> dict[str, Any] | None:
    for node in nodes:
        if node['name'] == target_name:
            return node
        found = _find_node(node.get('children', []), target_name)
        if found is not None:
            return found
    return None


def main() -> None:
    """Launch the studio demo showcasing menu_bar, tree_view, tabs, image."""
    app_data = make_default_data()
    theme = pyggy.make_theme()
    ui_state: dict[str, Any] = {
        'status': 'drag sidebar to edge to collapse (or press t).',
        'tex_tint': None,
        'tex_img': None,
        'reset_canvas': False,
        'panes': [True, True],
    }
    app_ref: dict[str, pyggy.App | None] = {'app': None}

    def get_preview_image() -> pyglet.image.ImageData:
        key = tuple(round(float(c), 2) for c in app_data['tint'])
        if ui_state['tex_tint'] != key or ui_state['tex_img'] is None:
            ui_state['tex_img'] = make_procedural_image(tint=app_data['tint'])
            ui_state['tex_tint'] = key
        return ui_state['tex_img']

    def add_child_to_selected() -> None:
        parent = _find_node(app_data['tree'], str(app_data['selected_id']))
        if parent is None:
            parent = app_data['tree'][0]
        nid = f"item_{app_data['next_id']}"
        app_data['next_id'] += 1
        parent.setdefault('children', []).append({
            'name': nid,
            'label': f"new item {app_data['next_id'] - 1}",
            'visible': True,
            'locked': False,
            'pos': [0.0, 0.0, 0.0],
            'children': [],
        })
        app_data['selected_id'] = nid
        ui_state['status'] = (
            f"added {nid} under {parent.get('label', parent['name'])}."
        )

    def draw_ui(layout: pyggy.Layout) -> None:
        # Top edge-to-edge menu bar
        mb = layout.menu_bar()
        file_act = mb.menu(
            'file',
            ['new scene', '---', 'save json', 'load json', '---', 'quit'],
        )
        if file_act == 'new scene':
            app_data.clear()
            app_data.update(make_default_data())
            if app_ref['app'] is not None:
                app_ref['app'].invalidate()
            ui_state['status'] = 'created fresh scene.'
        elif file_act == 'save json':
            SAVE_PATH.write_text(
                json.dumps(app_data, indent=2) + '\n', encoding='utf-8',
            )
            ui_state['status'] = f'saved to {SAVE_PATH.name}.'
        elif file_act == 'load json' and SAVE_PATH.exists():
            app_data.clear()
            app_data.update(json.loads(SAVE_PATH.read_text(encoding='utf-8')))
            if app_ref['app'] is not None:
                app_ref['app'].invalidate()
            ui_state['status'] = f'reloaded {SAVE_PATH.name}.'
        elif file_act == 'quit' and app_ref['app'] is not None:
            app_ref['app'].close()

        edit_act = mb.menu('edit', ['add child item', '---', 'reset tint'])
        if edit_act == 'add child item':
            add_child_to_selected()
        elif edit_act == 'reset tint':
            app_data['tint'] = [0.9, 0.9, 0.9]
            ui_state['status'] = 'reset image tint.'

        if layout.shortcut('t'):
            ui_state['panes'][0] = not ui_state['panes'][0]

        view_act = mb.menu(
            'view',
            [
                'toggle sidebar',
                '---',
                'fit: contain', 'fit: cover', 'fit: stretch',
                '---', 'reset view',
            ],
        )
        if view_act == 'toggle sidebar':
            ui_state['panes'][0] = not ui_state['panes'][0]
        elif view_act == 'fit: contain':
            app_data['image_fit'] = 'contain'
        elif view_act == 'fit: cover':
            app_data['image_fit'] = 'cover'
        elif view_act == 'fit: stretch':
            app_data['image_fit'] = 'stretch'
        elif view_act == 'reset view':
            ui_state['reset_canvas'] = True

        # Resizable, collapsible workspace: Outliner/Inspector | Canvas
        workspace = layout.row(
            weights=[0.36, 0.64],
            resizable=True,
            collapsible=[True, False],
            panes_open=ui_state['panes'],
        )
        left = workspace.frame(scrollable=True, border=True)

        if ui_state['panes'][0]:
            if p := left.panel('outliner (tree_view)'):
                p.tree_view(
                    app_data, 'selected_id', app_data['tree'], height=188,
                )
                p.tooltip(
                    'click chevron to fold, row to select, right-click menu',
                )
                if p.context_menu(['add child']) == 'add child':
                    add_child_to_selected()
                if p.button('+ add child to selected'):
                    add_child_to_selected()

            if p := left.panel('inspector (tabs + image)'):
                tab = p.tabs(
                    app_data, 'active_tab', ['item', 'preview', 'notes'],
                )
                if tab == 'item':
                    sel_id = str(app_data['selected_id'])
                    sel = _find_node(app_data['tree'], sel_id)
                    if sel is not None:
                        sel.setdefault('locked', False)
                        p.prop(
                            sel, 'locked', label='lock item',
                            widget='checkbox',
                        )
                        sel.setdefault('label', sel['name'])
                        fields = p.column()
                        fields.enabled = not sel['locked']
                        fields.prop(sel, 'label', label='name')
                        fields.prop(sel, 'pos', label='position', step=0.1)
                        fields.prop(sel, 'visible', widget='checkbox')
                        can_reset = (
                            not sel['locked']
                            and any(float(v) != 0.0 for v in sel['pos'])
                        )
                        if p.button('reset position', enabled=can_reset):
                            sel['pos'] = [0.0, 0.0, 0.0]
                            ui_state['status'] = (
                                f"reset position of {sel['name']}."
                            )
                        if not can_reset:
                            p.tooltip('unlock item or move it from (0, 0, 0)')
                elif tab == 'preview':
                    p.image(
                        get_preview_image(),
                        height=140,
                        fit=str(app_data['image_fit']),
                        opacity=float(app_data['opacity']),
                    )
                    p.prop(
                        app_data, 'image_fit', label='fit', widget='enum',
                        items=['contain', 'cover', 'stretch'], expand=True,
                    )
                    p.prop(app_data, 'tint', widget='color')
                    p.prop(
                        app_data, 'opacity',
                        widget='slider', min_val=0.1, max_val=1.0, step=0.02,
                    )
                elif tab == 'notes':
                    p.prop(
                        app_data, 'notes', label='',
                        widget='text_area', height=120,
                    )

            left.box().label(ui_state['status'], muted=True)

        # Right Canvas displaying the image texture with pan/zoom
        cv = workspace.canvas(pan_zoom=True)
        if ui_state['reset_canvas']:
            cv.reset_view()
            ui_state['reset_canvas'] = False
        cv.draw_grid(step=32.0, major_every=4)
        cv.draw_rect(
            'img_card', 70.0, 70.0, 400.0, 268.0,
            color=theme['panel_bg'], border_color=theme['border'],
            border=1.0, radius=5.0, order=15,
        )
        cv.draw_text(
            'img_title', 'canvas image viewer (pan & zoom)',
            82.0, 84.0, color=theme['text_muted'], order=25,
        )
        cv.draw_image(
            'preview', get_preview_image(), 82.0, 100.0, 376.0, 226.0,
            opacity=float(app_data['opacity']), order=20,
        )
        hud = (
            f'zoom: {int(round(cv.zoom * 100))}%  |  '
            f"fit: {app_data['image_fit']}"
        )
        cv.draw_rect(
            'hud_bg', cv.width - 210.0, cv.height - 34.0, 200.0, 24.0,
            color=(0.11, 0.11, 0.11, 0.84), border_color=theme['border'],
            border=1.0, radius=4.0, order=45, space='local',
        )
        cv.draw_text(
            'hud_txt', hud, cv.width - 110.0, cv.height - 22.0,
            color=theme['text_muted'], align='center', size=9.0,
            order=46, space='local',
        )

    app = pyggy.App(
        draw_ui,
        title='pyggy - studio',
        width=960,
        height=600,
        theme=theme,
    )
    app_ref['app'] = app
    app.run()


if __name__ == '__main__':
    main()
