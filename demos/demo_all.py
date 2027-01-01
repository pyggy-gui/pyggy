"""All-in-one pyggy showcase covering every widget, view, overlay, and canvas

Run with Pyglet (default) or Qt:
    PYTHONPATH=. python3 demos/demo_all.py
    PYTHONPATH=. python3 demos/demo_all.py --qt
"""

import sys
from pathlib import Path
from typing import Any

import pyggy

ICON_PNG = 'assets/pyggy_icon.png'

PAGES = [
    {'id': 'widgets', 'label': 'widgets & props', 'icon': 'options'},
    {'id': 'color', 'label': 'color & image', 'icon': 'eye'},
    {'id': 'views', 'label': 'list, tree & table', 'icon': 'list'},
    {'id': 'grid', 'label': 'grid view', 'icon': 'grid'},
    {'id': 'icons', 'label': 'built-in icons', 'icon': 'star'},
    {'id': 'canvas', 'label': 'canvas & bezier', 'icon': 'expand'},
    {'id': 'overlays', 'label': 'overlays & drop', 'icon': 'import'},
]


def make_state() -> dict[str, Any]:
    """Create initial JSON-friendly demo state"""
    return {
        'page': 0,
        'panes': [True, True],
        'status': 'ready - use sidebar or keys 1-7 to switch sections',
        # Widgets & props
        'title': 'shot_010_comp',
        'notes': 'multiline text_area\nwith Ctrl+A/C/X/V support.',
        'enabled_flag': True,
        'lock_section': False,
        'samples': 64,
        'exposure': 0.35,
        'progress': 0.68,
        'pos': [1.0, 2.5, -0.5],
        'mode': 'acescg',
        'shot_pick': 'sq010_sh020',
        'preset': 'rec709',
        'active_color_btn': 'red',
        'docs': ['shot_010', 'shot_020', 'shot_030'],
        'active_doc': 'shot_010',
        'dyn_items': [
            {'id': 'a', 'name': 'panel a', 'note': 'collapse me'},
            {'id': 'b', 'name': 'panel b', 'note': 'stays stable'},
        ],
        'next_dyn': 3,
        # Color & image
        'swatch': [0.25, 0.62, 0.90, 1.0],
        'hsv_col': [0.85, 0.38, 0.22, 1.0],
        'offset_col': [0.05, -0.02, 0.08],
        'image_fit': 'contain',
        'image_opacity': 1.0,
        # Views & multi-select
        'list_items': [
            {'label': 'hero_cam', 'icon': 'eye'},
            {'label': 'key_light', 'icon': 'star'},
            {'label': 'bg_plate.exr', 'icon': 'file'},
            {'label': 'dailies.mov', 'icon': 'play'},
            {'label': 'assets_dir', 'icon': 'folder'},
        ],
        'list_sel': [0],
        'tree_nodes': [
            {
                'label': 'sequence 010',
                'icon': 'folder',
                'status': '2 shots',
                'children': [
                    {
                        'label': 'sh010', 'icon': 'file', 'checked': True,
                        'frames': 120, 'status': 'done',
                    },
                    {
                        'label': 'sh020', 'icon': 'file', 'checked': False,
                        'frames': 85, 'status': 'wip',
                    },
                ],
            },
            {
                'label': 'sequence 020',
                'icon': 'folder',
                'status': '1 shot',
                'children': [
                    {
                        'label': 'sh010', 'icon': 'file', 'checked': True,
                        'frames': 64, 'status': 'queued',
                    },
                ],
            },
        ],
        'tree_sel': (0, 0),
        'table_rows': [
            {
                'ok': True, 'shot': 'sh010', 'version': 'v003',
                'versions': ['v001', 'v002', 'v003'],
                'exposure': 0.0, 'status': 'done',
            },
            {
                'ok': False, 'shot': 'sh020', 'version': 'v002',
                'versions': ['v001', 'v002'],
                'exposure': 0.45, 'status': 'rendering',
            },
            {
                'ok': False, 'shot': 'sh030', 'version': 'v001',
                'versions': ['v001', 'v002'],
                'exposure': -0.3, 'status': 'queued',
            },
        ],
        'table_sel': 0,
        # Grid view
        'grid_items': [
            {'image': ICON_PNG, 'label': 'pyggy icon', 'subtitle': 'png'},
            {'color': (0.82, 0.34, 0.26), 'label': 'terracotta',
             'subtitle': 'clay'},
            {'color': (0.28, 0.62, 0.50), 'label': 'jade',
             'subtitle': 'glass'},
            {'color': (0.26, 0.44, 0.78), 'label': 'cobalt',
             'subtitle': 'metal'},
            {'label': 'outdoor_hdri', 'subtitle': '4k exr'},
            {'label': 'studio_rig', 'subtitle': '3-point'},
        ],
        'grid_sel': 0,
        'grid_mode': 'grid',
        'grid_label': 'below',
        'grid_size': 120.0,
        # Icons browser
        'icon_query': '',
        'icon_size': 30.0,
        'icon_picked': '',
        # Canvas nodes
        'nodes': [
            {
                'id': 'read', 'label': 'read plate', 'x': 50.0, 'y': 90.0,
                'active': True,
            },
            {
                'id': 'grade', 'label': 'grade', 'x': 260.0, 'y': 140.0,
                'gain': 1.25,
            },
            {
                'id': 'write', 'label': 'write', 'x': 470.0, 'y': 95.0,
                'fmt': 'exr',
            },
        ],
        'drag_node': None,
        'reset_canvas': False,
        # Overlays & drop
        'drop_a': [],
        'drop_b': [],
        'dnd_layers': ['beauty', 'specular', 'shadow', 'comp'],
        'dnd_queue': [],
        'dialog_result': 'none',
    }


