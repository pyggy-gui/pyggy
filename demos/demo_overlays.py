"""Overlays demo: scrollable frames, text_area, popups, list_view, JSON."""

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / 'pyggy_overlays_state.json'


def make_default_data() -> dict[str, Any]:
    """Return 100% JSON-serializable application state."""
    return {
        'title': 'scene alpha',
        'speed': 2.4,
        'enabled': True,
        'mode': 'bezier',
        'position': [1.25, -0.5, 3.0],
        'scale': [1.0, 1.0],
        'tint': [0.82, 0.82, 0.82, 0.9],
        'ambient': [0.35, 0.42, 0.5],
        'notes': (
            'multi-line notes inside a scrollable frame.\n'
            'try enter for new lines, ctrl+a/c/x/v clipboard,\n'
            'or save/load json to test ui.invalidate().'
        ),
        'active_object': 0,
        'objects': [
            {'name': 'camera', 'visible': True, 'roughness': 0.2},
            {'name': 'key light', 'visible': True, 'roughness': 0.1},
            {'name': 'hero mesh', 'visible': True, 'roughness': 0.45},
            {'name': 'floor plane', 'visible': True, 'roughness': 0.75},
            {'name': 'backdrop', 'visible': False, 'roughness': 0.9},
            {'name': 'fill light', 'visible': True, 'roughness': 0.15},
            {'name': 'rim light', 'visible': True, 'roughness': 0.15},
            {'name': 'prop crate', 'visible': True, 'roughness': 0.65},
        ],
    }


