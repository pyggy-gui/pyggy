"""Immediate-mode widget interaction and rendering functions.

Widgets are stateless functions split into interaction (using known screen
rects synchronously during draw_ui) and rendering (using exact solved rects
during the single-pass layout commit). All Pyglet objects live in ui.cache.
"""

from __future__ import annotations

import colorsys
import math
from typing import TYPE_CHECKING, Any

from pyggy import common as graphics, icons, overlays, prop

if TYPE_CHECKING:
    from pyggy.layout import Layout
    from pyggy.ui import UiContext

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]


def _default_radii(ui: UiContext, radii: Radii | None) -> Radii:
    """Return explicit radii or uniform corner_radius from the active theme."""
    if radii is not None:
        return radii
    r = ui.theme['corner_radius']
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


def _truncate_text(ui: UiContext, text: str, max_w: float) -> str:
    """Truncate text with '..' so it stays within max_w pixels."""
    if not text or max_w <= 0.0 or ui.text_width(text) <= max_w:
        return text
    lo, hi = 1, len(text) - 1
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if ui.text_width(text[:mid] + '..') <= max_w:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return (text[:best] + '..') if best > 0 else text[:1]


def draw_label(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    text: str,
    align: str = 'left',
    color: graphics.Color | None = None,
    order: int | None = None,
) -> None:
    """Render a static single-line text label."""
    theme = ui.theme
    x, y, w, h = rect
    pad = theme['text_padding']
    if align == 'center':
        tx, anchor_x = x + w * 0.5, 'center'
    elif align == 'right':
        tx, anchor_x = x + w - pad, 'right'
    else:
        tx, anchor_x = x + pad, 'left'
    layer = ui.layer(graphics.LAYER_CONTENT) if order is None else order
    ui.draw_text(
        (widget_id, 'lbl'), text, tx, y + h * 0.5,
        color or theme['text'], layer, align=anchor_x,
    )


def draw_separator(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    line: bool = True,
) -> None:
    """Render an optional 1px horizontal divider centered inside rect."""
    if not line:
        return
    x, y, w, h = rect
    ui.draw_rect(
        (widget_id, 'sep'), (x, y + h * 0.5, w, 1.0),
        ui.theme['separator'], ui.layer(graphics.LAYER_WIDGET),
    )


def draw_box_bg(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    depth: int = 0,
    bg_color: graphics.Color | None = None,
    radii: Radii | None = None,
    border: float | None = None,
    border_color: graphics.Color | None = None,
) -> None:
    """Render a container background card (box, frame, popup, or panel)."""
    theme = ui.theme
    ui.draw_box(
        (widget_id, 'bg'), rect, bg_color or theme['box_bg'],
        border_color or theme['border'],
        ui.layer(graphics.LAYER_BOX + min(depth, 8)),
        border=border, radii=_default_radii(ui, radii),
    )


def interact_click(
    ui: UiContext, widget_id: Any, rect: Rect | None,
) -> bool:
    """Evaluate click interaction against the widget's known screen rect."""
    if rect is None:
        return False
    hovered = ui.hit_test(rect, widget_id)
    if hovered:
        ui.hot_id = widget_id
    return ui.handle_button_click(widget_id, hovered)


