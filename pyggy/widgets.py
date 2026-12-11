"""Immediate-mode widget interaction and rendering functions.

Widgets are stateless functions split into interaction (using known screen
rects synchronously during draw_ui) and rendering (using exact solved rects
during the single-pass layout commit). All Pyglet objects live in ui.cache.
"""

from typing import Any

from pyggy import graphics, prop

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]


def _default_radii(ui: Any, radii: Radii | None) -> Radii:
    """Return explicit radii or uniform corner_radius from the active theme."""
    if radii is not None:
        return radii
    r = float(ui.theme["corner_radius"])
    return (r, r, r, r)


def _inner_fill_radii(radii: Radii, ratio: float) -> Radii:
    """Adapt outer radii for an inset horizontal bar fill."""
    tl, tr, br, bl = radii
    right_ok = ratio >= 0.98
    return (
        max(0.0, tl - 1.0),
        max(0.0, tr - 1.0) if right_ok else 0.0,
        max(0.0, br - 1.0) if right_ok else 0.0,
        max(0.0, bl - 1.0),
    )


def _text_xy(
    rect: Rect,
    win_h: float,
    align: str,
    pad: float,
) -> tuple[float, float, str]:
    """Compute OpenGL (x, y) and anchor_x for a vertically centered label."""
    x, y, w, h = rect
    gl_y = win_h - y - h * 0.5
    if align == "center":
        return (x + w * 0.5, gl_y, "center")
    if align == "right":
        return (x + w - pad, gl_y, "right")
    return (x + pad, gl_y, "left")


def _normalize_items(
    items: list[Any] | tuple[Any, ...] | None,
) -> list[tuple[Any, str]]:
    """Normalize enum items to (value, display_label) pairs."""
    if not items:
        return []
    result: list[tuple[Any, str]] = []
    for item in items:
        if isinstance(item, tuple) and len(item) == 2:
            result.append((item[0], str(item[1])))
        else:
            result.append((item, str(item)))
    return result


def _split_ctrl_rect(
    rect: Rect,
    label: str,
    theme: dict[str, Any],
) -> tuple[Rect | None, Rect]:
    """Compute optional left label rect and right control rect."""
    if not label:
        return None, rect
    x, y, w, h = rect
    gap = theme["spacing"]
    factor = theme["split_factor"]
    lbl_w = max(40.0, (w - gap) * factor)
    ctrl_w = max(20.0, w - lbl_w - gap)
    return (x, y, lbl_w, h), (x + lbl_w + gap, y, ctrl_w, h)


def _radio_item_rect(
    rect: Rect,
    idx: int,
    count: int,
    border: float,
) -> Rect:
    """Compute Top-Left rect for a single expanded radio button."""
    x, y, w, h = rect
    step_w = (w + border * (count - 1)) / count
    bx = x + idx * (step_w - border)
    bw = (x + w - bx) if idx == count - 1 else step_w
    return (bx, y, bw, h)


def draw_label(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    text: str,
    align: str = "left",
    color: tuple[int, int, int, int] | None = None,
    order: int = graphics.LAYER_CONTENT,
) -> None:
    """Render a static single-line text label."""
    theme = ui.theme
    gx, gy, anchor_x = _text_xy(
        rect, ui.win_height, align, theme["text_padding"],
    )
    ui.cache.label(
        (widget_id, "lbl"),
        text,
        gx,
        gy,
        color or theme["text"],
        theme["font_name"],
        theme["font_size"],
        anchor_x,
        "center",
        order,
        parent=ui.current_clip,
    )


def draw_separator(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    line: bool = True,
) -> None:
    """Render an optional 1px horizontal divider centered inside rect."""
    if not line:
        return
    x, y, w, h = rect
    line_rect = (x, y + h * 0.5, w, 1.0)
    ui.cache.rect(
        (widget_id, "sep"),
        graphics.to_gl_rect(line_rect, ui.win_height),
        ui.theme["separator"],
        graphics.LAYER_WIDGET,
        parent=ui.current_clip,
    )


