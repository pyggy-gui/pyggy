"""Scrollbars, list_view, unified menu overlays, and floating tooltips."""

from collections.abc import Callable
from typing import Any

from pyggy import graphics, prop

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]


def handle_scrollbar_v(
    ui: Any,
    scroll_id: Any,
    view_rect: Rect,
    content_h: float,
    scroll_state: list[float],
) -> None:
    """Handle vertical wheel/thumb scrolling and draw scrollbar if needed."""
    vx, vy, vw, vh = view_rect
    max_scroll = max(0.0, content_h - vh)
    scroll_state[1] = max(0.0, min(max_scroll, scroll_state[1]))

    # Mouse wheel scrolling when pointer is over the viewport
    if (
        max_scroll > 0.5
        and ui.scroll_dy != 0.0
        and ui.open_menu is None
        and (ui.open_popup is None or ui.in_overlay)
        and ui.point_in_rect(view_rect)
    ):
        new_y = max(
            0.0, min(max_scroll, scroll_state[1] - ui.scroll_dy * 36.0),
        )
        if new_y != scroll_state[1]:
            scroll_state[1] = new_y
            ui.request_redraw()
        ui.scroll_dy = 0.0

    if max_scroll <= 0.5:
        return

    theme = ui.theme
    sb_w = float(theme["scrollbar_width"])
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

    drag_key = (scroll_id, "sb_v")
    hovered_thumb = ui.hit_test(thumb_rect)
    hovered_track = ui.hit_test(track_rect)

    if hovered_thumb and ui.mouse_pressed:
        ui.scroll_drag = {
            "id": drag_key,
            "start_mouse": ui.mouse_y,
            "start_scroll": scroll_state[1],
            "max_scroll": max_scroll,
            "travel": thumb_travel,
        }
    elif hovered_track and ui.mouse_pressed:
        click_ratio = max(
            0.0, min(1.0, (ui.mouse_y - ty - thumb_h * 0.5) / thumb_travel),
        )
        scroll_state[1] = click_ratio * max_scroll
        ui.request_redraw()

    dragging = (
        ui.scroll_drag is not None and ui.scroll_drag["id"] == drag_key
    )
    if dragging and ui.mouse_down:
        dy = ui.mouse_y - ui.scroll_drag["start_mouse"]
        delta = (dy / ui.scroll_drag["travel"]) * ui.scroll_drag["max_scroll"]
        new_y = max(
            0.0, min(max_scroll, ui.scroll_drag["start_scroll"] + delta),
        )
        if new_y != scroll_state[1]:
            scroll_state[1] = new_y
            ui.request_redraw()
        ratio = scroll_state[1] / max_scroll
        thumb_y = ty + ratio * thumb_travel
        thumb_rect = (tx, thumb_y, sb_w, thumb_h)

    r = sb_w * 0.5
    ui.cache.rect(
        (scroll_id, "sb_track"),
        graphics.to_gl_rect(track_rect, ui.win_height),
        theme["scrollbar_track"],
        ui.layer(graphics.LAYER_CONTENT + 2),
        parent=ui.current_clip,
        radii=(r, r, r, r),
    )
    thumb_col = (
        theme["scrollbar_thumb_hot"]
        if (hovered_thumb or dragging)
        else theme["scrollbar_thumb"]
    )
    ui.cache.rect(
        (scroll_id, "sb_thumb"),
        graphics.to_gl_rect(thumb_rect, ui.win_height),
        thumb_col,
        ui.layer(graphics.LAYER_CONTENT + 3),
        parent=ui.current_clip,
        radii=(r, r, r, r),
    )


def interact_list_view(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
) -> bool:
    """Handle item clicks inside a scrollable list_view."""
    if rect is None or not items:
        return False
    theme = ui.theme
    row_h = float(theme["row_height"])
    x, y, w, h = rect
    pad = 2.0
    sb_w = float(theme["scrollbar_width"]) + 4.0
    content_h = len(items) * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    item_w = max(1.0, w - 2.0 * pad - (sb_w if has_sb else 0.0))
    view_rect = (x + pad, y + pad, item_w, view_h)
    scroll_y = ui.get_scroll(widget_id)[1]

    if not ui.hit_test(view_rect, widget_id):
        return False

    current_idx = int(prop.get_prop(data, active_index_key))
    for idx in range(len(items)):
        iy = y + pad + idx * row_h - scroll_y
        if iy + row_h < y + pad or iy > y + h - pad:
            continue
        item_rect = (x + pad, iy, item_w, row_h)
        if ui.point_in_rect(item_rect) and ui.mouse_pressed:
            if idx != current_idx:
                prop.set_prop(data, active_index_key, idx)
                ui.mark_modified(widget_id)
                return True
            return False
    return False