def draw_widgets_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Core props, buttons, tabs, disabled state, and dynamic id_scope"""
    cols = layout.row(weights=[0.5, 0.5], resizable=True)
    left = cols.frame(scrollable=True, border=False)
    right = cols.frame(scrollable=True, border=False)

    if p := left.panel('text, numbers & vectors'):
        p.prop(
            state, 'title', placeholder='shot name...',
            default='shot_010_comp',
        )
        p.prop(state, 'samples', min_val=1, max_val=512, step=1, default=64)
        p.prop(
            state, 'exposure', widget='slider',
            min_val=-2.0, max_val=2.0, step=0.05, default=0.35,
        )
        p.tooltip('hover + Delete/Backspace resets to default (0.35)')
        p.prop(
            state, 'pos', label='position', step=0.1,
            default=[1.0, 2.5, -0.5],
        )
        p.prop(state, 'enabled_flag', label='toggle button', default=True)
        p.prop(
            state, 'enabled_flag', label='checkbox', widget='checkbox',
            default=True,
        )
        p.prop(
            state, 'progress', widget='slider',
            min_val=0.0, max_val=1.0, step=0.02, default=0.68,
        )
        p.progress_bar(state['progress'])
        p.prop(state, 'notes', widget='text_area', height=72.0)

    if p := left.panel('buttons & disabled container'):
        row = p.row(align=True)
        for name, col in (
            ('red', (0.72, 0.24, 0.22)),
            ('green', (0.22, 0.58, 0.30)),
            ('blue', (0.24, 0.44, 0.74)),
        ):
            if row.button(
                name, color=col, selected=state['active_color_btn'] == name,
            ):
                state['active_color_btn'] = name
                state['status'] = f'picked button: {name}'
        p.prop(state, 'lock_section', label='disable box', widget='checkbox')
        box = p.box(enabled=not state['lock_section'])
        if box.button('action inside box', icon='play'):
            state['status'] = 'clicked enabled action'
        box.tooltip('tooltips still appear when disabled')

    if p := right.panel('enums (radio, searchable, editable)'):
        p.prop(
            state, 'mode', label='radio', widget='enum', expand=True,
            items=['acescg', 'srgb', 'rec709'],
        )
        shots = [
            f'sq{sq:03d}_sh{sh:03d}'
            for sq in (10, 20, 30)
            for sh in range(10, 120, 10)
        ]
        p.prop(
            state, 'shot_pick', label='searchable', widget='enum',
            items=shots, searchable=True,
        )
        p.prop(
            state, 'preset', label='editable', widget='enum',
            items=['acescg', 'srgb', 'rec709', 'linear'],
            editable=True, placeholder='type or pick...',
        )

    if p := right.panel('closable tabs'):
        docs = state['docs']
        row = p.row()
        if row.button('add tab', icon='plus'):
            new_doc = f'shot_{len(docs) + 1:02d}0'
            docs.append(new_doc)
            state['active_doc'] = new_doc
        tab = p.tabs(state, 'active_doc', docs, on_close=docs.remove)
        if tab not in docs and docs:
            state['active_doc'] = tab = docs[0]
        p.label(f'active tab: {tab}', muted=True)

    if p := right.panel('dynamic list with id_scope'):
        bar = p.row()
        if bar.button('add panel', icon='plus'):
            n = state['next_dyn']
            state['next_dyn'] = n + 1
            state['dyn_items'].append(
                {'id': f'd{n}', 'name': f'panel {n}', 'note': 'stable state'},
            )
        if bar.button('remove first', icon='minus',
                      enabled=len(state['dyn_items']) > 1):
            state['dyn_items'].pop(0)
        for item in state['dyn_items']:
            with p.id_scope(item['id']):
                if sp := p.panel(item['name']):
                    sp.prop(item, 'note', label='')


def draw_color_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Color pickers (swatch, HSV wheel, offset wheel) and image widget"""
    cols = layout.row(weights=[0.5, 0.5], resizable=True)
    left = cols.frame(scrollable=True, border=False)
    right = cols.frame(scrollable=True, border=False)

    if p := left.panel('swatch & inline HSV wheel'):
        p.prop(state, 'swatch', label='popup swatch', widget='color')
        p.prop(
            state, 'hsv_col', label='inline hsv', widget='color',
            expand=True, height=150.0,
        )

    if p := right.panel('offset wheel & image opacity'):
        p.prop(
            state, 'offset_col', label='offset (signed)', widget='color',
            expand=True, wheel='offset', height=130.0,
        )
        p.separator()
        p.image(
            ICON_PNG,
            height=130.0,
            fit=state['image_fit'],
            opacity=float(state['image_opacity']),
        )
        p.prop(
            state, 'image_fit', label='fit', widget='enum', expand=True,
            items=['contain', 'cover', 'stretch'],
        )
        p.prop(
            state, 'image_opacity', label='opacity', widget='slider',
            min_val=0.0, max_val=1.0, step=0.02,
        )