def main() -> None:
    """Launch the overlays and scrolling interactive showcase."""
    app_data = make_default_data()
    theme = pyggy.make_theme()
    status = {'message': f'json file: {SAVE_PATH}'}
    app_ref: dict[str, pyggy.App | None] = {'app': None}

    def save_json() -> None:
        SAVE_PATH.write_text(
            json.dumps(app_data, indent=2) + '\n', encoding='utf-8',
        )
        status['message'] = f'saved app_data to {SAVE_PATH.name}.'

    def load_json() -> None:
        if not SAVE_PATH.exists():
            status['message'] = 'no saved json file yet; click save first.'
            return
        loaded = json.loads(SAVE_PATH.read_text(encoding='utf-8'))
        app_data.clear()
        app_data.update(loaded)
        if app_ref['app'] is not None:
            app_ref['app'].invalidate()
        status['message'] = f'reloaded {SAVE_PATH.name} + ui.invalidate().'

    def draw_ui(layout: pyggy.Layout) -> None:
        # Left scrollable frame (clipped via ScissorGroup + vertical scrollbar)
        left = layout.frame(
            x=12, y=12, width=380, height=None, scrollable=True, border=True,
        )

        bar = left.row(align=True)
        if bar.button('save json'):
            save_json()
        bar.tooltip('write app_data directly to json (no ui state)')
        if bar.button('load json'):
            load_json()
        bar.tooltip('reload json and call ui.invalidate() to resync text')
        if bar.button('reset'):
            app_data.clear()
            app_data.update(make_default_data())
            if app_ref['app'] is not None:
                app_ref['app'].invalidate()
            status['message'] = 'reset app_data and called ui.invalidate().'

        if p := left.panel('transform & material'):
            p.prop(app_data, 'title', label='scene')
            p.prop(app_data, 'position', step=0.1)
            p.tooltip('drag any axis horizontally or click to type')
            p.prop(app_data, 'scale', min_val=0.01, step=0.05)
            p.prop(app_data, 'tint', label='tint (popup)', widget='color')
            p.tooltip('click color swatch to open color wheel popup')
            p.prop(
                app_data, 'mode', label='curve', widget='enum',
                items=['linear', 'bezier', 'step'],
            )

        if p := left.panel('notes (text_area)'):
            p.prop(
                app_data, 'notes', label='', widget='text_area', height=120,
            )
            p.tooltip('multi-line editor with nested clip & clipboard')

        if p := left.panel('inline color (expand=True)'):
            p.prop(
                app_data, 'ambient', label='ambient rgb',
                widget='color', expand=True,
            )

        if p := left.panel('scroll test section'):
            p.label(
                'scroll the left frame with wheel or thumb drag.',
                muted=True,
            )
            p.prop(
                app_data, 'speed', widget='slider', min_val=0.0, max_val=10.0,
            )
            p.prop(app_data, 'enabled', widget='checkbox')

        # Right scrollable frame: list_view, context_menu, popup, status
        right = layout.frame(
            x=404, y=12, width=None, height=None, scrollable=True, border=True,
        )

        if p := right.panel('scene objects (list_view + right-click)'):
            objs: list[dict[str, Any]] = app_data['objects']
            p.list_view(
                app_data,
                'active_object',
                objs,
                height=168,
                label_fn=lambda o: (
                    f"{o['name']}" if o['visible'] else f"{o['name']} (hidden)"
                ),
            )
            p.tooltip('click to select, scroll, or right-click for menu')

            action = p.context_menu(['duplicate', 'toggle visible', 'delete'])
            raw_idx = app_data['active_object']
            idx = 0 if raw_idx is None else int(raw_idx)
            if action == 'duplicate' and 0 <= idx < len(objs):
                copy_item = dict(objs[idx])
                copy_item['name'] = f"{copy_item['name']} copy"
                objs.insert(idx + 1, copy_item)
                app_data['active_object'] = idx + 1
                status['message'] = f"duplicated {objs[idx]['name']}."
            elif action == 'toggle visible' and 0 <= idx < len(objs):
                objs[idx]['visible'] = not objs[idx]['visible']
                status['message'] = f"toggled {objs[idx]['name']} visibility."
            elif action == 'delete' and len(objs) > 1 and 0 <= idx < len(objs):
                removed = objs.pop(idx)
                app_data['active_object'] = min(idx, len(objs) - 1)
                status['message'] = f"deleted {removed['name']}."

            act = p.row(align=True)
            if act.button('add object'):
                objs.append({
                    'name': f'object {len(objs) + 1}',
                    'visible': True,
                    'roughness': 0.5,
                })
                app_data['active_object'] = len(objs) - 1
                status['message'] = 'added new object.'
            if act.button('remove') and len(objs) > 1:
                raw_idx = app_data['active_object']
                cur_i = 0 if raw_idx is None else int(raw_idx)
                idx = min(cur_i, len(objs) - 1)
                removed = objs.pop(idx)
                app_data['active_object'] = max(0, idx - 1)
                status['message'] = f"removed {removed['name']}."

            raw_idx = app_data['active_object']
            idx = max(0, min(
                0 if raw_idx is None else int(raw_idx), len(objs) - 1,
            ))
            app_data['active_object'] = idx
            selected = objs[idx]
            p.separator()
            p.prop(selected, 'name')
            p.prop(
                selected, 'roughness',
                widget='slider', min_val=0.0, max_val=1.0,
            )
            p.prop(selected, 'visible', widget='checkbox')

        if p := right.panel('overlays (popup & context menu)'):
            row = p.row(align=True)
            if row.button('open quick popup'):
                layout.open_popup('quick_popup')
            row.tooltip('opens a floating overlay panel above all frames')
            row.button('right-click me')
            ctx_choice = row.context_menu(
                ['reset speed', 'clear notes', 'print json'],
            )
            if ctx_choice == 'reset speed':
                app_data['speed'] = 1.0
                status['message'] = 'context menu: speed reset to 1.0.'
            elif ctx_choice == 'clear notes':
                app_data['notes'] = ''
                if app_ref['app'] is not None:
                    app_ref['app'].invalidate()
                status['message'] = 'context menu: cleared notes.'
            elif ctx_choice == 'print json':
                print(json.dumps(app_data, indent=2))
                status['message'] = 'printed json to stdout.'

        right.box().label(status['message'], muted=True)

        # Floating popup panel rendered on overlay layer when open
        if pop := layout.popup('quick_popup', width=250):
            pop.label('quick overlay popup', muted=True)
            pop.prop(
                app_data, 'speed',
                widget='slider', min_val=0.0, max_val=10.0,
            )
            pop.prop(app_data, 'enabled', widget='checkbox')
            pop.prop(
                app_data, 'mode', widget='enum',
                items=['linear', 'bezier', 'step'], expand=True,
            )
            if pop.button('close popup'):
                layout.close_popup()

    app = pyggy.App(
        draw_ui,
        title='pyggy - overlays & scroll',
        width=860,
        height=600,
        theme=theme,
    )
    app_ref['app'] = app
    app.run()


if __name__ == '__main__':
    main()
