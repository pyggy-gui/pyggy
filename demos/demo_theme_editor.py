"""Live pyggy theme editor - edit, preview, load, and save JSON themes

Launch with Pyglet (default) or PySide6/PySide2 (`--qt`), optionally passing
a theme JSON file path on the command line:

    python3 demos/demo_theme_editor.py
    python3 demos/demo_theme_editor.py --qt
    python3 demos/demo_theme_editor.py my_theme.json
"""

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402
from pyggy import theme as theme_mod  # noqa: E402

ICON_PNG = ROOT / 'assets' / 'pyggy_icon.png'
JSON_FILTERS = [('Theme JSON', '*.json')]

COLOR_GROUPS: list[tuple[str, list[str]]] = [
    ('Surfaces & Borders', [
        'window_bg', 'frame_bg', 'panel_bg', 'panel_header',
        'panel_header_hot', 'box_bg', 'list_row_alt', 'border', 'separator',
        'scrollbar_track', 'scrollbar_thumb', 'scrollbar_thumb_hot',
    ]),
    ('Widgets & Inputs', [
        'widget_bg', 'widget_hot', 'widget_active',
        'input_bg', 'input_hot', 'focus_border',
    ]),
    ('Accent & Progress', [
        'accent', 'accent_hot', 'progress_bg', 'progress_fill', 'slider_fill',
    ]),
    ('Text & Selection', [
        'text', 'text_muted', 'text_active', 'text_on_accent',
        'caret', 'selection_bg', 'selection_text',
    ]),
    ('Overlays & Tooltips', [
        'overlay_bg', 'overlay_border', 'overlay_hot', 'overlay_backdrop',
        'tooltip_bg', 'tooltip_border',
    ]),
    ('Canvas', [
        'canvas_bg', 'canvas_grid', 'canvas_grid_major', 'canvas_axis',
    ]),
]

# (key, widget, min_val, max_val, step, precision)
METRIC_SPECS: list[tuple[str, str | None, float, float, float, int]] = [
    ('ui_scale', None, 0.5, 2.5, 0.05, 2),
    ('font_size', None, 7, 20, 1, 0),
    ('row_height', None, 18, 42, 1, 0),
    ('panel_header_height', None, 18, 42, 1, 0),
    ('spacing', None, 0, 16, 1, 0),
    ('padding', None, 0, 24, 1, 0),
    ('box_padding', None, 0, 20, 1, 0),
    ('text_padding', None, 2, 16, 1, 0),
    ('border_width', None, 0.0, 4.0, 0.5, 1),
    ('corner_radius', 'slider', 0.0, 12.0, 0.5, 1),
    ('disabled_alpha', 'slider', 0.1, 0.9, 0.02, 2),
    ('scrollbar_width', None, 4.0, 16.0, 1.0, 1),
    ('tooltip_delay', None, 0.0, 2.0, 0.05, 2),
    ('separator_height', None, 2, 24, 1, 0),
    ('split_factor', 'slider', 0.15, 0.85, 0.02, 2),
]