def draw_views_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Multi-select list_view, checkable tree_view, and rich editable table"""
    top = layout.row(weights=[0.5, 0.5], resizable=True)
    left = top.column()
    left.label('list_view (multi-select + right-click)', muted=True)
    left.list_view(
        state, 'list_sel', state['list_items'], height=150.0,
        on_activate=lambda i, it: state.__setitem__(
            'status', f"activated list #{i}: {it['label']}",
        ),
    )
    if act := left.context_menu(['duplicate', '---', 'clear selection']):
        if act == 'clear selection':
            state['list_sel'] = []
        elif act == 'duplicate' and state['list_sel']:
            src = state['list_items'][state['list_sel'][-1]]
            state['list_items'].append(
                {'label': f"{src['label']}_copy", 'icon': src['icon']},
            )
    left.label(f"selected: {state['list_sel']}", muted=True)

    right = top.column()
    right.label('tree_view (columns + checkable + Space)', muted=True)
    right.tree_view(
        state,
        'tree_sel',
        state['tree_nodes'],
        height=150.0,
        columns=[
            ('label', 'item'),
            ('frames', 'frames', 'right'),
            ('status', 'status', 'right'),
        ],
        weights=[0.56, 0.20, 0.24],
        on_activate=lambda nid, nd: state.__setitem__(
            'status', f"activated tree {nid}: {nd['label']}",
        ),
    )
    right.label(f"active node: {state['tree_sel']}", muted=True)

    layout.label(
        'table (sort, resize, checkbox, enum, slider, button, on_activate)',
        muted=True,
    )

    def reset_row(row: dict[str, Any]) -> None:
        row['exposure'] = 0.0
        row['status'] = 'queued'
        state['status'] = f"reset {row['shot']}"

    layout.table(
        state,
        'table_sel',
        columns=[
            ('ok', 'ok', 'center'),
            'shot',
            {'key': 'version', 'items': lambda r: r['versions']},
            {
                'key': 'exposure', 'widget': 'slider',
                'min_val': -2.0, 'max_val': 2.0,
            },
            {
                'key': 'status',
                'items': ['queued', 'rendering', 'done', 'error'],
            },
            {
                'key': 'action', 'widget': 'button',
                'text': 'reset', 'on_click': reset_row,
            },
        ],
        rows=state['table_rows'],
        weights=[0.4, 0.85, 0.85, 1.35, 1.1, 0.8],
        editable=['ok', 'version', 'exposure', 'status'],
        height=None,
        on_activate=lambda i, r: state.__setitem__(
            'status', f"activated table row #{i}: {r['shot']}",
        ),
    )


def draw_grid_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Virtualized grid_view with live sizing, list mode, and preview popup"""
    bar = layout.row(weights=[0.30, 0.35, 0.35])
    bar.prop(
        state, 'grid_mode', label='mode', widget='enum', expand=True,
        items=['grid', 'list'],
    )
    bar.prop(
        state, 'grid_label', label='label', widget='enum',
        items=['below', 'hover', 'always', 'none'],
    )
    bar.prop(
        state, 'grid_size', label='size', widget='slider',
        min_val=64.0, max_val=200.0, precision=0,
    )
    sz = float(state['grid_size'])
    layout.grid_view(
        state,
        'grid_sel',
        state['grid_items'],
        item_size=(sz, round(sz * 0.72)),
        mode=state['grid_mode'],
        show_label=state['grid_label'],
        height=None,
        on_activate=lambda i, it: (
            state.__setitem__('status', f"preview #{i}: {it['label']}"),
            layout.open_popup('grid_preview'),
        ),
    )
    if pop := layout.popup('grid_preview', width=280.0, centered=True,
                           backdrop=True):
        idx = state['grid_sel']
        items = state['grid_items']
        if idx is not None and 0 <= idx < len(items):
            it = items[idx]
            pop.label(it['label'])
            if it.get('image'):
                pop.image(it['image'], height=140.0)
            pop.label(it.get('subtitle', ''), muted=True)
        if pop.button('close'):
            layout.close_popup()