def render_list_view(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    label_fn: Callable[[Any], str] | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a Blender UIList-style scrollable selectable list."""
    theme = ui.theme
    r = float(theme["corner_radius"])
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    pad = 2.0
    row_h = float(theme["row_height"])

    ui.cache.bordered_rect(
        (widget_id, "lv_bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        theme["frame_bg"],
        theme["border"],
        theme["border_width"],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    content_h = len(items) * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    sb_reserve = (float(theme["scrollbar_width"]) + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    inner_rect = (x + pad, y + pad, max(1.0, w - 2.0 * pad), view_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    # Clipped region for list rows
    clip_rect = (x + pad, y + pad, item_w, view_h)
    scissor_px = graphics.to_gl_scissor(
        clip_rect, ui.win_height, ui.pixel_ratio,
    )
    clip_group = ui.cache.get_scissor(
        (widget_id, "lv_clip"),
        scissor_px,
        order=ui.layer(graphics.LAYER_WIDGET_FG),
        parent=ui.current_clip,
    )

    current_idx = int(prop.get_prop(data, active_index_key))
    in_view = ui.hit_test(clip_rect, widget_id)
    item_r = max(0.0, r - 1.5)
    t_pad = theme["text_padding"]

    for idx, item in enumerate(items):
        iy = y + pad + idx * row_h - scroll_y
        if iy + row_h < y + pad or iy > y + h - pad:
            continue
        item_rect = (x + pad, iy, item_w, row_h)
        selected = idx == current_idx
        hovered = in_view and ui.point_in_rect(item_rect)

        if selected:
            bg = theme["accent"]
            fg = theme["text_on_accent"]
        elif hovered:
            bg = theme["widget_hot"]
            fg = theme["text"]
        elif idx % 2 == 1:
            bg = theme["list_row_alt"]
            fg = theme["text"]
        else:
            bg = None
            fg = theme["text"]

        if bg is not None:
            ui.cache.rect(
                (widget_id, "lv_row", idx),
                graphics.to_gl_rect(item_rect, ui.win_height),
                bg,
                0,
                parent=clip_group,
                radii=(item_r, item_r, item_r, item_r) if selected else (
                    0.0, 0.0, 0.0, 0.0
                ),
            )

        caption = label_fn(item) if label_fn is not None else str(item)
        gl_y = ui.win_height - iy - row_h * 0.5
        ui.cache.label(
            (widget_id, "lv_lbl", idx),
            caption,
            x + pad + t_pad,
            gl_y,
            fg,
            theme["font_name"],
            theme["font_size"],
            "left",
            "center",
            1,
            parent=clip_group,
        )


def draw_menu_overlay(ui: Any) -> None:
    """Render the active dropdown or context menu on the overlay layer."""
    menu = ui.open_menu
    if menu is None:
        return

    theme = ui.theme
    items = menu["items"]
    if not items:
        ui.close_menu()
        return

    row_h = float(theme["row_height"])
    menu_h = len(items) * row_h + 4.0
    is_dropdown = menu["kind"] == "dropdown"

    if is_dropdown:
        bx, by, bw, bh = menu["rect"]
        menu_w = bw
        menu_x = bx
        menu_y = by + bh + 2.0
        if menu_y + menu_h > ui.win_height - 4.0 and by - menu_h - 2.0 >= 4.0:
            menu_y = by - menu_h - 2.0
    else:
        px, py = menu["pos"]
        longest = max(len(lbl) for _, lbl in items)
        menu_w = max(140.0, longest * 7.5 + 24.0)
        menu_x = max(4.0, min(px, ui.win_width - menu_w - 4.0))
        menu_y = max(4.0, min(py, ui.win_height - menu_h - 4.0))

    menu_rect = (menu_x, menu_y, menu_w, menu_h)
    ui.overlay_rect = menu_rect

    if ui.mouse_pressed and not ui.point_in_rect(menu_rect):
        if not (is_dropdown and ui.point_in_rect(menu["rect"])):
            ui.close_menu()
            return

    mid = menu["id"]
    r = float(theme["corner_radius"])
    ui.cache.bordered_rect(
        (mid, "ov_bg"),
        graphics.to_gl_rect(menu_rect, ui.win_height),
        theme["overlay_bg"],
        theme["overlay_border"],
        theme["border_width"],
        graphics.LAYER_OVERLAY_BG,
        parent=None,
        radii=(r, r, r, r),
    )

    current = (
        prop.get_prop(menu["data"], menu["key"]) if is_dropdown else object()
    )
    item_r = max(0.0, r - 1.0)
    t_pad = theme["text_padding"]

    for idx, (item_val, item_lbl) in enumerate(items):
        iy = menu_y + 2.0 + idx * row_h
        item_rect = (menu_x + 2.0, iy, max(1.0, menu_w - 4.0), row_h)
        hovered = ui.point_in_rect(item_rect)
        selected = is_dropdown and item_val == current

        if hovered or selected:
            col = theme["overlay_hot"] if hovered else theme["widget_bg"]
            ui.cache.rect(
                (mid, "ov_item", idx),
                graphics.to_gl_rect(item_rect, ui.win_height),
                col,
                graphics.LAYER_OVERLAY_WIDGET,
                parent=None,
                radii=(item_r, item_r, item_r, item_r),
            )

        if hovered:
            lbl_col = theme["text_on_accent"]
        elif selected:
            lbl_col = theme["text_active"]
        else:
            lbl_col = theme["text"]

        gl_y = ui.win_height - iy - row_h * 0.5
        ui.cache.label(
            (mid, "ov_lbl", idx),
            item_lbl,
            menu_x + 2.0 + t_pad,
            gl_y,
            lbl_col,
            theme["font_name"],
            theme["font_size"],
            "left",
            "center",
            graphics.LAYER_OVERLAY_CONTENT,
            parent=None,
        )

        if hovered and ui.mouse_pressed:
            if is_dropdown:
                if current != item_val:
                    prop.set_prop(menu["data"], menu["key"], item_val)
                    ui.mark_modified(mid)
            else:
                ui.menu_result = (mid, item_val)
            ui.close_menu()
            return


def draw_tooltip_overlay(ui: Any) -> None:
    """Render a lightweight floating tooltip bubble near the pointer."""
    text = ui.tooltip_text
    if not text:
        return
    theme = ui.theme
    pad_x = 8.0
    pad_y = 5.0
    font_size = float(theme["font_size"])
    est_w = max(40.0, len(text) * (font_size * 0.64) + 2.0 * pad_x)
    est_h = font_size + 2.0 * pad_y + 6.0

    tx = ui.mouse_x + 12.0
    ty = ui.mouse_y + 18.0
    if tx + est_w > ui.win_width - 4.0:
        tx = max(4.0, ui.win_width - est_w - 4.0)
    if ty + est_h > ui.win_height - 4.0:
        ty = max(4.0, ui.mouse_y - est_h - 8.0)

    tip_rect = (tx, ty, est_w, est_h)
    r = float(theme["corner_radius"])
    ui.cache.bordered_rect(
        ("tooltip", "bg"),
        graphics.to_gl_rect(tip_rect, ui.win_height),
        theme["tooltip_bg"],
        theme["tooltip_border"],
        theme["border_width"],
        graphics.LAYER_TOOLTIP_BG,
        parent=None,
        radii=(r, r, r, r),
    )
    gl_y = ui.win_height - ty - est_h * 0.5
    ui.cache.label(
        ("tooltip", "lbl"),
        text,
        tx + pad_x,
        gl_y,
        theme["text"],
        theme["font_name"],
        font_size,
        "left",
        "center",
        graphics.LAYER_TOOLTIP_CONTENT,
        parent=None,
    )
