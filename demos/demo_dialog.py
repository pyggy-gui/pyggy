"""Dialog demo with centered backdrop popups, stretch(), and shortcuts."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def main() -> None:
    """Launch a window with confirmation, form, and quick-popover popups."""
    app_data: dict[str, Any] = {
        'output_path': '/shows/sh010/render/sh010_v001.exr',
        'format': 'exr',
        'quality': 90,
        'overwrite': False,
        'notes': '',
    }
    draft: dict[str, Any] = {
        'name': 'sh020',
        'dept': 'lighting',
        'frames': 120,
        'active': True,
    }
    ui_state: dict[str, Any] = {
        'status': 'open a centered dialog or a cursor popover below',
    }
    app_ref: dict[str, pyggy.App | None] = {'app': None}

    def draw_ui(layout: pyggy.Layout) -> None:
        p = layout.panel('export settings')
        p.prop(
            app_data,
            'output_path',
            label='output',
            placeholder='output file path...',
        )
        p.prop(
            app_data,
            'format',
            widget='enum',
            items=['exr', 'png', 'mp4'],
            expand=True,
        )
        p.prop(
            app_data,
            'quality',
            widget='slider',
            min_val=10,
            max_val=100,
            step=1,
            enabled=app_data['format'] != 'exr',
        )
        p.prop(app_data, 'overwrite', widget='checkbox')
        p.prop(
            app_data,
            'notes',
            widget='text_area',
            height=60,
            placeholder='optional notes...',
        )

        actions = layout.row(align=True)
        if actions.button('confirm reset...'):
            layout.open_popup('confirm_reset')
        if actions.button('new shot dialog...'):
            layout.open_popup('new_shot')
        if actions.button('quick popover'):
            layout.open_popup('quick_pop')

        # Confirmation dialog (centered, dimmed backdrop, explicit close)
        if pop := layout.popup(
            'confirm_reset',
            width=340,
            centered=True,
            backdrop=True,
        ):
            pop.label('reset settings')
            pop.separator()
            pop.label('reset all export settings to defaults?')
            pop.label('this action cannot be undone.', muted=True)
            pop.separator()
            btns = pop.row(align=True)
            btns.stretch()
            if btns.button('cancel'):
                layout.close_popup()
            if btns.button('reset') or pop.shortcut('enter'):
                app_data['output_path'] = '/shows/sh010/render/sh010_v001.exr'
                app_data['format'] = 'exr'
                app_data['quality'] = 90
                app_data['overwrite'] = False
                app_data['notes'] = ''
                ui_state['status'] = 'settings reset to defaults'
                layout.close_popup()

        # Rich widget dialog (centered, backdrop, any pyggy widgets inside)
        if pop := layout.popup(
            'new_shot',
            width=360,
            centered=True,
            backdrop=True,
        ):
            pop.label('new shot')
            pop.separator()
            pop.prop(draft, 'name', placeholder='shot code...')
            pop.prop(
                draft,
                'dept',
                widget='enum',
                items=['layout', 'anim', 'lighting', 'comp'],
            )
            pop.prop(
                draft, 'frames', widget='slider', min_val=1, max_val=500,
            )
            pop.prop(draft, 'active', widget='checkbox')
            pop.separator()
            btns = pop.row(align=True)
            btns.stretch()
            if btns.button('cancel'):
                layout.close_popup()
            if btns.button('create') or pop.shortcut('enter'):
                ui_state['status'] = (
                    f"created {draft['name']} ({draft['dept']}, "
                    f"{draft['frames']}f)"
                )
                layout.close_popup()

        # Lightweight popover at cursor (click outside dismisses it)
        if pop := layout.popup('quick_pop', width=220):
            pop.label('cursor popover', muted=True)
            pop.prop(app_data, 'overwrite', widget='checkbox')
            if pop.button('close'):
                layout.close_popup()

        layout.stretch()
        layout.separator()

        bar = layout.row(align=True)
        bar.label(str(ui_state['status']), muted=True)
        bar.stretch()
        if bar.button('quit') and app_ref['app'] is not None:
            app_ref['app'].close()
        can_export = bool(str(app_data['output_path']).strip())
        if (
            bar.button('export', enabled=can_export)
            or layout.shortcut('ctrl+s', enabled=can_export)
        ):
            ui_state['status'] = f"exported {app_data['format']}"

    app = pyggy.App(
        draw_ui,
        title='pyggy - dialog demo',
        width=540,
        height=420,
    )
    app_ref['app'] = app
    app.run()


if __name__ == '__main__':
    main()