def draw_icons_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Searchable gallery of all 40 built-in line icons"""
    top = layout.row(weights=[0.46, 0.36, 0.18])
    top.prop(state, 'icon_query', label='', placeholder='filter icons...')
    top.prop(
        state, 'icon_size', label='size', widget='slider',
        min_val=20.0, max_val=56.0, precision=0,
    )
    all_names = list(pyggy.glyph_names)
    q = state['icon_query'].strip().lower()
    names = [n for n in all_names if not q or q in n]
    top.label(f'{len(names)} / {len(all_names)}', align='right', muted=True)

    area = layout.frame(scrollable=True, border=False)
    sz = float(state['icon_size'])
    per_row = max(4, int(520.0 // max(22.0, sz)))
    for start in range(0, len(names), per_row):
        strip = area.row(align=True)
        for name in names[start:start + per_row]:
            if strip.button(
                icon=name, width=sz, height=sz,
                selected=state['icon_picked'] == name,
            ):
                state['icon_picked'] = name
                layout.ui.set_clipboard(name)
                state['status'] = f"copied icon name '{name}'"
            strip.tooltip(name)
        strip.stretch()


def draw_canvas_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Interactive pan/zoom Canvas with draggable nodes and bezier wires"""
    bar = layout.row()
    bar.label('middle-drag to pan, wheel to zoom, left-drag nodes', muted=True)
    bar.stretch()
    if bar.button('reset view', icon='refresh'):
        state['reset_canvas'] = True

    cv = layout.canvas(pan_zoom=True, height=None)
    if state['reset_canvas']:
        cv.reset_view()
        state['reset_canvas'] = False

    theme = layout.ui.theme
    cv.draw_grid(step=32.0, major_every=4)
    nodes = state['nodes']
    nw, nh = 160.0, 74.0

    # Drag interaction
    if cv.left_pressed:
        for nd in reversed(nodes):
            if cv.hit_world_rect(nd['x'], nd['y'], nw, nh):
                state['drag_node'] = nd['id']
                break
    if cv.left_dragging and state['drag_node'] is not None:
        dx, dy = cv.delta_world
        for nd in nodes:
            if nd['id'] == state['drag_node']:
                nd['x'] += dx
                nd['y'] += dy
    if cv.left_released:
        state['drag_node'] = None

    # Bezier links between consecutive nodes
    for idx in range(len(nodes) - 1):
        a, b = nodes[idx], nodes[idx + 1]
        cv.draw_bezier(
            f'wire_{idx}',
            a['x'] + nw, a['y'] + nh * 0.5,
            b['x'], b['y'] + nh * 0.5,
            color=theme['accent'], thickness=2.0, order=15,
        )

    for nd in nodes:
        active = state['drag_node'] == nd['id']
        cv.draw_rect(
            f"n_{nd['id']}", nd['x'], nd['y'], nw, nh,
            color=theme['panel_bg'],
            border_color=theme['focus_border'] if active else theme['border'],
            border=1.5 if active else 1.0, radius=5.0, order=20,
        )
        cv.draw_text(
            f"t_{nd['id']}", nd['label'],
            nd['x'] + nw * 0.5, nd['y'] + 16.0,
            color=theme['text'], align='center', order=25,
        )
        with cv.layout(
            nd['id'], nd['x'] + 10.0, nd['y'] + 34.0, nw - 20.0, order=26,
        ) as nl:
            if nd['id'] == 'read':
                nl.prop(nd, 'active', label='enabled', widget='checkbox')
            elif nd['id'] == 'grade':
                nl.prop(
                    nd, 'gain', label='gain', widget='slider',
                    min_val=0.0, max_val=3.0, step=0.05,
                )
            else:
                nl.prop(
                    nd, 'fmt', label='fmt', widget='enum',
                    items=['exr', 'png', 'mov'],
                )

    cv.draw_text(
        'hud', f'zoom: {int(round(cv.zoom * 100))}%',
        12.0, cv.height - 16.0, color=theme['text_muted'],
        order=40, space='local',
    )