PRESETS: dict[str, dict[str, Any]] = {
    'dark': {},
    'grey': {
        'window_bg': (0.36, 0.36, 0.36, 1.0),
        'frame_bg': (0.39, 0.39, 0.39, 1.0),
        'panel_bg': (0.42, 0.42, 0.42, 1.0),
        'panel_header': (0.33, 0.33, 0.33, 1.0),
        'panel_header_hot': (0.37, 0.37, 0.37, 1.0),
        'box_bg': (0.38, 0.38, 0.38, 1.0),
        'list_row_alt': (0.40, 0.40, 0.40, 1.0),
        'scrollbar_track': (0.32, 0.32, 0.32, 1.0),
        'scrollbar_thumb': (0.54, 0.54, 0.54, 1.0),
        'scrollbar_thumb_hot': (0.64, 0.64, 0.64, 1.0),
        'border': (0.26, 0.26, 0.26, 1.0),
        'separator': (0.50, 0.50, 0.50, 1.0),
        'widget_bg': (0.47, 0.47, 0.47, 1.0),
        'widget_hot': (0.53, 0.53, 0.53, 1.0),
        'widget_active': (0.30, 0.30, 0.30, 1.0),
        'input_bg': (0.30, 0.30, 0.30, 1.0),
        'input_hot': (0.34, 0.34, 0.34, 1.0),
        'focus_border': (0.76, 0.76, 0.76, 1.0),
        'accent': (0.28, 0.28, 0.28, 1.0),
        'accent_hot': (0.23, 0.23, 0.23, 1.0),
        'progress_bg': (0.30, 0.30, 0.30, 1.0),
        'progress_fill': (0.60, 0.60, 0.60, 1.0),
        'slider_fill': (0.32, 0.32, 0.32, 1.0),
        'overlay_bg': (0.34, 0.34, 0.34, 1.0),
        'overlay_border': (0.22, 0.22, 0.22, 1.0),
        'overlay_hot': (0.26, 0.26, 0.26, 1.0),
        'overlay_backdrop': (0.0, 0.0, 0.0, 0.45),
        'tooltip_bg': (0.24, 0.24, 0.24, 0.96),
        'tooltip_border': (0.54, 0.54, 0.54, 1.0),
        'canvas_bg': (0.32, 0.32, 0.32, 1.0),
        'canvas_grid': (0.37, 0.37, 0.37, 1.0),
        'canvas_grid_major': (0.44, 0.44, 0.44, 1.0),
        'canvas_axis': (0.58, 0.58, 0.58, 1.0),
        'text': (0.94, 0.94, 0.94, 1.0),
        'text_muted': (0.76, 0.76, 0.76, 1.0),
        'text_active': (0.98, 0.98, 0.98, 1.0),
        'text_on_accent': (0.98, 0.98, 0.98, 1.0),
        'caret': (0.96, 0.96, 0.96, 1.0),
        'selection_bg': (0.58, 0.58, 0.58, 1.0),
        'selection_text': (0.98, 0.98, 0.98, 1.0),
    },
    'light': {
        'window_bg': (0.90, 0.90, 0.90, 1.0),
        'frame_bg': (0.93, 0.93, 0.93, 1.0),
        'panel_bg': (0.95, 0.95, 0.95, 1.0),
        'panel_header': (0.86, 0.86, 0.86, 1.0),
        'panel_header_hot': (0.81, 0.81, 0.81, 1.0),
        'box_bg': (0.92, 0.92, 0.92, 1.0),
        'list_row_alt': (0.90, 0.90, 0.90, 1.0),
        'scrollbar_track': (0.86, 0.86, 0.86, 1.0),
        'scrollbar_thumb': (0.64, 0.64, 0.64, 1.0),
        'scrollbar_thumb_hot': (0.50, 0.50, 0.50, 1.0),
        'border': (0.72, 0.72, 0.72, 1.0),
        'separator': (0.78, 0.78, 0.78, 1.0),
        'widget_bg': (0.85, 0.85, 0.85, 1.0),
        'widget_hot': (0.79, 0.79, 0.79, 1.0),
        'widget_active': (0.52, 0.52, 0.52, 1.0),
        'input_bg': (0.99, 0.99, 0.99, 1.0),
        'input_hot': (0.96, 0.96, 0.96, 1.0),
        'focus_border': (0.36, 0.36, 0.36, 1.0),
        'accent': (0.44, 0.44, 0.44, 1.0),
        'accent_hot': (0.36, 0.36, 0.36, 1.0),
        'progress_bg': (0.83, 0.83, 0.83, 1.0),
        'progress_fill': (0.48, 0.48, 0.48, 1.0),
        'slider_fill': (0.48, 0.48, 0.48, 1.0),
        'overlay_bg': (0.97, 0.97, 0.97, 1.0),
        'overlay_border': (0.68, 0.68, 0.68, 1.0),
        'overlay_hot': (0.44, 0.44, 0.44, 1.0),
        'overlay_backdrop': (0.0, 0.0, 0.0, 0.30),
        'tooltip_bg': (0.18, 0.18, 0.18, 0.95),
        'tooltip_border': (0.36, 0.36, 0.36, 1.0),
        'canvas_bg': (0.94, 0.94, 0.94, 1.0),
        'canvas_grid': (0.87, 0.87, 0.87, 1.0),
        'canvas_grid_major': (0.79, 0.79, 0.79, 1.0),
        'canvas_axis': (0.60, 0.60, 0.60, 1.0),
        'text': (0.12, 0.12, 0.12, 1.0),
        'text_muted': (0.44, 0.44, 0.44, 1.0),
        'text_active': (0.04, 0.04, 0.04, 1.0),
        'text_on_accent': (0.97, 0.97, 0.97, 1.0),
        'caret': (0.12, 0.12, 0.12, 1.0),
        'selection_bg': (0.68, 0.68, 0.68, 1.0),
        'selection_text': (0.06, 0.06, 0.06, 1.0),
    },
}

