"""Immediate-mode widget interaction and rendering functions.

Widgets are stateless functions split into interaction (using known screen
rects synchronously during draw_ui) and rendering (using exact solved rects
during the single-pass layout commit). All Pyglet objects live in ui.cache.
"""

from typing import Any

from pyggy import common as graphics, overlays, prop

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]

draw_menu_overlay = overlays.draw_menu_overlay
draw_tooltip_overlay = overlays.draw_tooltip_overlay

_VEC_AXES = ('X', 'Y', 'Z', 'W')
_COLOR_CHANNELS = ('R', 'G', 'B', 'A')


def _default_radii(ui: Any, radii: Radii | None) -> Radii:
    """Return explicit radii or uniform corner_radius from the active theme."""
    if radii is not None:
        return radii
    r = float(ui.theme['corner_radius'])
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
    if align == 'center':
        return (x + w * 0.5, gl_y, 'center')
    if align == 'right':
        return (x + w - pad, gl_y, 'right')
    return (x + pad, gl_y, 'left')


def normalize_items(
    items: list[Any] | tuple[Any, ...] | None,
) -> list[tuple[Any, str]]:
    """Normalize enum or menu items to (value, display_label) pairs."""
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
    gap = theme['spacing']
    factor = theme['split_factor']
    lbl_w = max(40.0, (w - gap) * factor)
    ctrl_w = max(20.0, w - lbl_w - gap)
    return (x, y, lbl_w, h), (x + lbl_w + gap, y, ctrl_w, h)


def _joined_sub_rect(
    rect: Rect,
    idx: int,
    count: int,
    border: float,
) -> Rect:
    """Compute Top-Left rect for a horizontally joined aligned sub-item."""
    x, y, w, h = rect
    step_w = (w + border * (count - 1)) / count
    bx = x + idx * (step_w - border)
    bw = (x + w - bx) if idx == count - 1 else step_w
    return (bx, y, bw, h)


def _joined_sub_radii(radii: Radii, idx: int, count: int) -> Radii:
    """Compute corner radii for index idx inside a horizontal aligned group."""
    tl, tr, br, bl = radii
    first = idx == 0
    last = idx == count - 1
    return (
        tl if first else 0.0,
        tr if last else 0.0,
        br if last else 0.0,
        bl if first else 0.0,
    )


