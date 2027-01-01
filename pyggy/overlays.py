"""Floating overlays (menus, dropdowns, tooltips)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pyggy import common as graphics, icons, prop

if TYPE_CHECKING:
    from pyggy.ui import UiContext

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]

_SEP_HEIGHT = 9.0


def _is_separator_item(item_val: Any, item_lbl: str) -> bool:
    return item_val is None or item_lbl == '---'


def normalize_items(
    items: list[Any] | tuple[Any, ...] | None,
) -> list[tuple[Any, str, Any]]:
    """Normalize enum, tab, or menu items to (value, label, icon) triples."""
    if not items:
        return []
    result: list[tuple[Any, str, Any]] = []
    for item in items:
        if isinstance(item, dict):
            val = item.get('value', item.get('id', item.get('label')))
            raw_lbl = item.get('label')
            if raw_lbl is None:
                raw_lbl = '' if val is None else str(val)
            result.append((val, str(raw_lbl), item.get('icon')))
        elif isinstance(item, (tuple, list)) and len(item) >= 3:
            result.append((item[0], str(item[1]), item[2]))
        elif isinstance(item, (tuple, list)) and len(item) == 2:
            result.append((item[0], str(item[1]), None))
        else:
            result.append((item, str(item), None))
    return result


def interact_menu_bar_item(
    ui: UiContext,
    bar_id: Any,
    item_id: Any,
    rect: Rect | None,
    items: list[tuple[Any, str, Any]],
) -> Any:
    """Handle click and hover-switching on a menu_bar top-level item."""
    if rect is not None:
        hovered = ui.hit_test(rect, item_id)
        is_this_open = (
            ui.open_menu is not None
            and ui.open_menu['kind'] == 'menu_bar'
            and ui.open_menu['id'] == item_id
        )
        any_bar_open = (
            ui.open_menu is not None
            and ui.open_menu['kind'] == 'menu_bar'
            and ui.open_menu.get('bar_id') == bar_id
        )
        if hovered and ui.mouse_pressed:
            if is_this_open:
                ui.close_menu()
            else:
                ui.open_menu = {
                    'id': item_id,
                    'bar_id': bar_id,
                    'kind': 'menu_bar',
                    'rect': rect,
                    'items': items,
                }
                ui.request_redraw()
        elif hovered and any_bar_open and not is_this_open:
            ui.open_menu = {
                'id': item_id,
                'bar_id': bar_id,
                'kind': 'menu_bar',
                'rect': rect,
                'items': items,
            }
            ui.request_redraw()
    return ui.consume_menu_result(item_id)


def render_menu_bar_item(
    ui: UiContext,
    item_id: Any,
    rect: Rect,
    title: str,
) -> None:
    """Render a single compact top-level menu_bar button."""
    theme = ui.theme
    is_open = (
        ui.open_menu is not None
        and ui.open_menu['kind'] == 'menu_bar'
        and ui.open_menu['id'] == item_id
    )
    if is_open:
        ui.open_menu['rect'] = rect
    hovered = ui.hit_test(rect, item_id)
    r = max(0.0, theme['corner_radius'] - 1.0)

    if is_open or hovered:
        bg = theme['accent'] if is_open else theme['widget_hot']
        fg = theme['text_on_accent'] if is_open else theme['text']
        ui.draw_rect(
            (item_id, 'mb_bg'),
            (rect[0] + 1.0, rect[1] + 2.0, rect[2] - 2.0, rect[3] - 4.0),
            bg,
            ui.layer(graphics.LAYER_WIDGET_FG),
            radii=(r, r, r, r),
        )
    else:
        fg = theme['text']

    ui.draw_text(
        (item_id, 'mb_lbl'), title,
        rect[0] + rect[2] * 0.5, rect[1] + rect[3] * 0.5,
        fg, ui.layer(graphics.LAYER_CONTENT), align='center',
    )


_MENU_MAX_LIST_H = 260.0


def _menu_item_offsets(
    items: list[tuple[Any, str, Any]],
    row_h: float,
) -> tuple[list[tuple[float, float]], float]:
    """Compute vertical (offset, height) pairs and total height for items"""
    offsets: list[tuple[float, float]] = []
    cy = 0.0
    for val, lbl, _ic in items:
        h = _SEP_HEIGHT if _is_separator_item(val, lbl) else row_h
        offsets.append((cy, h))
        cy += h
    return offsets, cy


def draw_menu_overlay(ui: UiContext) -> None:
    """Render active dropdown, menu_bar, or context menu with scroll/search."""
    menu = ui.open_menu
    if menu is None:
        return

    theme = ui.theme
    all_items = menu['items']
    if not all_items:
        ui.close_menu()
        return

    row_h = theme['row_height']
    kind = menu['kind']
    is_dropdown = kind == 'dropdown'
    is_bar = kind == 'menu_bar'
    searchable = is_dropdown and bool(menu.get('searchable'))
    query = str(menu.get('query') or '') if searchable else ''
    tokens = query.strip().lower().split() if searchable else []

    if tokens:
        items = [
            it for it in all_items
            if not _is_separator_item(it[0], it[1])
            and all(tok in it[1].lower() for tok in tokens)
        ]
    else:
        items = all_items

    ico_sz = max(10.0, row_h - 8.0)
    has_icons = any(
        ic is not None
        for v, lbl, ic in all_items
        if not _is_separator_item(v, lbl)
    )
    ico_pad = (ico_sz + 6.0) if has_icons else 0.0
    search_h = (row_h + 4.0) if searchable else 0.0

    offsets, raw_content_h = _menu_item_offsets(items, row_h)
    content_h = max(row_h, raw_content_h) if searchable else raw_content_h

    if is_dropdown:
        bx, by, bw, bh = menu['rect']
        max_lbl_w = max(
            (
                ui.text_width(lbl)
                for v, lbl, _ic in all_items
                if not _is_separator_item(v, lbl)
            ),
            default=0.0,
        )
        sb_pad = 12.0 if content_h > _MENU_MAX_LIST_H else 0.0
        want_w = round(max_lbl_w + 28.0 + ico_pad + sb_pad)
        menu_w = min(max(bw, want_w), max(bw, ui.win_width - 8.0))
        menu_x = max(4.0, min(bx, ui.win_width - menu_w - 4.0))
        space_below = max(0.0, ui.win_height - (by + bh + 6.0))
        space_above = max(0.0, by - 6.0)
        want_h = min(content_h, _MENU_MAX_LIST_H) + search_h + 4.0
        place_below = space_below >= want_h or space_below >= space_above
        avail_space = space_below if place_below else space_above
        avail_list = max(row_h, avail_space - search_h - 4.0)
        list_h = min(content_h, min(_MENU_MAX_LIST_H, avail_list))
        menu_h = 4.0 + search_h + list_h
        menu_y = (
            (by + bh + 2.0)
            if place_below
            else max(4.0, by - menu_h - 2.0)
        )
    elif is_bar:
        bx, by, _bw, bh = menu['rect']
        max_lbl_w = max(
            (
                ui.text_width(lbl)
                for v, lbl, _ic in all_items
                if not _is_separator_item(v, lbl)
            ),
            default=60.0,
        )
        menu_w = max(150.0, round(max_lbl_w + 28.0 + ico_pad))
        menu_x = max(2.0, min(bx, ui.win_width - menu_w - 4.0))
        avail_list = max(row_h, ui.win_height - (by + bh + 6.0))
        list_h = min(content_h, min(_MENU_MAX_LIST_H, avail_list))
        menu_h = 4.0 + list_h
        menu_y = by + bh + 1.0
    else:
        px, py = menu['pos']
        max_lbl_w = max(
            (
                ui.text_width(lbl)
                for v, lbl, _ic in all_items
                if not _is_separator_item(v, lbl)
            ),
            default=60.0,
        )
        menu_w = max(140.0, round(max_lbl_w + 24.0 + ico_pad))
        menu_x = max(4.0, min(px, ui.win_width - menu_w - 4.0))
        list_h = min(
            content_h, min(_MENU_MAX_LIST_H, max(row_h, ui.win_height - 12.0)),
        )
        menu_h = 4.0 + list_h
        menu_y = max(4.0, min(py, ui.win_height - menu_h - 4.0))

    menu_rect = (menu_x, menu_y, menu_w, menu_h)
    ui.overlay_rect = menu_rect
    mid = menu['id']
    sb_drag_id = (mid, 'ov_sb')
    dragging_sb = (
        ui.scroll_drag is not None and ui.scroll_drag.get('id') == sb_drag_id
    )

    if (
        ui.mouse_pressed
        and not ui.point_in_rect(menu_rect)
        and not dragging_sb
    ):
        anchor = menu.get('anchor_rect', menu['rect'])
        keep_open = (is_dropdown or is_bar) and ui.point_in_rect(anchor)
        if not keep_open:
            ui.close_menu()
            return

    r = theme['corner_radius']
    ui.draw_box(
        (mid, 'ov_bg'), menu_rect, theme['overlay_bg'],
        theme['overlay_border'], graphics.LAYER_OVERLAY_BG,
        radii=(r, r, r, r), parent=None,
    )

    max_scroll = max(0.0, content_h - list_h)
    scroll_y = max(0.0, min(max_scroll, float(menu.get('scroll', 0.0))))
    if (
        max_scroll > 0.5
        and ui.scroll_dy != 0.0
        and ui.point_in_rect(menu_rect)
    ):
        new_sy = max(
            0.0, min(max_scroll, scroll_y - ui.scroll_dy * row_h * 3.0),
        )
        ui.scroll_dy = 0.0
        if new_sy != scroll_y:
            scroll_y = new_sy
            ui.request_redraw()

    t_pad = theme['text_padding']
    item_r = max(0.0, r - 1.0)
    if searchable:
        sr = (menu_x + 3.0, menu_y + 3.0, max(1.0, menu_w - 6.0), row_h)
        ui.draw_box(
            (mid, 'ov_srch_bg'), sr, theme['input_bg'],
            theme['focus_border'], graphics.LAYER_OVERLAY_WIDGET,
            radii=(item_r, item_r, item_r, item_r), parent=None,
        )
        s_ico = max(10.0, row_h - 10.0)
        icons.draw_icon(
            ui, (mid, 'ov_srch_ico'),
            (sr[0] + 5.0, sr[1] + (row_h - s_ico) * 0.5, s_ico, s_ico),
            'search', graphics.LAYER_OVERLAY_CONTENT,
            parent=None, color=theme['text_muted'],
        )
        clear_w = (s_ico + 8.0) if query else 0.0
        if query:
            clr_rect = (
                sr[0] + sr[2] - clear_w, sr[1], clear_w, row_h,
            )
            clr_hot = ui.point_in_rect(clr_rect)
            icons.draw_icon(
                ui, (mid, 'ov_srch_clr'),
                (
                    clr_rect[0] + 4.0, sr[1] + (row_h - s_ico) * 0.5,
                    s_ico, s_ico,
                ),
                'close', graphics.LAYER_OVERLAY_CONTENT, parent=None,
                color=theme['text'] if clr_hot else theme['text_muted'],
            )
            if clr_hot and ui.mouse_pressed:
                query = ''
                tokens = []
                items = all_items
                offsets, raw_content_h = _menu_item_offsets(items, row_h)
                content_h = max(row_h, raw_content_h)
                max_scroll = max(0.0, content_h - list_h)
                scroll_y = 0.0
                menu['query'] = ''
                menu['scroll'] = 0.0
                menu['kb_idx'] = None
                ui.request_redraw()
        txt_x = sr[0] + s_ico + 10.0
        srch_clip = ui.scissor(
            (mid, 'ov_srch_clip'),
            (txt_x, sr[1], max(1.0, sr[2] - (txt_x - sr[0]) - clear_w), row_h),
            graphics.LAYER_OVERLAY_CONTENT, parent=None,
        )
        disp = f'{query}|' if query else 'filter...'
        disp_col = theme['text'] if query else theme['text_muted']
        ui.draw_text(
            (mid, 'ov_srch_txt'), disp, txt_x, sr[1] + row_h * 0.5,
            disp_col, 0, parent=srch_clip,
        )

    get_val = menu.get('get_val')
    set_val = menu.get('set_val')
    if is_dropdown:
        current = (
            get_val()
            if get_val is not None
            else prop.get_prop(menu['data'], menu['key'])
        )
    else:
        current = object()
    selectable = [
        i for i, (v, lbl, _ic) in enumerate(items)
        if not _is_separator_item(v, lbl)
    ]
    kb_idx: int | None = menu.get('kb_idx')
    if kb_idx not in selectable and selectable:
        if is_dropdown and not tokens:
            kb_idx = next(
                (i for i in selectable if items[i][0] == current),
                selectable[0],
            )
            menu['kb_idx'] = kb_idx
        elif is_dropdown:
            kb_idx = selectable[0]
            menu['kb_idx'] = kb_idx
        else:
            kb_idx = None

    if is_dropdown and not menu.get('scrolled_init'):
        menu['scrolled_init'] = True
        if kb_idx is not None and kb_idx < len(offsets):
            y_off, i_h = offsets[kb_idx]
            if y_off + i_h > scroll_y + list_h:
                scroll_y = min(max_scroll, max(0.0, y_off - list_h * 0.5))

    kb_moved = False
    if selectable:
        page = max(1, int(list_h // max(1.0, row_h)))
        pos = selectable.index(kb_idx) if kb_idx in selectable else -1
        if ui.consume_key(graphics.KEY_DOWN):
            kb_idx = selectable[(pos + 1) % len(selectable)]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_UP):
            kb_idx = selectable[
                (pos - 1) % len(selectable) if pos >= 0 else -1
            ]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_HOME):
            kb_idx = selectable[0]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_END):
            kb_idx = selectable[-1]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_PAGEUP):
            kb_idx = selectable[max(0, (pos if pos >= 0 else 0) - page)]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_PAGEDOWN):
            kb_idx = selectable[
                min(len(selectable) - 1, (pos if pos >= 0 else 0) + page)
            ]
            kb_moved = True
        elif (
            ui.consume_key(graphics.KEY_ENTER)
            or ui.consume_key(graphics.KEY_RETURN)
            or (not searchable and ui.consume_key(graphics.KEY_SPACE))
        ):
            if kb_idx in selectable:
                chosen_val = items[kb_idx][0]
                if is_dropdown:
                    if current != chosen_val:
                        if set_val is not None:
                            set_val(chosen_val)
                        else:
                            prop.set_prop(
                                menu['data'], menu['key'], chosen_val,
                            )
                        ui.mark_modified(mid)
                else:
                    ui.menu_result = (mid, chosen_val)
            ui.close_menu()
            return
    elif (
        ui.consume_key(graphics.KEY_ENTER)
        or ui.consume_key(graphics.KEY_RETURN)
    ):
        ui.close_menu()
        return

    if kb_moved and kb_idx is not None:
        menu['kb_idx'] = kb_idx
        y_off, i_h = offsets[kb_idx]
        if y_off < scroll_y:
            scroll_y = y_off
        elif y_off + i_h > scroll_y + list_h:
            scroll_y = min(max_scroll, y_off + i_h - list_h)
        ui.request_redraw()

    menu['scroll'] = scroll_y

    has_sb = max_scroll > 0.5
    sb_w = (theme['scrollbar_width'] + 5.0) if has_sb else 0.0
    list_x = menu_x + 2.0
    list_y = menu_y + 2.0 + search_h
    list_w = max(1.0, menu_w - 4.0 - sb_w)
    list_rect = (list_x, list_y, list_w, list_h)

    clip_parent: Any = ui.scissor(
        (mid, 'ov_clip'), list_rect,
        graphics.LAYER_OVERLAY_WIDGET, parent=None,
    )
    bg_ord = 0
    fg_ord = 1

    if has_sb:
        sb_tw = theme['scrollbar_width']
        tx = menu_x + menu_w - sb_tw - 3.0
        thumb_h = max(16.0, list_h * (list_h / max(1.0, content_h)))
        travel = max(1.0, list_h - thumb_h)
        sb_hit = (tx - 2.0, list_y, sb_tw + 4.0, list_h)
        thumb_y = list_y + (scroll_y / max_scroll) * travel

        if dragging_sb:
            if ui.mouse_down:
                delta = ui.mouse_y - ui.scroll_drag['start_y']
                new_sy = max(
                    0.0,
                    min(
                        max_scroll,
                        ui.scroll_drag['start_scroll']
                        + (delta / travel) * max_scroll,
                    ),
                )
                if new_sy != scroll_y:
                    scroll_y = new_sy
                    menu['scroll'] = scroll_y
                    thumb_y = list_y + (scroll_y / max_scroll) * travel
                    ui.request_redraw()
            else:
                ui.scroll_drag = None
                dragging_sb = False
        elif ui.mouse_pressed and ui.point_in_rect(sb_hit):
            if not (thumb_y <= ui.mouse_y <= thumb_y + thumb_h):
                rel = (ui.mouse_y - list_y - thumb_h * 0.5) / travel
                ratio = max(0.0, min(1.0, rel))
                scroll_y = ratio * max_scroll
                menu['scroll'] = scroll_y
                thumb_y = list_y + (scroll_y / max_scroll) * travel
            ui.scroll_drag = {
                'id': sb_drag_id,
                'start_y': ui.mouse_y,
                'start_scroll': scroll_y,
            }
            dragging_sb = True
            ui.request_redraw()

        sb_r = sb_tw * 0.5
        thumb_hot = dragging_sb or ui.point_in_rect(sb_hit)
        thumb_col = (
            theme['scrollbar_thumb_hot']
            if thumb_hot
            else theme['scrollbar_thumb']
        )
        ui.draw_rect(
            (mid, 'ov_sb_trk'), (tx, list_y, sb_tw, list_h),
            theme['scrollbar_track'], graphics.LAYER_OVERLAY_WIDGET,
            radii=(sb_r, sb_r, sb_r, sb_r), parent=None,
        )
        ui.draw_rect(
            (mid, 'ov_sb_th'), (tx, thumb_y, sb_tw, thumb_h),
            thumb_col, graphics.LAYER_OVERLAY_CONTENT,
            radii=(sb_r, sb_r, sb_r, sb_r), parent=None,
        )

    if not items:
        ui.draw_text(
            (mid, 'ov_empty'), 'no matches',
            list_x + t_pad, list_y + row_h * 0.5,
            theme['text_muted'], fg_ord, parent=clip_parent,
        )
        return

    in_list = not dragging_sb and ui.point_in_rect(list_rect)
    if in_list and (ui.mouse_dx != 0.0 or ui.mouse_dy != 0.0):
        for idx, (item_val, item_lbl, _ic) in enumerate(items):
            if _is_separator_item(item_val, item_lbl):
                continue
            y_off, i_h = offsets[idx]
            cy = list_y + y_off - scroll_y
            if cy + i_h < list_y or cy > list_y + list_h:
                continue
            if ui.point_in_rect((list_x, cy, list_w, row_h)):
                kb_idx = idx
                menu['kb_idx'] = idx
                break

    min_step = max(1.0, min(row_h, _SEP_HEIGHT))
    pool_size = max(16, int(list_h // min_step) + 4)
    for idx, (item_val, item_lbl, item_ico) in enumerate(items):
        y_off, i_h = offsets[idx]
        cy = list_y + y_off - scroll_y
        if cy + i_h < list_y or cy > list_y + list_h:
            continue
        slot = idx % pool_size
        if _is_separator_item(item_val, item_lbl):
            line_rect = (
                list_x + 4.0, cy + _SEP_HEIGHT * 0.5,
                max(1.0, list_w - 8.0), 1.0,
            )
            ui.draw_rect(
                (mid, 'ov_sep', slot), line_rect, theme['separator'],
                bg_ord, parent=clip_parent,
            )
            continue

        item_rect = (list_x, cy, list_w, row_h)
        hovered = in_list and ui.point_in_rect(item_rect)
        highlighted = (idx == kb_idx) if kb_idx is not None else hovered
        selected = is_dropdown and item_val == current

        if highlighted or selected:
            col = theme['overlay_hot'] if highlighted else theme['widget_bg']
            ui.draw_rect(
                (mid, 'ov_item', slot), item_rect, col, bg_ord,
                radii=(item_r, item_r, item_r, item_r), parent=clip_parent,
            )

        if highlighted:
            lbl_col = theme['text_on_accent']
        elif selected:
            lbl_col = theme['text_active']
        else:
            lbl_col = theme['text']

        if item_ico is not None:
            ico_rect = (
                list_x + t_pad,
                item_rect[1] + (row_h - ico_sz) * 0.5,
                ico_sz,
                ico_sz,
            )
            icons.draw_icon(
                ui, (mid, 'ov_ico', slot), ico_rect, item_ico,
                fg_ord, parent=clip_parent, color=lbl_col,
            )

        ui.draw_text(
            (mid, 'ov_lbl', slot), item_lbl,
            list_x + t_pad + ico_pad, item_rect[1] + row_h * 0.5,
            lbl_col, fg_ord, parent=clip_parent,
        )

        if hovered and ui.mouse_pressed:
            if is_dropdown:
                if current != item_val:
                    if set_val is not None:
                        set_val(item_val)
                    else:
                        prop.set_prop(menu['data'], menu['key'], item_val)
                    ui.mark_modified(mid)
            else:
                ui.menu_result = (mid, item_val)
            ui.close_menu()
            return


def draw_tooltip_overlay(ui: UiContext) -> None:
    """Render a lightweight floating tooltip bubble near the pointer."""
    text = ui.tooltip_text
    if not text:
        return
    theme = ui.theme
    pad_x = 8.0
    pad_y = 5.0
    font_size = theme['font_size']
    est_w = max(40.0, ui.text_width(text) + 2.0 * pad_x)
    est_h = font_size + 2.0 * pad_y + 6.0

    tx = ui.mouse_x + 12.0
    ty = ui.mouse_y + 18.0
    if tx + est_w > ui.win_width - 4.0:
        tx = max(4.0, ui.win_width - est_w - 4.0)
    if ty + est_h > ui.win_height - 4.0:
        ty = max(4.0, ui.mouse_y - est_h - 8.0)

    tip_rect = (tx, ty, est_w, est_h)
    r = theme['corner_radius']
    ui.draw_box(
        ('tooltip', 'bg'), tip_rect, theme['tooltip_bg'],
        theme['tooltip_border'], graphics.LAYER_TOOLTIP_BG,
        radii=(r, r, r, r), parent=None,
    )
    ui.draw_text(
        ('tooltip', 'lbl'), text, tx + pad_x, ty + est_h * 0.5,
        theme['text'], graphics.LAYER_TOOLTIP_CONTENT,
        size=font_size, parent=None,
    )


def draw_dnd_overlay(ui: UiContext) -> None:
    """Render drop target highlight and floating drag pill during DnD"""
    dnd = ui.dnd
    if dnd is None:
        return
    theme = ui.theme
    r = theme['corner_radius']
    hover_rect = ui._dnd_hover_rect
    if hover_rect is not None:
        fc = theme['focus_border']
        tint = (fc[0], fc[1], fc[2], 0.14)
        ui.draw_box(
            ('dnd', 'target'), hover_rect, tint, fc,
            graphics.LAYER_TOOLTIP_BG - 2, border=2.0,
            radii=(r, r, r, r), parent=None,
        )
    text = dnd.get('label') or ''
    if not text:
        return
    pad_x = 8.0
    pad_y = 4.0
    font_size = theme['font_size']
    est_w = max(36.0, ui.text_width(text) + 2.0 * pad_x)
    est_h = font_size + 2.0 * pad_y + 6.0
    tx = ui.mouse_x + 14.0
    ty = ui.mouse_y + 16.0
    if tx + est_w > ui.win_width - 4.0:
        tx = max(4.0, ui.win_width - est_w - 4.0)
    if ty + est_h > ui.win_height - 4.0:
        ty = max(4.0, ui.mouse_y - est_h - 8.0)
    border_col = (
        theme['focus_border'] if hover_rect is not None
        else theme['overlay_border']
    )
    ui.draw_box(
        ('dnd', 'bg'), (tx, ty, est_w, est_h), theme['overlay_bg'],
        border_col, graphics.LAYER_TOOLTIP_BG,
        radii=(r, r, r, r), parent=None,
    )
    ui.draw_text(
        ('dnd', 'lbl'), text, tx + pad_x, ty + est_h * 0.5,
        theme['text'], graphics.LAYER_TOOLTIP_CONTENT,
        size=font_size, parent=None,
    )