def render_panel_header(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    title: str,
    is_open: bool,
) -> None:
    """Render a collapsible panel header with an anti-aliased chevron."""
    theme = ui.theme
    hovered = ui.hit_test(rect, widget_id)
    r = theme['corner_radius']
    hdr_radii = (r, r, 0.0, 0.0) if is_open else (r, r, r, r)
    bg = theme['panel_header_hot'] if hovered else theme['panel_header']
    ui.draw_box(
        (widget_id, 'hdr'), rect, bg, theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=hdr_radii,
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


def _mix_color(color: Any, target: float, amount: float) -> tuple:
    """Blend the rgb of color toward a gray level, keeping its alpha."""
    return (
        *(c + (target - c) * amount for c in color[:3]),
        *color[3:],
    )


def contrasting_text_color(color: Any) -> graphics.Color:
    """Return black or white, whichever reads best on color."""
    r, g, b = color[:3]
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (0.0, 0.0, 0.0, 1.0) if luminance > 0.55 else (1.0, 1.0, 1.0, 1.0)


def render_button(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    text: str,
    active: bool = False,
    radii: Radii | None = None,
    focused: bool = False,
    icon: Any = None,
    color: Any = None,
    text_color: Any = None,
    selected: bool = False,
) -> None:
    """Render a push or toggle button with optional icon and colors."""
    theme = ui.theme
    # Joined buttons overlap on their shared border: only the one that took
    # the hover in interaction, the one that gets the click, is highlighted
    hovered = ui.hit_test(rect, widget_id) and ui.hot_id in (None, widget_id)
    pressed = ui.active_id == widget_id and hovered

    if color is not None:
        # Custom color: lighter on hover, darker when pressed or active
        if pressed or active:
            bg = _mix_color(color, 0.0, 0.25)
        elif hovered:
            bg = _mix_color(color, 1.0, 0.12)
        else:
            bg = color
        fg = contrasting_text_color(bg)
    elif pressed or active:
        bg = theme['accent_hot'] if hovered and active else theme['accent']
        fg = theme['text_on_accent']
    elif hovered:
        bg = theme['widget_hot']
        fg = theme['text']
    else:
        bg = theme['widget_bg']
        fg = theme['text']
    if text_color is not None:
        fg = text_color

    # Selected: an outline in the text color, so it contrasts with the
    # button color, drawn above joined neighbors
    order = ui.layer(
        graphics.LAYER_WIDGET
        + (2 if focused or selected else (1 if (pressed or active) else 0)),
    )
    if selected:
        border_color = fg
    elif focused:
        border_color = theme['focus_border']
    else:
        border_color = theme['border']
    ui.draw_box(
        (widget_id, 'bg'), rect, bg, border_color, order,
        radii=_default_radii(ui, radii),
    )
    icons.draw_icon_label(
        ui, widget_id, rect, text, icon, fg, ui.layer(graphics.LAYER_CONTENT),
    )


def draw_progress_bar(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    value: float,
    text: str | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a read-only progress bar for a value in [0.0, 1.0]."""
    theme = ui.theme
    rad = _default_radii(ui, radii)
    clamped = max(0.0, min(1.0, value))
    ui.draw_box(
        (widget_id, 'bg'), rect, theme['progress_bg'], theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=rad,
    )

    x, y, w, h = rect
    inner_w = max(0.0, (w - 2.0) * clamped)
    if inner_w > 0.5:
        fill_rect = (x + 1.0, y + 1.0, inner_w, max(1.0, h - 2.0))
        ui.draw_rect(
            (widget_id, 'fill'), fill_rect, theme['progress_fill'],
            ui.layer(graphics.LAYER_WIDGET_FG),
            radii=_inner_fill_radii(rad, clamped),
        )

    caption = text if text is not None else f'{int(round(clamped * 100))}%'
    draw_label(
        ui, widget_id, rect, caption, align='center',
        color=theme['text_active'],
    )


def interact_prop_bool(
    ui: UiContext,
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
    ui: UiContext,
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
    cb_r = min(3.0, theme['corner_radius'])
    bg = theme['accent'] if value else (
        theme['input_hot'] if hovered else theme['input_bg']
    )
    ui.draw_box(
        (widget_id, 'cb_bg'), box_rect, bg,
        theme['focus_border'] if focused else theme['border'],
        ui.layer(graphics.LAYER_WIDGET + (2 if focused else 0)),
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
    ui: UiContext,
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

    ui.draw_box(
        (widget_id, 'bg'), ctrl_rect, bg, border_col, order, radii=radii,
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

    raw_text = prop.get_prop(data, key)
    current_text = '' if raw_text is None else str(raw_text)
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
        ph_col = (mr, mg, mb, ma * 0.68)
        ph_y = (cy + vpad) if multiline else (cy + ch * 0.5)
        ui.draw_text(
            (widget_id, 'ph'), placeholder, cx + pad, ph_y, ph_col,
            ui.layer(graphics.LAYER_CONTENT),
            anchor_y='top' if multiline else 'center',
        )

    # Subtle vertical scroll indicator when multiline text overflows
    if multiline:
        txt_lay = bundle['layout']
        content_h = getattr(txt_lay, 'content_height', 0.0)
        view_h = getattr(txt_lay, 'height', 1.0)
        if content_h > view_h + 2.0:
            sb_w = 4.0
            track_h = max(8.0, ch - 8.0)
            thumb_h = max(14.0, track_h * (view_h / content_h))
            max_vy = max(1.0, content_h - view_h)
            ratio = max(0.0, min(1.0, -txt_lay.view_y / max_vy))
            thumb_y = cy + 4.0 + ratio * max(0.0, track_h - thumb_h)
            ui.draw_rect(
                (widget_id, 'ta_sb'),
                (cx + cw - sb_w - 3.0, thumb_y, sb_w, thumb_h),
                theme['scrollbar_thumb'],
                ui.layer(graphics.LAYER_CONTENT),
                radii=(2.0, 2.0, 2.0, 2.0),
            )


def render_prop_str(
    ui: UiContext,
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
    ui: UiContext,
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


def _get_num(data: Any, key: str, index: int | None) -> Any:
    val = prop.get_prop(data, key)
    return val[index] if index is not None else val


def _set_num(data: Any, key: str, index: int | None, value: Any) -> None:
    if index is None:
        prop.set_prop(data, key, value)
        return
    seq = prop.get_prop(data, key)
    updated = list(seq)
    updated[index] = float(value)
    prop.set_prop(
        data, key, tuple(updated) if isinstance(seq, tuple) else updated,
    )


def interact_prop_number(
    ui: UiContext,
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
    index: int | None = None,
) -> bool:
    """Process drag or click-to-type interactions for a numeric property."""
    if rect is None or ui.focused_id == widget_id:
        return ui.was_modified(widget_id)

    raw_val = _get_num(data, key, index)
    value = int(round(raw_val)) if is_int else float(raw_val)
    hovered = ui.hit_test(rect, widget_id)
    if hovered:
        ui.hot_id = widget_id

    if hovered and ui.mouse_pressed:
        ui.active_id = widget_id
        ui.drag_state = {
            'id': widget_id,
            'start_x': ui.mouse_x,
            'prev_x': ui.mouse_x,
            'cur_val': float(value),
            'moved': False,
        }

    is_dragging = (
        ui.active_id == widget_id
        and ui.drag_state is not None
        and ui.drag_state['id'] == widget_id
    )
    changed = False

    if is_dragging and ui.mouse_down:
        step_dx = 0.0
        if not ui.drag_state['moved']:
            total_dx = ui.mouse_x - ui.drag_state['start_x']
            if abs(total_dx) >= 3.0:
                ui.drag_state['moved'] = True
                ui.drag_state['prev_x'] = ui.mouse_x
                step_dx = total_dx
                if widget != 'slider':
                    ui.set_mouse_lock(True)
        elif ui._mouse_locked:
            step_dx = ui.mouse_dx
        else:
            step_dx = ui.mouse_x - ui.drag_state['prev_x']
            ui.drag_state['prev_x'] = ui.mouse_x
        if ui.drag_state['moved'] and (
            step_dx != 0.0 or widget == 'slider'
        ):
            new_val, cur_val = _compute_drag_value(
                ui, rect, step_dx, ui.drag_state['cur_val'],
                is_int, widget, min_val, max_val, step,
            )
            ui.drag_state['cur_val'] = cur_val
            if new_val != value:
                _set_num(data, key, index, new_val)
                changed = True

    if is_dragging and ui.mouse_released:
        was_click = not ui.drag_state['moved']
        ui.set_mouse_lock(False)
        ui.active_id = None
        ui.drag_state = None
        if was_click:
            _enter_number_edit(
                ui, widget_id, rect, data, key, value, is_int,
                min_val, max_val, precision, index=index,
            )
    return changed or ui.was_modified(widget_id)


def render_prop_number(
    ui: UiContext,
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
    index: int | None = None,
) -> None:
    """Render a Blender-style draggable number field or slider."""
    theme = ui.theme
    rad = _default_radii(ui, radii)

    if ui.focused_id == widget_id and ui.disabled:
        ui.clear_focus(commit=True)

    raw_val = _get_num(data, key, index)
    value = int(round(raw_val)) if is_int else float(raw_val)
    if not ui.disabled:
        ui.register_focusable(
            widget_id,
            lambda: _enter_number_edit(
                ui, widget_id, rect, data, key, value, is_int,
                min_val, max_val, precision, index=index,
            ),
        )

    if ui.focused_id == widget_id:
        if ui.hit_test(rect, widget_id):
            ui.set_cursor('text')
        _render_number_edit_mode(
            ui, widget_id, rect, data, key, is_int, min_val, max_val, rad,
            index=index,
        )
        return

    hovered = ui.hit_test(rect, widget_id)
    is_dragging = ui.active_id == widget_id
    if hovered or is_dragging:
        ui.set_cursor('size_ew')

    bg = theme['widget_hot'] if (hovered or is_dragging) else (
        theme['widget_bg']
    )
    ui.draw_box(
        (widget_id, 'bg'), rect, bg, theme['border'],
        ui.layer(graphics.LAYER_WIDGET), radii=rad,
    )

    if widget == 'slider' and min_val is not None and max_val is not None:
        span = max_val - min_val
        ratio = 0.0 if span <= 0.0 else (
            max(0.0, min(1.0, (value - min_val) / span))
        )
        x, y, w, h = rect
        fill_w = max(0.0, (w - 2.0) * ratio)
        if fill_w > 0.5:
            fill_rect = (x + 1.0, y + 1.0, fill_w, max(1.0, h - 2.0))
            ui.draw_rect(
                (widget_id, 'fill'), fill_rect, theme['slider_fill'],
                ui.layer(graphics.LAYER_WIDGET_FG),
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
    ui: UiContext,
    rect: Rect,
    step_dx: float,
    cur_val: float,
    is_int: bool,
    widget: str,
    min_val: int | float | None,
    max_val: int | float | None,
    step: int | float | None,
) -> tuple[int | float, float]:
    """Compute updated numeric value and clamped accumulator during drag"""
    fine = 0.1 if ui.shift_down else 1.0
    if widget == 'slider' and min_val is not None and max_val is not None:
        x, _, w, _ = rect
        span = max_val - min_val
        if ui.shift_down:
            next_cur = float(
                prop.clamp_value(
                    cur_val + (step_dx / max(1.0, w)) * span * 0.1,
                    min_val, max_val,
                ),
            )
        else:
            ratio = max(0.0, min(1.0, (ui.mouse_x - x) / max(1.0, w)))
            next_cur = float(min_val + ratio * span)
    else:
        if step is not None:
            rate = step * 0.25 * fine
        elif is_int:
            rate = 0.25 * fine
        else:
            rate = 0.02 * fine
        next_cur = float(
            prop.clamp_value(cur_val + step_dx * rate, min_val, max_val),
        )

    raw: float = next_cur
    if step is not None and step > 0 and not ui.shift_down:
        raw = round(raw / step) * step

    clamped = prop.clamp_value(raw, min_val, max_val)
    out: int | float = int(round(clamped)) if is_int else float(clamped)
    return out, next_cur


def _commit_number_text(
    text_val: str,
    data: Any,
    key: str,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
    index: int | None = None,
) -> bool:
    """Parse and commit an edited numeric string back to data"""
    parsed = prop.parse_number(text_val, is_int, min_val, max_val)
    if parsed is None:
        return False
    prev = _get_num(data, key, index)
    if parsed == prev:
        return False
    _set_num(data, key, index, parsed)
    return True


def _step_number_editor(
    ui: UiContext,
    widget_id: Any,
    bundle: dict[str, Any],
    data: Any,
    key: str,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
    index: int | None,
    direction: int,
) -> bool:
    """Nudge active digit up/down or append a decimal digit on Right (0)"""
    doc = bundle['doc']
    caret = bundle['caret']
    if direction == 0:
        ext = prop.extend_number_decimal(doc.text, caret.position, is_int)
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
    _set_num(data, key, index, num)
    ui.mark_modified(widget_id)
    return True


def _enter_number_edit(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    value: int | float,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
    precision: int,
    index: int | None = None,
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

    def commit(raw: str) -> bool:
        return _commit_number_text(
            raw, data, key, is_int, min_val, max_val, index,
        )

    def step_fn(direction: int) -> bool:
        return _step_number_editor(
            ui, widget_id, bundle, data, key, is_int,
            min_val, max_val, index, direction,
        )

    ui.focus_text_editor(
        widget_id,
        bundle,
        rect,
        on_change=None,
        on_commit=commit,
        multiline=False,
        select_all=True,
        on_step=step_fn,
    )


def _render_number_edit_mode(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    is_int: bool,
    min_val: int | float | None,
    max_val: int | float | None,
    radii: Radii,
    index: int | None = None,
) -> None:
    """Render an active keyboard-editing numeric field."""
    theme = ui.theme
    ui.draw_box(
        (widget_id, 'bg'), rect, theme['input_hot'], theme['focus_border'],
        ui.layer(graphics.LAYER_WIDGET + 2), radii=radii,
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

    def commit(raw: str) -> bool:
        return _commit_number_text(
            raw, data, key, is_int, min_val, max_val, index,
        )

    def step_fn(direction: int) -> bool:
        return _step_number_editor(
            ui, widget_id, bundle, data, key, is_int,
            min_val, max_val, index, direction,
        )

    ui.register_focused_editor(
        widget_id,
        bundle,
        rect,
        on_change=None,
        on_commit=commit,
        multiline=False,
        on_step=step_fn,
    )


def interact_prop_vec(
    ui: UiContext,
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
    border = ui.theme['border_width']
    changed = False
    for idx in range(count):
        sub_id = (widget_id, 'vec', idx)
        sub_rect = _joined_sub_rect(ctrl_rect, idx, count, border)
        if interact_prop_number(
            ui, sub_id, sub_rect, data, key, False, 'float',
            min_val, max_val, step, precision, index=idx,
        ):
            changed = True
    return changed or ui.was_modified(widget_id)


def render_prop_vec(
    ui: UiContext,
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
    border = ui.theme['border_width']
    for idx in range(count):
        sub_id = (widget_id, 'vec', idx)
        sub_rect = _joined_sub_rect(ctrl_rect, idx, count, border)
        ui.store_rect(sub_id, sub_rect)
        sub_radii = _joined_sub_radii(rad, idx, count)
        render_prop_number(
            ui, sub_id, sub_rect, data, key, '', False, 'float',
            min_val=min_val, max_val=max_val, precision=precision,
            radii=sub_radii, index=idx,
        )


def _rgba_from_floats(
    seq: list[Any] | tuple[Any, ...],
) -> tuple[float, float, float, float]:
    """Clamp 3 or 4 floats into an RGBA tuple in [0.0, 1.0]."""
    r = max(0.0, min(1.0, float(seq[0])))
    g = max(0.0, min(1.0, float(seq[1])))
    b = max(0.0, min(1.0, float(seq[2])))
    a = max(0.0, min(1.0, float(seq[3]))) if len(seq) >= 4 else 1.0
    return (r, g, b, a)


def _rgb_to_hsv_state(
    ui: UiContext,
    widget_id: Any,
    seq: list[Any] | tuple[Any, ...],
) -> tuple[float, float, float]:
    """Read (h, s, v) with HDR v >= 0 and preserved hue/sat at zero."""
    r = float(seq[0])
    g = float(seq[1])
    b = float(seq[2])
    v = max(0.0, r, g, b)
    prev_h, prev_s = ui.color_states.get(widget_id, (0.0, 0.0))
    if v > 1e-6:
        rn = max(0.0, min(1.0, r / v))
        gn = max(0.0, min(1.0, g / v))
        bn = max(0.0, min(1.0, b / v))
        h, s, _ = colorsys.rgb_to_hsv(rn, gn, bn)
        if s <= 1e-5:
            h = prev_h
        ui.color_states[widget_id] = (h, s)
        return h, s, v
    return prev_h, prev_s, 0.0


# Offset reached at the wheel edge, and angle of the r, g, b axes (hsv hues)
offset_wheel_range = 0.5
_offset_axes = (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0)


def _wheel_state(
    ui: UiContext,
    widget_id: Any,
    seq: list[Any] | tuple[Any, ...],
    wheel: str,
) -> tuple[float, float, float]:
    """Read (angle, radius, bar value) of a color for the wheel mode.

    hsv: hue, saturation and value of the color.
    offset: direction and amount of the color shift around the rgb mean,
    which is the bar value and can be negative.
    """
    if wheel == 'hsv':
        return _rgb_to_hsv_state(ui, widget_id, seq)
    rgb = [float(c) for c in seq[:3]]
    master = sum(rgb) / 3.0
    # Project the zero-sum shift on the wheel plane
    px = sum((c - master) * math.cos(a) for c, a in zip(rgb, _offset_axes))
    py = sum((c - master) * math.sin(a) for c, a in zip(rgb, _offset_axes))
    # Radius 1 is the wheel edge, a larger shift goes past it
    s = math.hypot(px, py) * 2.0 / 3.0 / offset_wheel_range
    prev_h, _ = ui.color_states.get(widget_id, (0.0, 0.0))
    h = (math.atan2(py, px) / (2.0 * math.pi)) % 1.0 if s > 1e-5 else prev_h
    ui.color_states[widget_id] = (h, s)
    return h, s, master


def _wheel_rgb(
    wheel: str, h: float, s: float, v: float,
) -> tuple[float, float, float]:
    """Return the rgb color of a wheel position and bar value."""
    if wheel == 'hsv':
        return colorsys.hsv_to_rgb(h, s, v)
    angle = h * 2.0 * math.pi
    r, g, b = (
        v + offset_wheel_range * s * math.cos(angle - a)
        for a in _offset_axes
    )
    return r, g, b


def _write_rgb_channels(
    data: Any,
    key: str,
    r: float,
    g: float,
    b: float,
) -> None:
    """Write updated RGB floats into data[key], preserving alpha and type."""
    seq = prop.get_prop(data, key)
    updated = list(seq)
    updated[0] = round(r, 4)
    updated[1] = round(g, 4)
    updated[2] = round(b, 4)
    if isinstance(seq, tuple):
        prop.set_prop(data, key, tuple(updated))
    else:
        prop.set_prop(data, key, updated)


def _color_picker_metrics(
    count: int,
    label: str,
    row_h: float,
) -> tuple[float, float, float, float, float]:
    """Compute scaled spacing metrics for an expanded color picker"""
    scale = max(0.35, row_h / 24.0)
    hdr_box_h = float(round(18.0 * scale)) if label else 0.0
    hdr_h = float(round(22.0 * scale)) if label else 0.0
    gap = float(round(6.0 * scale))
    alpha_gap = float(round(4.0 * scale))
    alpha_h = (row_h + alpha_gap) if count >= 4 else 0.0
    return (hdr_box_h, hdr_h, gap, alpha_gap, alpha_h)


def color_expanded_height(
    count: int,
    label: str,
    row_h: float,
    wheel_h: float | None = None,
) -> float:
    """Compute total height of an inline expanded color wheel picker"""
    wh = 132.0 if wheel_h is None else max(64.0, wheel_h)
    _, hdr_h, gap, _, alpha_h = _color_picker_metrics(count, label, row_h)
    return hdr_h + wh + gap + row_h + alpha_h


def _color_picker_rects(
    rect: Rect,
    count: int,
    label: str,
    row_h: float,
    border: float,
    wheel_h: float | None = None,
) -> tuple[Rect | None, Rect, Rect, list[Rect], Rect | None]:
    """Compute sub-rects for wheel, infinite value bar, RGB row, and alpha"""
    x, y, w, h = rect
    scale = max(0.35, row_h / 24.0)
    hdr_box_h, hdr_h, gap, alpha_gap, alpha_h = _color_picker_metrics(
        count, label, row_h,
    )
    if h > 0.0:
        wh = max(16.0, h - hdr_h - gap - row_h - alpha_h)
    else:
        wh = 132.0 if wheel_h is None else max(64.0, wheel_h)
    hdr_rect: Rect | None = None
    cy = y
    if label:
        hdr_rect = (x, cy, w, hdr_box_h)
        cy += hdr_h

    vbar_w = max(8.0, float(round(18.0 * scale)))
    vbar_gap = max(3.0, float(round(8.0 * scale)))
    wheel_d = round(min(wh, max(32.0, w - vbar_w - vbar_gap)))
    group_w = wheel_d + vbar_gap + vbar_w
    wx = round(x + max(0.0, (w - group_w) * 0.5))
    wy = round(cy + max(0.0, (wh - wheel_d) * 0.5))
    wheel_rect: Rect = (wx, wy, wheel_d, wheel_d)
    vbar_rect: Rect = (wx + wheel_d + vbar_gap, wy, vbar_w, wheel_d)

    rgb_y = cy + wh + gap
    rgb_rects = [
        _joined_sub_rect((x, rgb_y, w, row_h), idx, 3, border)
        for idx in range(3)
    ]
    alpha_rect: Rect | None = None
    if count >= 4:
        alpha_rect = (x, rgb_y + row_h + alpha_gap, w, row_h)
    return hdr_rect, wheel_rect, vbar_rect, rgb_rects, alpha_rect


def _wheel_radial_unit(
    vx: float, vy: float, h: float, s: float,
) -> tuple[float, float]:
    """Return radial unit vector along current hue, else click vector"""
    if s > 0.05:
        ang = h * 2.0 * math.pi
        return (math.cos(ang), math.sin(ang))
    dist = math.hypot(vx, vy)
    if dist >= 6.0:
        return (vx / dist, vy / dist)
    ang = h * 2.0 * math.pi
    return (math.cos(ang), math.sin(ang))


def _consume_reset_key(ui: UiContext) -> bool:
    """Consume Delete or Backspace when no editor, menu, or drag is active"""
    if (
        ui.active_id is not None
        or ui.focused_editor is not None
        or ui.open_menu is not None
        or not ui.pressed_keys
    ):
        return False
    return (
        ui.consume_key(graphics.KEY_DELETE)
        or ui.consume_key(graphics.KEY_BACKSPACE)
    )


def interact_prop_color(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    label: str,
    expand: bool,
    wheel_h: float | None = None,
    wheel: str = 'hsv',
) -> bool:
    """Handle color swatch popup toggle or inline wheel + infinite V bar."""
    if rect is None:
        return False
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    theme = ui.theme
    row_h = theme['row_height']
    border = theme['border_width']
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

    _, wheel_rect, vbar_rect, rgb_rects, alpha_rect = _color_picker_rects(
        rect, count, label, row_h, border, wheel_h=wheel_h,
    )
    h, s, v = _wheel_state(ui, widget_id, seq, wheel)
    changed = False

    # --- 1. Hue/Saturation Wheel ---
    wx, wy, wd, wh_px = wheel_rect
    cx = wx + wd * 0.5
    cy = wy + wh_px * 0.5
    inner_r = max(1.0, wd * 0.5 - border - 1.0)
    wheel_id = (widget_id, 'wheel')
    in_wheel = (
        ui.active_id in (None, wheel_id)
        and ui.hit_test(wheel_rect, widget_id)
        and math.hypot(ui.mouse_x - cx, ui.mouse_y - cy) <= wd * 0.5 + 2.0
    )

    plain_dbl = (
        ui.mouse_pressed
        and ui.double_clicked
        and not (ui.shift_down or ui.ctrl_down)
    )
    if in_wheel and (plain_dbl or _consume_reset_key(ui)):
        # Reset wheel to neutral center while keeping value / master mean
        s = 0.0
        ui.color_states[widget_id] = (h, 0.0)
        r_out, g_out, b_out = _wheel_rgb(wheel, h, 0.0, v)
        _write_rgb_channels(data, key, r_out, g_out, b_out)
        changed = True
    elif in_wheel and ui.mouse_pressed:
        relative = ui.shift_down or ui.ctrl_down
        if relative:
            new_h, new_s = h, min(1.0, s)
            ui.set_mouse_lock(True)
        else:
            dx = ui.mouse_x - cx
            dy = cy - ui.mouse_y
            new_s = min(1.0, math.hypot(dx, dy) / inner_r)
            new_h = (
                (math.atan2(dy, dx) / (2.0 * math.pi)) % 1.0
                if new_s > 1e-5
                else h
            )
            ui.color_states[widget_id] = (new_h, new_s)
            r_out, g_out, b_out = _wheel_rgb(wheel, new_h, new_s, v)
            _write_rgb_channels(data, key, r_out, g_out, b_out)
            h, s = new_h, new_s
            changed = True
        ang = new_h * 2.0 * math.pi
        ui.active_id = wheel_id
        ui.drag_state = {
            'id': wheel_id,
            'kind': 'color_wheel',
            'cx': cx,
            'cy': cy,
            'radius': inner_r,
            'start_v': v,
            'prev_mx': ui.mouse_x,
            'prev_my': ui.mouse_y,
            'cur_x': math.cos(ang) * (new_s * inner_r),
            'cur_y': math.sin(ang) * (new_s * inner_r),
            'cur_h': new_h,
            'cur_s': new_s,
            'relative': relative,
            'ctrl_active': ui.ctrl_down,
            'ctrl_mode': None,
            'ctrl_dx': 0.0,
            'ctrl_dy': 0.0,
            'ctrl_rad': _wheel_radial_unit(
                ui.mouse_x - cx, cy - ui.mouse_y, new_h, new_s,
            ),
        }

    drag = ui.drag_state
    if drag is not None and drag['id'] == wheel_id and ui.mouse_down:
        if ui.shift_down or ui.ctrl_down:
            drag['relative'] = True
            ui.set_mouse_lock(True)
        if ui._mouse_locked:
            mdx = ui.mouse_dx
            mdy = -ui.mouse_dy
        else:
            mdx = ui.mouse_x - drag['prev_mx']
            mdy = drag['prev_my'] - ui.mouse_y

        if ui.ctrl_down and not drag['ctrl_active']:
            drag['ctrl_active'] = True
            drag['ctrl_mode'] = None
            drag['ctrl_dx'] = 0.0
            drag['ctrl_dy'] = 0.0
            drag['ctrl_rad'] = _wheel_radial_unit(
                drag['prev_mx'] - drag['cx'],
                drag['cy'] - drag['prev_my'],
                drag['cur_h'],
                drag['cur_s'],
            )
        elif not ui.ctrl_down and drag['ctrl_active']:
            drag['ctrl_active'] = False
            drag['ctrl_mode'] = None

        if mdx != 0.0 or mdy != 0.0:
            scale = 0.15 if ui.shift_down else 1.0
            new_h = drag['cur_h']
            new_s = drag['cur_s']
            apply_update = True

            if ui.ctrl_down:
                rx, ry = drag['ctrl_rad']
                if drag['ctrl_mode'] is None:
                    drag['ctrl_dx'] += mdx
                    drag['ctrl_dy'] += mdy
                    if math.hypot(drag['ctrl_dx'], drag['ctrl_dy']) >= 4.0:
                        rad_proj = abs(
                            drag['ctrl_dx'] * rx + drag['ctrl_dy'] * ry,
                        )
                        tan_proj = abs(
                            -drag['ctrl_dx'] * ry + drag['ctrl_dy'] * rx,
                        )
                        drag['ctrl_mode'] = (
                            'sat' if rad_proj >= tan_proj else 'hue'
                        )
                        mdx = drag['ctrl_dx']
                        mdy = drag['ctrl_dy']
                    else:
                        apply_update = False
                if drag['ctrl_mode'] == 'sat':
                    if new_s <= 0.05:
                        new_h = (math.atan2(ry, rx) / (2.0 * math.pi)) % 1.0
                    dr = (mdx * rx + mdy * ry) * scale
                    new_s = max(0.0, min(1.0, new_s + dr / drag['radius']))
                elif drag['ctrl_mode'] == 'hue':
                    ang = new_h * 2.0 * math.pi
                    dt = (-math.sin(ang) * mdx + math.cos(ang) * mdy) * scale
                    da = dt / max(18.0, drag['radius'] * 0.7)
                    new_h = (new_h + da / (2.0 * math.pi)) % 1.0
                ang = new_h * 2.0 * math.pi
                drag['cur_x'] = math.cos(ang) * (new_s * drag['radius'])
                drag['cur_y'] = math.sin(ang) * (new_s * drag['radius'])
            else:
                if drag['relative']:
                    px = drag['cur_x'] + mdx * scale
                    py = drag['cur_y'] + mdy * scale
                else:
                    px = ui.mouse_x - drag['cx']
                    py = drag['cy'] - ui.mouse_y
                dist = math.hypot(px, py)
                if dist > drag['radius']:
                    k = drag['radius'] / dist
                    px *= k
                    py *= k
                drag['cur_x'] = px
                drag['cur_y'] = py
                new_s = min(1.0, math.hypot(px, py) / drag['radius'])
                if new_s > 1e-5:
                    new_h = (math.atan2(py, px) / (2.0 * math.pi)) % 1.0

            drag['prev_mx'] = ui.mouse_x
            drag['prev_my'] = ui.mouse_y
            drag['cur_h'] = new_h
            drag['cur_s'] = new_s
            if apply_update:
                ui.color_states[widget_id] = (new_h, new_s)
                r_out, g_out, b_out = _wheel_rgb(
                    wheel, new_h, new_s, drag['start_v'],
                )
                _write_rgb_channels(data, key, r_out, g_out, b_out)
                h, s = new_h, new_s
                changed = True

    # --- 2. Infinite Relative Value Bar (HDR capable) ---
    vbar_id = (widget_id, 'vbar')
    vbar_hot = ui.active_id in (None, vbar_id) and ui.hit_test(
        vbar_rect, widget_id,
    )
    if vbar_hot:
        ui.set_cursor('size_ns')
    if vbar_hot and (plain_dbl or _consume_reset_key(ui)):
        # Reset to the neutral value: 1 for a color, 0 for an offset
        v = 1.0 if wheel == 'hsv' else 0.0
        r_out, g_out, b_out = _wheel_rgb(wheel, h, s, v)
        _write_rgb_channels(data, key, r_out, g_out, b_out)
        changed = True
    elif vbar_hot and ui.mouse_pressed:
        ui.active_id = vbar_id
        ui.drag_state = {
            'id': vbar_id,
            'kind': 'color_val',
            'prev_y': ui.mouse_y,
            'val': v,
            'h': h,
            's': s,
        }

    drag = ui.drag_state
    if drag is not None and drag['id'] == vbar_id and ui.mouse_down:
        ui.set_cursor('size_ns')
        dy = (
            -ui.mouse_dy
            if ui._mouse_locked
            else (drag['prev_y'] - ui.mouse_y)
        )
        drag['prev_y'] = ui.mouse_y
        if dy != 0.0:
            ui.set_mouse_lock(True)
            step = 0.001 if ui.shift_down else 0.01
            new_v = drag['val'] + dy * step
            if wheel == 'hsv':
                new_v = max(0.0, new_v)
            drag['val'] = new_v
            r_out, g_out, b_out = _wheel_rgb(
                wheel, drag['h'], drag['s'], new_v,
            )
            _write_rgb_channels(data, key, r_out, g_out, b_out)
            v = new_v
            changed = True

    # --- 3. Compact RGB numeric row + optional Alpha slider ---
    min_rgb = 0.0 if wheel == 'hsv' else None
    for idx in range(3):
        sub_id = (widget_id, 'col', idx)
        if interact_prop_number(
            ui, sub_id, rgb_rects[idx], data, key, False, 'number',
            min_rgb, None, 0.01, 2, index=idx,
        ):
            changed = True

    if alpha_rect is not None:
        sub_id = (widget_id, 'col', 3)
        if interact_prop_number(
            ui, sub_id, alpha_rect, data, key, False, 'slider',
            0.0, 1.0, 0.01, 2, index=3,
        ):
            changed = True
    return changed or ui.was_modified(widget_id)


def render_prop_color(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    expand: bool = False,
    radii: Radii | None = None,
    wheel_h: float | None = None,
    wheel: str = 'hsv',
) -> None:
    """Render a color swatch or inline HSV wheel + infinite value slider."""
    theme = ui.theme
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    row_h = theme['row_height']
    border = theme['border_width']
    x, y, w, _ = rect

    if not expand:
        rgba = _rgba_from_floats(seq)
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
        ui.draw_box(
            (widget_id, 'swatch'), ctrl_rect,
            (rgba[0], rgba[1], rgba[2], 1.0),
            theme['focus_border'] if hovered else theme['border'],
            ui.layer(graphics.LAYER_WIDGET), border=border, radii=rad,
        )
        if count >= 4:
            ax, ay, aw, ah = ctrl_rect
            bar_h = 2.0
            inset = max(1.0, border)
            rl = min(ah * 0.5, rad[3])
            rr = min(ah * 0.5, rad[2])
            dl = max(0.0, rl * rl - (rl - inset) ** 2)
            dr = max(0.0, rr * rr - (rr - inset) ** 2)
            pad_l = inset if rl <= inset else rl - math.sqrt(dl) + 1.0
            pad_r = inset if rr <= inset else rr - math.sqrt(dr) + 1.0
            max_w = max(1.0, aw - pad_l - pad_r)
            alpha_w = max_w * max(0.0, min(1.0, float(seq[3])))
            if alpha_w >= 0.5:
                bar_r = bar_h * 0.5 if (rl > inset or rr > inset) else 0.0
                bar_col = contrasting_text_color(
                    (rgba[0], rgba[1], rgba[2], 1.0),
                )
                ui.draw_rect(
                    (widget_id, 'alpha'),
                    (ax + pad_l, ay + ah - bar_h - inset, alpha_w, bar_h),
                    bar_col,
                    ui.layer(graphics.LAYER_WIDGET_FG),
                    radii=(bar_r, bar_r, bar_r, bar_r),
                )
        return

    hdr_rect, wheel_rect, vbar_rect, rgb_rects, alpha_rect = (
        _color_picker_rects(
            rect, count, label, row_h, border, wheel_h=wheel_h,
        )
    )
    h, s, v = _wheel_state(ui, widget_id, seq, wheel)

    if hdr_rect is not None:
        draw_label(
            ui,
            (widget_id, 'prop_lbl'),
            hdr_rect,
            label,
            align='left',
            color=theme['text_muted'],
        )

    # --- 1. GPU / QPainter HSV Wheel + Reticle ---
    wx, wy, wd, wh_px = wheel_rect
    ui.cache.color_wheel(
        (widget_id, 'wheel'),
        graphics.to_gl_rect(wheel_rect, ui.win_height),
        # An offset wheel shows its hues at full brightness
        min(1.0, v) if wheel == 'hsv' else 1.0,
        theme['border'],
        border,
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
    )
    cx = wx + wd * 0.5
    cy = wy + wh_px * 0.5
    inner_r = max(1.0, wd * 0.5 - border - 1.0)
    angle = h * 2.0 * math.pi
    drag = ui.drag_state
    if drag is not None and drag['id'] == (widget_id, 'wheel'):
        ctrl_mode = drag.get('ctrl_mode')
        fc = theme['focus_border']
        guide_col = (fc[0], fc[1], fc[2], fc[3] * 0.85)
        if ctrl_mode == 'sat':
            cy_gl = ui.win_height - cy
            ex = cx + math.cos(angle) * inner_r
            ey_gl = cy_gl + math.sin(angle) * inner_r
            ui.cache.line(
                (widget_id, 'w_ray'), cx, cy_gl, ex, ey_gl, 2.0,
                guide_col, ui.layer(graphics.LAYER_WIDGET_FG),
                parent=ui.current_clip,
            )
        elif ctrl_mode == 'hue':
            sr = min(1.0, s) * inner_r
            if sr >= 3.0:
                ui.draw_box(
                    (widget_id, 'w_ring'),
                    (cx - sr, cy - sr, sr * 2.0, sr * 2.0),
                    (0.0, 0.0, 0.0, 0.0),
                    guide_col,
                    ui.layer(graphics.LAYER_WIDGET_FG),
                    border=2.0,
                    radii=(sr, sr, sr, sr),
                )
    dot_x = cx + math.cos(angle) * (min(1.0, s) * inner_r)
    dot_y = cy - math.sin(angle) * (min(1.0, s) * inner_r)
    dot_d = max(5.0, float(round(9.0 * max(0.35, row_h / 24.0))))
    dot_r = dot_d * 0.5
    dot_rect = (dot_x - dot_r, dot_y - dot_r, dot_d, dot_d)
    ui.draw_box(
        (widget_id, 'w_dot'), dot_rect, (0.98, 0.98, 0.98, 0.95),
        (0.06, 0.06, 0.06, 0.95), ui.layer(graphics.LAYER_CONTENT),
        border=1.5, radii=(dot_r, dot_r, dot_r, dot_r),
    )

    # --- 2. Infinite Relative Value Bar with scrolling ticks ---
    vx, vy, vw, vh = vbar_rect
    vbar_id = (widget_id, 'vbar')
    vbar_hot = ui.hit_test(vbar_rect, widget_id)
    vbar_drag = ui.drag_state is not None and ui.drag_state['id'] == vbar_id
    base_v = v if wheel == 'hsv' else (v + 0.5)
    top_v = min(1.0, max(0.0, base_v))
    bot_v = min(1.0, max(0.0, base_v - 1.0))
    vr = min(3.0, theme['corner_radius'])
    ui.cache.v_gradient_rect(
        (widget_id, 'vbar_bg'),
        graphics.to_gl_rect(vbar_rect, ui.win_height),
        (top_v, top_v, top_v, 1.0),
        (bot_v, bot_v, bot_v, 1.0),
        theme['focus_border'] if (vbar_hot or vbar_drag) else theme['border'],
        border,
        (vr, vr, vr, vr),
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
    )
    tick_step = 10.0
    tick_phase = (-(v * 100.0)) % tick_step
    tick_w = max(4.0, vw - 8.0)
    tick_x = round(vx + (vw - tick_w) * 0.5)
    t_idx = 0
    ty = vy + 3.0 + tick_phase
    while ty < vy + vh - 3.0:
        t_norm = (ty - vy) / max(1.0, vh)
        lum = top_v * (1.0 - t_norm) + bot_v * t_norm
        t_col = (0.0, 0.0, 0.0, 0.42) if lum > 0.45 else (1.0, 1.0, 1.0, 0.28)
        ui.draw_rect(
            (widget_id, 'vt', t_idx), (tick_x, round(ty), tick_w, 1.0),
            t_col, ui.layer(graphics.LAYER_WIDGET_FG),
        )
        t_idx += 1
        ty += tick_step

    # --- 3. Compact RGB numeric row + optional Alpha slider ---
    r = theme['corner_radius']
    rad = (r, r, r, r)
    for idx in range(3):
        sub_id = (widget_id, 'col', idx)
        sub_rect = rgb_rects[idx]
        ui.store_rect(sub_id, sub_rect)
        sub_rad = _joined_sub_radii(rad, idx, 3)
        render_prop_number(
            ui, sub_id, sub_rect, data, key, '', False, 'number',
            min_val=0.0 if wheel == 'hsv' else None, max_val=None,
            precision=2, radii=sub_rad, index=idx,
        )

    if alpha_rect is not None:
        sub_id = (widget_id, 'col', 3)
        ui.store_rect(sub_id, alpha_rect)
        render_prop_number(
            ui, sub_id, alpha_rect, data, key, 'a', False, 'slider',
            min_val=0.0, max_val=1.0, precision=2, radii=rad, index=3,
        )


def build_color_popup(
    popup_layout: Layout,
    data: Any,
    key: str,
    parent_wid: Any = None,
    wheel: str = 'hsv',
) -> None:
    """Populate a floating color picker popup with HSV wheel and V bar."""
    seq = prop.get_prop(data, key)
    count = min(4, len(seq))
    rgba_u8 = graphics.to_rgba_u8(seq)
    v = max(0.0, float(seq[0]), float(seq[1]), float(seq[2]))
    hex_str = f'#{rgba_u8[0]:02x}{rgba_u8[1]:02x}{rgba_u8[2]:02x}'
    if count >= 4:
        hex_str += f'{rgba_u8[3]:02x}'
    hdr = f'{hex_str}  v {v:.2f}' if v > 1.005 else hex_str
    popup_layout.label(hdr, muted=True, height=18.0)
    if popup_layout.prop(
        data, key, label='', widget='color', expand=True, height=144.0,
        wheel=wheel,
    ):
        if parent_wid is not None:
            popup_layout.ui.mark_modified(parent_wid)


def _enum_editable_rects(rect: Rect, border: float) -> tuple[Rect, Rect]:
    """Split editable dropdown rect into joined text field and chevron btn"""
    x, y, w, h = rect
    btn_w = min(22.0, max(16.0, w * 0.25))
    text_w = max(1.0, w - btn_w + border)
    return (x, y, text_w, h), (x + w - btn_w, y, btn_w, h)


def interact_prop_enum(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    label: str,
    items: list[Any] | tuple[Any, ...] | None,
    expand: bool = False,
    searchable: bool = False,
    editable: bool = False,
) -> bool:
    """Process radio or dropdown clicks and keyboard focus for an enum."""
    norm = overlays.normalize_items(items)
    if rect is None or (not norm and not editable):
        return ui.was_modified(widget_id)
    _, ctrl_rect = _split_ctrl_rect(rect, label, ui.theme)

    if (
        not editable
        and ui.focused_id == widget_id
        and not ui.disabled
        and ui.open_menu is None
    ):
        current = prop.get_prop(data, key)
        values = [
            val for val, lbl, _ in norm
            if not overlays._is_separator_item(val, lbl)
        ]
        if values:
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
                if searchable and ui.focused_editor is not None:
                    ui.clear_focus(commit=True)
                ui.open_menu = {
                    'id': widget_id,
                    'kind': 'dropdown',
                    'rect': ctrl_rect,
                    'data': data,
                    'key': key,
                    'items': norm,
                    'searchable': bool(searchable),
                    'query': '',
                    'scroll': 0.0,
                }
                ui.request_redraw()

    if expand:
        current = prop.get_prop(data, key)
        border = ui.theme['border_width']
        count = len(norm)
        for idx, (item_val, _, _) in enumerate(norm):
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
    if editable:
        _, btn_rect = _enum_editable_rects(ctrl_rect, ui.theme['border_width'])
        if norm and interact_click(ui, (widget_id, 'dd_btn'), btn_rect):
            if is_open:
                ui.close_menu()
            else:
                if ui.focused_editor is not None:
                    ui.clear_focus(commit=True)
                ui.open_menu = {
                    'id': widget_id,
                    'kind': 'dropdown',
                    'rect': ctrl_rect,
                    'anchor_rect': btn_rect,
                    'data': data,
                    'key': key,
                    'items': norm,
                    'searchable': bool(searchable),
                    'query': '',
                    'scroll': 0.0,
                }
        return ui.was_modified(widget_id)

    if interact_click(ui, widget_id, ctrl_rect):
        if is_open:
            ui.close_menu()
        else:
            if searchable and ui.focused_editor is not None:
                ui.clear_focus(commit=True)
            ui.open_menu = {
                'id': widget_id,
                'kind': 'dropdown',
                'rect': ctrl_rect,
                'data': data,
                'key': key,
                'items': norm,
                'searchable': bool(searchable),
                'query': '',
                'scroll': 0.0,
            }
    return ui.was_modified(widget_id)


def render_prop_enum(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    label: str,
    items: list[Any] | tuple[Any, ...] | None,
    expand: bool = False,
    editable: bool = False,
    placeholder: str = '',
    radii: Radii | None = None,
) -> None:
    """Render an enum property as expanded radio buttons or a dropdown."""
    norm = overlays.normalize_items(items)
    if not norm and not editable:
        return
    if not editable:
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
    elif editable:
        _render_enum_editable(
            ui, widget_id, ctrl_rect, data, key, norm, rad,
            placeholder=placeholder,
        )
    else:
        _render_enum_dropdown(ui, widget_id, ctrl_rect, data, key, norm, rad)


def _render_enum_editable(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
    radii: Radii,
    placeholder: str = '',
) -> None:
    """Render an editable combobox (joined text input + dropdown chevron)"""
    theme = ui.theme
    text_rect, btn_rect = _enum_editable_rects(rect, theme['border_width'])
    left_rad = (radii[0], 0.0, 0.0, radii[3])
    right_rad = (0.0, radii[1], radii[2], 0.0)

    is_open = (
        ui.open_menu is not None
        and ui.open_menu['kind'] == 'dropdown'
        and ui.open_menu['id'] == widget_id
    )
    if is_open:
        ui.open_menu['rect'] = rect
        ui.open_menu['anchor_rect'] = btn_rect
        ui.open_menu['items'] = items

    _render_text_box(
        ui, widget_id, text_rect, data, key, False, left_rad,
        placeholder=placeholder,
    )

    btn_id = (widget_id, 'dd_btn')
    ui.store_rect(btn_id, btn_rect)
    hovered = ui.hit_test(btn_rect, btn_id)
    bg = theme['accent'] if is_open else (
        theme['widget_hot'] if hovered else theme['widget_bg']
    )
    fg = theme['text_on_accent'] if is_open else theme['text']
    border_c = theme['focus_border'] if is_open else theme['border']
    ui.draw_box(
        (widget_id, 'dd_btn_bg'), btn_rect, bg, border_c,
        ui.layer(graphics.LAYER_WIDGET + (2 if is_open else 0)),
        radii=right_rad,
    )
    bx, by, bw, bh = btn_rect
    ui.cache.chevron(
        (widget_id, 'dd_chev'),
        bx + bw * 0.5,
        ui.win_height - (by + bh * 0.5),
        6.0,
        'up' if is_open else 'down',
        fg,
        ui.layer(graphics.LAYER_CONTENT),
        parent=ui.current_clip,
    )


def _render_enum_radio(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
    radii: Radii,
) -> None:
    """Render joined horizontal radio buttons with Blender-style corners."""
    current = prop.get_prop(data, key)
    count = len(items)
    border = ui.theme['border_width']
    for idx, (item_val, item_lbl, item_ico) in enumerate(items):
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
            icon=item_ico,
        )
    if ui.focused_id == widget_id:
        ui.draw_box(
            (widget_id, 'rad_focus'), rect, (0, 0, 0, 0),
            ui.theme['focus_border'], ui.layer(graphics.LAYER_WIDGET + 2),
            radii=radii,
        )


def _render_enum_dropdown(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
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
    ui.draw_box(
        (widget_id, 'dd_bg'), rect, bg,
        theme['focus_border'] if (is_open or focused) else theme['border'],
        ui.layer(graphics.LAYER_WIDGET + (2 if (is_open or focused) else 0)),
        radii=radii,
    )

    current = prop.get_prop(data, key)
    display = str(current)
    cur_ico: Any = None
    for item_val, item_lbl, item_ico in items:
        if item_val == current:
            display = item_lbl
            cur_ico = item_ico
            break

    x, y, w, h = rect
    t_pad = theme['text_padding']
    lbl_x = x
    if cur_ico is not None:
        ico_sz = max(10.0, h - 8.0)
        ico_rect = (x + t_pad, y + (h - ico_sz) * 0.5, ico_sz, ico_sz)
        if icons.draw_icon(
            ui, (widget_id, 'dd_ico'), ico_rect, cur_ico,
            ui.layer(graphics.LAYER_CONTENT), parent=ui.current_clip, color=fg,
        ):
            lbl_x = x + ico_sz + 5.0
    lbl_w = max(1.0, x + w - lbl_x - 18.0)
    lbl_rect = (lbl_x, y, lbl_w, h)
    fitted = _truncate_text(ui, display, max(1.0, lbl_w - theme['text_padding']))
    draw_label(
        ui, (widget_id, 'dd_lbl'), lbl_rect, fitted, align='left', color=fg,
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


def _tab_rects(
    ui: UiContext,
    rect: Rect,
    items: list[tuple[Any, str, Any]],
    expand: bool,
    closable: bool = False,
) -> list[Rect]:
    """Compute per-tab Top-Left rects (compact Qt-style or full-width)."""
    x, y, w, h = rect
    count = len(items)
    if count == 0:
        return []
    border = ui.theme['border_width']
    if expand:
        step_w = (w + border * (count - 1)) / count
        return [
            (
                x + idx * (step_w - border),
                y,
                (x + w - (x + idx * (step_w - border)))
                if idx == count - 1
                else step_w,
                h,
            )
            for idx in range(count)
        ]

    widths: list[float] = []
    for _val, lbl, ico in items:
        tw = ui.text_width(lbl) if lbl else 0.0
        ico_w = (
            max(10.0, h - 8.0) + (6.0 if lbl else 0.0)
            if ico is not None
            else 0.0
        )
        min_w = 48.0 if lbl else (h + 8.0)
        close_w = tab_close_size + 4.0 if closable else 0.0
        widths.append(max(min_w, tw + ico_w + 26.0 + close_w))

    total_w = sum(widths) - border * max(0, count - 1)
    if total_w > w and sum(widths) > 0.0:
        avail = max(1.0, w + border * max(0, count - 1))
        scale = avail / sum(widths)
        widths = [max(24.0, tw * scale) for tw in widths]

    rects: list[Rect] = []
    cx = x
    for idx, tw in enumerate(widths):
        if idx == count - 1 and cx + tw > x + w:
            tw = max(16.0, x + w - cx)
        rects.append((cx, y, tw, h))
        cx += tw - border
    return rects


tab_close_size = 16.0


def _tab_close_rect(tab_rect: Rect) -> Rect:
    """Return the rect of the close cross at the right of a tab."""
    tx, ty, tw, th = tab_rect
    size = tab_close_size
    return (tx + tw - size - 6.0, ty + (th - size) * 0.5, size, size)


def interact_tabs(
    ui: UiContext,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
    expand: bool = False,
    on_close: Any = None,
) -> Any:
    """Handle clicks on a horizontal tab bar and return current active tab.

    With on_close, each tab shows a close cross that calls on_close(value).
    """
    current = prop.get_prop(data, key)
    if rect is None or not items:
        return current
    closable = on_close is not None
    for idx, ((val, _lbl, _ico), tab_rect) in enumerate(
        zip(items, _tab_rects(ui, rect, items, expand, closable)),
    ):
        tab_id = (widget_id, 'tab', idx)
        close_hovered = False
        if closable:
            close_id = (widget_id, 'close', idx)
            close_hovered = ui.hit_test(_tab_close_rect(tab_rect), tab_id)
            if close_hovered:
                ui.hot_id = close_id
            if ui.handle_button_click(close_id, close_hovered):
                on_close(val)
                ui.mark_modified(widget_id)
                current = prop.get_prop(data, key)
                break
        hovered = ui.hit_test(tab_rect, tab_id) and not close_hovered
        if hovered:
            ui.hot_id = tab_id
        if ui.handle_button_click(tab_id, hovered):
            if current != val:
                prop.set_prop(data, key, val)
                current = val
                ui.mark_modified(widget_id)
    return current


def render_tabs(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
    expand: bool = False,
    closable: bool = False,
) -> None:
    """Render a compact Qt/Blender-style top-rounded tab bar."""
    if not items:
        return
    theme = ui.theme
    current = prop.get_prop(data, key)
    x, y, w, h = rect
    border = theme['border_width']
    r = theme['corner_radius']
    content_layer = ui.layer(graphics.LAYER_CONTENT)
    rects = _tab_rects(ui, rect, items, expand, closable)

    if not expand:
        base_rect = (x, y + h - border, w, border)
        ui.draw_rect(
            (widget_id, 'base'), base_rect, theme['border'],
            ui.layer(graphics.LAYER_WIDGET),
        )

    for idx, ((val, lbl, ico), tab_rect) in enumerate(zip(items, rects)):
        tx, _ty, tw, _th = tab_rect
        tab_id = (widget_id, 'tab', idx)
        ui.store_rect(tab_id, tab_rect)
        active = val == current
        hovered = ui.hit_test(tab_rect, tab_id)

        if active:
            bg = theme['panel_header_hot']
            fg = theme['text_active']
        elif hovered:
            bg = theme['widget_hot']
            fg = theme['text']
        else:
            bg = theme['box_bg']
            fg = theme['text_muted']

        order = ui.layer(graphics.LAYER_WIDGET + (1 if active else 0))
        ui.draw_box(
            (tab_id, 'bg'), tab_rect, bg, theme['border'], order,
            border=border, radii=(r, r, 0.0, 0.0),
        )
        if active:
            bar_rect = (tx + 1.0, y + h - 2.0, max(1.0, tw - 2.0), 2.0)
            ui.draw_rect(
                (tab_id, 'ind'), bar_rect, theme['accent'],
                ui.layer(graphics.LAYER_WIDGET_FG),
            )
        if not closable:
            icons.draw_icon_label(
                ui, tab_id, tab_rect, lbl, ico, fg, content_layer,
            )
            continue
        # Label left of the close cross
        close_rect = _tab_close_rect(tab_rect)
        label_w = max(0.0, close_rect[0] - tx)
        if label_w > 1.0:
            icons.draw_icon_label(
                ui, tab_id, (tx, y, label_w, h), lbl, ico, fg, content_layer,
            )
        close_id = (widget_id, 'close', idx)
        close_hot = ui.hot_id == close_id
        if close_hot:
            ui.draw_box(
                (close_id, 'bg'), close_rect, theme['widget_hot'],
                theme['widget_hot'], ui.layer(graphics.LAYER_WIDGET_FG),
                radii=(3.0, 3.0, 3.0, 3.0),
            )
        icons.draw_glyph(
            ui, (close_id, 'x'), close_rect, 'close',
            theme['text'] if close_hot else theme['text_muted'],
            content_layer, parent=ui.current_clip,
        )


def render_image_widget(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    source: Any,
    fit: str = 'contain',
    border: bool = True,
    opacity: float = 1.0,
    radii: Radii | None = None,
) -> None:
    """Render a cached image/texture inside a clipped layout box."""
    theme = ui.theme
    rad = _default_radii(ui, radii)
    x, y, w, h = rect

    if border:
        ui.draw_box(
            (widget_id, 'img_bg'), rect, theme['input_bg'], theme['border'],
            ui.layer(graphics.LAYER_WIDGET), radii=rad,
        )

    img = ui.cache.resolve_image(source)
    if img is None:
        ui.draw_text(
            (widget_id, 'img_miss'), 'No Image', x + w * 0.5, y + h * 0.5,
            theme['text_muted'], ui.layer(graphics.LAYER_CONTENT),
            align='center',
        )
        return

    pad = 2.0 if border else 0.0
    vx, vy = x + pad, y + pad
    vw, vh = max(1.0, w - 2.0 * pad), max(1.0, h - 2.0 * pad)
    img_w, img_h = icons.image_dimensions(img)

    if fit == 'stretch':
        dw, dh = vw, vh
    elif fit == 'cover':
        scale = max(vw / img_w, vh / img_h)
        dw, dh = img_w * scale, img_h * scale
    else:
        scale = min(vw / img_w, vh / img_h)
        dw, dh = img_w * scale, img_h * scale

    dx = vx + (vw - dw) * 0.5
    dy = vy + (vh - dh) * 0.5
    clip_group = ui.scissor(
        (widget_id, 'img_clip'), (vx, vy, vw, vh),
        ui.layer(graphics.LAYER_WIDGET_FG),
    )
    ui.cache.sprite(
        (widget_id, 'img_spr'),
        img,
        graphics.to_gl_rect((dx, dy, dw, dh), ui.win_height),
        0,
        parent=clip_group,
        opacity=opacity,
    )