def draw_label(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    text: str,
    align: str = 'left',
    color: tuple[int, int, int, int] | None = None,
    order: int | None = None,
) -> None:
    """Render a static single-line text label."""
    theme = ui.theme
    gx, gy, anchor_x = _text_xy(
        rect, ui.win_height, align, theme['text_padding'],
    )
    layer = ui.layer(graphics.LAYER_CONTENT) if order is None else order
    ui.cache.label(
        (widget_id, 'lbl'),
        text,
        gx,
        gy,
        color or theme['text'],
        theme['font_name'],
        theme['font_size'],
        anchor_x,
        'center',
        layer,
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
        (widget_id, 'sep'),
        graphics.to_gl_rect(line_rect, ui.win_height),
        ui.theme['separator'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
    )


def draw_box_bg(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    depth: int = 0,
    bg_color: tuple[int, int, int, int] | None = None,
    radii: Radii | None = None,
    border: float | None = None,
    border_color: tuple[int, int, int, int] | None = None,
) -> None:
    """Render a container background card (box, frame, popup, or panel)."""
    theme = ui.theme
    order = ui.layer(graphics.LAYER_BOX + min(depth, 8))
    bw = theme['border_width'] if border is None else border
    ui.cache.bordered_rect(
        (widget_id, 'bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        bg_color or theme['box_bg'],
        border_color or theme['border'],
        bw,
        order,
        parent=ui.current_clip,
        radii=_default_radii(ui, radii),
    )


def interact_click(ui: Any, widget_id: Any, rect: Rect | None) -> bool:
    """Evaluate click interaction against the widget's known screen rect."""
    if rect is None:
        return False
    hovered = ui.hit_test(rect, widget_id)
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
    hovered = ui.hit_test(rect, widget_id)
    r = float(theme['corner_radius'])
    hdr_radii = (r, r, 0.0, 0.0) if is_open else (r, r, r, r)
    bg = theme['panel_header_hot'] if hovered else theme['panel_header']
    ui.cache.bordered_rect(
        (widget_id, 'hdr'),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=hdr_radii,
    )

    x, y, w, h = rect
    cx = x + 13.0
    cy_gl = ui.win_height - y - h * 0.5
    ui.cache.chevron(
        (widget_id, 'arr'),
        cx,
        cy_gl,
        6.5,
        'down' if is_open else 'right',
        theme['text_muted'],
        ui.layer(graphics.LAYER_CONTENT),
        parent=ui.current_clip,
    )

    title_rect = (x + 21.0, y, max(1.0, w - 25.0), h)
    draw_label(ui, (widget_id, 'title'), title_rect, title, align='left')


def render_button(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    text: str,
    active: bool = False,
    radii: Radii | None = None,
    focused: bool = False,
) -> None:
    """Render a push or toggle button."""
    theme = ui.theme
    hovered = ui.hit_test(rect, widget_id)
    pressed = ui.active_id == widget_id and hovered

    if pressed or active:
        bg = theme['accent_hot'] if hovered and active else theme['accent']
        fg = theme['text_on_accent']
    elif hovered:
        bg = theme['widget_hot']
        fg = theme['text']
    else:
        bg = theme['widget_bg']
        fg = theme['text']

    order = ui.layer(
        graphics.LAYER_WIDGET
        + (2 if focused else (1 if (pressed or active) else 0)),
    )
    ui.cache.bordered_rect(
        (widget_id, 'bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme['focus_border'] if focused else theme['border'],
        theme['border_width'],
        order,
        parent=ui.current_clip,
        radii=_default_radii(ui, radii),
    )
    draw_label(ui, widget_id, rect, text, align='center', color=fg)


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
        (widget_id, 'bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        theme['progress_bg'],
        theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    x, y, w, h = rect
    inner_w = max(0.0, (w - 2.0) * clamped)
    if inner_w > 0.5:
        fill_rect = (x + 1.0, y + 1.0, inner_w, max(1.0, h - 2.0))
        ui.cache.rect(
            (widget_id, 'fill'),
            graphics.to_gl_rect(fill_rect, ui.win_height),
            theme['progress_fill'],
            ui.layer(graphics.LAYER_WIDGET_FG),
            parent=ui.current_clip,
            radii=_inner_fill_radii(rad, clamped),
        )

    caption = text if text is not None else f'{int(round(clamped * 100))}%'
    draw_label(
        ui, widget_id, rect, caption, align='center',
        color=theme['text_active'],
    )


def interact_prop_bool(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
) -> bool:
    """Toggle a boolean property on click or focused Space/Enter."""
    if ui.focused_id == widget_id and not ui.disabled and (
        ui.consume_key(graphics.KEY_SPACE)
        or ui.consume_key(graphics.KEY_ENTER)
    ):
        prop.set_prop(data, key, not bool(prop.get_prop(data, key)))
        ui.mark_modified(widget_id)
        return True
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
    if ui.focused_id == widget_id and ui.disabled:
        ui.clear_focus(commit=False)
    if not ui.disabled:
        ui.register_focusable(
            widget_id, lambda: ui.focus_widget(widget_id),
        )
    focused = ui.focused_id == widget_id
    value = bool(prop.get_prop(data, key))
    if widget != 'checkbox':
        render_button(
            ui, widget_id, rect, label, active=value,
            radii=radii, focused=focused,
        )
        return

    theme = ui.theme
    hovered = ui.hit_test(rect, widget_id)
    x, y, w, h = rect
    box_size = min(16.0, h - 4.0)
    box_y = y + (h - box_size) * 0.5
    box_rect = (x + 2.0, box_y, box_size, box_size)
    cb_r = min(3.0, float(theme['corner_radius']))
    bg = theme['accent'] if value else (
        theme['input_hot'] if hovered else theme['input_bg']
    )
    ui.cache.bordered_rect(
        (widget_id, 'cb_bg'),
        graphics.to_gl_rect(box_rect, ui.win_height),
        bg,
        theme['focus_border'] if focused else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET + (2 if focused else 0)),
        parent=ui.current_clip,
        radii=(cb_r, cb_r, cb_r, cb_r),
    )

    if value:
        cx = box_rect[0] + box_size * 0.5
        cy_gl = ui.win_height - (box_rect[1] + box_size * 0.5)
        ui.cache.chevron(
            (widget_id, 'cb_mark'),
            cx,
            cy_gl,
            box_size * 0.58,
            'check',
            theme['text_on_accent'],
            ui.layer(graphics.LAYER_WIDGET_FG),
            thickness=1.05,
            parent=ui.current_clip,
        )

    if label:
        lbl_rect = (
            x + box_size + 6.0, y, max(1.0, w - box_size - 8.0), h,
        )
        draw_label(ui, (widget_id, 'cb_lbl'), lbl_rect, label, align='left')


def _render_text_box(
    ui: Any,
    widget_id: Any,
    ctrl_rect: Rect,
    data: Any,
    key: str,
    multiline: bool,
    radii: Radii,
    placeholder: str = '',
) -> None:
    """Shared persistent IncrementalTextLayout + Caret renderer."""
    theme = ui.theme
    hovered = ui.hit_test(ctrl_rect, widget_id)
    if hovered:
        ui.hot_id = widget_id
        ui.set_cursor('text')

    focused = ui.focused_id == widget_id
    if focused and ui.disabled:
        ui.clear_focus(commit=True)
        focused = False
    bg = theme['input_hot'] if (hovered or focused) else theme['input_bg']
    border_col = theme['focus_border'] if focused else theme['border']
    order = ui.layer(graphics.LAYER_WIDGET + (2 if focused else 0))

    ui.cache.bordered_rect(
        (widget_id, 'bg'),
        graphics.to_gl_rect(ctrl_rect, ui.win_height),
        bg,
        border_col,
        theme['border_width'],
        order,
        parent=ui.current_clip,
        radii=radii,
    )

    pad = theme['text_padding']
    vpad = 4.0 if multiline else 1.0
    cx, cy, cw, ch = ctrl_rect
    inner_rect = (
        cx + pad,
        cy + vpad,
        max(4.0, cw - 2.0 * pad),
        max(4.0, ch - 2.0 * vpad),
    )
    bundle = ui.cache.text_input(
        (widget_id, 'txt'),
        graphics.to_gl_rect(inner_rect, ui.win_height),
        theme,
        ui.layer(graphics.LAYER_CONTENT),
        multiline=multiline,
        parent=ui.current_clip,
    )

    current_text = str(prop.get_prop(data, key))
    doc = bundle['doc']
    caret = bundle['caret']

    if focused:
        ui.register_focused_editor(
            widget_id,
            bundle,
            ctrl_rect,
            on_change=lambda val: prop.set_prop(data, key, val),
            on_commit=None,
            multiline=multiline,
        )
        caret.visible = True
    else:
        caret.visible = False
        if doc.text != current_text or ui.force_sync:
            doc.text = current_text

    if not ui.disabled:
        ui.register_focusable(
            widget_id,
            lambda: ui.focus_text_editor(
                widget_id,
                bundle,
                ctrl_rect,
                on_change=lambda val: prop.set_prop(data, key, val),
                on_commit=None,
                multiline=multiline,
                select_all=not multiline,
            ),
        )

    if hovered and ui.mouse_pressed:
        ui.focus_text_editor(
            widget_id,
            bundle,
            ctrl_rect,
            on_change=lambda val: prop.set_prop(data, key, val),
            on_commit=None,
            multiline=multiline,
            click_pos=(ui.mouse_x, ui.mouse_y),
        )

    active_text = doc.text if focused else current_text
    if placeholder and not active_text:
        mr, mg, mb, ma = theme['text_muted']
        ph_col = (mr, mg, mb, int(round(ma * 0.68)))
        if multiline:
            ph_y = ui.win_height - (cy + vpad)
            ph_ay = 'top'
        else:
            ph_y = ui.win_height - (cy + ch * 0.5)
            ph_ay = 'center'
        ui.cache.label(
            (widget_id, 'ph'),
            placeholder,
            cx + pad,
            ph_y,
            ph_col,
            theme['font_name'],
            theme['font_size'],
            'left',
            ph_ay,
            ui.layer(graphics.LAYER_CONTENT),
            parent=ui.current_clip,
        )

    # Subtle vertical scroll indicator when multiline text overflows
    if multiline:
        txt_lay = bundle['layout']
        content_h = float(getattr(txt_lay, 'content_height', 0))
        view_h = float(getattr(txt_lay, 'height', 1))
        if content_h > view_h + 2.0:
            sb_w = 4.0
            track_h = max(8.0, ch - 8.0)
            thumb_h = max(14.0, track_h * (view_h / content_h))
            max_vy = max(1.0, content_h - view_h)
            ratio = max(0.0, min(1.0, -float(txt_lay.view_y) / max_vy))
            thumb_y = cy + 4.0 + ratio * max(0.0, track_h - thumb_h)
            ind_rect = (cx + cw - sb_w - 3.0, thumb_y, sb_w, thumb_h)
            ui.cache.rect(
                (widget_id, 'ta_sb'),
                graphics.to_gl_rect(ind_rect, ui.win_height),
                theme['scrollbar_thumb'],
                ui.layer(graphics.LAYER_CONTENT),
                parent=ui.current_clip,
                radii=(2.0, 2.0, 2.0, 2.0),
            )


def render_prop_str(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    radii: Radii | None = None,
    placeholder: str = '',
) -> None:
    """Render a single-line editable string field with persistent Caret."""
    theme = ui.theme
    lbl_rect, ctrl_rect = _split_ctrl_rect(rect, label, theme)
    if lbl_rect is not None:
        draw_label(
            ui,
            (widget_id, 'prop_lbl'),
            lbl_rect,
            label,
            align='right',
            color=theme['text_muted'],
        )
    _render_text_box(
        ui,
        widget_id,
        ctrl_rect,
        data,
        key,
        False,
        _default_radii(ui, radii),
        placeholder=placeholder,
    )


def render_prop_text_area(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    radii: Radii | None = None,
    placeholder: str = '',
) -> None:
    """Render a multi-line editable text area with optional top label."""
    x, y, w, h = rect
    ctrl_rect = rect
    if label:
        lbl_h = 18.0
        draw_label(
            ui,
            (widget_id, 'prop_lbl'),
            (x, y, w, lbl_h),
            label,
            align='left',
            color=ui.theme['text_muted'],
        )
        ctrl_rect = (x, y + lbl_h + 2.0, w, max(24.0, h - lbl_h - 2.0))
    _render_text_box(
        ui,
        widget_id,
        ctrl_rect,
        data,
        key,
        True,
        _default_radii(ui, radii),
        placeholder=placeholder,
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
    hovered = ui.hit_test(rect, widget_id)
    if hovered:
        ui.hot_id = widget_id

    if hovered and ui.mouse_pressed:
        ui.active_id = widget_id
        ui.drag_state = {
            'id': widget_id,
            'start_x': ui.mouse_x,
            'start_value': value,
            'moved': False,
        }

    is_dragging = (
        ui.active_id == widget_id
        and ui.drag_state is not None
        and ui.drag_state['id'] == widget_id
    )
    changed = False

    if is_dragging and ui.mouse_down:
        dx = ui.mouse_x - ui.drag_state['start_x']
        if abs(dx) >= 3.0:
            ui.drag_state['moved'] = True
        if ui.drag_state['moved']:
            new_val = _compute_drag_value(
                ui, rect, dx, ui.drag_state['start_value'],
                is_int, widget, min_val, max_val, step,
            )
            if new_val != value:
                prop.set_prop(data, key, new_val)
                changed = True

    if is_dragging and ui.mouse_released:
        was_click = not ui.drag_state['moved']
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

    if ui.focused_id == widget_id and ui.disabled:
        ui.clear_focus(commit=True)

    raw_val = prop.get_prop(data, key)
    value = int(round(raw_val)) if is_int else float(raw_val)
    if not ui.disabled:
        ui.register_focusable(
            widget_id,
            lambda: _enter_number_edit(
                ui, widget_id, rect, data, key, value, is_int,
                min_val, max_val, precision,
            ),
        )

    if ui.focused_id == widget_id:
        if ui.hit_test(rect, widget_id):
            ui.set_cursor('text')
        _render_number_edit_mode(
            ui, widget_id, rect, data, key, is_int, min_val, max_val, rad,
        )
        return

    hovered = ui.hit_test(rect, widget_id)
    is_dragging = ui.active_id == widget_id
    if hovered or is_dragging:
        ui.set_cursor('size_ew')

    bg = theme['widget_hot'] if (hovered or is_dragging) else (
        theme['widget_bg']
    )
    ui.cache.bordered_rect(
        (widget_id, 'bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    if widget == 'slider' and min_val is not None and max_val is not None:
        span = float(max_val - min_val)
        ratio = 0.0 if span <= 0.0 else (
            max(0.0, min(1.0, (float(value) - float(min_val)) / span))
        )
        x, y, w, h = rect
        fill_w = max(0.0, (w - 2.0) * ratio)
        if fill_w > 0.5:
            fill_rect = (x + 1.0, y + 1.0, fill_w, max(1.0, h - 2.0))
            ui.cache.rect(
                (widget_id, 'fill'),
                graphics.to_gl_rect(fill_rect, ui.win_height),
                theme['slider_fill'],
                ui.layer(graphics.LAYER_WIDGET_FG),
                parent=ui.current_clip,
                radii=_inner_fill_radii(rad, ratio),
            )

    val_str = prop.format_number(value, is_int, precision)
    if label:
        draw_label(
            ui, (widget_id, 'lbl'), rect, label, align='left',
            color=theme['text'],
        )
        draw_label(
            ui, (widget_id, 'val'), rect, val_str, align='right',
            color=theme['text_active'],
        )
    else:
        draw_label(
            ui, (widget_id, 'val'), rect, val_str, align='center',
            color=theme['text_active'],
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
    if widget == 'slider' and min_val is not None and max_val is not None:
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
    pad = theme['text_padding']
    x, y, w, h = rect
    inner_rect = (
        x + pad, y + 1.0, max(4.0, w - 2.0 * pad), max(4.0, h - 2.0),
    )
    bundle = ui.cache.text_input(
        (widget_id, 'num_txt'),
        graphics.to_gl_rect(inner_rect, ui.win_height),
        theme,
        ui.layer(graphics.LAYER_CONTENT),
        multiline=False,
        parent=ui.current_clip,
    )
    bundle['doc'].text = prop.format_number(value, is_int, precision)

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
        (widget_id, 'bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        theme['input_hot'],
        theme['focus_border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET + 2),
        parent=ui.current_clip,
        radii=radii,
    )
    pad = theme['text_padding']
    x, y, w, h = rect
    inner_rect = (
        x + pad, y + 1.0, max(4.0, w - 2.0 * pad), max(4.0, h - 2.0),
    )
    bundle = ui.cache.text_input(
        (widget_id, 'num_txt'),
        graphics.to_gl_rect(inner_rect, ui.win_height),
        theme,
        ui.layer(graphics.LAYER_CONTENT),
        multiline=False,
        parent=ui.current_clip,
    )
    bundle['caret'].visible = True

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


class _SeqSlot:
    """Tiny proxy exposing seq[idx] via get_prop/set_prop with a stable ID."""

    def __init__(self, data: Any, key: str, idx: int) -> None:
        self._data = data
        self._key = key
        self._idx = idx
        self.prop_id = (id(data), key, idx)

    @property
    def val(self) -> float:
        return float(prop.get_prop(self._data, self._key)[self._idx])

    @val.setter
    def val(self, value: float) -> None:
        seq = prop.get_prop(self._data, self._key)
        updated = list(seq)
        updated[self._idx] = float(value)
        prop.set_prop(
            self._data,
            self._key,
            tuple(updated) if isinstance(seq, tuple) else updated,
        )


def interact_prop_vec(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    label: str,
    min_val: int | float | None,
    max_val: int | float | None,
    step: int | float | None,
    precision: int,
) -> bool:
    """Process drag/click interactions on joined 2-4 float vector fields."""
    if rect is None:
        return False
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    _, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)
    border = float(ui.theme['border_width'])
    changed = False
    for idx in range(count):
        sub_id = (widget_id, 'vec', idx)
        sub_rect = _joined_sub_rect(ctrl_rect, idx, count, border)
        slot = _SeqSlot(data, key, idx)
        if interact_prop_number(
            ui, sub_id, sub_rect, slot, 'val', False, 'float',
            min_val, max_val, step, precision,
        ):
            changed = True
    return changed


def render_prop_vec(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    min_val: int | float | None = None,
    max_val: int | float | None = None,
    precision: int = 2,
    radii: Radii | None = None,
) -> None:
    """Render 2-4 joined draggable float fields (Blender vector style)."""
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    lbl_rect, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)
    if lbl_rect is not None:
        draw_label(
            ui,
            (widget_id, 'prop_lbl'),
            lbl_rect,
            label,
            align='right',
            color=ui.theme['text_muted'],
        )

    rad = _default_radii(ui, radii)
    border = float(ui.theme['border_width'])
    for idx in range(count):
        sub_id = (widget_id, 'vec', idx)
        sub_rect = _joined_sub_rect(ctrl_rect, idx, count, border)
        ui.store_rect(sub_id, sub_rect)
        sub_radii = _joined_sub_radii(rad, idx, count)
        axis_lbl = _VEC_AXES[idx] if sub_rect[2] >= 54.0 else ''
        slot = _SeqSlot(data, key, idx)
        render_prop_number(
            ui, sub_id, sub_rect, slot, 'val', axis_lbl, False, 'float',
            min_val=min_val, max_val=max_val, precision=precision,
            radii=sub_radii,
        )


def _rgba_from_floats(seq: list[Any] | tuple[Any, ...]) -> tuple[int, ...]:
    """Convert 3 or 4 floats in [0.0, 1.0] into an RGBA 0-255 tuple."""
    r = int(round(max(0.0, min(1.0, float(seq[0]))) * 255))
    g = int(round(max(0.0, min(1.0, float(seq[1]))) * 255))
    b = int(round(max(0.0, min(1.0, float(seq[2]))) * 255))
    a = (
        int(round(max(0.0, min(1.0, float(seq[3]))) * 255))
        if len(seq) >= 4
        else 255
    )
    return (r, g, b, a)


def interact_prop_color(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    label: str,
    expand: bool,
) -> bool:
    """Handle color swatch popup toggle or inline RGB/RGBA slider edits."""
    if rect is None:
        return False
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    theme = ui.theme
    row_h = float(theme['row_height'])
    border = float(theme['border_width'])
    x, y, w, _ = rect

    if not expand:
        _, ctrl_rect = _split_ctrl_rect((x, y, w, row_h), label, theme)
        pop_id = (widget_id, 'color_pop')
        if interact_click(ui, widget_id, ctrl_rect):
            if ui.is_popup_open(pop_id):
                ui.close_popup()
            else:
                ui.open_popup_at(
                    pop_id, pos=(ctrl_rect[0], ctrl_rect[1] + row_h + 4.0),
                )
        return ui.was_modified(widget_id)

    changed = False
    for idx in range(count):
        sy = y + row_h + 4.0 + idx * (row_h - border)
        sub_id = (widget_id, 'col', idx)
        slot = _SeqSlot(data, key, idx)
        if interact_prop_number(
            ui, sub_id, (x, sy, w, row_h), slot, 'val', False, 'slider',
            0.0, 1.0, 0.01, 2,
        ):
            changed = True
    return changed


def render_prop_color(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    expand: bool = False,
    radii: Radii | None = None,
) -> None:
    """Render a color swatch preview with optional inline RGB/RGBA sliders."""
    theme = ui.theme
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    rgba = _rgba_from_floats(seq)
    row_h = float(theme['row_height'])
    border = float(theme['border_width'])
    x, y, w, _ = rect
    top_rect = (x, y, w, row_h)
    lbl_rect, ctrl_rect = _split_ctrl_rect(top_rect, label, theme)

    if lbl_rect is not None:
        draw_label(
            ui,
            (widget_id, 'prop_lbl'),
            lbl_rect,
            label,
            align='right',
            color=theme['text_muted'],
        )

    rad = _default_radii(ui, radii)
    hovered = ui.hit_test(ctrl_rect, widget_id)
    ui.cache.bordered_rect(
        (widget_id, 'swatch'),
        graphics.to_gl_rect(ctrl_rect, ui.win_height),
        (rgba[0], rgba[1], rgba[2], 255),
        theme['focus_border'] if hovered else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )
    if count >= 4:
        ax, ay, aw, ah = ctrl_rect
        bar_h = 3.0
        alpha_w = max(1.0, (aw - 2.0) * max(0.0, min(1.0, float(seq[3]))))
        ui.cache.rect(
            (widget_id, 'alpha'),
            graphics.to_gl_rect(
                (ax + 1.0, ay + ah - bar_h - 1.0, alpha_w, bar_h),
                ui.win_height,
            ),
            (235, 235, 235, 255),
            ui.layer(graphics.LAYER_WIDGET_FG),
            parent=ui.current_clip,
        )

    if not expand:
        return

    r = float(theme['corner_radius'])
    for idx in range(count):
        sy = y + row_h + 4.0 + idx * (row_h - border)
        sub_id = (widget_id, 'col', idx)
        ui.store_rect(sub_id, (x, sy, w, row_h))
        first = idx == 0
        last = idx == count - 1
        sub_rad = (
            r if first else 0.0,
            r if first else 0.0,
            r if last else 0.0,
            r if last else 0.0,
        )
        slot = _SeqSlot(data, key, idx)
        render_prop_number(
            ui, sub_id, (x, sy, w, row_h), slot, 'val',
            _COLOR_CHANNELS[idx], False, 'slider',
            min_val=0.0, max_val=1.0, precision=2, radii=sub_rad,
        )


def build_color_popup(
    popup_layout: Any,
    data: Any,
    key: str,
) -> None:
    """Populate a floating color picker popup with RGB/RGBA sliders."""
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    rgba = _rgba_from_floats(seq)
    hex_str = f'#{rgba[0]:02X}{rgba[1]:02X}{rgba[2]:02X}'
    if count >= 4:
        hex_str += f'{rgba[3]:02X}'

    popup_layout.label(f'Color  {hex_str}', muted=True, height=18.0)
    col = popup_layout.column(align=True)
    for idx in range(count):
        slot = _SeqSlot(data, key, idx)
        col.prop(
            slot,
            'val',
            label=_COLOR_CHANNELS[idx],
            widget='slider',
            min_val=0.0,
            max_val=1.0,
            step=0.01,
            precision=2,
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
    """Process radio or dropdown clicks and keyboard focus for an enum."""
    norm = normalize_items(items)
    if not norm or rect is None:
        return ui.was_modified(widget_id)
    _, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)

    if ui.focused_id == widget_id and not ui.disabled and ui.open_menu is None:
        current = prop.get_prop(data, key)
        values = [val for val, _ in norm]
        cur_idx = values.index(current) if current in values else 0
        if ui.consume_key(graphics.KEY_LEFT) or ui.consume_key(
            graphics.KEY_UP,
        ):
            nxt = values[(cur_idx - 1) % len(values)]
            if nxt != current:
                prop.set_prop(data, key, nxt)
                ui.mark_modified(widget_id)
                return True
        elif ui.consume_key(graphics.KEY_RIGHT) or ui.consume_key(
            graphics.KEY_DOWN,
        ):
            nxt = values[(cur_idx + 1) % len(values)]
            if nxt != current:
                prop.set_prop(data, key, nxt)
                ui.mark_modified(widget_id)
                return True
        elif not expand and (
            ui.consume_key(graphics.KEY_SPACE)
            or ui.consume_key(graphics.KEY_ENTER)
        ):
            is_open_kb = (
                ui.open_menu is not None
                and ui.open_menu['kind'] == 'dropdown'
                and ui.open_menu['id'] == widget_id
            )
            if is_open_kb:
                ui.close_menu()
            else:
                ui.open_menu = {
                    'id': widget_id,
                    'kind': 'dropdown',
                    'rect': ctrl_rect,
                    'data': data,
                    'key': key,
                    'items': norm,
                }
            ui.request_redraw()

    if expand:
        current = prop.get_prop(data, key)
        border = float(ui.theme['border_width'])
        count = len(norm)
        for idx, (item_val, _) in enumerate(norm):
            btn_rect = _joined_sub_rect(ctrl_rect, idx, count, border)
            if interact_click(ui, (widget_id, 'radio', idx), btn_rect):
                if current != item_val:
                    prop.set_prop(data, key, item_val)
                    return True
        return False

    is_open = (
        ui.open_menu is not None
        and ui.open_menu['kind'] == 'dropdown'
        and ui.open_menu['id'] == widget_id
    )
    if interact_click(ui, widget_id, ctrl_rect):
        if is_open:
            ui.close_menu()
        else:
            ui.open_menu = {
                'id': widget_id,
                'kind': 'dropdown',
                'rect': ctrl_rect,
                'data': data,
                'key': key,
                'items': norm,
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
    norm = normalize_items(items)
    if not norm:
        return
    if ui.focused_id == widget_id and ui.disabled:
        ui.clear_focus(commit=False)
    if not ui.disabled:
        ui.register_focusable(
            widget_id, lambda: ui.focus_widget(widget_id),
        )
    lbl_rect, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)
    if lbl_rect is not None:
        draw_label(
            ui,
            (widget_id, 'prop_lbl'),
            lbl_rect,
            label,
            align='right',
            color=ui.theme['text_muted'],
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
    border = float(ui.theme['border_width'])
    for idx, (item_val, item_lbl) in enumerate(items):
        btn_rect = _joined_sub_rect(rect, idx, count, border)
        btn_id = (widget_id, 'radio', idx)
        ui.store_rect(btn_id, btn_rect)
        render_button(
            ui,
            btn_id,
            btn_rect,
            item_lbl,
            active=(current == item_val),
            radii=_joined_sub_radii(radii, idx, count),
        )
    if ui.focused_id == widget_id:
        ui.cache.bordered_rect(
            (widget_id, 'rad_focus'),
            graphics.to_gl_rect(rect, ui.win_height),
            (0, 0, 0, 0),
            ui.theme['focus_border'],
            ui.theme['border_width'],
            ui.layer(graphics.LAYER_WIDGET + 2),
            parent=ui.current_clip,
            radii=radii,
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
    hovered = ui.hit_test(rect, widget_id)
    is_open = (
        ui.open_menu is not None
        and ui.open_menu['kind'] == 'dropdown'
        and ui.open_menu['id'] == widget_id
    )
    if is_open:
        ui.open_menu['rect'] = rect
        ui.open_menu['items'] = items

    focused = ui.focused_id == widget_id
    bg = theme['accent'] if is_open else (
        theme['widget_hot'] if hovered else theme['widget_bg']
    )
    fg = theme['text_on_accent'] if is_open else theme['text']
    ui.cache.bordered_rect(
        (widget_id, 'dd_bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        bg,
        theme['focus_border'] if (is_open or focused) else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET + (2 if (is_open or focused) else 0)),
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
        ui, (widget_id, 'dd_lbl'), lbl_rect, display, align='left', color=fg,
    )

    cx = x + w - 12.0
    cy_gl = ui.win_height - y - h * 0.5
    ui.cache.chevron(
        (widget_id, 'dd_arr'),
        cx,
        cy_gl,
        6.0,
        'down',
        theme['text_on_accent'] if is_open else theme['text_muted'],
        ui.layer(graphics.LAYER_CONTENT),
        parent=ui.current_clip,
    )