def draw_overlays_page(layout: pyggy.Layout, state: dict[str, Any]) -> None:
    """Popups, native OS file dialogs, and per-widget OS file drop zones"""
    row = layout.row()
    if row.button('popover popup', icon='info'):
        layout.open_popup('info_pop')
    if row.button('centered modal', icon='warning'):
        layout.open_popup('modal_pop')
    if row.button('open file...', icon='folder'):
        picked = pyggy.file_dialog(mode='open', title='pick a file')
        state['dialog_result'] = str(picked)
        state['status'] = f'file_dialog: {picked}'
    if row.button('select folder...', icon='folder'):
        picked = pyggy.file_dialog(mode='dir', title='pick a folder')
        state['dialog_result'] = str(picked)
        state['status'] = f'dir_dialog: {picked}'

    layout.label(f"last dialog result: {state['dialog_result']}", muted=True)

    zones = layout.row(weights=[0.5, 0.5], resizable=True)
    for key, title in (('drop_a', 'drop zone A'), ('drop_b', 'drop zone B')):
        fr = zones.frame(scrollable=True, border=True, height=140.0)
        fr.label(title, muted=True)
        files = state[key]
        if files:
            for idx, path in enumerate(files):
                fr.label(f'{idx + 1}. {Path(path).name}')
        else:
            fr.label('drag OS files here...', muted=True)
        dropped = zones.dropped_files()
        if dropped:
            files.extend(dropped)
            state['status'] = f'dropped {len(dropped)} file(s) onto {title}'

    if p := layout.panel('internal drag & drop (reorder or drop to queue)'):
        dnd_cols = p.row(weights=[0.5, 0.5])
        left = dnd_cols.column()
        left.label('drag layers to reorder:', muted=True)
        layers = state['dnd_layers']
        for idx, name in enumerate(list(layers)):
            if left.button(f'{idx + 1}. {name}', icon='list'):
                state['status'] = f'clicked layer: {name}'
            left.drag_source(idx, kind='layer', label=name)
            src = left.drop_target('layer')
            if src is not None and src != idx:
                moved = layers.pop(src)
                layers.insert(idx, moved)
                state['status'] = f'moved {moved} to slot {idx + 1}'

        right = dnd_cols.column()
        right.label('render queue drop target:', muted=True)
        qbox = right.box()
        q_src = qbox.drop_target('layer')
        if q_src is not None and 0 <= q_src < len(layers):
            picked = layers[q_src]
            if picked not in state['dnd_queue']:
                state['dnd_queue'].append(picked)
            state['status'] = f'queued layer: {picked}'
        if state['dnd_queue']:
            for item in state['dnd_queue']:
                qbox.label(f'- {item}')
            if qbox.button('clear queue', icon='trash'):
                state['dnd_queue'].clear()
        else:
            qbox.label('drop any layer here...', muted=True)

    if pop := layout.popup('info_pop', width=220.0):
        pop.label('floating popover')
        pop.label('click outside or press Esc', muted=True)
        if pop.button('done'):
            layout.close_popup()

    if pop := layout.popup(
        'modal_pop', width=300.0, centered=True, backdrop=True,
    ):
        pop.label('centered modal dialog')
        pop.label('blocks background clicks & shortcuts', muted=True)
        btns = pop.row()
        btns.stretch()
        if btns.button('cancel'):
            layout.close_popup()
        if btns.button('confirm', color=(0.24, 0.54, 0.32)):
            state['status'] = 'modal confirmed'
            layout.close_popup()