PRESET_ITEMS = [
    ('dark', 'Dark'),
    ('grey', 'Neutral Grey'),
    ('light', 'Light'),
]


def _values_differ(val: Any, default_val: Any) -> bool:
    if isinstance(default_val, tuple) and isinstance(val, (tuple, list)):
        if len(val) != len(default_val):
            return True
        return any(
            abs(float(a) - float(b)) > 1e-3 for a, b in zip(val, default_val)
        )
    if isinstance(default_val, float) and isinstance(val, (int, float)):
        return abs(float(val) - default_val) > 1e-4
    return val != default_val


def _theme_overrides(theme: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, default_val in theme_mod.DEFAULT_THEME.items():
        val = theme.get(key, default_val)
        if _values_differ(val, default_val):
            out[key] = list(val) if isinstance(val, tuple) else val
    return out


def _theme_json(theme: dict[str, Any], diff_only: bool) -> str:
    if diff_only:
        payload = _theme_overrides(theme)
    else:
        payload = {
            k: list(v) if isinstance(v, tuple) else v
            for k, v in theme.items()
        }
    return json.dumps(payload, indent=2)


def _apply_theme_in_place(
    theme: dict[str, Any],
    source: dict[str, Any],
    ui_state: dict[str, Any],
) -> None:
    fresh = pyggy.make_theme(source)
    theme.clear()
    theme.update(fresh)
    ui_state['font_name'] = '' if theme['font_name'] is None else str(
        theme['font_name'],
    )


def main() -> None:
    use_qt = '--qt' in sys.argv
    cli_paths = [a for a in sys.argv[1:] if not a.startswith('-')]

    theme = pyggy.make_theme()
    ui_state: dict[str, Any] = {
        'preset': 'dark',
        'filter': '',
        'preview_tab': 'widgets',
        'file_path': '',
        'status': 'Ready - edit any value to see changes live',
        'font_name': '',
        'diff_only': False,
        'json_buf': '',
        'json_snap': None,
    }
    preview: dict[str, Any] = {
        'name': 'Hero Shot',
        'notes': (
            'Select text here to preview selection_bg,\n'
            'caret, focus_border, and input_bg live.'
        ),
        'enabled': True,
        'toggle': True,
        'speed': 0.65,
        'samples': 128,
        'mode': 'bezier',
        'tint': [0.38, 0.64, 0.90, 1.0],
        'list_idx': 1,
        'tree_sel': 'cam',
        'table_row': 0,
        'disable_demo': False,
    }
    list_items = [
        {'label': 'Main Camera', 'icon': 'eye'},
        {'label': 'Key Light', 'icon': 'star'},
        {'label': 'Comp Grade', 'icon': 'options'},
        {'label': 'Render Output', 'icon': 'export'},
        {'label': 'Shot Notes', 'icon': 'file'},
    ]
    tree_nodes = [
        {
            'name': 'scene',
            'label': 'Scene Root',
            'icon': 'folder',
            'checked': True,
            'children': [
                {'name': 'cam', 'label': 'Camera_01', 'icon': 'eye',
                 'checked': True},
                {'name': 'rig', 'label': 'Lighting Rig', 'icon': 'star',
                 'checked': True},
                {'name': 'fx', 'label': 'FX Cache', 'icon': 'file',
                 'checked': False},
            ],
        },
        {
            'name': 'comp',
            'label': 'Compositing',
            'icon': 'folder',
            'checked': True,
            'children': [
                {'name': 'grade', 'label': 'Color Grade', 'icon': 'options',
                 'checked': True},
            ],
        },
    ]
    table_cols = [
        {'key': 'active', 'label': 'On', 'widget': 'checkbox'},
        {'key': 'layer', 'label': 'Layer', 'editable': True},
        {'key': 'opacity', 'label': 'Opacity', 'widget': 'slider',
         'min_val': 0.0, 'max_val': 1.0},
        {'key': 'mode', 'label': 'Blend', 'widget': 'enum',
         'items': ['normal', 'add', 'screen', 'multiply']},
    ]
    table_rows = [
        {'active': True, 'layer': 'Beauty', 'opacity': 1.0, 'mode': 'normal'},
        {'active': True, 'layer': 'Specular', 'opacity': 0.72, 'mode': 'add'},
        {'active': True, 'layer': 'Glow', 'opacity': 0.35, 'mode': 'screen'},
        {'active': False, 'layer': 'AO', 'opacity': 0.50, 'mode': 'multiply'},
        {'active': True, 'layer': 'Grain', 'opacity': 0.18, 'mode': 'normal'},
    ]

    def load_from_path(path_str: str) -> None:
        try:
            loaded = pyggy.load_theme(path_str)
        except Exception as exc:
            ui_state['status'] = f'Load failed: {exc}'
            return
        _apply_theme_in_place(theme, loaded, ui_state)
        ui_state['file_path'] = str(path_str)
        ui_state['status'] = f'Loaded {Path(path_str).name}'

    def open_dialog() -> None:
        start_dir = (
            Path(ui_state['file_path']).parent
            if ui_state['file_path']
            else ROOT
        )
        picked = pyggy.file_dialog(
            'open',
            title='Load Theme JSON',
            directory=start_dir,
            filters=JSON_FILTERS,
        )
        if isinstance(picked, str) and picked:
            load_from_path(picked)

    def save_to_path(path_str: str) -> None:
        if not path_str.lower().endswith('.json'):
            path_str += '.json'
        try:
            if ui_state['diff_only']:
                Path(path_str).write_text(
                    _theme_json(theme, True) + '\n', encoding='utf-8',
                )
            else:
                pyggy.save_theme(path_str, theme)
        except Exception as exc:
            ui_state['status'] = f'Save failed: {exc}'
            return
        ui_state['file_path'] = path_str
        suffix = ' (overrides only)' if ui_state['diff_only'] else ''
        ui_state['status'] = f'Saved {Path(path_str).name}{suffix}'

    def save_as_dialog() -> None:
        cur = ui_state['file_path']
        start_dir = Path(cur).parent if cur else ROOT
        default_name = Path(cur).name if cur else 'theme.json'
        picked = pyggy.file_dialog(
            'save',
            title='Save Theme JSON',
            directory=start_dir,
            default_name=default_name,
            filters=JSON_FILTERS,
        )
        if isinstance(picked, str) and picked:
            save_to_path(picked)

    def save_current() -> None:
        if ui_state['file_path']:
            save_to_path(ui_state['file_path'])
        else:
            save_as_dialog()

    def reset_all() -> None:
        _apply_theme_in_place(theme, {}, ui_state)
        ui_state['preset'] = 'dark'
        ui_state['status'] = 'Reset all keys to DEFAULT_THEME'

    def on_drop(paths: list[str]) -> None:
        for p in paths:
            if p.lower().endswith('.json'):
                load_from_path(p)
                return
        ui_state['status'] = 'Drop a .json theme file to load it'

    if cli_paths:
        load_from_path(cli_paths[0])

    def draw_editor_pane(pane: pyggy.Layout) -> None:
        frow = pane.row(weights=[1.0, 0.14], align=True)
        frow.prop(
            ui_state, 'filter', label='', placeholder='Filter theme keys...',
        )
        if frow.button(icon='close', enabled=bool(ui_state['filter'])):
            ui_state['filter'] = ''
        frow.tooltip('Clear filter')

        query = ui_state['filter'].strip().lower()
        tokens = query.split() if query else []

        def matches(key: str, group_title: str) -> bool:
            if not tokens:
                return True
            hay = f'{key} {key.replace("_", " ")} {group_title}'.lower()
            return all(tok in hay for tok in tokens)

        scope_mode = 'flt' if tokens else 'all'
        for idx, (group_title, keys) in enumerate(COLOR_GROUPS):
            visible = [k for k in keys if matches(k, group_title)]
            if not visible:
                continue
            with pane.id_scope((scope_mode, group_title)):
                p = pane.panel(
                    group_title, default_open=(idx < 3 or bool(tokens)),
                )
                if not p:
                    continue
                for key in visible:
                    dirty = _values_differ(
                        theme[key], theme_mod.DEFAULT_THEME[key],
                    )
                    with p.id_scope(key):
                        row = p.row(weights=[1.0, 0.13], spacing=4)
                        row.prop(
                            theme, key, label=key, widget='color',
                        )
                        if (
                            row.context_menu([('reset', 'Reset to default')])
                            == 'reset'
                        ):
                            theme[key] = theme_mod.DEFAULT_THEME[key]
                        if row.button(icon='refresh', enabled=dirty):
                            theme[key] = theme_mod.DEFAULT_THEME[key]
                        row.tooltip(f'Reset {key} to default')

        vis_metrics = [
            spec for spec in METRIC_SPECS
            if matches(spec[0], 'Typography & Metrics')
        ]
        show_font = matches('font_name', 'Typography & Metrics')
        if vis_metrics or show_font:
            with pane.id_scope((scope_mode, 'Typography & Metrics')):
                mp = pane.panel(
                    'Typography & Metrics', default_open=bool(tokens),
                )
                if mp:
                    if show_font:
                        dirty = theme['font_name'] is not None
                        with mp.id_scope('font_name'):
                            frow2 = mp.row(weights=[1.0, 0.13], spacing=4)
                            if frow2.prop(
                                ui_state, 'font_name', label='font_name',
                                placeholder='System default',
                            ):
                                clean = ui_state['font_name'].strip()
                                theme['font_name'] = clean if clean else None
                            if (
                                frow2.context_menu(
                                    [('reset', 'Reset to default')],
                                )
                                == 'reset'
                            ):
                                theme['font_name'] = None
                                ui_state['font_name'] = ''
                            if frow2.button(icon='refresh', enabled=dirty):
                                theme['font_name'] = None
                                ui_state['font_name'] = ''
                            frow2.tooltip('Reset font_name to system default')
                    for key, widget, lo, hi, step, prec in vis_metrics:
                        dirty = _values_differ(
                            theme[key], theme_mod.DEFAULT_THEME[key],
                        )
                        with mp.id_scope(key):
                            row = mp.row(weights=[1.0, 0.13], spacing=4)
                            row.prop(
                                theme, key, label=key, widget=widget,
                                min_val=lo, max_val=hi, step=step,
                                precision=prec,
                            )
                            if (
                                row.context_menu(
                                    [('reset', 'Reset to default')],
                                )
                                == 'reset'
                            ):
                                theme[key] = theme_mod.DEFAULT_THEME[key]
                            if row.button(icon='refresh', enabled=dirty):
                                theme[key] = theme_mod.DEFAULT_THEME[key]
                            row.tooltip(f'Reset {key} to default')

    def draw_preview_pane(pane: pyggy.Layout) -> None:
        pane.tabs(
            ui_state,
            'preview_tab',
            [
                ('widgets', 'Widgets', 'options'),
                ('views', 'Views', 'list'),
                ('canvas', 'Canvas', 'grid'),
                ('json', 'JSON', 'file'),
            ],
        )
        tab = ui_state['preview_tab']

        if tab == 'widgets':
            sc = pane.scroll_area(height=None)
            p1 = sc.panel('Buttons, Toggles & Sliders')
            if p1:
                brow = p1.row(align=True)
                brow.button('Default', icon='play')
                brow.button('Selected', icon='check', selected=True)
                brow.button('Disabled', icon='lock', enabled=False)
                brow.tooltip('Hover preview for tooltip_bg & tooltip_border')

                r2 = p1.row(weights=[1, 1])
                r2.prop(preview, 'toggle', label='Toggle Button')
                r2.prop(
                    preview, 'enabled', label='Checkbox', widget='checkbox',
                )
                p1.prop(
                    preview, 'speed', label='Slider Fill', widget='slider',
                    min_val=0.0, max_val=1.0,
                )
                p1.prop(
                    preview, 'samples', label='Numeric Drag',
                    min_val=1, max_val=512, step=1,
                )
                p1.progress_bar(
                    preview['speed'],
                    text=f"Progress {int(preview['speed'] * 100)}%",
                )

            p2 = sc.panel('Inputs, Dropdown & Overlays')
            if p2:
                p2.prop(preview, 'name', label='Text Input')
                p2.prop(
                    preview, 'mode', label='Dropdown', widget='enum',
                    items=[
                        ('linear', 'Linear', 'minus'),
                        ('bezier', 'Bezier', 'edit'),
                        ('step', 'Step', 'grid'),
                    ],
                )
                p2.prop(
                    preview, 'mode', label='Radio', widget='enum',
                    items=['linear', 'bezier', 'step'], expand=True,
                )
                p2.prop(
                    preview, 'notes', label='Text Area', widget='text_area',
                    height=90,
                )
                orow = p2.row(weights=[1, 1])
                if orow.button('Open Modal Popup', icon='expand'):
                    pane.open_popup('preview_modal')
                orow.label('Hover for tooltip', muted=True, align='right')
                orow.tooltip('Live tooltip preview using tooltip_bg/border')

            b = sc.box()
            b.label('Container Box & Disabled State')
            b.prop(
                preview, 'disable_demo', label='Disable controls below',
                widget='checkbox',
            )
            b.separator()
            drow = b.row(enabled=not preview['disable_demo'])
            drow.button('Action A')
            drow.button('Action B')
            drow.prop(preview, 'tint', label='', widget='color')

        elif tab == 'views':
            sc = pane.scroll_area(height=None)
            top = sc.row(weights=[1, 1])
            lc = top.column()
            lc.label('list_view', muted=True)
            lc.list_view(preview, 'list_idx', list_items, height=130)

            rc = top.column()
            rc.label('tree_view', muted=True)
            rc.tree_view(preview, 'tree_sel', tree_nodes, height=130)

            sc.separator()
            sc.label('table (alternating rows, sliders, enums)', muted=True)
            sc.table(
                preview, 'table_row', table_cols, table_rows,
                weights=[0.5, 1.8, 1.4, 1.3], editable=True, height=160,
            )

        elif tab == 'canvas':
            pane.label(
                'Middle-drag to pan, wheel to zoom (previews canvas_* keys)',
                muted=True,
            )
            cv = pane.canvas(height=None)
            cv.draw_grid(step=32.0, major_every=4)
            cv.draw_bezier(
                'wire', -20.0, 22.0, 90.0, -28.0,
                color=theme['accent'], thickness=2.0, order=15,
            )
            cv.draw_rect(
                'src', -150.0, -10.0, 130.0, 64.0,
                color=theme['panel_bg'], border_color=theme['focus_border'],
                border=1.5, radius=theme['corner_radius'], order=20,
            )
            cv.draw_text(
                'src_lbl', 'Theme Source', -138.0, 22.0,
                color=theme['text'], order=25,
            )
            cv.draw_rect(
                'dst', 90.0, -60.0, 130.0, 64.0,
                color=theme['panel_bg'], border_color=theme['border'],
                border=1.5, radius=theme['corner_radius'], order=20,
            )
            cv.draw_text(
                'dst_lbl', 'Live Output', 102.0, -28.0,
                color=theme['text'], order=25,
            )

        else:
            jbar = pane.row(weights=[1.0, 0.45, 0.45])
            jbar.prop(
                ui_state, 'diff_only', label='Only modified keys',
                widget='checkbox',
            )
            if jbar.button('Copy', icon='copy'):
                pane.ui.set_clipboard(
                    _theme_json(theme, ui_state['diff_only']),
                )
                ui_state['status'] = 'Copied theme JSON to clipboard'
            if jbar.button('Apply', icon='check'):
                try:
                    parsed = json.loads(ui_state['json_buf'])
                    if not isinstance(parsed, dict):
                        raise ValueError('JSON root must be an object')
                except Exception as exc:
                    ui_state['status'] = f'Invalid JSON: {exc}'
                else:
                    _apply_theme_in_place(theme, parsed, ui_state)
                    ui_state['status'] = 'Applied JSON to live theme'

            snap = _theme_json(theme, ui_state['diff_only'])
            if snap != ui_state['json_snap']:
                ui_state['json_snap'] = snap
                ui_state['json_buf'] = snap
                pane.ui.force_sync = True
            pane.prop(
                ui_state, 'json_buf', label='', widget='text_area',
                height=None,
            )

    def draw_ui(layout: pyggy.Layout) -> None:
        if layout.shortcut('ctrl+o'):
            open_dialog()
        if layout.shortcut('ctrl+s'):
            save_current()
        if layout.shortcut('ctrl+shift+s'):
            save_as_dialog()

        mb = layout.menu_bar()
        file_act = mb.menu('File', [
            ('open', 'Open JSON...  Ctrl+O', 'folder'),
            ('save', 'Save  Ctrl+S', 'save'),
            ('save_as', 'Save As...  Ctrl+Shift+S', 'export'),
            '---',
            ('reset', 'Reset to Default', 'refresh'),
        ])
        if file_act == 'open':
            open_dialog()
        elif file_act == 'save':
            save_current()
        elif file_act == 'save_as':
            save_as_dialog()
        elif file_act == 'reset':
            reset_all()

        preset_act = mb.menu('Presets', PRESET_ITEMS)
        if preset_act in PRESETS:
            _apply_theme_in_place(theme, PRESETS[preset_act], ui_state)
            ui_state['preset'] = preset_act
            ui_state['status'] = f'Applied preset: {preset_act}'

        tb = layout.row(
            weights=[0.9, 0.8, 0.9, 0.9, 1.5], spacing=6,
        )
        if tb.button('Open', icon='folder'):
            open_dialog()
        if tb.button('Save', icon='save'):
            save_current()
        if tb.button('Save As', icon='export'):
            save_as_dialog()
        if tb.button('Reset', icon='refresh'):
            reset_all()
        if tb.prop(
            ui_state, 'preset', label='Preset', widget='enum',
            items=PRESET_ITEMS,
        ):
            _apply_theme_in_place(theme, PRESETS[ui_state['preset']], ui_state)
            ui_state['status'] = f"Applied preset: {ui_state['preset']}"

        main_split = layout.split(factor=0.45, resizable=True)
        left = main_split.frame(scrollable=True, height=None)
        draw_editor_pane(left)

        right = main_split.frame(border=True, height=None)
        draw_preview_pane(right)

        diff_count = len(_theme_overrides(theme))
        fname = (
            Path(ui_state['file_path']).name
            if ui_state['file_path']
            else 'Unsaved theme'
        )
        footer = layout.row(weights=[1.5, 1.0, 0.6], spacing=6)
        footer.label(ui_state['status'], muted=True)
        footer.label(fname, align='right', muted=True)
        footer.label(f'{diff_count} modified', align='right', muted=True)

        with layout.popup(
            'preview_modal', width=320, centered=True, backdrop=True,
        ) as pop:
            pop.label('Modal Popup Preview')
            pop.label(
                'Previews overlay_bg, overlay_border, and overlay_backdrop.',
                muted=True,
            )
            pop.separator()
            pbar = pop.row(align=True)
            pbar.stretch()
            if pbar.button('Close', icon='close'):
                layout.close_popup()

    title = 'pyggy - Theme Editor'
    if use_qt:
        from pyggy import qt as pyggy_qt
        pyggy_qt.run(
            draw_ui,
            title=f'{title} (Qt)',
            width=1080,
            height=700,
            theme=theme,
            icon=ICON_PNG,
            on_file_drop=on_drop,
        )
    else:
        pyggy.run(
            draw_ui,
            title=title,
            width=1080,
            height=700,
            theme=theme,
            icon=ICON_PNG,
            on_file_drop=on_drop,
        )


if __name__ == '__main__':
    main()
