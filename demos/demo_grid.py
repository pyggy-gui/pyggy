"""Data-driven grid_view demo: images, colors, cards, grid/list modes."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def main() -> None:
    """Launch an interactive asset browser showcasing layout.grid_view."""
    icon_path = str(ROOT / 'assets' / 'pyggy_icon.png')
    items: list[dict[str, Any]] = [
        {'image': icon_path, 'label': 'pyggy_icon', 'subtitle': 'png 512x512'},
        {'color': (0.82, 0.36, 0.28), 'label': 'terracotta',
         'subtitle': 'clay shader'},
        {'color': (0.28, 0.56, 0.72), 'label': 'slate_blue',
         'subtitle': 'metal preset'},
        {'color': (0.34, 0.64, 0.44), 'label': 'moss_green',
         'subtitle': 'foliage mat'},
        {'label': 'outdoor_hdri', 'subtitle': '4k exr'},
        {'label': 'studio_rim', 'subtitle': 'light rig'},
        {'image': icon_path, 'label': 'sh010_comp', 'subtitle': 'v012'},
        {'color': (0.86, 0.68, 0.32), 'label': 'warm_amber',
         'subtitle': 'key light'},
        {'label': 'camera_50mm', 'subtitle': 'anamorphic'},
        {'image': None, 'label': 'sh020_render', 'subtitle': 'loading'},
        {'color': (0.58, 0.38, 0.72), 'label': 'violet_fog',
         'subtitle': 'volume'},
        {'label': 'lut_aces', 'subtitle': 'rec709'},
    ]
    state: dict[str, Any] = {
        'selected': 0,
        'preview': None,
        'mode': 'grid',
        'size': 132.0,
        'spacing': 8.0,
        'show_label': 'below',
        'status': 'double-click or enter to preview, right-click for menu',
    }

    def draw_ui(layout: pyggy.Layout) -> None:
        def on_activate(idx: int, item: dict[str, Any]) -> None:
            state['preview'] = item
            state['status'] = f"opened #{idx}: {item.get('label', '')}"
            layout.open_popup('item_preview')

        top = layout.row(weights=[1.2, 1.5, 1.0, 1.2])
        top.prop(
            state, 'mode', label='', widget='enum',
            items=['grid', 'list'], expand=True,
        )
        top.prop(
            state, 'size', label='size', widget='slider',
            min_val=64.0, max_val=220.0, precision=0,
        )
        top.prop(
            state, 'spacing', label='gap', widget='slider',
            min_val=0.0, max_val=24.0, precision=0,
        )
        top.prop(
            state, 'show_label', label='label', widget='enum',
            items=['below', 'hover', 'always', 'none'],
        )

        sel = state['selected']
        sel_txt = (
            f"selected: {items[sel]['label']}"
            if sel is not None and 0 <= sel < len(items)
            else 'selected: none'
        )
        info = layout.row()
        info.label(sel_txt)
        info.label(str(state['status']), align='right', muted=True)

        w = float(state['size'])
        if layout.grid_view(
            state,
            'selected',
            items,
            item_size=(w, round(w * 0.72)),
            spacing=float(state['spacing']),
            mode=str(state['mode']),
            show_label=str(state['show_label']),
            on_activate=on_activate,
            height=None,
        ):
            cur = state['selected']
            if cur is not None:
                state['status'] = f"selected #{cur}: {items[cur]['label']}"
            else:
                state['status'] = 'cleared selection'

        act = layout.context_menu(['open', '---', 'duplicate', 'delete'])
        cur = state['selected']
        if act == 'open' and cur is not None:
            on_activate(cur, items[cur])
        elif act == 'duplicate' and cur is not None:
            copy = dict(items[cur])
            copy['label'] = f"{copy.get('label', 'item')}_copy"
            items.insert(cur + 1, copy)
            state['selected'] = cur + 1
            state['status'] = f"duplicated {copy['label']}"
        elif act == 'delete' and cur is not None and len(items) > 1:
            removed = items.pop(cur)
            state['selected'] = min(cur, len(items) - 1)
            state['status'] = f"deleted {removed.get('label', '')}"

        # Double-click / Enter preview popup
        item = state['preview']
        if item is not None and (
            pop := layout.popup(
                'item_preview', width=320, centered=True, backdrop=True,
                dismiss_on_outside=True,
            )
        ):
            pop.label(str(item.get('label', 'item')))
            if item.get('subtitle'):
                pop.label(str(item['subtitle']), muted=True)
            pop.separator()
            if item.get('image') is not None:
                pop.image(item['image'], height=180)
            elif 'color' in item:
                pop.prop(item, 'color', label='', widget='color', expand=True)
            else:
                pop.label('no preview media attached', muted=True)
            pop.separator()
            bar = pop.row(align=True)
            bar.stretch()
            if bar.button('close'):
                layout.close_popup()

    pyggy.run(
        draw_ui,
        title='pyggy - grid_view',
        width=700,
        height=480,
    )


if __name__ == '__main__':
    main()
