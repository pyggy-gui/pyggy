"""Scrollbars and collection views: list_view, tree_view, table, grid_view."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pyggy import common as graphics, icons, overlays, prop

if TYPE_CHECKING:
    from pyggy.ui import UiContext

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]
Color = graphics.Color


def handle_scrollbar_v(
    ui: UiContext,
    scroll_id: Any,
    view_rect: Rect,
    content_h: float,
    scroll_state: list[float],
) -> None:
    """Handle vertical wheel/thumb scrolling and draw scrollbar if needed."""
    vx, vy, vw, vh = view_rect
    max_scroll = max(0.0, content_h - vh)
    scroll_state[1] = max(0.0, min(max_scroll, scroll_state[1]))

    if (
        not ui.disabled
        and max_scroll > 0.5
        and ui.scroll_dy != 0.0
        and ui.open_menu is None
        and (ui.open_popup is None or ui.in_overlay)
        and (
            ui.current_clip_rect is None
            or ui.point_in_rect(ui.current_clip_rect)
        )
        and ui.point_in_rect(view_rect)
    ):
        step = max(36.0, ui.theme['row_height'] * 3.0)
        new_y = max(
            0.0, min(max_scroll, scroll_state[1] - ui.scroll_dy * step),
        )
        if new_y != scroll_state[1]:
            scroll_state[1] = new_y
            ui.request_redraw()
        ui.scroll_dy = 0.0

    if max_scroll <= 0.5:
        return

    theme = ui.theme
    sb_w = theme['scrollbar_width']
    pad = 2.0
    tx = vx + vw - sb_w - pad
    ty = vy + pad
    th = max(8.0, vh - 2.0 * pad)
    track_rect = (tx, ty, sb_w, th)

    thumb_h = max(20.0, th * (vh / max(1.0, content_h)))
    thumb_travel = max(1.0, th - thumb_h)
    ratio = scroll_state[1] / max_scroll
    thumb_y = ty + ratio * thumb_travel
    thumb_rect = (tx, thumb_y, sb_w, thumb_h)

    drag_key = (scroll_id, 'sb_v')
    hovered_thumb = ui.hit_test(thumb_rect)
    hovered_track = ui.hit_test(track_rect)

    if hovered_thumb and ui.mouse_pressed:
        ui.scroll_drag = {
            'id': drag_key,
            'start_mouse': ui.mouse_y,
            'start_scroll': scroll_state[1],
            'max_scroll': max_scroll,
            'travel': thumb_travel,
        }
    elif hovered_track and ui.mouse_pressed:
        click_ratio = max(
            0.0, min(1.0, (ui.mouse_y - ty - thumb_h * 0.5) / thumb_travel),
        )
        scroll_state[1] = click_ratio * max_scroll
        ui.scroll_drag = {
            'id': drag_key,
            'start_mouse': ui.mouse_y,
            'start_scroll': scroll_state[1],
            'max_scroll': max_scroll,
            'travel': thumb_travel,
        }
        ratio = scroll_state[1] / max_scroll
        thumb_y = ty + ratio * thumb_travel
        thumb_rect = (tx, thumb_y, sb_w, thumb_h)
        ui.request_redraw()

    dragging = (
        ui.scroll_drag is not None and ui.scroll_drag['id'] == drag_key
    )
    if dragging and (ui.disabled or not ui.mouse_down):
        ui.scroll_drag = None
        dragging = False
    elif dragging:
        dy = ui.mouse_y - ui.scroll_drag['start_mouse']
        delta = (dy / ui.scroll_drag['travel']) * ui.scroll_drag['max_scroll']
        new_y = max(
            0.0, min(max_scroll, ui.scroll_drag['start_scroll'] + delta),
        )
        if new_y != scroll_state[1]:
            scroll_state[1] = new_y
            ui.request_redraw()
        ratio = scroll_state[1] / max_scroll
        thumb_y = ty + ratio * thumb_travel
        thumb_rect = (tx, thumb_y, sb_w, thumb_h)

    r = sb_w * 0.5
    ui.draw_rect(
        (scroll_id, 'sb_track'), track_rect, theme['scrollbar_track'],
        ui.layer(graphics.LAYER_CONTENT + 2), radii=(r, r, r, r),
    )
    thumb_col = (
        theme['scrollbar_thumb_hot']
        if (hovered_thumb or dragging)
        else theme['scrollbar_thumb']
    )
    ui.draw_rect(
        (scroll_id, 'sb_thumb'), thumb_rect, thumb_col,
        ui.layer(graphics.LAYER_CONTENT + 3), radii=(r, r, r, r),
    )


def _rows_ensure_visible(
    idx: int,
    row_h: float,
    content_h: float,
    view_h: float,
    scroll_state: list[float],
) -> None:
    """Scroll vertically so fixed-height row idx lies inside the viewport."""
    top = idx * row_h
    bot = top + row_h
    if top < scroll_state[1]:
        scroll_state[1] = max(0.0, top)
    elif bot > scroll_state[1] + view_h:
        max_scroll = max(0.0, content_h - view_h)
        scroll_state[1] = min(max_scroll, bot - view_h)


def _row_bg_fg(
    theme: dict[str, Any],
    selected: bool,
    hovered: bool,
    idx: int,
) -> tuple[Color | None, Color]:
    """Resolve row background and text colors for list/tree/table views."""
    if selected:
        return theme['accent'], theme['text_on_accent']
    if hovered:
        return theme['widget_hot'], theme['text']
    if idx % 2 == 1:
        return theme['list_row_alt'], theme['text']
    return None, theme['text']


def _row_sel_radii(
    item_r: float,
    selected: bool,
    prev_sel: bool,
    next_sel: bool,
) -> Radii:
    """Compute row highlight corner radii joining adjacent selected rows"""
    if not selected:
        return (0.0, 0.0, 0.0, 0.0)
    top_r = 0.0 if prev_sel else item_r
    bot_r = 0.0 if next_sel else item_r
    return (top_r, top_r, bot_r, bot_r)


def _consume_nav_key(
    ui: UiContext,
    key: int,
    allow_shift: bool,
) -> tuple[bool, bool]:
    """Consume a navigation key unmodified or with Shift"""
    if ui.consume_key(key, 0):
        return (True, False)
    if allow_shift and ui.consume_key(key, graphics.MOD_SHIFT):
        return (True, True)
    return (False, False)


def _selection_mode(
    data: Any,
    key: str,
    selection_key: str | None,
) -> tuple[bool, bool, bool]:
    """Return (is_multi, use_set, dual_mode) from bound data values"""
    if selection_key is not None:
        raw_sel = prop.get_prop(data, selection_key)
        return (True, isinstance(raw_sel, set), True)
    raw = prop.get_prop(data, key)
    if isinstance(raw, (list, set)):
        return (True, isinstance(raw, set), False)
    return (False, False, False)


def _read_selection(
    ui: UiContext,
    widget_id: Any,
    data: Any,
    key: str,
    selection_key: str | None = None,
    cast_int: bool = False,
) -> dict[str, Any]:
    """Read single or multi-selection state, active cursor, and anchor"""
    is_multi, use_set, dual = _selection_mode(data, key, selection_key)
    if not is_multi:
        raw = prop.get_prop(data, key)
        cur = (None if raw is None else int(raw)) if cast_int else raw
        s_list = [cur] if cur is not None else []
        return {
            'multi': False,
            'use_set': False,
            'dual': False,
            'list': s_list,
            'set': set(s_list),
            'cursor': cur,
            'anchor': cur,
        }
    s_key = selection_key if dual else key
    raw_sel = prop.get_prop(data, s_key)
    seen: set[Any] = set()
    s_list: list[Any] = []
    if isinstance(raw_sel, (list, tuple, set)):
        for val in raw_sel:
            item = int(val) if cast_int else val
            if item not in seen:
                seen.add(item)
                s_list.append(item)
    st = ui.selection_states.get(widget_id, {})
    if dual:
        raw_act = prop.get_prop(data, key)
        act = (
            (None if raw_act is None else int(raw_act))
            if cast_int
            else raw_act
        )
        cursor = act if act is not None else st.get('cursor')
    else:
        cursor = st.get('cursor')
        if cursor not in seen:
            cursor = s_list[-1] if s_list else None
    anchor = st.get('anchor')
    if anchor is None:
        anchor = cursor
    return {
        'multi': True,
        'use_set': use_set,
        'dual': dual,
        'list': s_list,
        'set': seen,
        'cursor': cursor,
        'anchor': anchor,
    }


def _write_selection(
    ui: UiContext,
    widget_id: Any,
    data: Any,
    key: str,
    selection_key: str | None,
    info: dict[str, Any],
    new_list: list[Any],
    new_cursor: Any,
    new_anchor: Any,
) -> bool:
    """Persist selection back to app_data and update transient anchor/cursor"""
    dedup: list[Any] = []
    seen: set[Any] = set()
    for val in new_list:
        if val not in seen:
            seen.add(val)
            dedup.append(val)
    ui.selection_states[widget_id] = {
        'anchor': new_anchor,
        'cursor': new_cursor,
    }
    changed = False
    if info['multi']:
        s_key = selection_key if info['dual'] else key
        old_sel = prop.get_prop(data, s_key)
        new_val: Any = set(dedup) if info['use_set'] else dedup
        if new_val != old_sel or type(new_val) is not type(old_sel):
            prop.set_prop(data, s_key, new_val)
            changed = True
        if info['dual']:
            old_act = prop.get_prop(data, key)
            if new_cursor != old_act:
                prop.set_prop(data, key, new_cursor)
                changed = True
    else:
        old_act = prop.get_prop(data, key)
        if new_cursor != old_act:
            prop.set_prop(data, key, new_cursor)
            changed = True
    if changed:
        ui.mark_modified(widget_id)
    return changed


def _apply_click_selection(
    ui: UiContext,
    widget_id: Any,
    order: Any,
    hit_id: Any,
    data: Any,
    key: str,
    selection_key: str | None = None,
    cast_int: bool = False,
) -> tuple[bool, Any]:
    """Apply plain, Ctrl, Shift, or Ctrl+Shift click selection"""
    info = _read_selection(ui, widget_id, data, key, selection_key, cast_int)
    if not info['multi']:
        if ui.ctrl_down and hit_id == info['cursor']:
            changed = _write_selection(
                ui, widget_id, data, key, selection_key, info, [], None, None,
            )
            return changed, None
        changed = _write_selection(
            ui, widget_id, data, key, selection_key, info,
            [hit_id], hit_id, hit_id,
        )
        return changed, hit_id

    if ui.shift_down and hit_id in order:
        b_idx = order.index(hit_id)
        if info['anchor'] in order:
            a_idx = order.index(info['anchor'])
        elif info['cursor'] in order:
            a_idx = order.index(info['cursor'])
        else:
            a_idx = b_idx
        lo, hi = (a_idx, b_idx) if a_idx <= b_idx else (b_idx, a_idx)
        span = list(order[lo:hi + 1])
        new_list = [*info['list'], *span] if ui.ctrl_down else span
        changed = _write_selection(
            ui, widget_id, data, key, selection_key, info,
            new_list, hit_id, order[a_idx],
        )
        return changed, hit_id

    if ui.ctrl_down:
        if hit_id in info['set']:
            new_list = [v for v in info['list'] if v != hit_id]
            nxt_cur = new_list[-1] if new_list else None
            changed = _write_selection(
                ui, widget_id, data, key, selection_key, info,
                new_list, nxt_cur, nxt_cur,
            )
            return changed, nxt_cur
        new_list = [*info['list'], hit_id]
        changed = _write_selection(
            ui, widget_id, data, key, selection_key, info,
            new_list, hit_id, hit_id,
        )
        return changed, hit_id

    changed = _write_selection(
        ui, widget_id, data, key, selection_key, info,
        [hit_id], hit_id, hit_id,
    )
    return changed, hit_id


def _apply_key_selection(
    ui: UiContext,
    widget_id: Any,
    order: Any,
    nxt_id: Any,
    extend: bool,
    data: Any,
    key: str,
    selection_key: str | None = None,
    cast_int: bool = False,
) -> bool:
    """Apply plain or Shift-extended keyboard navigation selection"""
    info = _read_selection(ui, widget_id, data, key, selection_key, cast_int)
    if not info['multi'] or not extend or nxt_id not in order:
        return _write_selection(
            ui, widget_id, data, key, selection_key, info,
            [nxt_id], nxt_id, nxt_id,
        )
    b_idx = order.index(nxt_id)
    if info['anchor'] in order:
        a_idx = order.index(info['anchor'])
    elif info['cursor'] in order:
        a_idx = order.index(info['cursor'])
    else:
        a_idx = b_idx
    lo, hi = (a_idx, b_idx) if a_idx <= b_idx else (b_idx, a_idx)
    span = list(order[lo:hi + 1])
    return _write_selection(
        ui, widget_id, data, key, selection_key, info,
        span, nxt_id, order[a_idx],
    )


def _apply_select_all(
    ui: UiContext,
    widget_id: Any,
    order: Any,
    data: Any,
    key: str,
    selection_key: str | None = None,
    cast_int: bool = False,
) -> bool:
    """Select all items in visual order (Ctrl+A in multi-select mode)"""
    info = _read_selection(ui, widget_id, data, key, selection_key, cast_int)
    if not info['multi'] or not order:
        return False
    all_ids = list(order)
    cur = info['cursor'] if info['cursor'] in order else all_ids[-1]
    anc = info['anchor'] if info['anchor'] in order else all_ids[0]
    return _write_selection(
        ui, widget_id, data, key, selection_key, info, all_ids, cur, anc,
    )


def _clear_selection(
    ui: UiContext,
    widget_id: Any,
    data: Any,
    key: str,
    selection_key: str | None = None,
    cast_int: bool = False,
) -> bool:
    """Clear current selection and reset transient anchor/cursor"""
    info = _read_selection(ui, widget_id, data, key, selection_key, cast_int)
    if not info['list'] and info['cursor'] is None:
        return False
    return _write_selection(
        ui, widget_id, data, key, selection_key, info, [], None, None,
    )


# ---------------------------------------------------------------------------
# list_view
# ---------------------------------------------------------------------------


def interact_list_view(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    on_activate: Callable[[int, Any], None] | None = None,
    selection_key: str | None = None,
) -> bool:
    """Handle clicks, double-click activation, and key nav in list_view."""
    if rect is None:
        return False
    count = len(items)
    theme = ui.theme
    row_h = theme['row_height']
    x, y, w, h = rect
    pad = 2.0
    sb_w = theme['scrollbar_width'] + 4.0
    content_h = count * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    item_w = max(1.0, w - 2.0 * pad - (sb_w if has_sb else 0.0))
    view_rect = (x + pad, y + pad, item_w, view_h)
    scroll_state = ui.get_scroll(widget_id)
    scroll_y = max(0.0, min(max(0.0, content_h - view_h), scroll_state[1]))
    order = range(count)
    sel_info = _read_selection(
        ui, widget_id, data, active_index_key, selection_key, cast_int=True,
    )
    cur_idx: int | None = sel_info['cursor']
    is_multi = sel_info['multi']
    changed = False

    if ui.hit_test(view_rect, widget_id) and ui.mouse_pressed:
        cand = int((ui.mouse_y - (y + pad) + scroll_y) // max(1.0, row_h))
        hit_idx: int | None = cand if 0 <= cand < count else None

        if hit_idx is not None:
            ui.focus_widget(widget_id)
            did, cur_idx = _apply_click_selection(
                ui, widget_id, order, hit_idx, data,
                active_index_key, selection_key, cast_int=True,
            )
            changed = changed or did
            if (
                ui.double_clicked
                and not ui.ctrl_down
                and not ui.shift_down
                and on_activate is not None
            ):
                on_activate(hit_idx, items[hit_idx])
        else:
            if ui.focused_id == widget_id:
                ui.focused_id = None
            if _clear_selection(
                ui, widget_id, data, active_index_key, selection_key,
                cast_int=True,
            ):
                cur_idx = None
                changed = True

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and count > 0
    ):
        if is_multi and ui.consume_key(graphics.KEY_A, graphics.MOD_ACCEL):
            if _apply_select_all(
                ui, widget_id, order, data, active_index_key, selection_key,
                cast_int=True,
            ):
                changed = True
            return changed

        page = max(1, int(view_h // max(1.0, row_h)))
        has_cur = cur_idx is not None and 0 <= cur_idx < count
        base = cur_idx if has_cur else 0
        nxt: int | None = None
        extend = False
        for key_code, target_idx in (
            (graphics.KEY_UP, max(0, base - 1) if has_cur else 0),
            (
                graphics.KEY_DOWN,
                min(count - 1, base + 1) if has_cur else 0,
            ),
            (graphics.KEY_HOME, 0),
            (graphics.KEY_END, count - 1),
            (
                graphics.KEY_PAGEUP,
                max(0, base - page) if has_cur else 0,
            ),
            (
                graphics.KEY_PAGEDOWN,
                min(count - 1, base + page) if has_cur else 0,
            ),
        ):
            hit, shifted = _consume_nav_key(ui, key_code, is_multi)
            if hit:
                nxt = target_idx
                extend = shifted
                break
        if nxt is None and (
            ui.consume_key(graphics.KEY_RETURN)
            or ui.consume_key(graphics.KEY_ENTER)
        ):
            if cur_idx is not None and 0 <= cur_idx < count:
                if on_activate is not None:
                    on_activate(cur_idx, items[cur_idx])

        if nxt is not None:
            _rows_ensure_visible(nxt, row_h, content_h, view_h, scroll_state)
            if _apply_key_selection(
                ui, widget_id, order, nxt, extend, data,
                active_index_key, selection_key, cast_int=True,
            ):
                changed = True

    return changed


def render_list_view(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    label_fn: Callable[[Any], str] | None = None,
    icon_key: str | None = 'icon',
    icon_fn: Callable[[Any], Any] | None = None,
    selection_key: str | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a Blender UIList-style scrollable selectable list."""
    if ui.disabled and ui.focused_id == widget_id:
        ui.clear_focus(commit=False)
    if not ui.disabled:
        ui.register_focusable(widget_id, lambda: ui.focus_widget(widget_id))
    theme = ui.theme
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    pad = 2.0
    row_h = theme['row_height']
    focused = not ui.disabled and ui.focused_id == widget_id

    ui.draw_box(
        (widget_id, 'lv_bg'), rect, theme['frame_bg'],
        theme['focus_border'] if focused else theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=rad,
    )

    content_h = len(items) * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    sb_reserve = (theme['scrollbar_width'] + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    inner_rect = (x + pad, y + pad, max(1.0, w - 2.0 * pad), view_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    clip_rect = (x + pad, y + pad, item_w, view_h)
    clip_group = ui.scissor(
        (widget_id, 'lv_clip'), clip_rect, ui.layer(graphics.LAYER_WIDGET_FG),
    )

    sel_set = _read_selection(
        ui, widget_id, data, active_index_key, selection_key, cast_int=True,
    )['set']
    in_view = ui.hit_test(clip_rect, widget_id)
    item_r = max(0.0, r - 1.5)
    t_pad = theme['text_padding']

    count = len(items)
    step_h = max(1.0, row_h)
    first = max(0, int(scroll_y // step_h))
    last = min(count, int((scroll_y + view_h) // step_h) + 2)
    pool_size = max(16, int(view_h // step_h) + 4)

    for idx in range(first, last):
        item = items[idx]
        iy = y + pad + idx * row_h - scroll_y
        if iy + row_h < y + pad or iy > y + h - pad:
            continue
        slot = idx % pool_size
        item_rect = (x + pad, iy, item_w, row_h)
        selected = idx in sel_set
        hovered = in_view and ui.point_in_rect(item_rect)
        bg, fg = _row_bg_fg(theme, selected, hovered, idx)

        if bg is not None:
            row_rad = _row_sel_radii(
                item_r, selected, (idx - 1) in sel_set, (idx + 1) in sel_set,
            )
            ui.draw_rect(
                (widget_id, 'lv_row', slot), item_rect, bg, 0,
                radii=row_rad, parent=clip_group,
            )

        if label_fn is not None:
            caption = label_fn(item)
        elif isinstance(item, dict):
            raw_lbl = item.get('label', item.get('name'))
            caption = str(item) if raw_lbl is None else str(raw_lbl)
        else:
            caption = str(item)

        if icon_fn is not None:
            ico_src = icon_fn(item)
        elif icon_key:
            ico_src = (
                item.get(icon_key)
                if isinstance(item, dict)
                else getattr(item, icon_key, None)
            )
        else:
            ico_src = None

        lbl_x = x + pad + t_pad
        if ico_src is not None:
            ico_sz = max(10.0, row_h - 8.0)
            ico_rect = (lbl_x, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz)
            if icons.draw_icon(
                ui, (widget_id, 'lv_ico', slot), ico_rect, ico_src,
                1, parent=clip_group, color=fg,
            ):
                lbl_x += ico_sz + 6.0

        ui.draw_text(
            (widget_id, 'lv_lbl', slot), caption, lbl_x, iy + row_h * 0.5,
            fg, 1, parent=clip_group,
        )


# ---------------------------------------------------------------------------
# tree_view
# ---------------------------------------------------------------------------


def _node_get_opt(node: Any, key: str) -> tuple[bool, Any]:
    """Return (present, value) for key on a dict or object node."""
    if isinstance(node, dict):
        if key in node:
            return True, node[key]
        return False, None
    if hasattr(node, key):
        return True, getattr(node, key)
    return False, None


def _node_checked(node: Any, checked_key: str | None) -> bool | None:
    """Return bool checked state if node exposes a bool checked_key."""
    if not checked_key:
        return None
    found, val = _node_get_opt(node, checked_key)
    if found and isinstance(val, bool):
        return val
    return None


def _flatten_tree(
    ui: UiContext,
    tree_id: Any,
    nodes: list[Any] | tuple[Any, ...],
    name_key: str,
    label_key: str,
    children_key: str,
    default_open: bool,
    depth: int = 0,
    out: list[tuple[Any, str, int, bool, bool, Any, Any, Any]] | None = None,
    icon_key: str | None = 'icon',
    parent_id: Any = None,
    path_prefix: tuple[int, ...] = (),
) -> list[tuple[Any, str, int, bool, bool, Any, Any, Any]]:
    """Flatten visible tree rows to (id, lbl, d, kids, op, ico, node, pid)."""
    rows = [] if out is None else out
    for idx, node in enumerate(nodes):
        idx_path = (*path_prefix, idx)
        has_name, raw_name = _node_get_opt(node, name_key)
        has_lbl, raw_lbl = _node_get_opt(node, label_key)
        nid = raw_name if has_name else idx_path
        lbl = str(raw_lbl if has_lbl else (raw_name if has_name else node))
        kids = (
            node.get(children_key, ())
            if isinstance(node, dict)
            else getattr(node, children_key, ())
        )
        ico = (
            (
                node.get(icon_key)
                if isinstance(node, dict)
                else getattr(node, icon_key, None)
            )
            if icon_key
            else None
        )
        has_kids = bool(kids)
        is_open = (
            ui.get_tree_open(tree_id, nid, default_open)
            if has_kids
            else False
        )
        rows.append((nid, lbl, depth, has_kids, is_open, ico, node, parent_id))
        if has_kids and is_open:
            _flatten_tree(
                ui, tree_id, kids, name_key, label_key, children_key,
                default_open, depth + 1, rows, icon_key=icon_key,
                parent_id=nid, path_prefix=idx_path,
            )
    return rows


def _interact_col_resize(
    ui: UiContext,
    widget_id: Any,
    hdr_rect: Rect,
    spans: list[tuple[float, float]],
    col_weights: list[float],
    item_w: float,
) -> bool:
    """Handle active drag and hover/press on resizable column dividers"""
    split_id = (widget_id, 't_cols')
    drag = ui.split_drag
    if drag is not None and drag['id'] == split_id:
        if ui.mouse_down:
            idx = drag['index']
            delta = (
                (ui.mouse_x - drag['start_mouse']) / max(1.0, drag['span'])
            )
            w_a = drag['start_weights'][idx]
            w_b = drag['start_weights'][idx + 1]
            pair_sum = w_a + w_b
            min_f = min(pair_sum * 0.45, 24.0 / max(1.0, drag['span']))
            new_a = max(min_f, min(pair_sum - min_f, w_a + delta))
            col_weights[idx] = new_a
            col_weights[idx + 1] = pair_sum - new_a
            ui.set_cursor('size_ew')
            return True
        ui.split_drag = None

    if len(spans) > 1 and ui.hit_test(hdr_rect, widget_id):
        for idx in range(len(spans) - 1):
            bx = spans[idx][0] + spans[idx][1]
            if abs(ui.mouse_x - bx) <= 6.0:
                ui.set_cursor('size_ew')
                if ui.mouse_pressed:
                    ui.split_drag = {
                        'id': split_id,
                        'index': idx,
                        'start_mouse': ui.mouse_x,
                        'start_weights': list(col_weights),
                        'span': max(1.0, item_w),
                    }
                return True
    return False


def _tree_geometry(
    ui: UiContext,
    rect: Rect,
    row_count: int,
    has_header: bool,
) -> tuple[float, float, float, float, float, float, float]:
    """Return shared (pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h)"""
    theme = ui.theme
    _, y, w, h = rect
    pad = 2.0
    hdr_h = theme['panel_header_height'] if has_header else 0.0
    row_h = theme['row_height']
    y_hdr = y + pad
    y_body = y_hdr + hdr_h
    body_h = max(1.0, h - 2.0 * pad - hdr_h)
    content_h = row_count * row_h
    has_sb = content_h > body_h + 0.5
    sb_reserve = (theme['scrollbar_width'] + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    return pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h


def interact_tree_view(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    nodes: list[Any] | tuple[Any, ...],
    data: Any,
    active_key: str,
    name_key: str = 'name',
    label_key: str = 'label',
    children_key: str = 'children',
    checked_key: str | None = 'checked',
    default_open: bool = True,
    on_activate: Callable[[Any, Any], None] | None = None,
    selection_key: str | None = None,
    columns: list[Any] | tuple[Any, ...] | None = None,
    weights: list[float] | tuple[float, ...] | None = None,
    resizable: bool = True,
    header: bool = True,
) -> bool:
    """Handle clicks, expand/collapse, column resize, and keys in tree_view"""
    if rect is None:
        return False
    rows = _flatten_tree(
        ui, widget_id, nodes, name_key, label_key, children_key, default_open,
        icon_key=None,
    )
    count = len(rows)
    row_ids = [r[0] for r in rows]
    cols = _normalize_table_columns(columns) if columns else []
    has_header = bool(cols) and header
    theme = ui.theme
    row_h = theme['row_height']
    x, _, w, _ = rect
    pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h = _tree_geometry(
        ui, rect, count, has_header,
    )
    spans: list[tuple[float, float]] = []
    col_resizing = False
    if cols:
        col_weights = _table_col_weights(ui, widget_id, len(cols), weights)
        spans = _table_col_spans(x + pad, item_w, col_weights)
        if has_header and resizable and len(cols) > 1:
            hdr_rect = (x + pad, y_hdr, max(1.0, w - 2.0 * pad), hdr_h)
            col_resizing = _interact_col_resize(
                ui, widget_id, hdr_rect, spans, col_weights, item_w,
            )

    view_rect = (x + pad, y_body, item_w, body_h)
    scroll_state = ui.get_scroll(widget_id)
    scroll_y = max(0.0, min(max(0.0, content_h - body_h), scroll_state[1]))
    sel_info = _read_selection(
        ui, widget_id, data, active_key, selection_key,
    )
    current_id = sel_info['cursor']
    is_multi = sel_info['multi']
    changed = False

    if (
        not col_resizing
        and ui.hit_test(view_rect, widget_id)
        and ui.mouse_pressed
    ):
        cand = int((ui.mouse_y - y_body + scroll_y) // max(1.0, row_h))
        hit_i: int | None = cand if 0 <= cand < count else None

        if hit_i is not None:
            ui.focus_widget(widget_id)
            nid, _lbl, depth, has_kids, _op, _ico, node, _pid = rows[hit_i]
            iy = y_body + hit_i * row_h - scroll_y
            chev_rect = (x + pad + depth * 16.0, iy, 20.0, row_h)
            cb_sz = min(14.0, row_h - 6.0)
            cb_hit = (
                x + pad + depth * 16.0 + 18.0, iy, cb_sz + 6.0, row_h,
            )
            in_col0 = not spans or ui.mouse_x <= spans[0][0] + spans[0][1]
            chk_val = _node_checked(node, checked_key)
            if in_col0 and has_kids and ui.point_in_rect(chev_rect):
                ui.toggle_tree_open(widget_id, nid, default_open)
            elif in_col0 and chk_val is not None and ui.point_in_rect(cb_hit):
                prop.set_prop(node, str(checked_key), not chk_val)
                if not is_multi and nid != current_id:
                    prop.set_prop(data, active_key, nid)
                    current_id = nid
                ui.mark_modified(widget_id)
                changed = True
            else:
                did, current_id = _apply_click_selection(
                    ui, widget_id, row_ids, nid, data,
                    active_key, selection_key,
                )
                changed = changed or did
                if (
                    ui.double_clicked
                    and not ui.ctrl_down
                    and not ui.shift_down
                ):
                    if on_activate is not None:
                        on_activate(nid, node)
                    elif has_kids:
                        ui.toggle_tree_open(widget_id, nid, default_open)
        else:
            if ui.focused_id == widget_id:
                ui.focused_id = None
            if _clear_selection(
                ui, widget_id, data, active_key, selection_key,
            ):
                current_id = None
                changed = True

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and count > 0
    ):
        if is_multi and ui.consume_key(graphics.KEY_A, graphics.MOD_ACCEL):
            if _apply_select_all(
                ui, widget_id, row_ids, data, active_key, selection_key,
            ):
                changed = True
            return changed

        cur_i: int | None = next(
            (i for i, row in enumerate(rows) if row[0] == current_id), None,
        )
        page = max(1, int(body_h // max(1.0, row_h)))
        base = 0 if cur_i is None else cur_i
        nxt_i: int | None = None
        extend = False

        for key_code, target_i in (
            (graphics.KEY_UP, max(0, base - 1) if cur_i is not None else 0),
            (
                graphics.KEY_DOWN,
                min(count - 1, base + 1) if cur_i is not None else 0,
            ),
            (graphics.KEY_HOME, 0),
            (graphics.KEY_END, count - 1),
            (
                graphics.KEY_PAGEUP,
                max(0, base - page) if cur_i is not None else 0,
            ),
            (
                graphics.KEY_PAGEDOWN,
                min(count - 1, base + page) if cur_i is not None else 0,
            ),
        ):
            hit, shifted = _consume_nav_key(ui, key_code, is_multi)
            if hit:
                nxt_i = target_i
                extend = shifted
                break

        if nxt_i is None:
            if ui.consume_key(graphics.KEY_RIGHT):
                if cur_i is not None:
                    nid, _l, _d, has_kids, is_open, _ic, _nd, _p = rows[cur_i]
                    if has_kids and not is_open:
                        ui.toggle_tree_open(widget_id, nid, default_open)
                    elif has_kids and is_open and cur_i + 1 < count:
                        nxt_i = cur_i + 1
                else:
                    nxt_i = 0
            elif ui.consume_key(graphics.KEY_LEFT):
                if cur_i is not None:
                    nid, _l, _d, has_kids, is_open, _ic, _nd, pid = rows[cur_i]
                    if has_kids and is_open:
                        ui.toggle_tree_open(widget_id, nid, default_open)
                    elif pid is not None:
                        nxt_i = next(
                            (i for i, r in enumerate(rows) if r[0] == pid),
                            None,
                        )
                else:
                    nxt_i = 0
            elif (
                checked_key
                and cur_i is not None
                and ui.consume_key(graphics.KEY_SPACE)
            ):
                _nid, _l, _d, _hk, _op, _ic, node, _p = rows[cur_i]
                chk_val = _node_checked(node, checked_key)
                if chk_val is not None:
                    prop.set_prop(node, checked_key, not chk_val)
                    ui.mark_modified(widget_id)
                    changed = True
            elif (
                ui.consume_key(graphics.KEY_RETURN)
                or ui.consume_key(graphics.KEY_ENTER)
            ):
                if cur_i is not None:
                    nid, _l, _d, has_kids, _op, _ic, node, _p = rows[cur_i]
                    if on_activate is not None:
                        on_activate(nid, node)
                    elif has_kids:
                        ui.toggle_tree_open(widget_id, nid, default_open)

        if nxt_i is not None:
            _rows_ensure_visible(
                nxt_i, row_h, content_h, body_h, scroll_state,
            )
            if _apply_key_selection(
                ui, widget_id, row_ids, rows[nxt_i][0], extend, data,
                active_key, selection_key,
            ):
                changed = True

    return changed


def render_tree_view(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    nodes: list[Any] | tuple[Any, ...],
    data: Any,
    active_key: str,
    name_key: str = 'name',
    label_key: str = 'label',
    children_key: str = 'children',
    icon_key: str | None = 'icon',
    checked_key: str | None = 'checked',
    default_open: bool = True,
    selection_key: str | None = None,
    columns: list[Any] | tuple[Any, ...] | None = None,
    weights: list[float] | tuple[float, ...] | None = None,
    resizable: bool = True,
    header: bool = True,
    radii: Radii | None = None,
) -> None:
    """Render a Blender Outliner-style collapsible hierarchical tree_view"""
    if ui.disabled and ui.focused_id == widget_id:
        ui.clear_focus(commit=False)
    if not ui.disabled:
        ui.register_focusable(widget_id, lambda: ui.focus_widget(widget_id))
    theme = ui.theme
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    x, _, w, _ = rect
    row_h = theme['row_height']
    focused = not ui.disabled and ui.focused_id == widget_id

    ui.draw_box(
        (widget_id, 'tv_bg'), rect, theme['frame_bg'],
        theme['focus_border'] if focused else theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=rad,
    )

    rows = _flatten_tree(
        ui, widget_id, nodes, name_key, label_key, children_key, default_open,
        icon_key=icon_key,
    )
    cols = _normalize_table_columns(columns) if columns else []
    has_header = bool(cols) and header
    pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h = _tree_geometry(
        ui, rect, len(rows), has_header,
    )
    item_r = max(0.0, r - 1.5)

    spans: list[tuple[float, float]] = []
    if cols:
        col_weights = _table_col_weights(ui, widget_id, len(cols), weights)
        spans = _table_col_spans(x + pad, item_w, col_weights)
        if has_header:
            hdr_w = max(1.0, w - 2.0 * pad)
            _render_table_header(
                ui, widget_id, cols, spans, (x + pad, y_hdr, hdr_w, hdr_h),
                y_body, item_r, None, False, resizable, False,
            )

    inner_rect = (x + pad, y_body, max(1.0, w - 2.0 * pad), body_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    clip_rect = (x + pad, y_body, item_w, body_h)
    clip_group = ui.scissor(
        (widget_id, 'tv_clip'), clip_rect, ui.layer(graphics.LAYER_WIDGET_FG),
    )
    if cols:
        c0x, c0w = spans[0]
        col0_clip = ui.scissor(
            (widget_id, 'tv_cclip', 0),
            (c0x + 1.0, y_body, max(1.0, c0w - 3.0), body_h),
            2, parent=clip_group,
        )
    else:
        col0_clip = clip_group

    sel_set = _read_selection(
        ui, widget_id, data, active_key, selection_key,
    )['set']
    in_view = ui.hit_test(clip_rect, widget_id)

    count = len(rows)
    step_h = max(1.0, row_h)
    first = max(0, int(scroll_y // step_h))
    last = min(count, int((scroll_y + body_h) // step_h) + 2)
    pool_size = max(16, int(body_h // step_h) + 4)

    visible_rows: list[tuple[int, float, Color, bool, Any]] = []
    for idx in range(first, last):
        row = rows[idx]
        nid, lbl, depth, has_kids, is_open, ico, node = row[:7]
        iy = y_body + idx * row_h - scroll_y
        if iy + row_h < y_body or iy > y_body + body_h:
            continue
        slot = idx % pool_size
        item_rect = (x + pad, iy, item_w, row_h)
        selected = nid in sel_set
        hovered = in_view and ui.point_in_rect(item_rect)
        bg, fg = _row_bg_fg(theme, selected, hovered, idx)
        chev_col = (
            theme['text_on_accent'] if selected
            else (theme['text'] if hovered else theme['text_muted'])
        )

        if bg is not None:
            prev_s = idx > 0 and rows[idx - 1][0] in sel_set
            next_s = idx + 1 < count and rows[idx + 1][0] in sel_set
            ui.draw_rect(
                (widget_id, 'tv_row', slot), item_rect, bg, 0,
                radii=_row_sel_radii(item_r, selected, prev_s, next_s),
                parent=clip_group,
            )

        indent = depth * 16.0
        cy = iy + row_h * 0.5
        if has_kids:
            ui.cache.chevron(
                (widget_id, 'tv_ch', slot),
                x + pad + indent + 10.0,
                ui.win_height - cy,
                6.0,
                'down' if is_open else 'right',
                chev_col,
                1,
                parent=col0_clip,
            )

        lbl_x = x + pad + indent + 20.0
        chk_val = _node_checked(node, checked_key)
        if chk_val is not None:
            cb_sz = min(14.0, row_h - 6.0)
            cb_rect = (lbl_x, iy + (row_h - cb_sz) * 0.5, cb_sz, cb_sz)
            cb_r = min(3.0, r)
            cb_bg = theme['accent'] if chk_val else theme['input_bg']
            ui.draw_box(
                (widget_id, 'tv_cb', slot), cb_rect, cb_bg, theme['border'],
                1, radii=(cb_r, cb_r, cb_r, cb_r), parent=col0_clip,
            )
            if chk_val:
                ui.cache.chevron(
                    (widget_id, 'tv_ck', slot),
                    cb_rect[0] + cb_sz * 0.5,
                    ui.win_height - (cb_rect[1] + cb_sz * 0.5),
                    cb_sz * 0.56,
                    'check',
                    theme['text_on_accent'],
                    2,
                    thickness=1.05,
                    parent=col0_clip,
                )
            lbl_x += cb_sz + 6.0

        if ico is not None:
            ico_sz = max(10.0, row_h - 8.0)
            ico_rect = (lbl_x, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz)
            if icons.draw_icon(
                ui, (widget_id, 'tv_ico', slot), ico_rect, ico,
                1, parent=col0_clip, color=fg,
            ):
                lbl_x += ico_sz + 5.0

        col0_lbl = lbl
        if cols and cols[0]['key'] != label_key:
            found0, val0 = _node_get_opt(node, str(cols[0]['key']))
            if found0 and val0 is not None:
                col0_lbl = str(val0)
        ui.draw_text(
            (widget_id, 'tv_lbl', slot), col0_lbl, lbl_x, cy,
            fg, 1, parent=col0_clip,
        )
        if len(cols) > 1:
            visible_rows.append((slot, iy, fg, selected, node))

    if len(cols) > 1:
        t_pad = theme['text_padding']
        for col_idx in range(1, len(cols)):
            col_spec = cols[col_idx]
            key = col_spec['key']
            align = col_spec['align']
            cx, cw = spans[col_idx]
            if has_header:
                ui.draw_rect(
                    (widget_id, 'tv_cdiv', col_idx),
                    (cx - 0.5, y_body, 1.0, body_h),
                    theme['border'], 1, parent=clip_group,
                )
            cclip = ui.scissor(
                (widget_id, 'tv_cclip', col_idx),
                (cx + 2.0, y_body, max(1.0, cw - 4.0), body_h),
                2, parent=clip_group,
            )
            if align == 'right':
                tx = cx + cw - t_pad
            elif align == 'center':
                tx = cx + cw * 0.5
            else:
                tx = cx + t_pad
            for slot, iy, fg, row_sel, node in visible_rows:
                val = _read_table_cell(node, key)
                cell_rect = (cx, iy, cw, row_h)
                if isinstance(val, bool):
                    _render_table_bool_cell(
                        ui, widget_id, key, align, val, col_idx, slot,
                        cell_rect, row_sel, False, False, cclip,
                    )
                else:
                    _render_table_text_cell(
                        ui, widget_id, col_spec, node, val, col_idx, slot,
                        cell_rect, tx, fg, row_sel, False, cclip,
                    )


# ---------------------------------------------------------------------------
# table
# ---------------------------------------------------------------------------


def _normalize_table_columns(
    columns: list[Any] | tuple[Any, ...],
) -> list[dict[str, Any]]:
    """Normalize table column specs into uniform dicts."""
    out: list[dict[str, Any]] = []
    for col in columns:
        if isinstance(col, dict):
            key = col['key']
            raw_lbl = col.get('label')
            label = (
                str(raw_lbl) if raw_lbl is not None else (
                    prop.default_label(key) if isinstance(key, str)
                    else str(key)
                )
            )
            widget = col.get('widget')
            items_spec = col.get('items')
            if widget is None and items_spec is not None:
                widget = 'enum'
            def_align = 'center' if widget == 'button' else 'left'
            align = str(col.get('align', def_align))
            spec = {
                'key': key,
                'label': label,
                'align': align if align in ('left', 'center', 'right')
                else 'left',
                'widget': widget,
                'items': items_spec,
                'min_val': col.get('min_val'),
                'max_val': col.get('max_val'),
                'precision': int(col.get('precision', 2)),
                'text': col.get('text'),
                'on_click': col.get('on_click'),
            }
        elif isinstance(col, (tuple, list)) and len(col) >= 2:
            align = str(col[2]) if len(col) >= 3 else 'left'
            items_spec = col[3] if len(col) >= 4 else None
            spec = {
                'key': col[0],
                'label': str(col[1]),
                'align': align if align in ('left', 'center', 'right')
                else 'left',
                'widget': 'enum' if items_spec is not None else None,
                'items': items_spec,
                'min_val': None,
                'max_val': None,
                'precision': 2,
                'text': None,
                'on_click': None,
            }
        else:
            label = (
                prop.default_label(col) if isinstance(col, str) else str(col)
            )
            spec = {
                'key': col,
                'label': label,
                'align': 'left',
                'widget': None,
                'items': None,
                'min_val': None,
                'max_val': None,
                'precision': 2,
                'text': None,
                'on_click': None,
            }
        out.append(spec)
    return out


def _resolve_table_cell_items(
    items_spec: Any, row: Any,
) -> list[tuple[Any, str, Any]]:
    """Resolve per-column or per-row enum items into (val, lbl, icon)."""
    if items_spec is None:
        return []
    raw = items_spec(row) if callable(items_spec) else items_spec
    return overlays.normalize_items(raw)


def _open_table_enum_menu(
    ui: UiContext,
    widget_id: Any,
    cell_rect: Rect,
    row: Any,
    key: Any,
    items: list[tuple[Any, str, Any]],
) -> None:
    """Open the shared floating dropdown overlay anchored to a table cell."""
    ui.open_menu = {
        'id': widget_id,
        'kind': 'dropdown',
        'rect': cell_rect,
        'data': row,
        'key': key,
        'items': items,
        'get_val': lambda: _read_table_cell(row, key),
        'set_val': lambda v: _set_table_cell(row, key, v),
    }
    ui.request_redraw()


def _read_table_cell(row: Any, key: Any) -> Any:
    """Read a cell value from a dict, sequence, or plain Python object."""
    if isinstance(row, dict):
        return row.get(key, '')
    if isinstance(row, (list, tuple)) and isinstance(key, int):
        return row[key] if 0 <= key < len(row) else ''
    return getattr(row, str(key), '')


def _table_sort_key(value: Any) -> tuple[int, int, Any]:
    """Build a type-safe sort key handling mixed numbers, strings, and None."""
    if value is None:
        return (1, 0, '')
    if isinstance(value, bool):
        return (0, 0, int(value))
    if isinstance(value, (int, float)):
        return (0, 0, value)
    if isinstance(value, str):
        return (0, 1, value.lower())
    return (0, 2, str(value).lower())


def _sorted_table_indices(
    rows: list[Any] | tuple[Any, ...],
    cols: list[dict[str, Any]],
    sort_col: int | None,
    sort_desc: bool,
) -> list[int]:
    """Return original row indices ordered by the active sort column."""
    indices = list(range(len(rows)))
    if sort_col is None or not (0 <= sort_col < len(cols)):
        return indices
    key = cols[sort_col]['key']
    indices.sort(
        key=lambda i: _table_sort_key(_read_table_cell(rows[i], key)),
        reverse=sort_desc,
    )
    return indices


def _table_col_weights(
    ui: UiContext,
    widget_id: Any,
    count: int,
    weights: list[float] | tuple[float, ...] | None,
) -> list[float]:
    """Resolve and persist normalized column weights for a table."""
    if count <= 0:
        return []
    if weights:
        raw = [
            max(0.01, weights[i]) if i < len(weights) else 1.0
            for i in range(count)
        ]
        total = sum(raw)
        defaults = [v / total for v in raw]
    else:
        defaults = [1.0 / count] * count
    return ui.get_split_weights((widget_id, 't_cols'), defaults)


def _table_col_spans(
    x0: float,
    total_w: float,
    col_weights: list[float],
) -> list[tuple[float, float]]:
    """Convert normalized column weights into (x, width) pixel spans."""
    spans: list[tuple[float, float]] = []
    cx = x0
    rem = total_w
    last = len(col_weights) - 1
    for idx, wt in enumerate(col_weights):
        cw = rem if idx == last else max(1.0, total_w * wt)
        spans.append((cx, cw))
        cx += cw
        rem = max(1.0, rem - cw)
    return spans


def _table_geometry(
    ui: UiContext,
    rect: Rect,
    row_count: int,
) -> tuple[float, float, float, float, float, float, float, bool]:
    """Return shared (pad, hdr_h, y_hdr, y_body, body_h, item_w, ch, sb)."""
    theme = ui.theme
    _, y, w, h = rect
    pad = 2.0
    hdr_h = theme['panel_header_height']
    row_h = theme['row_height']
    y_hdr = y + pad
    y_body = y_hdr + hdr_h
    body_h = max(1.0, h - 2.0 * pad - hdr_h)
    content_h = row_count * row_h
    has_sb = content_h > body_h + 0.5
    sb_reserve = (theme['scrollbar_width'] + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    return pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, has_sb


def _is_table_col_editable(editable: Any, key: Any) -> bool:
    """Return True if column key allows inline editing."""
    if isinstance(editable, bool):
        return editable
    return key in editable


def _set_table_cell(row: Any, key: Any, value: Any) -> None:
    """Write value into a dict, list, or plain Python object row."""
    if isinstance(row, dict):
        row[key] = value
    elif isinstance(row, list) and isinstance(key, int):
        if 0 <= key < len(row):
            row[key] = value
    else:
        setattr(row, str(key), value)


def _write_table_cell(
    row: Any,
    key: Any,
    raw: str,
    orig_val: Any,
    min_val: float | int | None = None,
    max_val: float | int | None = None,
) -> bool:
    """Parse raw using orig_val's type and write back to row."""
    if isinstance(orig_val, int) and not isinstance(orig_val, bool):
        parsed = prop.parse_number(raw, True, min_val=min_val, max_val=max_val)
        if parsed is None:
            return False
        new_val: Any = int(parsed)
    elif isinstance(orig_val, float):
        parsed = prop.parse_number(
            raw, False, min_val=min_val, max_val=max_val,
        )
        if parsed is None:
            return False
        new_val = float(parsed)
    else:
        new_val = raw
    _set_table_cell(row, key, new_val)
    return new_val != orig_val


def _table_checkbox_rect(
    cx: float,
    iy: float,
    cw: float,
    row_h: float,
    align: str,
    t_pad: float,
) -> Rect:
    """Return the (x, y, size, size) rect for an inline table checkbox."""
    size = min(14.0, max(10.0, row_h - 8.0))
    if align == 'center':
        bx = cx + (cw - size) * 0.5
    elif align == 'right':
        bx = cx + cw - t_pad - size
    else:
        bx = cx + t_pad
    return (bx, iy + (row_h - size) * 0.5, size, size)


def _table_slider_value(
    mouse_x: float,
    sx: float,
    sw: float,
    min_v: float,
    max_v: float,
    is_int: bool,
    precision: int,
) -> int | float:
    """Map horizontal pointer position inside a slider cell to a value."""
    ratio = max(0.0, min(1.0, (mouse_x - sx) / max(1.0, sw)))
    raw = min_v + ratio * (max_v - min_v)
    if is_int:
        return int(round(raw))
    return round(raw, precision)


def _interact_table_keys(
    ui: UiContext,
    widget_id: Any,
    cols: list[dict[str, Any]],
    rows: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    spans: list[tuple[float, float]],
    y_body: float,
    body_h: float,
    content_h: float,
    row_h: float,
    editable: Any,
    on_activate: Callable[[int, Any], None] | None = None,
    selection_key: str | None = None,
) -> bool | None:
    """Handle keyboard navigation/activation when table is focused."""
    sort_col, sort_desc = ui.get_table_sort(widget_id)
    order = _sorted_table_indices(rows, cols, sort_col, sort_desc)
    sel_info = _read_selection(
        ui, widget_id, data, active_index_key, selection_key, cast_int=True,
    )
    current_idx = sel_info['cursor']
    is_multi = sel_info['multi']
    if is_multi and ui.consume_key(graphics.KEY_A, graphics.MOD_ACCEL):
        if _apply_select_all(
            ui, widget_id, order, data, active_index_key, selection_key,
            cast_int=True,
        ):
            return True
        return ui.was_modified(widget_id)

    has_sel = current_idx is not None and current_idx in order
    cur_vis = order.index(current_idx) if has_sel else -1
    cur_col = ui.get_table_col(widget_id, len(cols))
    page = max(1, int(body_h // max(1.0, row_h)))
    new_vis: int | None = None
    extend = False

    for key_code, target_v in (
        (graphics.KEY_UP, max(0, cur_vis - 1) if has_sel else len(order) - 1),
        (
            graphics.KEY_DOWN,
            min(len(order) - 1, cur_vis + 1) if has_sel else 0,
        ),
        (graphics.KEY_HOME, 0),
        (graphics.KEY_END, len(order) - 1),
        (graphics.KEY_PAGEUP, max(0, cur_vis - page) if has_sel else 0),
        (
            graphics.KEY_PAGEDOWN,
            min(len(order) - 1, cur_vis + page) if has_sel else 0,
        ),
    ):
        hit, shifted = _consume_nav_key(ui, key_code, is_multi)
        if hit:
            new_vis = target_v
            extend = shifted
            break

    if new_vis is None:
        if ui.consume_key(graphics.KEY_LEFT):
            if cur_col > 0:
                ui.set_table_col(widget_id, cur_col - 1)
            return ui.was_modified(widget_id)
        if ui.consume_key(graphics.KEY_RIGHT):
            if cur_col < len(cols) - 1:
                ui.set_table_col(widget_id, cur_col + 1)
            return ui.was_modified(widget_id)

    if new_vis is not None:
        _rows_ensure_visible(
            new_vis, row_h, content_h, body_h, ui.get_scroll(widget_id),
        )
        orig_idx = order[new_vis]
        if _apply_key_selection(
            ui, widget_id, order, orig_idx, extend, data,
            active_index_key, selection_key, cast_int=True,
        ):
            return True
        ui.request_redraw()
        return ui.was_modified(widget_id)

    is_enter = (
        ui.consume_key(graphics.KEY_ENTER)
        or ui.consume_key(graphics.KEY_RETURN)
    )
    is_edit_key = (
        ui.consume_key(graphics.KEY_F1 + 1)
        or ui.consume_key(graphics.KEY_SPACE)
    )
    if not (is_enter or is_edit_key):
        return None

    if current_idx is None or not (0 <= current_idx < len(rows)):
        return None
    col_spec = cols[cur_col]
    c_key = col_spec['key']
    if col_spec['widget'] == 'button':
        cb = col_spec['on_click']
        if callable(cb):
            cb(rows[current_idx])
        ui.mark_modified(widget_id)
        return True
    if editable and _is_table_col_editable(editable, c_key):
        norm_items = _resolve_table_cell_items(
            col_spec['items'], rows[current_idx],
        )
        cell_val = _read_table_cell(rows[current_idx], c_key)
        if norm_items and has_sel:
            scroll_st = ui.get_scroll(widget_id)
            _rows_ensure_visible(cur_vis, row_h, content_h, body_h, scroll_st)
            cx, cw = spans[cur_col]
            iy = y_body + cur_vis * row_h - scroll_st[1]
            _open_table_enum_menu(
                ui, widget_id, (cx, iy, cw, row_h),
                rows[current_idx], c_key, norm_items,
            )
        elif isinstance(cell_val, bool):
            _set_table_cell(rows[current_idx], c_key, not cell_val)
            ui.mark_modified(widget_id)
            return True
        else:
            if has_sel:
                _rows_ensure_visible(
                    cur_vis, row_h, content_h, body_h,
                    ui.get_scroll(widget_id),
                )
            ui.table_edit_pending = (widget_id, current_idx, cur_col)
            ui.request_redraw()
    elif is_enter and on_activate is not None:
        on_activate(current_idx, rows[current_idx])
    return None


def interact_table(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    columns: list[Any] | tuple[Any, ...],
    rows: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    weights: list[float] | tuple[float, ...] | None = None,
    resizable: bool = True,
    sortable: bool = True,
    editable: bool | list[Any] | tuple[Any, ...] | set[Any] = False,
    on_activate: Callable[[int, Any], None] | None = None,
    selection_key: str | None = None,
) -> bool:
    """Process keyboard nav, cell edit, column resize, sort, and row clicks."""
    cols = _normalize_table_columns(columns)
    if rect is None or not cols:
        return ui.was_modified(widget_id)
    x, _, w, _ = rect
    pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, _ = _table_geometry(
        ui, rect, len(rows),
    )
    col_weights = _table_col_weights(ui, widget_id, len(cols), weights)
    spans = _table_col_spans(x + pad, item_w, col_weights)
    slider_id = (widget_id, 't_slider')
    row_h = ui.theme['row_height']

    # Active inline slider drag
    sdrag = ui.drag_state
    if sdrag is not None and sdrag.get('id') == slider_id:
        if ui.mouse_down:
            new_v = _table_slider_value(
                ui.mouse_x, sdrag['x'], sdrag['w'], sdrag['min_val'],
                sdrag['max_val'], sdrag['is_int'], sdrag['precision'],
            )
            old_v = _read_table_cell(sdrag['row'], sdrag['key'])
            ui.set_cursor('size_ew')
            if new_v != old_v:
                _set_table_cell(sdrag['row'], sdrag['key'], new_v)
                ui.mark_modified(widget_id)
                return True
            return ui.was_modified(widget_id)
        ui.drag_state = None

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and ui.pressed_keys
        and rows
    ):
        kb_res = _interact_table_keys(
            ui, widget_id, cols, rows, data, active_index_key,
            spans, y_body, body_h, content_h, row_h, editable,
            on_activate=on_activate,
            selection_key=selection_key,
        )
        if kb_res is not None:
            return kb_res

    # Header divider resize and column sort click
    hdr_rect = (x + pad, y_hdr, max(1.0, w - 2.0 * pad), hdr_h)
    if resizable and _interact_col_resize(
        ui, widget_id, hdr_rect, spans, col_weights, item_w,
    ):
        return ui.was_modified(widget_id)
    if sortable and ui.hit_test(hdr_rect, widget_id) and ui.mouse_pressed:
        for idx, (cx, cw) in enumerate(spans):
            if cx <= ui.mouse_x <= cx + cw:
                ui.cycle_table_sort(widget_id, idx)
                return ui.was_modified(widget_id)

    # Toggle closed when clicking the anchor cell of an open table dropdown
    if (
        ui.open_menu is not None
        and ui.open_menu.get('id') == widget_id
        and ui.open_menu.get('kind') == 'dropdown'
        and ui.mouse_pressed
        and ui.point_in_rect(ui.open_menu['rect'])
    ):
        ui.close_menu()
        return ui.was_modified(widget_id)

    # Row click selection & inline cell interactions
    body_rect = (x + pad, y_body, item_w, body_h)
    if (
        not ui.hit_test(body_rect, widget_id)
        or not ui.mouse_pressed
    ):
        return ui.was_modified(widget_id)

    scroll_y = max(
        0.0, min(max(0.0, content_h - body_h), ui.get_scroll(widget_id)[1]),
    )
    vis_idx = int((ui.mouse_y - y_body + scroll_y) // max(1.0, row_h))
    sort_col, sort_desc = ui.get_table_sort(widget_id)
    order = _sorted_table_indices(rows, cols, sort_col, sort_desc)
    if not (0 <= vis_idx < len(order)):
        if ui.focused_id == widget_id:
            ui.focused_id = None
        if _clear_selection(
            ui, widget_id, data, active_index_key, selection_key,
            cast_int=True,
        ):
            return True
        return ui.was_modified(widget_id)

    ui.focus_widget(widget_id)

    orig_idx = order[vis_idx]
    changed, _ = _apply_click_selection(
        ui, widget_id, order, orig_idx, data,
        active_index_key, selection_key, cast_int=True,
    )

    clicked_col: int | None = None
    for c_idx, (cx, cw) in enumerate(spans):
        if cx <= ui.mouse_x <= cx + cw:
            clicked_col = c_idx
            ui.set_table_col(widget_id, c_idx)
            break

    if ui.ctrl_down or ui.shift_down or clicked_col is None:
        return changed or ui.was_modified(widget_id)

    col_spec = cols[clicked_col]
    c_key = col_spec['key']
    c_widget = col_spec['widget']
    cx, cw = spans[clicked_col]
    iy = y_body + vis_idx * row_h - scroll_y

    if c_widget == 'button':
        btn_rect = (
            cx + 3.0, iy + 2.0, max(4.0, cw - 6.0), max(10.0, row_h - 4.0),
        )
        if ui.point_in_rect(btn_rect):
            cb = col_spec['on_click']
            if callable(cb):
                cb(rows[orig_idx])
            ui.mark_modified(widget_id)
            return True
    elif editable and _is_table_col_editable(editable, c_key):
        norm_items = _resolve_table_cell_items(
            col_spec['items'], rows[orig_idx],
        )
        cell_val = _read_table_cell(rows[orig_idx], c_key)
        if c_widget == 'slider':
            if ui.double_clicked:
                ui.table_edit_pending = (widget_id, orig_idx, clicked_col)
                ui.request_redraw()
            else:
                sx, sw = cx + 3.0, max(1.0, cw - 6.0)
                min_v = (
                    0.0 if col_spec['min_val'] is None else col_spec['min_val']
                )
                max_v = (
                    1.0 if col_spec['max_val'] is None else col_spec['max_val']
                )
                is_int = (
                    isinstance(cell_val, int)
                    and not isinstance(cell_val, bool)
                )
                prec = col_spec['precision']
                new_v = _table_slider_value(
                    ui.mouse_x, sx, sw, min_v, max_v, is_int, prec,
                )
                ui.drag_state = {
                    'id': slider_id,
                    'row': rows[orig_idx],
                    'key': c_key,
                    'x': sx,
                    'w': sw,
                    'min_val': min_v,
                    'max_val': max_v,
                    'is_int': is_int,
                    'precision': prec,
                }
                ui.set_cursor('size_ew')
                if new_v != cell_val:
                    _set_table_cell(rows[orig_idx], c_key, new_v)
                    ui.mark_modified(widget_id)
                    return True
        elif norm_items:
            chev_hit = (cx + cw - 18.0, iy, 18.0, row_h)
            if ui.point_in_rect(chev_hit) or ui.double_clicked:
                _open_table_enum_menu(
                    ui, widget_id, (cx, iy, cw, row_h),
                    rows[orig_idx], c_key, norm_items,
                )
        elif isinstance(cell_val, bool):
            cbx, cby, cbs, _ = _table_checkbox_rect(
                cx, iy, cw, row_h, col_spec['align'],
                ui.theme['text_padding'],
            )
            cb_hit = (cbx - 3.0, cby - 3.0, cbs + 6.0, cbs + 6.0)
            if ui.point_in_rect(cb_hit) or ui.double_clicked:
                _set_table_cell(rows[orig_idx], c_key, not cell_val)
                ui.mark_modified(widget_id)
                return True
        elif ui.double_clicked:
            ui.table_edit_pending = (widget_id, orig_idx, clicked_col)
            ui.request_redraw()
    elif ui.double_clicked and on_activate is not None:
        on_activate(orig_idx, rows[orig_idx])

    return changed or ui.was_modified(widget_id)


def _render_table_header(
    ui: UiContext,
    widget_id: Any,
    cols: list[dict[str, Any]],
    spans: list[tuple[float, float]],
    hdr_rect: Rect,
    y_body: float,
    item_r: float,
    sort_col: int | None,
    sort_desc: bool,
    resizable: bool,
    sortable: bool,
) -> None:
    """Render the table header bar, sort indicators, and column dividers."""
    theme = ui.theme
    hx, y_hdr, hdr_w, hdr_h = hdr_rect
    t_pad = theme['text_padding']

    ui.draw_rect(
        (widget_id, 'tb_hdr'), hdr_rect, theme['panel_header'],
        ui.layer(graphics.LAYER_WIDGET) + 1,
        radii=(item_r, item_r, 0.0, 0.0),
    )
    ui.draw_rect(
        (widget_id, 'tb_hdr_sep'), (hx, y_body - 1.0, hdr_w, 1.0),
        theme['border'], ui.layer(graphics.LAYER_WIDGET_FG) + 2,
    )

    split_id = (widget_id, 't_cols')
    drag = ui.split_drag
    drag_idx = (
        drag['index'] if drag is not None and drag['id'] == split_id else -1
    )
    in_hdr = ui.hit_test(hdr_rect, widget_id)
    hover_div = -1
    if resizable and in_hdr and len(cols) > 1:
        for idx in range(len(cols) - 1):
            bx = spans[idx][0] + spans[idx][1]
            if abs(ui.mouse_x - bx) <= 6.0:
                hover_div = idx
                break

    hdr_gl_y = ui.win_height - y_hdr - hdr_h * 0.5
    for idx, col_spec in enumerate(cols):
        align = col_spec['align']
        cx, cw = spans[idx]
        cell_rect = (cx, y_hdr, cw, hdr_h)
        is_sorted = idx == sort_col
        is_hot = (
            sortable
            and in_hdr
            and hover_div < 0
            and drag_idx < 0
            and ui.point_in_rect(cell_rect)
        )
        if is_hot:
            ui.draw_rect(
                (widget_id, 'tb_hhot', idx), cell_rect,
                theme['panel_header_hot'],
                ui.layer(graphics.LAYER_WIDGET) + 2,
                radii=(
                    item_r if idx == 0 else 0.0,
                    item_r if idx == len(cols) - 1 else 0.0,
                    0.0,
                    0.0,
                ),
            )
        chevron_pad = 14.0 if is_sorted else 0.0
        hclip_rect = (
            cx + 2.0, y_hdr, max(1.0, cw - 4.0 - chevron_pad), hdr_h,
        )
        hclip = ui.scissor(
            (widget_id, 'tb_hclip', idx), hclip_rect,
            ui.layer(graphics.LAYER_WIDGET_FG),
        )
        if align == 'right':
            tx = cx + cw - t_pad - chevron_pad
        elif align == 'center':
            tx = cx + (cw - chevron_pad) * 0.5
        else:
            tx = cx + t_pad
        ui.draw_text(
            (widget_id, 'tb_hlbl', idx), col_spec['label'],
            tx, y_hdr + hdr_h * 0.5,
            theme['text'] if (is_sorted or is_hot) else theme['text_muted'],
            1, align=align, parent=hclip,
        )
        if is_sorted:
            ui.cache.chevron(
                (widget_id, 'tb_sort', idx),
                cx + cw - 9.0,
                hdr_gl_y,
                5.5,
                'down' if sort_desc else 'up',
                theme['accent'],
                ui.layer(graphics.LAYER_WIDGET_FG) + 2,
                parent=ui.current_clip,
            )
        if idx < len(cols) - 1:
            bx = cx + cw
            div_active = idx == drag_idx
            div_hot = idx == hover_div
            div_col = (
                theme['accent'] if div_active else (
                    theme['scrollbar_thumb_hot'] if div_hot
                    else theme['separator']
                )
            )
            div_w = 2.0 if (div_active or div_hot) else 1.0
            div_h = max(1.0, hdr_h - 6.0)
            ui.draw_rect(
                (widget_id, 'tb_hdiv', idx),
                (bx - div_w * 0.5, y_hdr + 3.0, div_w, div_h),
                div_col, ui.layer(graphics.LAYER_WIDGET_FG) + 2,
            )


def _render_table_edit_cell(
    ui: UiContext,
    widget_id: Any,
    row_obj: Any,
    key: Any,
    val: Any,
    orig_idx: int,
    col_idx: int,
    cell_rect: Rect,
    item_r: float,
    just_started: bool,
    in_body: bool,
    body_clip: Any,
    min_val: float | int | None = None,
    max_val: float | int | None = None,
) -> None:
    """Render an inline text input editor inside an active table cell."""
    theme = ui.theme
    t_pad = theme['text_padding']
    cx, iy, cw, row_h = cell_rect
    edit_rect = (
        cx + 1.0, iy + 1.0, max(8.0, cw - 2.0), max(14.0, row_h - 2.0),
    )
    ui.draw_box(
        (widget_id, 'tb_ebg'), edit_rect, theme['input_bg'],
        theme['focus_border'], 3, radii=(item_r, item_r, item_r, item_r),
        parent=body_clip,
    )
    in_rect = (
        edit_rect[0] + t_pad,
        edit_rect[1] + 1.0,
        max(4.0, edit_rect[2] - 2.0 * t_pad),
        max(4.0, edit_rect[3] - 2.0),
    )
    bundle = ui.cache.text_input(
        (widget_id, 'tb_edit'),
        graphics.to_gl_rect(in_rect, ui.win_height),
        theme,
        4,
        multiline=False,
        parent=body_clip,
    )
    cell_id = (widget_id, 't_edit', orig_idx, col_idx)

    def _commit(raw: str) -> None:
        if _write_table_cell(
            row_obj, key, raw, val, min_val=min_val, max_val=max_val,
        ):
            ui.mark_modified(widget_id)

    is_num = isinstance(val, (int, float)) and not isinstance(val, bool)
    is_int = isinstance(val, int) and not isinstance(val, bool)
    step_fn: Any = None
    if is_num:
        def _step(direction: int) -> bool:
            doc = bundle['doc']
            caret = bundle['caret']
            if direction == 0:
                ext = prop.extend_number_decimal(
                    doc.text, caret.position, is_int,
                )
                if ext is None:
                    return False
                new_text, new_pos = ext
                caret.mark = None
                bundle['layout'].set_selection(0, 0)
                doc.text = new_text
                caret.position = new_pos
                return True
            res = prop.nudge_number_text(
                doc.text, caret.position, direction, is_int, min_val, max_val,
            )
            if res is None:
                return False
            new_text, new_pos, num = res
            caret.mark = None
            bundle['layout'].set_selection(0, 0)
            if doc.text != new_text:
                doc.text = new_text
            caret.position = new_pos
            _set_table_cell(row_obj, key, num)
            ui.mark_modified(widget_id)
            return True

        step_fn = _step

    if just_started:
        bundle['doc'].text = '' if val is None else str(val)
        ui.focus_text_editor(
            cell_id, bundle, edit_rect, on_change=None, on_commit=_commit,
            multiline=False, select_all=True, on_step=step_fn,
        )
    else:
        ui.register_focused_editor(
            cell_id, bundle, edit_rect, on_change=None, on_commit=_commit,
            multiline=False, on_step=step_fn,
        )
        bundle['caret'].visible = True
    if in_body and ui.point_in_rect(edit_rect):
        ui.set_cursor('text')


def _render_table_button_cell(
    ui: UiContext,
    widget_id: Any,
    col_spec: dict[str, Any],
    row_obj: Any,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    in_body: bool,
    cclip: Any,
) -> None:
    """Render an inline push button inside a table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    btn_rect = (cx + 3.0, iy + 2.0, max(4.0, cw - 6.0), max(10.0, row_h - 4.0))
    btn_r = min(3.0, theme['corner_radius'])
    btn_hot = in_body and not ui.disabled and ui.point_in_rect(btn_rect)
    ui.draw_box(
        (widget_id, 'tb_btn', col_idx, vis_idx), btn_rect,
        theme['widget_hot'] if btn_hot else theme['widget_bg'],
        theme['border'], 1, radii=(btn_r, btn_r, btn_r, btn_r), parent=cclip,
    )
    t_spec = col_spec['text']
    if callable(t_spec):
        btn_lbl = str(t_spec(row_obj))
    elif t_spec is not None:
        btn_lbl = str(t_spec)
    else:
        btn_lbl = str(col_spec['label'])
    ui.draw_text(
        (widget_id, 'tb_blbl', col_idx, vis_idx), btn_lbl,
        btn_rect[0] + btn_rect[2] * 0.5, iy + row_h * 0.5,
        theme['text'], 2, align='center', parent=cclip,
    )


def _render_table_slider_cell(
    ui: UiContext,
    widget_id: Any,
    col_spec: dict[str, Any],
    val: Any,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    editable: Any,
    in_body: bool,
    cclip: Any,
) -> None:
    """Render a draggable horizontal slider inside a table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    sl_rect = (cx + 3.0, iy + 2.0, max(4.0, cw - 6.0), max(10.0, row_h - 4.0))
    sl_r = min(3.0, theme['corner_radius'])
    min_v = 0.0 if col_spec['min_val'] is None else col_spec['min_val']
    max_v = 1.0 if col_spec['max_val'] is None else col_spec['max_val']
    num = float(val) if isinstance(val, (int, float)) else min_v
    frac = max(0.0, min(1.0, (num - min_v) / max(1e-6, max_v - min_v)))
    sl_hot = (
        in_body
        and not ui.disabled
        and _is_table_col_editable(editable, col_spec['key'])
        and ui.point_in_rect(sl_rect)
    )
    if sl_hot:
        ui.set_cursor('size_ew')
    ui.draw_box(
        (widget_id, 'tb_sl', col_idx, vis_idx), sl_rect,
        theme['input_hot'] if sl_hot else theme['input_bg'],
        theme['border'], 1, radii=(sl_r, sl_r, sl_r, sl_r), parent=cclip,
    )
    fill_w = max(0.0, (sl_rect[2] - 2.0) * frac)
    if fill_w > 0.5:
        fr = max(0.0, sl_r - 1.0)
        fill_rect = (
            sl_rect[0] + 1.0, sl_rect[1] + 1.0, fill_w,
            max(1.0, sl_rect[3] - 2.0),
        )
        ui.draw_rect(
            (widget_id, 'tb_slf', col_idx, vis_idx), fill_rect,
            theme['slider_fill'], 2,
            radii=(fr, fr if frac > 0.98 else 0.0,
                   fr if frac > 0.98 else 0.0, fr),
            parent=cclip,
        )
    is_int = isinstance(val, int) and not isinstance(val, bool)
    sl_txt = prop.format_number(num, is_int, col_spec['precision'])
    ui.draw_text(
        (widget_id, 'tb_sll', col_idx, vis_idx), sl_txt,
        sl_rect[0] + sl_rect[2] * 0.5, iy + row_h * 0.5,
        theme['text_active'], 3, align='center', parent=cclip,
    )


def _render_table_bool_cell(
    ui: UiContext,
    widget_id: Any,
    key: Any,
    align: str,
    val: bool,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    row_sel: bool,
    editable: Any,
    in_body: bool,
    cclip: Any,
) -> None:
    """Render an inline checkbox for a boolean table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    cb_rect = _table_checkbox_rect(
        cx, iy, cw, row_h, align, theme['text_padding'],
    )
    cb_r = min(3.0, theme['corner_radius'])
    cb_hot = (
        in_body
        and not ui.disabled
        and _is_table_col_editable(editable, key)
        and ui.point_in_rect(cb_rect)
    )
    if row_sel:
        cb_bg = theme['widget_bg'] if val else theme['input_bg']
    else:
        cb_bg = (
            theme['accent'] if val else (
                theme['input_hot'] if cb_hot else theme['input_bg']
            )
        )
    ui.draw_box(
        (widget_id, 'tb_cb', col_idx, vis_idx), cb_rect, cb_bg,
        theme['border'], 1, radii=(cb_r, cb_r, cb_r, cb_r), parent=cclip,
    )
    if val:
        ui.cache.chevron(
            (widget_id, 'tb_cbm', col_idx, vis_idx),
            cb_rect[0] + cb_rect[2] * 0.5,
            ui.win_height - (cb_rect[1] + cb_rect[3] * 0.5),
            cb_rect[2] * 0.58,
            'check',
            theme['text_on_accent'],
            2,
            thickness=1.05,
            parent=cclip,
        )


def _render_table_text_cell(
    ui: UiContext,
    widget_id: Any,
    col_spec: dict[str, Any],
    row_obj: Any,
    val: Any,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    tx: float,
    fg: Color,
    row_sel: bool,
    editable: Any,
    cclip: Any,
) -> None:
    """Render a plain text, numeric, or enum dropdown table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    align = col_spec['align']
    t_pad = theme['text_padding']
    norm_items = _resolve_table_cell_items(col_spec['items'], row_obj)
    cell_icon: Any = None
    text_val = '' if val is None else str(val)
    if norm_items:
        for it_val, it_lbl, it_ico in norm_items:
            if it_val == val:
                text_val = it_lbl
                cell_icon = it_ico
                break

    has_dd = bool(norm_items) and _is_table_col_editable(
        editable, col_spec['key'],
    )
    cy = iy + row_h * 0.5
    lbl_x = tx - 14.0 if (has_dd and align == 'right') else tx
    if cell_icon is not None and align == 'left':
        ico_sz = max(10.0, row_h - 8.0)
        ico_rect = (cx + t_pad, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz)
        if icons.draw_icon(
            ui, (widget_id, 'tb_ico', col_idx, vis_idx),
            ico_rect, cell_icon, 1, parent=cclip, color=fg,
        ):
            lbl_x += ico_sz + 5.0

    ui.draw_text(
        (widget_id, 'tb_cell', col_idx, vis_idx), text_val, lbl_x, cy,
        fg, 1, align=align, parent=cclip,
    )
    if has_dd:
        ui.cache.chevron(
            (widget_id, 'tb_dd', col_idx, vis_idx),
            cx + cw - 9.0,
            ui.win_height - cy,
            5.0,
            'down',
            theme['text_on_accent'] if row_sel else theme['text_muted'],
            2,
            parent=cclip,
        )


def render_table(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    columns: list[Any] | tuple[Any, ...],
    rows: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    weights: list[float] | tuple[float, ...] | None = None,
    resizable: bool = True,
    sortable: bool = True,
    editable: bool | list[Any] | tuple[Any, ...] | set[Any] = False,
    selection_key: str | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a sortable, resizable, editable, scrollable multi-col table."""
    cols = _normalize_table_columns(columns)
    if not cols:
        return
    is_editing_this = (
        isinstance(ui.focused_id, tuple)
        and len(ui.focused_id) == 4
        and ui.focused_id[0] == widget_id
        and ui.focused_id[1] == 't_edit'
    )
    if ui.disabled and (ui.focused_id == widget_id or is_editing_this):
        ui.clear_focus(commit=False)
        is_editing_this = False
    if not ui.disabled:
        ui.register_focusable(widget_id, lambda: ui.focus_widget(widget_id))

    theme = ui.theme
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    x, _, w, _ = rect
    row_h = theme['row_height']
    t_pad = theme['text_padding']
    pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, _ = _table_geometry(
        ui, rect, len(rows),
    )

    focused_table = (
        not ui.disabled and (ui.focused_id == widget_id or is_editing_this)
    )
    ui.draw_box(
        (widget_id, 'tb_bg'), rect, theme['frame_bg'],
        theme['focus_border'] if focused_table else theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=rad,
    )

    col_weights = _table_col_weights(ui, widget_id, len(cols), weights)
    spans = _table_col_spans(x + pad, item_w, col_weights)
    sort_col, sort_desc = ui.get_table_sort(widget_id)
    hdr_w = max(1.0, w - 2.0 * pad)
    item_r = max(0.0, r - 1.5)
    _render_table_header(
        ui, widget_id, cols, spans, (x + pad, y_hdr, hdr_w, hdr_h),
        y_body, item_r, sort_col, sort_desc, resizable, sortable,
    )

    scroll_state = ui.get_scroll(widget_id)
    handle_scrollbar_v(
        ui, widget_id, (x + pad, y_body, hdr_w, body_h),
        content_h, scroll_state,
    )
    scroll_y = scroll_state[1]

    body_clip_rect = (x + pad, y_body, item_w, body_h)
    body_clip = ui.scissor(
        (widget_id, 'tb_clip'), body_clip_rect,
        ui.layer(graphics.LAYER_WIDGET_FG),
    )

    order = _sorted_table_indices(rows, cols, sort_col, sort_desc)
    sel_info = _read_selection(
        ui, widget_id, data, active_index_key, selection_key, cast_int=True,
    )
    sel_set = sel_info['set']
    current_idx = sel_info['cursor']
    in_body = ui.hit_test(body_clip_rect, widget_id)

    step_h = max(1.0, row_h)
    first_v = max(0, int(scroll_y // step_h))
    last_v = min(len(order), int((scroll_y + body_h) // step_h) + 2)
    pool_size = max(16, int(body_h // step_h) + 4)

    visible_rows: list[tuple[int, int, int, float, Color]] = []
    for vis_idx in range(first_v, last_v):
        orig_idx = order[vis_idx]
        iy = y_body + vis_idx * row_h - scroll_y
        if iy + row_h < y_body or iy > y_body + body_h:
            continue
        slot = vis_idx % pool_size
        row_rect = (x + pad, iy, item_w, row_h)
        selected = orig_idx in sel_set
        hovered = in_body and ui.point_in_rect(row_rect)
        bg, fg = _row_bg_fg(theme, selected, hovered, vis_idx)
        if bg is not None:
            prev_s = vis_idx > 0 and order[vis_idx - 1] in sel_set
            next_s = (
                vis_idx + 1 < len(order) and order[vis_idx + 1] in sel_set
            )
            ui.draw_rect(
                (widget_id, 'tb_row', slot), row_rect, bg, 0,
                radii=_row_sel_radii(item_r, selected, prev_s, next_s),
                parent=body_clip,
            )
        visible_rows.append((slot, vis_idx, orig_idx, iy, fg))

    edit_orig: int | None = None
    edit_col: int | None = None
    just_started = False
    pending = ui.table_edit_pending
    if (
        editable
        and not ui.disabled
        and pending is not None
        and pending[0] == widget_id
    ):
        edit_orig, edit_col = pending[1], pending[2]
        ui.table_edit_pending = None
        just_started = True
    elif is_editing_this:
        edit_orig, edit_col = ui.focused_id[2], ui.focused_id[3]

    active_col = ui.get_table_col(widget_id, len(cols))
    show_active_cell = (
        focused_table
        and edit_orig is None
        and bool(editable)
        and current_idx is not None
    )

    for col_idx, col_spec in enumerate(cols):
        key = col_spec['key']
        align = col_spec['align']
        c_widget = col_spec['widget']
        cx, cw = spans[col_idx]
        if col_idx < len(cols) - 1:
            ui.draw_rect(
                (widget_id, 'tb_cdiv', col_idx),
                (cx + cw - 0.5, y_body, 1.0, body_h),
                theme['border'], 1, parent=body_clip,
            )
        cclip = ui.scissor(
            (widget_id, 'tb_cclip', col_idx),
            (cx + 2.0, y_body, max(1.0, cw - 4.0), body_h),
            2, parent=body_clip,
        )
        if align == 'right':
            tx = cx + cw - t_pad
        elif align == 'center':
            tx = cx + cw * 0.5
        else:
            tx = cx + t_pad

        for slot, _vis_idx, orig_idx, iy, fg in visible_rows:
            row_obj = rows[orig_idx]
            val = _read_table_cell(row_obj, key)
            cell_rect = (cx, iy, cw, row_h)

            if orig_idx == edit_orig and col_idx == edit_col:
                _render_table_edit_cell(
                    ui, widget_id, row_obj, key, val, orig_idx, col_idx,
                    cell_rect, item_r, just_started, in_body, body_clip,
                    min_val=col_spec['min_val'], max_val=col_spec['max_val'],
                )
                continue

            if (
                show_active_cell
                and orig_idx == current_idx
                and col_idx == active_col
            ):
                cell_hl = (
                    cx + 1.0, iy + 1.0, max(4.0, cw - 2.0),
                    max(4.0, row_h - 2.0),
                )
                ui.draw_box(
                    (widget_id, 'tb_acell'), cell_hl, (0.0, 0.0, 0.0, 0.11),
                    theme['text_on_accent'], 1, border=1.2,
                    radii=(item_r, item_r, item_r, item_r), parent=body_clip,
                )

            row_sel = orig_idx in sel_set
            if c_widget == 'button':
                _render_table_button_cell(
                    ui, widget_id, col_spec, row_obj, col_idx, slot,
                    cell_rect, in_body, cclip,
                )
            elif c_widget == 'slider':
                _render_table_slider_cell(
                    ui, widget_id, col_spec, val, col_idx, slot,
                    cell_rect, editable, in_body, cclip,
                )
            elif col_spec['items'] is not None:
                _render_table_text_cell(
                    ui, widget_id, col_spec, row_obj, val, col_idx, slot,
                    cell_rect, tx, fg, row_sel, editable, cclip,
                )
            elif isinstance(val, bool):
                _render_table_bool_cell(
                    ui, widget_id, key, align, val, col_idx, slot,
                    cell_rect, row_sel, editable, in_body, cclip,
                )
            else:
                _render_table_text_cell(
                    ui, widget_id, col_spec, row_obj, val, col_idx, slot,
                    cell_rect, tx, fg, row_sel, editable, cclip,
                )


# ---------------------------------------------------------------------------
# grid_view
# ---------------------------------------------------------------------------


def _fit_label(
    ui: UiContext, text: str, max_w: float, font_size: float,
) -> str:
    """Truncate text with ellipsis so it stays within max_w pixels."""
    if not text or ui.text_width(text, font_size) <= max_w:
        return text
    lo, hi = 1, len(text) - 1
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if ui.text_width(text[:mid] + '..', font_size) <= max_w:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return (text[:best] + '..') if best > 0 else text[:1]


def _grid_extract_item(
    item: Any,
    image_key: str,
    color_key: str,
    label_key: str,
    subtitle_key: str,
    image_exts: frozenset[str],
) -> tuple[bool, Any, Any, str, str]:
    """Return (has_img, img_src, color, label, subtitle) for a grid item."""
    if isinstance(item, (str, Path)):
        p = Path(item)
        if p.suffix.lower() in image_exts:
            return (True, item, None, p.name, '')
        return (False, None, None, str(item), '')
    if hasattr(item, 'width') and hasattr(item, 'height'):
        return (True, item, None, '', '')
    if isinstance(item, dict):
        has_img = image_key in item
        img_src = item.get(image_key)
        col = item.get(color_key)
        lbl = item.get(label_key)
        if lbl is None and 'name' in item:
            lbl = item['name']
        if lbl is None and isinstance(img_src, (str, Path)):
            lbl = Path(img_src).name
        sub = item.get(subtitle_key, '')
        return (
            has_img, img_src, col,
            '' if lbl is None else str(lbl),
            '' if sub is None else str(sub),
        )
    has_img = hasattr(item, image_key)
    img_src = getattr(item, image_key, None) if has_img else None
    col = getattr(item, color_key, None)
    lbl = getattr(item, label_key, None)
    if lbl is None and hasattr(item, 'name'):
        lbl = getattr(item, 'name')
    if lbl is None and isinstance(img_src, (str, Path)):
        lbl = Path(img_src).name
    sub = getattr(item, subtitle_key, '')
    return (
        has_img, img_src, col,
        str(item) if lbl is None else str(lbl),
        '' if sub is None else str(sub),
    )


def _grid_metrics(
    rect: Rect,
    count: int,
    item_size: float | tuple[float, float],
    spacing: float,
    mode: str,
    show_label: str,
    theme: dict[str, Any],
) -> dict[str, Any]:
    """Compute virtualized grid or list geometry inside rect."""
    x, y, w, h = rect
    pad = 6.0
    gap = max(0.0, spacing)
    sb_w = theme['scrollbar_width'] + 4.0
    if isinstance(item_size, (int, float)):
        iw = ih = max(24.0, item_size)
    else:
        iw = max(24.0, item_size[0])
        ih = max(24.0, item_size[1])

    view_h = max(1.0, h - 2.0)
    if mode == 'list':
        lbl_h = 0.0
        tile_h = max(theme['row_height'] + 4.0, min(ih, 96.0))
        cols = 1
        rows = count
        content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        has_sb = content_h > view_h + 0.5
        tile_w = max(1.0, w - 2.0 * pad - (sb_w if has_sb else 0.0))
    else:
        lbl_h = 18.0 if show_label == 'below' else 0.0
        tile_h = ih + lbl_h
        raw_w = max(1.0, w - 2.0 * pad)
        cols = max(1, int((raw_w + gap) // (iw + gap)))
        rows = (count + cols - 1) // cols if count > 0 else 0
        content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        has_sb = content_h > view_h + 0.5
        avail_w = max(1.0, raw_w - (sb_w if has_sb else 0.0))
        if has_sb:
            cols = max(1, int((avail_w + gap) // (iw + gap)))
            rows = (count + cols - 1) // cols if count > 0 else 0
            content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        tile_w = min(iw, avail_w)

    return {
        'pad': pad,
        'gap': gap,
        'iw': iw,
        'ih': ih,
        'lbl_h': lbl_h,
        'tile_w': tile_w,
        'tile_h': tile_h,
        'cols': cols,
        'rows': rows,
        'content_h': content_h,
        'has_sb': has_sb,
        'view_rect': (
            x + 1.0, y + 1.0,
            max(1.0, w - 2.0 - (sb_w if has_sb else 0.0)), view_h,
        ),
        'inner_rect': (x + 1.0, y + 1.0, max(1.0, w - 2.0), view_h),
        'stride_x': tile_w + gap,
        'stride_y': tile_h + gap,
    }


def _grid_tile_rect(
    rect: Rect,
    m: dict[str, Any],
    idx: int,
    scroll_y: float,
) -> Rect:
    """Compute Top-Left screen rect for item index idx."""
    cols = m['cols']
    row = idx // cols
    col = idx % cols
    tx = rect[0] + m['pad'] + col * m['stride_x']
    ty = rect[1] + m['pad'] + row * m['stride_y'] - scroll_y
    return (tx, ty, m['tile_w'], m['tile_h'])


def _grid_ensure_visible(
    m: dict[str, Any],
    idx: int,
    scroll_state: list[float],
) -> None:
    """Scroll vertically so item idx lies inside the visible viewport."""
    row = idx // m['cols']
    top = m['pad'] + row * m['stride_y']
    bot = top + m['tile_h'] + m['pad']
    view_h = m['view_rect'][3]
    if top < scroll_state[1]:
        scroll_state[1] = max(0.0, top - m['pad'])
    elif bot > scroll_state[1] + view_h:
        max_scroll = max(0.0, m['content_h'] - view_h)
        scroll_state[1] = min(max_scroll, bot - view_h)


def interact_grid_view(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    item_size: float | tuple[float, float] = (140.0, 100.0),
    spacing: float = 6.0,
    mode: str = 'grid',
    show_label: str = 'below',
    on_activate: Callable[[int, Any], None] | None = None,
    selection_key: str | None = None,
) -> bool:
    """Handle clicks, double-click activation, and arrow nav in grid_view."""
    if rect is None:
        return False
    count = len(items)
    m = _grid_metrics(
        rect, count, item_size, spacing, mode, show_label, ui.theme,
    )
    scroll_state = ui.get_scroll(widget_id)
    max_sy = max(0.0, m['content_h'] - m['view_rect'][3])
    scroll_y = max(0.0, min(max_sy, scroll_state[1]))
    order = range(count)
    sel_info = _read_selection(
        ui, widget_id, data, active_index_key, selection_key, cast_int=True,
    )
    cur_idx: int | None = sel_info['cursor']
    is_multi = sel_info['multi']
    changed = False

    if ui.hit_test(m['view_rect'], widget_id) and ui.mouse_pressed:
        hit_idx: int | None = None
        if count > 0:
            first_row = max(
                0, int((scroll_y - m['pad']) // max(1.0, m['stride_y'])),
            )
            last_row = min(
                m['rows'] - 1,
                int((scroll_y + m['view_rect'][3]) // max(1.0, m['stride_y']))
                + 1,
            )
            for idx in range(
                first_row * m['cols'], min(count, (last_row + 1) * m['cols']),
            ):
                if ui.point_in_rect(_grid_tile_rect(rect, m, idx, scroll_y)):
                    hit_idx = idx
                    break

        if hit_idx is not None:
            ui.focus_widget(widget_id)
            did, cur_idx = _apply_click_selection(
                ui, widget_id, order, hit_idx, data,
                active_index_key, selection_key, cast_int=True,
            )
            changed = changed or did
            if (
                ui.double_clicked
                and not ui.ctrl_down
                and not ui.shift_down
                and on_activate is not None
            ):
                on_activate(hit_idx, items[hit_idx])
        else:
            if ui.focused_id == widget_id:
                ui.focused_id = None
            if _clear_selection(
                ui, widget_id, data, active_index_key, selection_key,
                cast_int=True,
            ):
                cur_idx = None
                changed = True

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and count > 0
    ):
        if is_multi and ui.consume_key(graphics.KEY_A, graphics.MOD_ACCEL):
            if _apply_select_all(
                ui, widget_id, order, data, active_index_key, selection_key,
                cast_int=True,
            ):
                changed = True
            return changed

        cols = m['cols']
        page_rows = max(1, int(m['view_rect'][3] // max(1.0, m['stride_y'])))
        page = page_rows * cols
        has_cur = cur_idx is not None and 0 <= cur_idx < count
        base = cur_idx if has_cur else 0
        nxt: int | None = None
        extend = False
        for key_code, target_idx in (
            (
                graphics.KEY_LEFT,
                max(0, base - 1) if has_cur else 0,
            ),
            (
                graphics.KEY_RIGHT,
                min(count - 1, base + 1) if has_cur else 0,
            ),
            (
                graphics.KEY_UP,
                max(0, base - cols) if has_cur else 0,
            ),
            (
                graphics.KEY_DOWN,
                min(count - 1, base + cols) if has_cur else 0,
            ),
            (graphics.KEY_HOME, 0),
            (graphics.KEY_END, count - 1),
            (
                graphics.KEY_PAGEUP,
                max(0, base - page) if has_cur else 0,
            ),
            (
                graphics.KEY_PAGEDOWN,
                min(count - 1, base + page) if has_cur else 0,
            ),
        ):
            hit, shifted = _consume_nav_key(ui, key_code, is_multi)
            if hit:
                nxt = target_idx
                extend = shifted
                break
        if nxt is None and (
            ui.consume_key(graphics.KEY_RETURN)
            or ui.consume_key(graphics.KEY_ENTER)
        ):
            if cur_idx is not None and 0 <= cur_idx < count:
                if on_activate is not None:
                    on_activate(cur_idx, items[cur_idx])

        if nxt is not None:
            _grid_ensure_visible(m, nxt, scroll_state)
            if _apply_key_selection(
                ui, widget_id, order, nxt, extend, data,
                active_index_key, selection_key, cast_int=True,
            ):
                changed = True

    return changed


def _render_grid_preview(
    ui: UiContext,
    widget_id: Any,
    idx: int,
    box_rect: Rect,
    has_img: bool,
    img_src: Any,
    color: Any,
    fit: str,
    clip_group: Any,
    radii: Radii,
) -> None:
    """Render an image thumbnail, color swatch, or loading placeholder."""
    theme = ui.theme
    bx, by, bw, bh = box_rect
    if has_img:
        img = ui.cache.resolve_image(img_src)
        if img is None:
            ui.draw_text(
                (widget_id, 'g_load', idx),
                '...' if img_src is None else 'no image',
                bx + bw * 0.5, by + bh * 0.5, theme['text_muted'], 2,
                align='center', size=max(7.5, theme['font_size'] - 1.5),
                parent=clip_group,
            )
            return
        img_w, img_h = icons.image_dimensions(img)
        if fit == 'stretch':
            dw, dh = bw, bh
        elif fit == 'cover':
            scale = max(bw / img_w, bh / img_h)
            dw, dh = img_w * scale, img_h * scale
        else:
            scale = min(bw / img_w, bh / img_h)
            dw, dh = img_w * scale, img_h * scale
        dx = bx + (bw - dw) * 0.5
        dy = by + (bh - dh) * 0.5
        spr_parent = clip_group
        if fit == 'cover':
            spr_parent = ui.scissor(
                (widget_id, 'gt_clip', idx), box_rect, 2, parent=clip_group,
            )
        ui.cache.sprite(
            (widget_id, 'g_img', idx),
            img,
            graphics.to_gl_rect((dx, dy, dw, dh), ui.win_height),
            2 if spr_parent is clip_group else 0,
            parent=spr_parent,
        )
    elif color is not None:
        ui.draw_box(
            (widget_id, 'g_col', idx), box_rect, color, theme['border'], 2,
            radii=radii, parent=clip_group,
        )


def _render_grid_list_row(
    ui: UiContext,
    widget_id: Any,
    slot: int,
    idx: int,
    t_rect: Rect,
    m: dict[str, Any],
    parsed: tuple[bool, Any, Any, str, str],
    selected: bool,
    hovered: bool,
    fit: str,
    tile_rad: Radii,
    inner_rad: Radii,
    clip_group: Any,
) -> None:
    """Render one horizontal row when grid_view is in list mode."""
    theme = ui.theme
    tx, ty, tw, th = t_rect
    has_img, img_src, col, lbl, sub = parsed
    has_visual = has_img or col is not None
    font_sz = theme['font_size']
    sub_sz = max(7.5, font_sz - 1.5)

    row_bg = (
        theme['accent'] if selected else (
            theme['widget_hot'] if hovered else (
                theme['list_row_alt'] if idx % 2 == 1 else theme['box_bg']
            )
        )
    )
    ui.draw_box(
        (widget_id, 'g_tile', slot), t_rect, row_bg,
        theme['focus_border'] if selected else theme['border'], 1,
        radii=tile_rad, parent=clip_group,
    )
    text_x = tx + 8.0
    if has_visual:
        thumb_h = max(12.0, th - 8.0)
        aspect = m['iw'] / max(1.0, m['ih'])
        thumb_w = min(tw * 0.35, max(16.0, thumb_h * aspect))
        thumb_rect = (tx + 4.0, ty + 4.0, thumb_w, thumb_h)
        if has_img:
            ui.draw_rect(
                (widget_id, 'g_pbg', slot), thumb_rect, theme['input_bg'], 1,
                radii=inner_rad, parent=clip_group,
            )
        _render_grid_preview(
            ui, widget_id, slot, thumb_rect, has_img, img_src, col,
            fit, clip_group, inner_rad,
        )
        text_x = tx + thumb_w + 12.0

    avail_tw = max(12.0, tx + tw - text_x - 8.0)
    fg = theme['text_on_accent'] if selected else theme['text']
    sub_fg = theme['text_on_accent'] if selected else theme['text_muted']
    if sub and th >= 36.0:
        ui.draw_text(
            (widget_id, 'g_lbl', slot), _fit_label(ui, lbl, avail_tw, font_sz),
            text_x, ty + th * 0.36, fg, 4, size=font_sz, parent=clip_group,
        )
        ui.draw_text(
            (widget_id, 'g_sub', slot), _fit_label(ui, sub, avail_tw, sub_sz),
            text_x, ty + th * 0.68, sub_fg, 4, size=sub_sz, parent=clip_group,
        )
    elif lbl:
        ui.draw_text(
            (widget_id, 'g_lbl', slot), _fit_label(ui, lbl, avail_tw, font_sz),
            text_x, ty + th * 0.5, fg, 4, size=font_sz, parent=clip_group,
        )


def _render_grid_tile(
    ui: UiContext,
    widget_id: Any,
    idx: int,
    t_rect: Rect,
    m: dict[str, Any],
    parsed: tuple[bool, Any, Any, str, str],
    selected: bool,
    hovered: bool,
    fit: str,
    show_label: str,
    tile_rad: Radii,
    inner_rad: Radii,
    pill_r: float,
    clip_group: Any,
) -> None:
    """Render one card tile when grid_view is in grid mode."""
    theme = ui.theme
    tx, ty, tw, th = t_rect
    has_img, img_src, col, lbl, sub = parsed
    has_visual = has_img or col is not None
    font_sz = theme['font_size']
    sub_sz = max(7.5, font_sz - 1.5)

    preview_h = max(12.0, th - m['lbl_h'])
    preview_rect = (tx, ty, tw, preview_h)
    card_bg = (
        theme['input_bg'] if has_img else (
            theme['accent'] if (selected and not has_visual) else (
                theme['widget_hot'] if hovered else theme['box_bg']
            )
        )
    )
    card_bd = (
        theme['focus_border'] if selected else (
            theme['separator'] if hovered else theme['border']
        )
    )
    ui.draw_box(
        (widget_id, 'g_tile', idx), preview_rect, card_bg, card_bd, 1,
        border=1.5 if selected else theme['border_width'],
        radii=tile_rad, parent=clip_group,
    )

    if has_visual:
        inner_box = (
            tx + 2.0, ty + 2.0,
            max(2.0, tw - 4.0), max(2.0, preview_h - 4.0),
        )
        _render_grid_preview(
            ui, widget_id, idx, inner_box, has_img, img_src, col,
            fit, clip_group, inner_rad,
        )
        if show_label == 'below' and lbl:
            lbl_rect = (tx, ty + preview_h + 2.0, tw, m['lbl_h'] - 2.0)
            if selected:
                ui.draw_rect(
                    (widget_id, 'g_lbg', idx), lbl_rect, theme['accent'], 3,
                    radii=(pill_r, pill_r, pill_r, pill_r), parent=clip_group,
                )
            ui.draw_text(
                (widget_id, 'g_lbl', idx),
                _fit_label(ui, lbl, tw - 6.0, sub_sz),
                tx + tw * 0.5, lbl_rect[1] + lbl_rect[3] * 0.5,
                theme['text_on_accent'] if selected else theme['text'], 4,
                align='center', size=sub_sz, parent=clip_group,
            )
        elif lbl and (
            show_label == 'always'
            or (show_label == 'hover' and (hovered or selected))
        ):
            pill_h = min(18.0, preview_h * 0.45)
            pill_rect = (
                tx + 2.0, ty + preview_h - pill_h - 2.0,
                max(4.0, tw - 4.0), pill_h,
            )
            ui.draw_rect(
                (widget_id, 'g_lbg', idx), pill_rect, (0.06, 0.06, 0.06, 0.78),
                3, radii=(0.0, 0.0, pill_r, pill_r), parent=clip_group,
            )
            ui.draw_text(
                (widget_id, 'g_lbl', idx),
                _fit_label(ui, lbl, tw - 10.0, sub_sz),
                tx + tw * 0.5, pill_rect[1] + pill_h * 0.5,
                theme['text_active'], 4, align='center', size=sub_sz,
                parent=clip_group,
            )
        return

    fg = theme['text_on_accent'] if selected else theme['text']
    sub_fg = theme['text_on_accent'] if selected else theme['text_muted']
    if sub and preview_h >= 40.0:
        ui.draw_text(
            (widget_id, 'g_lbl', idx), _fit_label(ui, lbl, tw - 10.0, font_sz),
            tx + tw * 0.5, ty + preview_h * 0.40, fg, 4,
            align='center', size=font_sz, parent=clip_group,
        )
        ui.draw_text(
            (widget_id, 'g_sub', idx), _fit_label(ui, sub, tw - 10.0, sub_sz),
            tx + tw * 0.5, ty + preview_h * 0.66, sub_fg, 4,
            align='center', size=sub_sz, parent=clip_group,
        )
    elif lbl:
        ui.draw_text(
            (widget_id, 'g_lbl', idx), _fit_label(ui, lbl, tw - 10.0, font_sz),
            tx + tw * 0.5, ty + preview_h * 0.5, fg, 4,
            align='center', size=font_sz, parent=clip_group,
        )


def render_grid_view(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    item_size: float | tuple[float, float] = (140.0, 100.0),
    spacing: float = 6.0,
    mode: str = 'grid',
    fit: str = 'contain',
    show_label: str = 'below',
    image_key: str = 'image',
    color_key: str = 'color',
    label_key: str = 'label',
    subtitle_key: str = 'subtitle',
    selection_key: str | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a virtualized selectable grid or list of tiles."""
    if ui.disabled and ui.focused_id == widget_id:
        ui.clear_focus(commit=False)
    if not ui.disabled:
        ui.register_focusable(widget_id, lambda: ui.focus_widget(widget_id))
    theme = ui.theme
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    focused = not ui.disabled and ui.focused_id == widget_id
    count = len(items)
    m = _grid_metrics(rect, count, item_size, spacing, mode, show_label, theme)

    ui.draw_box(
        (widget_id, 'gv_bg'), rect, theme['frame_bg'],
        theme['focus_border'] if focused else theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=rad,
    )

    scroll_state = ui.get_scroll(widget_id)
    handle_scrollbar_v(
        ui, widget_id, m['inner_rect'], m['content_h'], scroll_state,
    )
    scroll_y = scroll_state[1]
    if count == 0:
        return

    view_rect = m['view_rect']
    clip_group = ui.scissor(
        (widget_id, 'gv_clip'), view_rect, ui.layer(graphics.LAYER_WIDGET_FG),
    )

    sel_set = _read_selection(
        ui, widget_id, data, active_index_key, selection_key, cast_int=True,
    )['set']
    in_view = ui.hit_test(view_rect, widget_id)
    tile_r = max(0.0, r)
    tile_rad = (tile_r, tile_r, tile_r, tile_r)
    inner_r = max(0.0, tile_r - 1.0)
    inner_rad = (inner_r, inner_r, inner_r, inner_r)
    pill_r = min(tile_r, 2.5)
    is_list = mode == 'list'

    exts_fn = getattr(ui.cache, 'supported_image_exts', None)
    image_exts = (
        exts_fn()
        if exts_fn is not None
        else frozenset({'.png', '.jpg', '.jpeg', '.bmp', '.gif'})
    )
    first_row = max(0, int((scroll_y - m['pad']) // max(1.0, m['stride_y'])))
    last_row = min(
        m['rows'] - 1,
        int((scroll_y + view_rect[3]) // max(1.0, m['stride_y'])) + 1,
    )
    vis_rows = int(view_rect[3] // max(1.0, m['stride_y'])) + 4
    pool_size = max(16, vis_rows * m['cols'])
    for idx in range(
        first_row * m['cols'], min(count, (last_row + 1) * m['cols']),
    ):
        slot = idx % pool_size
        t_rect = _grid_tile_rect(rect, m, idx, scroll_y)
        selected = idx in sel_set
        hovered = in_view and ui.point_in_rect(t_rect)
        parsed = _grid_extract_item(
            items[idx], image_key, color_key, label_key, subtitle_key,
            image_exts,
        )
        if is_list:
            _render_grid_list_row(
                ui, widget_id, slot, idx, t_rect, m, parsed, selected, hovered,
                fit, tile_rad, inner_rad, clip_group,
            )
        else:
            _render_grid_tile(
                ui, widget_id, slot, t_rect, m, parsed, selected, hovered,
                fit, show_label, tile_rad, inner_rad, pill_r, clip_group,
            )