PAGE_DRAWERS = {
    'widgets': draw_widgets_page,
    'color': draw_color_page,
    'views': draw_views_page,
    'grid': draw_grid_page,
    'icons': draw_icons_page,
    'canvas': draw_canvas_page,
    'overlays': draw_overlays_page,
}


def build_demo(backend: str = 'Pyglet') -> tuple[dict[str, Any], Any]:
    """Build shared state and draw_ui callback for demo_all"""
    state = make_state()

    def draw_ui(layout: pyggy.Layout) -> None:
        if layout.shortcut('ctrl+r'):
            state.clear()
            state.update(make_state())
            layout.ui.invalidate()
            state['status'] = 'state reset (Ctrl+R)'
        for idx in range(len(PAGES)):
            if layout.shortcut(str(idx + 1)):
                state['page'] = idx

        mb = layout.menu_bar()
        f_act = mb.menu('file', [
            ('open', 'open file...', 'folder'),
            ('reset', 'reset demo', 'refresh'),
        ])
        if f_act == 'open':
            res = pyggy.file_dialog(mode='open')
            state['status'] = f'opened: {res}'
        elif f_act == 'reset':
            state.clear()
            state.update(make_state())
            layout.ui.invalidate()

        v_act = mb.menu('view', [
            ('sidebar', 'toggle sidebar', 'list'),
            '---',
            ('round', 'rounded corners', 'options'),
            ('sharp', 'sharp corners', 'options'),
        ])
        if v_act == 'sidebar':
            state['panes'][0] = not state['panes'][0]
        elif v_act == 'round':
            layout.ui.theme['corner_radius'] = 4.0
        elif v_act == 'sharp':
            layout.ui.theme['corner_radius'] = 0.0

        ws = layout.row(
            weights=[0.22, 0.78],
            resizable=True,
            collapsible=[True, False],
            panes_open=state['panes'],
        )
        side = ws.column()
        if state['panes'][0]:
            side.list_view(state, 'page', PAGES, height=None)

        body = ws.column()
        idx = state['page']
        if idx is None or not (0 <= idx < len(PAGES)):
            idx = 0
            state['page'] = 0
        PAGE_DRAWERS[PAGES[idx]['id']](body, state)

        foot = layout.row()
        foot.label(state['status'], muted=True)
        foot.label(
            f'backend: {backend}  |  Ctrl+R reset  |  1-7 pages',
            align='right', muted=True,
        )

    return state, draw_ui


def main() -> None:
    """Launch the unified pyggy showcase in Pyglet or Qt (--qt)"""
    use_qt = '--qt' in sys.argv
    backend = 'Qt' if use_qt else 'Pyglet'
    _state, draw_ui = build_demo(backend=backend)
    if use_qt:
        from pyggy import qt as pyggy_qt

        pyggy_qt.run(
            draw_ui,
            title='pyggy - all-in-one showcase (Qt)',
            width=980,
            height=640,
            icon=ICON_PNG,
        )
    else:
        pyggy.run(
            draw_ui,
            title='pyggy - all-in-one showcase',
            width=980,
            height=640,
            icon=ICON_PNG,
        )


if __name__ == '__main__':
    main()