def draw_box_bg(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    depth: int = 0,
    bg_color: tuple[int, int, int, int] | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a container background card (box or panel body)."""
    theme = ui.theme
    order = graphics.LAYER_BOX + min(depth, 8)
    ui.cache.bordered_rect(
        (widget_id, "bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        bg_color or theme["box_bg"],
        theme["border"],
        theme["border_width"],
        order,
        parent=ui.current_clip,
        radii=_default_radii(ui, radii),
    )


def interact_click(ui: Any, widget_id: Any, rect: Rect | None) -> bool:
    """Evaluate click interaction against the widget's known screen rect."""
    if rect is None:
        return False
    hovered = ui.hit_test(rect)
    if hovered:
        ui.hot_id = widget_id
    return ui.handle_button_click(widget_id, hovered)


def render_panel_header(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    title: str,
    is_open: bool,
) -> None:
    """Render a collapsible panel header with an anti-aliased chevron."""
    theme = ui.theme
    hovered = ui.hit_test(rect)
    r = float(theme["corner_radius"])
    hdr_radii = (r, r, 0.0, 0.0) if is_open else (r, r, r, r)
    bg = theme["panel_header_hot"] if hovered else theme["panel_header"]
    ui.cache.bordered_rect(
        (widget_id, "hdr"),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme["border"],
        theme["border_width"],
        graphics.LAYER_WIDGET,
        parent=ui.current_clip,
        radii=hdr_radii,
    )

    x, y, w, h = rect
    cx = x + 13.0
    cy_gl = ui.win_height - y - h * 0.5
    ui.cache.chevron(
        (widget_id, "arr"),
        cx,
        cy_gl,
        6.5,
        "down" if is_open else "right",
        theme["text_muted"],
        graphics.LAYER_CONTENT,
        parent=ui.current_clip,
    )

    title_rect = (x + 21.0, y, max(1.0, w - 25.0), h)
    draw_label(ui, (widget_id, "title"), title_rect, title, align="left")


def render_button(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    text: str,
    active: bool = False,
    radii: Radii | None = None,
) -> None:
    """Render a push or toggle button."""
    theme = ui.theme
    hovered = ui.hit_test(rect)
    pressed = ui.active_id == widget_id and hovered

    if pressed or active:
        bg = theme["accent_hot"] if hovered and active else theme["accent"]
        fg = theme["text_on_accent"]
    elif hovered:
        bg = theme["widget_hot"]
        fg = theme["text"]
    else:
        bg = theme["widget_bg"]
        fg = theme["text"]

    order = graphics.LAYER_WIDGET + (1 if (pressed or active) else 0)
    ui.cache.bordered_rect(
        (widget_id, "bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme["border"],
        theme["border_width"],
        order,
        parent=ui.current_clip,
        radii=_default_radii(ui, radii),
    )
    draw_label(ui, widget_id, rect, text, align="center", color=fg)


def draw_progress_bar(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    value: float,
    text: str | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a read-only progress bar for a value in [0.0, 1.0]."""
    theme = ui.theme
    rad = _default_radii(ui, radii)
    clamped = max(0.0, min(1.0, float(value)))
    ui.cache.bordered_rect(
        (widget_id, "bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        theme["progress_bg"],
        theme["border"],
        theme["border_width"],
        graphics.LAYER_WIDGET,
        parent=ui.current_clip,
        radii=rad,
    )

    x, y, w, h = rect
    inner_w = max(0.0, (w - 2.0) * clamped)
    if inner_w > 0.5:
        fill_rect = (x + 1.0, y + 1.0, inner_w, max(1.0, h - 2.0))
        ui.cache.rect(
            (widget_id, "fill"),
            graphics.to_gl_rect(fill_rect, ui.win_height),
            theme["progress_fill"],
            graphics.LAYER_WIDGET_FG,
            parent=ui.current_clip,
            radii=_inner_fill_radii(rad, clamped),
        )

    caption = text if text is not None else f"{int(round(clamped * 100))}%"
    draw_label(
        ui, widget_id, rect, caption, align="center",
        color=theme["text_active"],
    )


def interact_prop_bool(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
) -> bool:
    """Toggle a boolean property if clicked."""
    if interact_click(ui, widget_id, rect):
        prop.set_prop(data, key, not bool(prop.get_prop(data, key)))
        return True
    return False


def render_prop_bool(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    widget: str,
    radii: Radii | None = None,
) -> None:
    """Render a boolean property as a toggle button or checkbox."""
    value = bool(prop.get_prop(data, key))
    if widget != "checkbox":
        render_button(ui, widget_id, rect, label, active=value, radii=radii)
        return

    theme = ui.theme
    hovered = ui.hit_test(rect)
    x, y, w, h = rect
    box_size = min(16.0, h - 4.0)
    box_y = y + (h - box_size) * 0.5
    box_rect = (x + 2.0, box_y, box_size, box_size)
    cb_r = min(3.0, float(theme["corner_radius"]))
    bg = theme["accent"] if value else (
        theme["input_hot"] if hovered else theme["input_bg"]
    )
    ui.cache.bordered_rect(
        (widget_id, "cb_bg"),
        graphics.to_gl_rect(box_rect, ui.win_height),
        bg,
        theme["border"],
        theme["border_width"],
        graphics.LAYER_WIDGET,
        parent=ui.current_clip,
        radii=(cb_r, cb_r, cb_r, cb_r),
    )

    if value:
        inner = 4.0
        mark_rect = (
            box_rect[0] + inner,
            box_rect[1] + inner,
            max(2.0, box_size - 2.0 * inner),
            max(2.0, box_size - 2.0 * inner),
        )
        ui.cache.rect(
            (widget_id, "cb_mark"),
            graphics.to_gl_rect(mark_rect, ui.win_height),
            theme["text_on_accent"],
            graphics.LAYER_WIDGET_FG,
            parent=ui.current_clip,
            radii=(1.5, 1.5, 1.5, 1.5),
        )

    if label:
        lbl_rect = (
            x + box_size + 6.0, y, max(1.0, w - box_size - 8.0), h,
        )
        draw_label(ui, (widget_id, "cb_lbl"), lbl_rect, label, align="left")


def render_prop_str(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    radii: Radii | None = None,
) -> None:
    """Render a single-line editable string field with persistent Caret."""
    theme = ui.theme
    lbl_rect, ctrl_rect = _split_ctrl_rect(rect, label, theme)
    if lbl_rect is not None:
        draw_label(
            ui,
            (widget_id, "prop_lbl"),
            lbl_rect,
            label,
            align="right",
            color=theme["text_muted"],
        )

    rad = _default_radii(ui, radii)
    hovered = ui.hit_test(ctrl_rect)
    if hovered:
        ui.hot_id = widget_id

    focused = ui.focused_id == widget_id
    bg = theme["input_hot"] if (hovered or focused) else theme["input_bg"]
    border_col = theme["focus_border"] if focused else theme["border"]
    order = graphics.LAYER_WIDGET + (2 if focused else 0)

    ui.cache.bordered_rect(
        (widget_id, "bg"),
        graphics.to_gl_rect(ctrl_rect, ui.win_height),
        bg,
        border_col,
        theme["border_width"],
        order,
        parent=ui.current_clip,
        radii=rad,
    )

    pad = theme["text_padding"]
    cx, cy, cw, ch = ctrl_rect
    inner_rect = (
        cx + pad,
        cy + 1.0,
        max(4.0, cw - 2.0 * pad),
        max(4.0, ch - 2.0),
    )
    bundle = ui.cache.text_input(
        (widget_id, "txt"),
        graphics.to_gl_rect(inner_rect, ui.win_height),
        theme,
        graphics.LAYER_CONTENT,
        multiline=False,
        parent=ui.current_clip,
    )

    current_text = str(prop.get_prop(data, key))
    doc = bundle["doc"]
    caret = bundle["caret"]

    if focused:
        ui.register_focused_editor(
            widget_id,
            bundle,
            ctrl_rect,
            on_change=lambda val: prop.set_prop(data, key, val),
            on_commit=None,
            multiline=False,
        )
        caret.visible = True
    else:
        caret.visible = False
        if doc.text != current_text or ui.force_sync:
            doc.text = current_text

    if hovered and ui.mouse_pressed:
        ui.focus_text_editor(
            widget_id,
            bundle,
            ctrl_rect,
            on_change=lambda val: prop.set_prop(data, key, val),
            on_commit=None,
            multiline=False,
            click_pos=(ui.mouse_x, ui.mouse_y),
        )


def interact_prop_number(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    is_int: bool,
    widget: str,
    min_val: int | float | None,
    max_val: int | float | None,
    step: int | float | None,
    precision: int,
) -> bool:
    """Process drag or click-to-type interactions for a numeric property."""
    if rect is None or ui.focused_id == widget_id:
        return ui.was_modified(widget_id)

    raw_val = prop.get_prop(data, key)
    value = int(round(raw_val)) if is_int else float(raw_val)
    hovered = ui.hit_test(rect)
    if hovered:
        ui.hot_id = widget_id

    if hovered and ui.mouse_pressed:
        ui.active_id = widget_id
        ui.drag_state = {
            "id": widget_id,
            "start_x": ui.mouse_x,
            "start_value": value,
            "moved": False,
        }

    is_dragging = (
        ui.active_id == widget_id
        and ui.drag_state is not None
        and ui.drag_state["id"] == widget_id
    )
    changed = False

    if is_dragging and ui.mouse_down:
        dx = ui.mouse_x - ui.drag_state["start_x"]
        if abs(dx) >= 3.0:
            ui.drag_state["moved"] = True
        if ui.drag_state["moved"]:
            new_val = _compute_drag_value(
                ui, rect, dx, ui.drag_state["start_value"],
                is_int, widget, min_val, max_val, step,
            )
            if new_val != value:
                prop.set_prop(data, key, new_val)
                changed = True

    if is_dragging and ui.mouse_released:
        was_click = not ui.drag_state["moved"]
        ui.active_id = None
        ui.drag_state = None
        if was_click:
            _enter_number_edit(
                ui, widget_id, rect, data, key, value, is_int,
                min_val, max_val, precision,
            )
    return changed


def render_prop_number(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    is_int: bool,
    widget: str,
    min_val: int | float | None = None,
    max_val: int | float | None = None,
    precision: int = 2,
    radii: Radii | None = None,
) -> None:
    """Render a Blender-style draggable number field or slider."""
    theme = ui.theme
    rad = _default_radii(ui, radii)

    if ui.focused_id == widget_id:
        _render_number_edit_mode(
            ui, widget_id, rect, data, key, is_int, min_val, max_val, rad,
        )
        return

    raw_val = prop.get_prop(data, key)
    value = int(round(raw_val)) if is_int else float(raw_val)
    hovered = ui.hit_test(rect)
    is_dragging = ui.active_id == widget_id

    bg = theme["widget_hot"] if (hovered or is_dragging) else (
        theme["widget_bg"]
    )
    ui.cache.bordered_rect(
        (widget_id, "bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme["border"],
        theme["border_width"],
        graphics.LAYER_WIDGET,
        parent=ui.current_clip,
        radii=rad,
    )

    if widget == "slider" and min_val is not None and max_val is not None:
        span = float(max_val - min_val)
        ratio = 0.0 if span <= 0.0 else (
            max(0.0, min(1.0, (float(value) - float(min_val)) / span))
        )
        x, y, w, h = rect
        fill_w = max(0.0, (w - 2.0) * ratio)
        if fill_w > 0.5:
            fill_rect = (x + 1.0, y + 1.0, fill_w, max(1.0, h - 2.0))
            ui.cache.rect(
                (widget_id, "fill"),
                graphics.to_gl_rect(fill_rect, ui.win_height),
                theme["slider_fill"],
                graphics.LAYER_WIDGET_FG,
                parent=ui.current_clip,
                radii=_inner_fill_radii(rad, ratio),
            )

    val_str = prop.format_number(value, is_int, precision)
    if label:
        draw_label(
            ui, (widget_id, "lbl"), rect, label, align="left",
            color=theme["text"],
        )
        draw_label(
            ui, (widget_id, "val"), rect, val_str, align="right",
            color=theme["text_active"],
        )
    else:
        draw_label(
            ui, (widget_id, "val"), rect, val_str, align="center",
            color=theme["text_active"],
        )


def _compute_drag_value(
    ui: Any,
    rect: Rect,
    dx: float,
    start_value: int | float,
    is_int: bool,
    widget: str,
    min_val: int | float | None,
    max_val: int | float | None,
    step: int | float | None,
) -> int | float:
    """Compute updated numeric value during a mouse drag."""
    fine = 0.1 if ui.shift_down else 1.0
    if widget == "slider" and min_val is not None and max_val is not None:
        x, _, w, _ = rect
        span = float(max_val - min_val)
        if ui.shift_down:
            raw = float(start_value) + (dx / max(1.0, w)) * span * 0.1
        else:
            ratio = max(0.0, min(1.0, (ui.mouse_x - x) / max(1.0, w)))
            raw = float(min_val) + ratio * span
    else:
        if step is not None:
            rate = float(step) * 0.25 * fine
        elif is_int:
            rate = 0.25 * fine
        else:
            rate = 0.02 * fine
        raw = float(start_value) + dx * rate

    if step is not None and step > 0 and not ui.shift_down:
        raw = round(raw / step) * step

    clamped = prop.clamp_value(raw, min_val, max_val)
    return int(round(clamped)) if is_int else float(clamped)


def _commit_number_text(
    text_val: str,
    data: Any,
    key: str,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
) -> None:
    """Parse and commit an edited numeric string back to data."""
    parsed = prop.parse_number(text_val, is_int, min_val, max_val)
    if parsed is not None:
        prop.set_prop(data, key, parsed)


def _enter_number_edit(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    value: int | float,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
    precision: int,
) -> None:
    """Switch a numeric field into keyboard text-entry mode."""
    theme = ui.theme
    pad = theme["text_padding"]
    x, y, w, h = rect
    inner_rect = (
        x + pad, y + 1.0, max(4.0, w - 2.0 * pad), max(4.0, h - 2.0),
    )
    bundle = ui.cache.text_input(
        (widget_id, "num_txt"),
        graphics.to_gl_rect(inner_rect, ui.win_height),
        theme,
        graphics.LAYER_CONTENT,
        multiline=False,
        parent=ui.current_clip,
    )
    bundle["doc"].text = prop.format_number(value, is_int, precision)

    def commit(raw: str) -> None:
        _commit_number_text(raw, data, key, is_int, min_val, max_val)

    ui.focus_text_editor(
        widget_id,
        bundle,
        rect,
        on_change=None,
        on_commit=commit,
        multiline=False,
        select_all=True,
    )


def _render_number_edit_mode(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
    radii: Radii,
) -> None:
    """Render an active keyboard-editing numeric field."""
    theme = ui.theme
    ui.cache.bordered_rect(
        (widget_id, "bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        theme["input_hot"],
        theme["focus_border"],
        theme["border_width"],
        graphics.LAYER_WIDGET + 2,
        parent=ui.current_clip,
        radii=radii,
    )
    pad = theme["text_padding"]
    x, y, w, h = rect
    inner_rect = (
        x + pad, y + 1.0, max(4.0, w - 2.0 * pad), max(4.0, h - 2.0),
    )
    bundle = ui.cache.text_input(
        (widget_id, "num_txt"),
        graphics.to_gl_rect(inner_rect, ui.win_height),
        theme,
        graphics.LAYER_CONTENT,
        multiline=False,
        parent=ui.current_clip,
    )
    bundle["caret"].visible = True

    def commit(raw: str) -> None:
        _commit_number_text(raw, data, key, is_int, min_val, max_val)

    ui.register_focused_editor(
        widget_id,
        bundle,
        rect,
        on_change=None,
        on_commit=commit,
        multiline=False,
    )


def interact_prop_enum(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    label: str,
    items: list[Any] | tuple[Any, ...] | None,
    expand: bool = False,
) -> bool:
    """Process radio or dropdown clicks for an enum property."""
    norm = _normalize_items(items)
    if not norm or rect is None:
        return ui.was_modified(widget_id)
    _, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)

    if expand:
        current = prop.get_prop(data, key)
        border = float(ui.theme["border_width"])
        count = len(norm)
        for idx, (item_val, _) in enumerate(norm):
            btn_rect = _radio_item_rect(ctrl_rect, idx, count, border)
            if interact_click(ui, (widget_id, "radio", idx), btn_rect):
                if current != item_val:
                    prop.set_prop(data, key, item_val)
                    return True
        return False

    is_open = (
        ui.open_dropdown is not None
        and ui.open_dropdown["id"] == widget_id
    )
    if interact_click(ui, widget_id, ctrl_rect):
        if is_open:
            ui.close_dropdown()
        else:
            ui.open_dropdown = {
                "id": widget_id,
                "rect": ctrl_rect,
                "data": data,
                "key": key,
                "items": norm,
            }
    return ui.was_modified(widget_id)


def render_prop_enum(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    items: list[Any] | tuple[Any, ...] | None,
    expand: bool = False,
    radii: Radii | None = None,
) -> None:
    """Render an enum property as expanded radio buttons or a dropdown."""
    norm = _normalize_items(items)
    if not norm:
        return
    lbl_rect, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)
    if lbl_rect is not None:
        draw_label(
            ui,
            (widget_id, "prop_lbl"),
            lbl_rect,
            label,
            align="right",
            color=ui.theme["text_muted"],
        )

    rad = _default_radii(ui, radii)
    if expand:
        _render_enum_radio(ui, widget_id, ctrl_rect, data, key, norm, rad)
    else:
        _render_enum_dropdown(ui, widget_id, ctrl_rect, data, key, norm, rad)


def _render_enum_radio(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str]],
    radii: Radii,
) -> None:
    """Render joined horizontal radio buttons with Blender-style corners."""
    current = prop.get_prop(data, key)
    count = len(items)
    border = float(ui.theme["border_width"])
    tl, tr, br, bl = radii
    for idx, (item_val, item_lbl) in enumerate(items):
        btn_rect = _radio_item_rect(rect, idx, count, border)
        first = idx == 0
        last = idx == count - 1
        btn_radii = (
            tl if first else 0.0,
            tr if last else 0.0,
            br if last else 0.0,
            bl if first else 0.0,
        )
        render_button(
            ui,
            (widget_id, "radio", idx),
            btn_rect,
            item_lbl,
            active=(current == item_val),
            radii=btn_radii,
        )


def _render_enum_dropdown(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str]],
    radii: Radii,
) -> None:
    """Render a dropdown button and keep its overlay anchor rect in sync."""
    theme = ui.theme
    hovered = ui.hit_test(rect)
    is_open = (
        ui.open_dropdown is not None
        and ui.open_dropdown["id"] == widget_id
    )
    if is_open:
        ui.open_dropdown["rect"] = rect
        ui.open_dropdown["items"] = items

    bg = theme["accent"] if is_open else (
        theme["widget_hot"] if hovered else theme["widget_bg"]
    )
    fg = theme["text_on_accent"] if is_open else theme["text"]
    ui.cache.bordered_rect(
        (widget_id, "dd_bg"),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme["focus_border"] if is_open else theme["border"],
        theme["border_width"],
        graphics.LAYER_WIDGET + (1 if is_open else 0),
        parent=ui.current_clip,
        radii=radii,
    )

    current = prop.get_prop(data, key)
    display = str(current)
    for item_val, item_lbl in items:
        if item_val == current:
            display = item_lbl
            break

    x, y, w, h = rect
    lbl_rect = (x, y, max(1.0, w - 18.0), h)
    draw_label(
        ui, (widget_id, "dd_lbl"), lbl_rect, display, align="left", color=fg,
    )

    cx = x + w - 12.0
    cy_gl = ui.win_height - y - h * 0.5
    ui.cache.chevron(
        (widget_id, "dd_arr"),
        cx,
        cy_gl,
        6.0,
        "down",
        theme["text_on_accent"] if is_open else theme["text_muted"],
        graphics.LAYER_CONTENT,
        parent=ui.current_clip,
    )


def draw_dropdown_overlay(ui: Any) -> None:
    """Render the active dropdown menu on top of all widgets."""
    dd = ui.open_dropdown
    if dd is None:
        return

    theme = ui.theme
    items = dd["items"]
    bx, by, bw, bh = dd["rect"]
    row_h = theme["row_height"]
    menu_h = len(items) * row_h + 4.0
    menu_y = by + bh + 2.0
    if menu_y + menu_h > ui.win_height - 4.0 and by - menu_h - 2.0 >= 4.0:
        menu_y = by - menu_h - 2.0

    menu_rect = (bx, menu_y, bw, menu_h)
    ui.overlay_rect = menu_rect

    if ui.mouse_pressed and not ui.point_in_rect(menu_rect):
        if not ui.point_in_rect(dd["rect"]):
            ui.close_dropdown()
            return

    dd_id = dd["id"]
    r = float(theme["corner_radius"])
    ui.cache.bordered_rect(
        (dd_id, "ov_bg"),
        graphics.to_gl_rect(menu_rect, ui.win_height),
        theme["overlay_bg"],
        theme["overlay_border"],
        theme["border_width"],
        graphics.LAYER_OVERLAY_BG,
        parent=None,
        radii=(r, r, r, r),
    )

    current = prop.get_prop(dd["data"], dd["key"])
    item_r = max(0.0, r - 1.0)
    for idx, (item_val, item_lbl) in enumerate(items):
        iy = menu_y + 2.0 + idx * row_h
        item_rect = (bx + 2.0, iy, max(1.0, bw - 4.0), row_h)
        hovered = ui.point_in_rect(item_rect)
        selected = item_val == current

        if hovered or selected:
            col = theme["overlay_hot"] if hovered else theme["widget_bg"]
            ui.cache.rect(
                (dd_id, "ov_item", idx),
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

        draw_label(
            ui,
            (dd_id, "ov_lbl", idx),
            item_rect,
            item_lbl,
            align="left",
            color=lbl_col,
            order=graphics.LAYER_OVERLAY_CONTENT,
        )

        if hovered and ui.mouse_pressed:
            if current != item_val:
                prop.set_prop(dd["data"], dd["key"], item_val)
                ui.mark_modified(dd_id)
            ui.close_dropdown()
            return
