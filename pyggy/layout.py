"""Geometry layout layer (layout): pure Top-Left (0, 0) single-pass tree.

Supports both flat Blender-style sub-layouts (``col = layout.column();
col.prop(...)``) and optional ``with`` blocks (``with layout.frame(...):``).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from pyggy import (
    canvas as canvas_mod,
    common as graphics,
    overlays,
    prop,
    views,
    widgets,
)

if TYPE_CHECKING:
    from pyggy.ui import UiContext

Rect = tuple[float, float, float, float]
CornerMask = tuple[bool, bool, bool, bool]
Radii = tuple[float, float, float, float]

_ALL_CORNERS: CornerMask = (True, True, True, True)
_AUTO_HEIGHT: Any = object()
_NO_DEFAULT: Any = object()


def _clone_default(default: Any, current: Any) -> Any:
    """Copy a default value while preserving list/tuple container type"""
    if isinstance(default, (list, tuple)):
        if isinstance(current, tuple):
            return tuple(default)
        return list(default)
    return default


def _intersect_rects(a: Rect | None, b: Rect | None) -> Rect | None:
    """Return the intersection of two optional Top-Left rectangles."""
    if a is None:
        return b
    if b is None:
        return a
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[0] + a[2], b[0] + b[2])
    y1 = min(a[1] + a[3], b[1] + b[3])
    return (x0, y0, max(0.0, x1 - x0), max(0.0, y1 - y0))


def _child_mask(
    parent_mask: CornerMask,
    align: bool,
    horizontal: bool,
    idx: int,
    total: int,
) -> CornerMask:
    """Compute (tl, tr, br, bl) rounding flags for an aligned child."""
    if not align:
        return _ALL_CORNERS
    ptl, ptr, pbr, pbl = parent_mask
    first = idx == 0
    last = idx >= total - 1
    if horizontal:
        return (
            ptl and first,
            ptr and last,
            pbr and last,
            pbl and first,
        )
    return (
        ptl and first,
        ptr and first,
        pbr and last,
        pbl and last,
    )


def _mask_to_radii(mask: CornerMask, radius: float) -> Radii:
    """Convert a 4-corner boolean mask into pixel corner radii."""
    return (
        radius if mask[0] else 0.0,
        radius if mask[1] else 0.0,
        radius if mask[2] else 0.0,
        radius if mask[3] else 0.0,
    )


def _normalize_weights(
    raw_weights: list[float] | tuple[float, ...] | None,
    count: int,
) -> list[float]:
    """Return count positive weights normalized to sum to 1.0."""
    if count <= 0:
        return []
    if not raw_weights:
        return [1.0 / count] * count
    vals = [max(0.01, v) for v in raw_weights[:count]]
    if len(vals) < count:
        avg = sum(vals) / len(vals)
        vals.extend([avg] * (count - len(vals)))
    total = sum(vals)
    return [v / total for v in vals]


def _resolve_collapsible(
    raw: bool | list[bool] | tuple[bool, ...] | None,
    count: int,
) -> list[bool]:
    """Normalize collapsible flag into a per-pane boolean list."""
    if not raw:
        return [False] * count
    if isinstance(raw, bool):
        return [True] * count
    flags = [bool(v) for v in raw[:count]]
    if len(flags) < count:
        flags.extend([False] * (count - len(flags)))
    return flags


def _find_open_neighbor(weights: list[float], idx: int) -> int | None:
    """Return index of an adjacent (or any other) open pane."""
    total = len(weights)
    order = (
        [idx + 1, idx - 1] if idx == 0 else [idx - 1, idx + 1]
    ) + list(range(total))
    for j in order:
        if 0 <= j < total and j != idx and weights[j] > 1e-6:
            return j
    return None


def _sync_panes_open(
    node_id: Any,
    weights: list[float],
    defaults: list[float],
    panes_open: list[bool] | None,
    ui: UiContext,
) -> None:
    """Sync weights with an external panes_open list before solving."""
    if panes_open is None or len(panes_open) != len(weights):
        return
    saved = ui.split_saved_weights.setdefault(node_id, {})
    for idx in range(len(weights)):
        is_open = weights[idx] > 1e-6
        want_open = bool(panes_open[idx])
        if is_open and not want_open:
            nbr = _find_open_neighbor(weights, idx)
            if nbr is not None:
                saved[idx] = weights[idx]
                weights[nbr] += weights[idx]
                weights[idx] = 0.0
        elif not is_open and want_open:
            nbr = _find_open_neighbor(weights, idx)
            if nbr is not None:
                restore = saved.get(idx, defaults[idx])
                take = max(0.05, min(restore, weights[nbr] * 0.6))
                weights[idx] = take
                weights[nbr] = max(0.05, weights[nbr] - take)
    total = sum(weights)
    if total > 1e-6 and abs(total - 1.0) > 1e-6:
        inv = 1.0 / total
        for idx in range(len(weights)):
            weights[idx] *= inv


def _update_split_drag(
    node_id: Any,
    weights: list[float],
    defaults: list[float],
    hit_rects: list[Rect],
    span: float,
    horizontal: bool,
    ui: UiContext,
    collapsible: list[bool] | None = None,
    panes_open: list[bool] | None = None,
) -> tuple[int, int]:
    """Handle splitter divider drag/hover and return (drag_idx, hover_idx)."""
    drag = ui.split_drag
    drag_idx = -1
    hover_idx = -1
    mouse_pos = ui.mouse_x if horizontal else ui.mouse_y
    saved = ui.split_saved_weights.setdefault(node_id, {})

    if drag is not None and drag['id'] == node_id:
        idx = drag['index']
        if 0 <= idx < len(weights) - 1:
            can_a = bool(collapsible and collapsible[idx])
            can_b = bool(collapsible and collapsible[idx + 1])
            sw = drag['start_weights']
            pair = sw[idx] + sw[idx + 1]
            min_px = 64.0 if (can_a or can_b) else 48.0
            min_f = min(pair * 0.45, min_px / max(1.0, drag['span']))
            snap_f = min_f * 0.55

            if ui.mouse_down:
                drag_idx = idx
                delta = (mouse_pos - drag['start_mouse']) / max(
                    1.0, drag['span'],
                )
                raw_a = sw[idx] + delta
                raw_b = pair - raw_a
                was_a_open = weights[idx] > 1e-6
                was_b_open = weights[idx + 1] > 1e-6

                if can_a and raw_a <= snap_f:
                    if was_a_open:
                        saved[idx] = max(
                            min_f,
                            sw[idx] if sw[idx] > 1e-6 else defaults[idx],
                        )
                    new_a, new_b = 0.0, pair
                elif can_b and raw_b <= snap_f:
                    if was_b_open:
                        saved[idx + 1] = max(
                            min_f,
                            sw[idx + 1]
                            if sw[idx + 1] > 1e-6
                            else defaults[idx + 1],
                        )
                    new_a, new_b = pair, 0.0
                else:
                    new_a = max(min_f, min(pair - min_f, raw_a))
                    new_b = pair - new_a

                if (
                    abs(new_a - weights[idx]) > 1e-6
                    or abs(new_b - weights[idx + 1]) > 1e-6
                ):
                    weights[idx] = new_a
                    weights[idx + 1] = new_b
                    now_a_open = new_a > 1e-6
                    now_b_open = new_b > 1e-6
                    if panes_open is not None and len(panes_open) == len(
                        weights,
                    ):
                        panes_open[idx] = now_a_open
                        panes_open[idx + 1] = now_b_open
                    if now_a_open != was_a_open or now_b_open != was_b_open:
                        ui.request_redraw()
                ui.set_cursor('size_ew' if horizontal else 'size_ns')
            elif (
                ui.mouse_released
                and abs(mouse_pos - drag['start_mouse']) < 4.0
            ):
                # Pure click on a collapsed edge handle restores the pane
                if sw[idx] <= 1e-6 and can_a:
                    restore = saved.get(idx, defaults[idx])
                    new_a = max(min_f, min(pair - min_f, restore))
                    weights[idx] = new_a
                    weights[idx + 1] = pair - new_a
                    if panes_open is not None and len(panes_open) == len(
                        weights,
                    ):
                        panes_open[idx] = True
                    ui.request_redraw()
                elif sw[idx + 1] <= 1e-6 and can_b:
                    restore = saved.get(idx + 1, defaults[idx + 1])
                    new_b = max(min_f, min(pair - min_f, restore))
                    weights[idx + 1] = new_b
                    weights[idx] = pair - new_b
                    if panes_open is not None and len(panes_open) == len(
                        weights,
                    ):
                        panes_open[idx + 1] = True
                    ui.request_redraw()
        return drag_idx, hover_idx

    if ui.disabled or ui.split_drag is not None:
        return drag_idx, hover_idx

    for idx, rect in enumerate(hit_rects):
        if ui.hit_test(rect):
            hover_idx = idx
            ui.set_cursor('size_ew' if horizontal else 'size_ns')
            if ui.mouse_pressed:
                ui.split_drag = {
                    'id': node_id,
                    'index': idx,
                    'start_mouse': mouse_pos,
                    'start_weights': list(weights),
                    'span': max(1.0, span),
                }
                drag_idx = idx
            break
    return drag_idx, hover_idx


def _draw_split_handles(
    node_id: Any,
    gaps: list[Rect],
    horizontal: bool,
    drag_idx: int,
    hover_idx: int,
    ui: UiContext,
    collapsed_gaps: list[bool] | None = None,
) -> None:
    """Render subtle draggable divider grips inside resizable gaps."""
    theme = ui.theme
    for idx, (gx, gy, gw, gh) in enumerate(gaps):
        active = idx == drag_idx
        hot = idx == hover_idx
        is_col = bool(collapsed_gaps and collapsed_gaps[idx])
        col = (
            theme['accent']
            if active
            else (
                theme['scrollbar_thumb_hot']
                if hot
                else (
                    theme['scrollbar_thumb']
                    if is_col
                    else theme['separator']
                )
            )
        )
        thick = 2.0 if (active or hot or is_col) else 1.0
        if horizontal:
            bar_h = (
                gh
                if (active or hot)
                else (
                    min(54.0, gh * 0.45)
                    if is_col
                    else min(36.0, gh * 0.35)
                )
            )
            bar_rect = (
                gx + (gw - thick) * 0.5,
                gy + (gh - bar_h) * 0.5,
                thick,
                max(2.0, bar_h),
            )
        else:
            bar_w = (
                gw
                if (active or hot)
                else (
                    min(54.0, gw * 0.45)
                    if is_col
                    else min(36.0, gw * 0.35)
                )
            )
            bar_rect = (
                gx + (gw - bar_w) * 0.5,
                gy + (gh - thick) * 0.5,
                max(2.0, bar_w),
                thick,
            )
        ui.cache.rect(
            (node_id, 's_hdl', idx),
            graphics.to_gl_rect(bar_rect, ui.win_height),
            col,
            ui.layer(graphics.LAYER_WIDGET_FG),
            parent=ui.current_clip,
            radii=(1.0, 1.0, 1.0, 1.0),
        )


def _measure_column_height(
    children: list[dict[str, Any]],
    w: float,
    gap: float,
    ui: UiContext,
) -> float:
    """Measure non-stretch vertical height of a column without rendering."""
    flow = [
        c for c in children
        if not c.get('absolute') and c['kind'] != 'stretch'
    ]
    if not flow:
        return 0.0
    total = sum(_measure_height(c, w, ui) for c in flow)
    return total + gap * (len(flow) - 1)


def _measure_height(
    node: dict[str, Any], w: float, ui: UiContext,
) -> float:
    """Estimate natural height of a node for stretch slack computation."""
    kind = node['kind']
    if kind == 'stretch':
        return 0.0
    if kind == 'leaf':
        return node['height'] if node['height'] is not None else 200.0
    if kind == 'frame':
        if node.get('absolute'):
            return 0.0
        return node['height'] if node['height'] is not None else 200.0
    if kind == 'canvas':
        if node.get('absolute'):
            return 0.0
        return node['height'] if node['height'] is not None else 200.0
    if kind == 'menu_bar':
        bh = node['height']
        if node.get('full_width'):
            return max(0.0, bh - ui.theme['padding'])
        return bh
    if kind == 'column':
        if node.get('height') is not None:
            return node['height']
        return _measure_column_height(
            node['children'], w, node['spacing'], ui,
        )
    if kind == 'row':
        children = [c for c in node['children'] if c['kind'] != 'stretch']
        if not children:
            return 0.0
        cw = max(1.0, w / len(children))
        return max(_measure_height(c, cw, ui) for c in children)
    if kind == 'box':
        pad = node['padding']
        inner = _measure_column_height(
            node['children'],
            max(1.0, w - 2.0 * pad),
            node['spacing'],
            ui,
        )
        return inner + 2.0 * pad
    if kind == 'panel':
        theme = ui.theme
        hdr_h = theme['panel_header_height']
        if not node.get('is_open', True):
            return hdr_h
        pad = theme['padding']
        border = theme['border_width']
        inner = _measure_column_height(
            node['children'],
            max(1.0, w - 2.0 * pad),
            node['spacing'],
            ui,
        )
        return hdr_h + inner + 2.0 * pad - border
    return 0.0


def _has_fill_height(node: dict[str, Any]) -> bool:
    """Return True if node (or a flow descendant) stretches vertically."""
    kind = node['kind']
    if kind in ('leaf', 'frame', 'canvas'):
        return not node.get('absolute') and node.get('height') is None
    if kind == 'column':
        if node.get('height') is not None:
            return False
        if node.get('weights') is not None or node.get('resizable'):
            return True
        return any(_has_fill_height(c) for c in node.get('children', ()))
    if kind == 'row':
        return any(_has_fill_height(c) for c in node.get('children', ()))
    return False


def _solve_children_column(
    children: list[dict[str, Any]],
    x: float,
    y: float,
    w: float,
    gap: float,
    align: bool,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Lay out children vertically and return their combined height."""
    flow = [c for c in children if not c.get('absolute')]
    absolute = [c for c in children if c.get('absolute')]
    total = len(flow)
    stretches = [c for c in flow if c['kind'] == 'stretch']

    if not stretches:
        last_fill = -1
        for idx in range(total - 1, -1, -1):
            if _has_fill_height(flow[idx]):
                last_fill = idx
                break
        fill_reserve = 0.0
        if 0 <= last_fill < total - 1:
            tail = flow[last_fill + 1:]
            fill_reserve = (
                sum(_measure_height(c, w, ui) for c in tail)
                + gap * len(tail)
            )
        cy = y
        bottom = (y + avail_h) if avail_h is not None else None
        for idx, child in enumerate(flow):
            mask = _child_mask(corner_mask, align, False, idx, total)
            if idx == last_fill and last_fill < total - 1:
                base_avail = (
                    (bottom - cy)
                    if bottom is not None
                    else _fill_height(cy, ui)
                )
                child_avail: float | None = max(
                    40.0, base_avail - fill_reserve,
                )
            else:
                child_avail = (
                    max(40.0, bottom - cy) if bottom is not None else None
                )
            ch = solve_node(
                child, x, cy, w, mask, box_depth, ui, avail_h=child_avail,
            )
            cy += ch + gap
        for child in absolute:
            solve_node(child, x, y, w, _ALL_CORNERS, 0, ui)
        return max(0.0, cy - gap - y) if total > 0 else 0.0

    non_stretch = [c for c in flow if c['kind'] != 'stretch']
    ns_total = len(non_stretch)
    fixed_h = (
        sum(_measure_height(c, w, ui) for c in non_stretch)
        + gap * max(0, ns_total - 1)
    )
    total_h = avail_h if avail_h is not None else _fill_height(y, ui)
    slack = max(0.0, total_h - fixed_h)
    w_sum = sum(c.get('weight', 1.0) for c in stretches)

    cy = y
    ns_idx = 0
    for child in flow:
        if child['kind'] == 'stretch':
            cy += slack * (child.get('weight', 1.0) / w_sum)
            continue
        mask = _child_mask(corner_mask, align, False, ns_idx, ns_total)
        ch = solve_node(child, x, cy, w, mask, box_depth, ui)
        cy += ch
        ns_idx += 1
        if ns_idx < ns_total:
            cy += gap
    for child in absolute:
        solve_node(child, x, y, w, _ALL_CORNERS, 0, ui)
    return max(0.0, cy - y)


def _fill_height(y: float, ui: UiContext) -> float:
    """Compute remaining height down to enclosing clip or window bottom."""
    pad = ui.theme['padding']
    if ui.current_clip_rect is not None:
        _, cy, _, ch = ui.current_clip_rect
        bottom = cy + ch - pad
    else:
        bottom = ui.win_height - pad
    return max(40.0, bottom - y)


def _solve_frame(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Resolve a clipped, optionally scrollable frame or scroll_area."""
    theme = ui.theme
    pad = node['padding']
    r = theme['corner_radius']
    is_abs = node['absolute']

    fx = node['x'] if is_abs else x
    fy = node['y'] if is_abs else y
    if node['width'] is not None:
        fw = node['width']
    elif is_abs:
        fw = max(40.0, ui.win_width - fx - theme['padding'])
    else:
        fw = w
    if node['height'] is not None:
        fh = node['height']
    elif not is_abs and avail_h is not None:
        fh = max(40.0, avail_h)
    else:
        fh = _fill_height(fy, ui)

    frame_rect = (fx, fy, fw, fh)
    ui.store_rect(node['id'], frame_rect)

    if node['border']:
        widgets.draw_box_bg(
            ui,
            node['id'],
            frame_rect,
            depth=box_depth,
            bg_color=theme['frame_bg'],
            radii=_mask_to_radii(corner_mask, r),
        )

    scrollable = node['scrollable']
    sb_reserve = (theme['scrollbar_width'] + 6.0) if scrollable else 0.0
    view_rect = (
        fx + 1.0,
        fy + 1.0,
        max(1.0, fw - 2.0),
        max(1.0, fh - 2.0),
    )
    scroll_state = ui.get_scroll(node['id']) if scrollable else None
    scroll_y = scroll_state[1] if scroll_state is not None else 0.0

    # Push nested ScissorGroup and Top-Left clip rect
    prev_clip = ui.current_clip
    prev_clip_rect = ui.current_clip_rect
    clip_order = ui.layer(graphics.LAYER_WIDGET + min(box_depth, 8))
    ui.current_clip = ui.scissor(
        (node['id'], 'clip'), view_rect, clip_order, parent=prev_clip,
    )
    ui.current_clip_rect = _intersect_rects(prev_clip_rect, view_rect)

    inner_x = fx + pad
    inner_y = fy + pad - scroll_y
    inner_w = max(1.0, fw - 2.0 * pad - sb_reserve)
    inner_h = _solve_children_column(
        node['children'],
        inner_x,
        inner_y,
        inner_w,
        node['spacing'],
        False,
        _ALL_CORNERS,
        0,
        ui,
        avail_h=max(40.0, fh - 2.0 * pad),
    )

    ui.current_clip = prev_clip
    ui.current_clip_rect = prev_clip_rect

    if scrollable and scroll_state is not None:
        total_content_h = inner_h + 2.0 * pad
        views.handle_scrollbar_v(
            ui, node['id'], view_rect, total_content_h, scroll_state,
        )

    return 0.0 if is_abs else fh


def solve_popup(node: dict[str, Any], ui: UiContext) -> Rect:
    """Resolve and render a floating or centered modal popup panel."""
    theme = ui.theme
    pad = theme['padding']
    r = theme['corner_radius']
    centered = node.get('centered', False)
    pw = round(min(node['width'], max(120.0, ui.win_width - 16.0)))
    inner_w = max(1.0, pw - 2.0 * pad)
    fixed_h = node.get('height')

    if fixed_h is not None:
        total_h = round(min(fixed_h, max(40.0, ui.win_height - 16.0)))
        avail_h: float | None = max(1.0, total_h - 2.0 * pad)
    else:
        est_h = _measure_column_height(
            node['children'], inner_w, node['spacing'], ui,
        )
        total_h = round(est_h + 2.0 * pad)
        avail_h = None

    if centered:
        px = round(max(4.0, (ui.win_width - pw) * 0.5))
        py = round(max(4.0, (ui.win_height - total_h) * 0.5))
    else:
        px, py = node['pos']
        px = round(max(4.0, min(px, ui.win_width - pw - 4.0)))
        py = round(max(4.0, min(py, ui.win_height - total_h - 4.0)))

    focus_mark = len(ui._next_focusables)
    inner_h = _solve_children_column(
        node['children'],
        px + pad,
        py + pad,
        inner_w,
        node['spacing'],
        False,
        _ALL_CORNERS,
        1,
        ui,
        avail_h=avail_h,
    )

    if fixed_h is None:
        actual_h = round(inner_h + 2.0 * pad)
        if abs(actual_h - total_h) > 0.5:
            total_h = actual_h
            if centered:
                py = round(max(4.0, (ui.win_height - total_h) * 0.5))
            else:
                py = round(max(4.0, min(py, ui.win_height - total_h - 4.0)))
            del ui._next_focusables[focus_mark:]
            _solve_children_column(
                node['children'],
                px + pad,
                py + pad,
                inner_w,
                node['spacing'],
                False,
                _ALL_CORNERS,
                1,
                ui,
            )

    if node.get('backdrop', False):
        ui.draw_rect(
            (node['id'], 'backdrop'),
            (0.0, 0.0, ui.win_width, ui.win_height),
            theme['overlay_backdrop'],
            ui.layer(graphics.LAYER_BG),
            parent=None,
        )

    pop_rect = (px, py, pw, total_h)
    widgets.draw_box_bg(
        ui,
        node['id'],
        pop_rect,
        depth=0,
        bg_color=theme['overlay_bg'],
        border_color=theme['overlay_border'],
        radii=(r, r, r, r),
    )
    return pop_rect


def solve_node(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Resolve Top-Left geometry for node, store ui.rects, and render"""
    if not node.get('enabled', True) and not ui.disabled:
        prev_disabled = ui.disabled
        prev_alpha = getattr(ui.cache, 'alpha_scale', 1.0)
        ui.disabled = True
        ui.cache.alpha_scale = ui.theme['disabled_alpha']
        res = _solve_node_inner(
            node, x, y, w, corner_mask, box_depth, ui, avail_h=avail_h,
        )
        ui.disabled = prev_disabled
        ui.cache.alpha_scale = prev_alpha
        return res
    return _solve_node_inner(
        node, x, y, w, corner_mask, box_depth, ui, avail_h=avail_h,
    )


def _solve_menu_bar(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
) -> float:
    """Resolve and render a horizontal menu_bar and its top-level items."""
    theme = ui.theme
    r = theme['corner_radius']
    bh = node['height']
    full = node['full_width']
    bx = 0.0 if full else x
    by = 0.0 if full else y
    bw = ui.win_width if full else w
    bar_rect = (bx, by, bw, bh)
    ui.store_rect(node['id'], bar_rect)
    widgets.draw_box_bg(
        ui,
        node['id'],
        bar_rect,
        depth=box_depth,
        bg_color=theme['panel_header'],
        radii=(0.0, 0.0, 0.0, 0.0) if full else _mask_to_radii(
            corner_mask, r,
        ),
    )
    cx = bx + 4.0
    for child in node['children']:
        iw = child['width']
        irect = (cx, by, iw, bh)
        ui.store_rect(child['id'], irect)
        if not child.get('enabled', True) and not ui.disabled:
            prev_d = ui.disabled
            prev_a = getattr(ui.cache, 'alpha_scale', 1.0)
            ui.disabled = True
            ui.cache.alpha_scale = ui.theme['disabled_alpha']
            overlays.render_menu_bar_item(
                ui, child['id'], irect, child['title'],
            )
            ui.disabled = prev_d
            ui.cache.alpha_scale = prev_a
        else:
            overlays.render_menu_bar_item(
                ui, child['id'], irect, child['title'],
            )
        cx += iw + 2.0
    return bh if not full else max(0.0, bh - y)


def _solve_column(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Resolve a plain, weighted, or resizable vertical column."""
    children = node['children']
    raw_w = node.get('weights')
    resizable = node.get('resizable', False)
    if raw_w is None and not resizable:
        exp_h = node.get('height')
        eff_avail = exp_h if exp_h is not None else avail_h
        col_h = _solve_children_column(
            children, x, y, w, node['spacing'], node['align'],
            corner_mask, box_depth, ui, avail_h=eff_avail,
        )
        out_h = exp_h if exp_h is not None else col_h
        ui.store_rect(node['id'], (x, y, w, out_h))
        return out_h
    flow = [c for c in children if not c.get('absolute')]
    absolute = [c for c in children if c.get('absolute')]
    total = len(flow)
    if total == 0:
        return 0.0
    gap = node['spacing']
    exp_h = node.get('height')
    total_h = (
        exp_h
        if exp_h is not None
        else (avail_h if avail_h is not None else _fill_height(y, ui))
    )
    span = max(1.0, total_h - gap * max(0, total - 1))
    defaults = _normalize_weights(raw_w, total)
    weights = (
        ui.get_split_weights(node['id'], defaults) if resizable else defaults
    )
    col_flags = _resolve_collapsible(node.get('collapsible'), total)
    panes_open = node.get('panes_open')
    if resizable:
        _sync_panes_open(node['id'], weights, defaults, panes_open, ui)
    drag_idx = -1
    hover_idx = -1
    if resizable and total > 1:
        hit_rects: list[Rect] = []
        hy = y
        for idx in range(total - 1):
            hy += span * weights[idx]
            hit_rects.append((x, hy - 2.0, w, gap + 4.0))
            hy += gap
        drag_idx, hover_idx = _update_split_drag(
            node['id'], weights, defaults, hit_rects, span, False, ui,
            collapsible=col_flags, panes_open=panes_open,
        )
    open_ids = [i for i in range(total) if weights[i] > 1e-6]
    last_open = open_ids[-1] if open_ids else -1
    cy = y
    gaps: list[Rect] = []
    for idx, child in enumerate(flow):
        if weights[idx] <= 1e-6:
            ch = 0.0
        else:
            if idx == last_open:
                trailing = (total - 1 - idx) * gap
                ch = max(1.0, y + total_h - trailing - cy)
            else:
                ch = max(1.0, span * weights[idx])
            mask = _child_mask(corner_mask, node['align'], False, idx, total)
            solve_node(child, x, cy, w, mask, box_depth, ui, avail_h=ch)
        cy += ch
        if idx < total - 1:
            gaps.append((x, cy, w, gap))
            cy += gap
    for child in absolute:
        solve_node(child, x, y, w, _ALL_CORNERS, 0, ui)
    ui.store_rect(node['id'], (x, y, w, total_h))
    if resizable and gaps:
        col_gaps = [
            weights[i] <= 1e-6 or weights[i + 1] <= 1e-6
            for i in range(len(gaps))
        ]
        _draw_split_handles(
            node['id'], gaps, False, drag_idx, hover_idx, ui,
            collapsed_gaps=col_gaps,
        )
    return total_h


def _node_hint_width(node: dict[str, Any]) -> float:
    """Return natural width for a node placed inside a stretch row."""
    hint = node.get('hint_w')
    if hint:
        return float(hint)
    if node.get('kind') == 'row':
        children = [c for c in node['children'] if c['kind'] != 'stretch']
        if children:
            gap = node.get('spacing', 0.0)
            return sum(_node_hint_width(c) for c in children) + gap * (
                len(children) - 1
            )
    return 100.0


def _solve_stretch_row(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    gap: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Resolve a horizontal row containing one or more flexible stretchers."""
    children = node['children']
    stretches = [c for c in children if c['kind'] == 'stretch']
    non_stretch = [c for c in children if c['kind'] != 'stretch']
    ns_total = len(non_stretch)
    ns_widths = [_node_hint_width(c) for c in non_stretch]
    fixed_w = sum(ns_widths) + gap * max(0, ns_total - 1)
    if fixed_w > w and sum(ns_widths) > 0.0:
        scale = max(0.1, (w - gap * max(0, ns_total - 1))) / sum(ns_widths)
        ns_widths = [max(16.0, nw * scale) for nw in ns_widths]
        fixed_w = sum(ns_widths) + gap * max(0, ns_total - 1)
    slack = max(0.0, w - fixed_w)
    w_sum = sum(c.get('weight', 1.0) for c in stretches)
    cx = x
    max_h = 0.0
    ns_idx = 0
    for idx, child in enumerate(children):
        if child['kind'] == 'stretch':
            cx += slack * (child.get('weight', 1.0) / w_sum)
            continue
        cw = ns_widths[ns_idx]
        if node['align']:
            ptl, ptr, pbr, pbl = corner_mask
            first = idx == 0 or children[idx - 1]['kind'] == 'stretch'
            last = (
                idx + 1 >= len(children)
                or children[idx + 1]['kind'] == 'stretch'
            )
            mask = (ptl and first, ptr and last, pbr and last, pbl and first)
        else:
            mask = _ALL_CORNERS
        if (
            child['kind'] == 'row'
            and child.get('weights') is None
            and not child.get('resizable')
            and not any(c['kind'] == 'stretch' for c in child['children'])
        ):
            ch = _solve_stretch_row(
                child, cx, y, cw, child['spacing'], mask, box_depth, ui,
                avail_h=avail_h,
            )
        else:
            ch = solve_node(child, cx, y, cw, mask, box_depth, ui, avail_h=avail_h)
        max_h = max(max_h, ch)
        cx += cw
        ns_idx += 1
        if ns_idx < ns_total:
            cx += gap
    ui.store_rect(node['id'], (x, y, w, max_h))
    return max_h


def _solve_row(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Resolve an equal-column, stretched, weighted, or resizable row."""
    children = node['children']
    total = len(children)
    if total == 0:
        return 0.0
    gap = node['spacing']
    raw_w = node.get('weights')
    resizable = node.get('resizable', False)
    if raw_w is None and not resizable:
        if any(c['kind'] == 'stretch' for c in children):
            return _solve_stretch_row(
                node, x, y, w, gap, corner_mask, box_depth, ui,
                avail_h=avail_h,
            )
        cols = max(total, node['columns'] or total)
        item_w = max(1.0, (w - gap * (cols - 1)) / cols)
        cx = x
        max_h = 0.0
        for idx, child in enumerate(children):
            cw = max(1.0, x + w - cx) if idx == cols - 1 else item_w
            mask = _child_mask(corner_mask, node['align'], True, idx, total)
            ch = solve_node(
                child, cx, y, cw, mask, box_depth, ui, avail_h=avail_h,
            )
            cx += item_w + gap
            max_h = max(max_h, ch)
        ui.store_rect(node['id'], (x, y, w, max_h))
        return max_h

    span = max(1.0, w - gap * max(0, total - 1))
    defaults = _normalize_weights(raw_w, total)
    weights = (
        ui.get_split_weights(node['id'], defaults) if resizable else defaults
    )
    col_flags = _resolve_collapsible(node.get('collapsible'), total)
    panes_open = node.get('panes_open')
    if resizable:
        _sync_panes_open(node['id'], weights, defaults, panes_open, ui)
    drag_idx = -1
    hover_idx = -1
    if resizable and total > 1:
        prev_r = ui.rects.get(node['id'])
        est_h = (
            prev_r[3]
            if prev_r is not None
            else (avail_h if avail_h is not None else _fill_height(y, ui))
        )
        hit_rects: list[Rect] = []
        hx = x
        for idx in range(total - 1):
            hx += span * weights[idx]
            hit_rects.append((hx - 2.0, y, gap + 4.0, est_h))
            hx += gap
        drag_idx, hover_idx = _update_split_drag(
            node['id'], weights, defaults, hit_rects, span, True, ui,
            collapsible=col_flags, panes_open=panes_open,
        )
    open_ids = [i for i in range(total) if weights[i] > 1e-6]
    last_open = open_ids[-1] if open_ids else -1
    cx = x
    max_h = 0.0
    gap_xs: list[float] = []
    for idx, child in enumerate(children):
        if weights[idx] <= 1e-6:
            cw = 0.0
        else:
            if idx == last_open:
                trailing = (total - 1 - idx) * gap
                cw = max(1.0, x + w - trailing - cx)
            else:
                cw = max(1.0, span * weights[idx])
            mask = _child_mask(corner_mask, node['align'], True, idx, total)
            ch = solve_node(
                child, cx, y, cw, mask, box_depth, ui, avail_h=avail_h,
            )
            max_h = max(max_h, ch)
        cx += cw
        if idx < total - 1:
            gap_xs.append(cx)
            cx += gap
    ui.store_rect(node['id'], (x, y, w, max_h))
    if resizable and gap_xs:
        gaps = [(gx, y, gap, max_h) for gx in gap_xs]
        col_gaps = [
            weights[i] <= 1e-6 or weights[i + 1] <= 1e-6
            for i in range(len(gaps))
        ]
        _draw_split_handles(
            node['id'], gaps, True, drag_idx, hover_idx, ui,
            collapsed_gaps=col_gaps,
        )
    return max_h


def _solve_panel(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    box_depth: int,
    ui: UiContext,
) -> float:
    """Resolve and render a collapsible panel header and optional body."""
    theme = ui.theme
    r = theme['corner_radius']
    hdr_h = theme['panel_header_height']
    hdr_rect = (x, y, w, hdr_h)
    ui.store_rect(node['id'], hdr_rect)
    is_open = node['is_open']
    widgets.render_panel_header(
        ui, node['id'], hdr_rect, node['title'], is_open,
    )
    if not is_open:
        return hdr_h
    pad = theme['padding']
    border = theme['border_width']
    body_y = y + hdr_h - border
    inner_h = _solve_children_column(
        node['children'], x + pad, body_y + pad, max(1.0, w - 2.0 * pad),
        node['spacing'], False, _ALL_CORNERS, box_depth + 1, ui,
    )
    body_h = inner_h + 2.0 * pad
    widgets.draw_box_bg(
        ui, (node['id'], 'body'), (x, body_y, w, body_h),
        depth=box_depth, bg_color=theme['panel_bg'], radii=(0.0, 0.0, r, r),
    )
    return hdr_h + body_h - border


def _solve_node_inner(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: UiContext,
    avail_h: float | None = None,
) -> float:
    """Inner solver dispatching each layout node kind."""
    r = ui.theme['corner_radius']
    kind = node['kind']

    if kind == 'stretch':
        return 0.0
    if kind == 'leaf':
        raw_h = node['height']
        if raw_h is None:
            h = (
                max(40.0, avail_h) if avail_h is not None
                else _fill_height(y, ui)
            )
        else:
            h = raw_h
        rect = (x, y, w, h)
        ui.store_rect(node['id'], rect)
        node['render'](rect, _mask_to_radii(corner_mask, r))
        return h
    if kind == 'frame':
        return _solve_frame(
            node, x, y, w, corner_mask, box_depth, ui, avail_h=avail_h,
        )
    if kind == 'canvas':
        cv = node['canvas']
        is_abs = node['absolute']
        if is_abs:
            rect = cv.rect
        else:
            if node['height'] is not None:
                ch = node['height']
            elif avail_h is not None:
                ch = max(40.0, avail_h)
            else:
                ch = _fill_height(y, ui)
            rect = (x, y, w, ch)
        cv.commit(rect, _mask_to_radii(corner_mask, r), box_depth)
        return 0.0 if is_abs else rect[3]
    if kind == 'menu_bar':
        return _solve_menu_bar(node, x, y, w, corner_mask, box_depth, ui)
    if kind == 'column':
        return _solve_column(
            node, x, y, w, corner_mask, box_depth, ui, avail_h=avail_h,
        )
    if kind == 'row':
        return _solve_row(
            node, x, y, w, corner_mask, box_depth, ui, avail_h=avail_h,
        )
    if kind == 'box':
        pad = node['padding']
        inner_h = _solve_children_column(
            node['children'], x + pad, y + pad, max(1.0, w - 2.0 * pad),
            node['spacing'], False, _ALL_CORNERS, box_depth + 1, ui,
        )
        total_h = inner_h + 2.0 * pad
        box_rect = (x, y, w, total_h)
        ui.store_rect(node['id'], box_rect)
        widgets.draw_box_bg(
            ui, node['id'], box_rect,
            depth=box_depth, radii=_mask_to_radii(corner_mask, r),
        )
        return total_h
    if kind == 'panel':
        return _solve_panel(node, x, y, w, box_depth, ui)
    return 0.0


class Layout:
    """Blender-inspired sub-layout handle supporting flat and ``with`` APIs."""

    def __init__(
        self,
        ui: UiContext,
        node: dict[str, Any] | None = None,
        suppressed: bool = False,
        parent: 'Layout | None' = None,
        in_overlay: bool = False,
        enabled: bool = True,
        scope_id: Any = None,
    ) -> None:
        self.ui = ui
        self._node: dict[str, Any] = node if node is not None else {}
        self._suppressed = suppressed
        self._parent = parent
        self._in_overlay = in_overlay
        self._enabled = enabled
        self._scope_id = scope_id
        self._scope_index = 0
        self._last_widget_id: Any = None
        self._last_widget_enabled = True

    @property
    def enabled(self) -> bool:
        """Whether widgets inside this container accept user interaction."""
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = value
        if self._node and self._scope_id is None:
            self._node['enabled'] = self._enabled

    def reset(self, width: float, height: float) -> None:
        """Create a fresh root column node for a new frame."""
        pad = self.ui.theme['padding']
        self._suppressed = False
        self._in_overlay = False
        self._enabled = True
        self._last_widget_id = None
        self._last_widget_enabled = True
        self.ui._with_stack.clear()
        self._node = {
            'kind': 'column',
            'id': ('root',),
            'x': pad,
            'y': pad,
            'w': max(1.0, width - 2.0 * pad),
            'h': max(1.0, height - 2.0 * pad),
            'spacing': self.ui.theme['spacing'],
            'align': False,
            'enabled': True,
            'child_index': 0,
            'children': [],
        }

    def solve(self) -> None:
        """Run the single-pass Top-Left solver and render all primitives."""
        n = self._node
        solve_node(n, n['x'], n['y'], n['w'], _ALL_CORNERS, 0, self.ui)

    def __bool__(self) -> bool:
        """False for collapsed panels or closed popups."""
        return not self._suppressed

    def __enter__(self) -> 'Layout':
        self.ui._with_stack.append(self)
        return self

    def __exit__(self, *_exc: object) -> None:
        if self.ui._with_stack and self.ui._with_stack[-1] is self:
            self.ui._with_stack.pop()
        if (
            self._scope_id is not None
            and self._parent is not None
            and self._last_widget_id is not None
        ):
            self._parent._last_widget_id = self._last_widget_id
            self._parent._last_widget_enabled = self._last_widget_enabled

    def _is_ancestor_of(self, other: 'Layout') -> bool:
        cur: Layout | None = other
        while cur is not None:
            if cur is self:
                return True
            cur = cur._parent
        return False

    def _target(self) -> 'Layout':
        """Resolve active target, honoring nested ``with`` blocks if used."""
        stack = self.ui._with_stack
        if stack and self._is_ancestor_of(stack[-1]):
            target = stack[-1]
        else:
            target = self
        self.ui.in_overlay = target._in_overlay
        return target

    def _next_id(self, target: 'Layout', *extra: Any) -> tuple[Any, ...]:
        if target._scope_id is not None:
            idx = target._scope_index
            target._scope_index = idx + 1
            return (target._scope_id, idx, *extra)
        node = target._node
        idx = node['child_index']
        node['child_index'] = idx + 1
        return (node['id'], idx, *extra)

    def id_scope(self, scope_id: Any) -> 'Layout':
        """Return a transparent sub-layout anchoring child widget IDs"""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        base_id = (
            target._scope_id
            if target._scope_id is not None
            else target._node['id']
        )
        return Layout(
            self.ui,
            target._node,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=target._enabled,
            scope_id=(base_id, 'scope', scope_id),
        )

    def _suppressed_child(self, target: 'Layout') -> 'Layout':
        return Layout(
            self.ui,
            {'kind': 'column', 'id': (), 'children': [], 'child_index': 0},
            suppressed=True,
            parent=target,
            in_overlay=target._in_overlay,
        )

    def _resolve_gap(self, spacing: float | None, align: bool) -> float:
        if spacing is not None:
            return spacing
        if align:
            return -self.ui.theme['border_width']
        return self.ui.theme['spacing']

    def _is_enabled(self, target: 'Layout', explicit: bool = True) -> bool:
        """Return True if explicit and every ancestor layout is enabled."""
        if not explicit:
            return False
        cur: Layout | None = target
        while cur is not None:
            if not cur._enabled:
                return False
            cur = cur._parent
        return True

    def frame(
        self,
        x: float | None = None,
        y: float | None = None,
        width: float | None = None,
        height: float | None = None,
        scrollable: bool = False,
        border: bool = True,
        padding: float | None = None,
        enabled: bool = True,
    ) -> 'Layout':
        """Create a clipped, optionally scrollable container (flat or with)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, 'frame')
        is_abs = x is not None or y is not None
        is_en = self._is_enabled(target, enabled)
        pad = self.ui.theme['padding'] if padding is None else padding
        node = {
            'kind': 'frame',
            'id': cid,
            'x': 0.0 if x is None else x,
            'y': 0.0 if y is None else y,
            'width': width,
            'height': height,
            'absolute': is_abs,
            'scrollable': scrollable,
            'border': border,
            'padding': pad,
            'spacing': self.ui.theme['spacing'],
            'enabled': is_en,
            'child_index': 0,
            'children': [],
        }
        target._node['children'].append(node)
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return Layout(
            self.ui,
            node,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=is_en,
        )

    def scroll_area(
        self,
        x: float | None = None,
        y: float | None = None,
        width: float | None = None,
        height: float | None = None,
        padding: float | None = None,
        enabled: bool = True,
    ) -> 'Layout':
        """Direct alias to frame(scrollable=True, border=False)."""
        return self.frame(
            x=x,
            y=y,
            width=width,
            height=height,
            scrollable=True,
            border=False,
            padding=padding,
            enabled=enabled,
        )

    def canvas(
        self,
        x: float | None = None,
        y: float | None = None,
        width: float | None = None,
        height: float | None = None,
        pan_zoom: bool = True,
        min_zoom: float = 0.2,
        max_zoom: float = 5.0,
        border: bool = True,
        bg_color: graphics.Color | None = None,
        enabled: bool = True,
    ) -> canvas_mod.Canvas:
        """Create a clipped 2D custom canvas (flat or ``with``)."""
        target = self._target()
        if target._suppressed:
            return canvas_mod.Canvas(
                self.ui,
                (),
                (0.0, 0.0, 0.0, 0.0),
                pan_zoom=pan_zoom,
                min_zoom=min_zoom,
                max_zoom=max_zoom,
                border=border,
                bg_color=bg_color,
                enabled=False,
                suppressed=True,
            )
        cid = self._next_id(target, 'canvas')
        is_abs = x is not None or y is not None
        is_en = self._is_enabled(target, enabled)
        pad = self.ui.theme['padding']
        if is_abs:
            cx = 0.0 if x is None else x
            cy = 0.0 if y is None else y
            cw = (
                width
                if width is not None
                else max(40.0, self.ui.win_width - cx - pad)
            )
            ch = (
                height
                if height is not None
                else max(40.0, self.ui.win_height - cy - pad)
            )
            rect = (cx, cy, cw, ch)
        else:
            fallback_h = 240.0 if height is None else height
            rect = self.ui.rects.get(cid, (0.0, 0.0, 200.0, fallback_h))

        cv = canvas_mod.Canvas(
            self.ui,
            cid,
            rect,
            pan_zoom=pan_zoom,
            min_zoom=min_zoom,
            max_zoom=max_zoom,
            border=border,
            bg_color=bg_color,
            enabled=is_en,
        )
        target._node['children'].append({
            'kind': 'canvas',
            'id': cid,
            'absolute': is_abs,
            'height': height,
            'enabled': is_en,
            'canvas': cv,
        })
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return cv

    def menu_bar(
        self,
        height: float | None = None,
        full_width: bool | None = None,
        enabled: bool = True,
    ) -> 'Layout':
        """Create a horizontal top menu bar container (use ``.menu()``)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, 'menu_bar')
        is_en = self._is_enabled(target, enabled)
        bh = (
            self.ui.theme['panel_header_height'] + 2.0
            if height is None
            else height
        )
        is_full = (
            target._node.get('id') == ('root',)
            if full_width is None
            else full_width
        )
        node = {
            'kind': 'menu_bar',
            'id': cid,
            'height': bh,
            'full_width': is_full,
            'enabled': is_en,
            'child_index': 0,
            'children': [],
        }
        target._node['children'].append(node)
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return Layout(
            self.ui,
            node,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=is_en,
        )

    def menu(
        self,
        title: str,
        items: list[Any] | tuple[Any, ...],
        enabled: bool = True,
    ) -> Any:
        """Add a top-level dropdown menu inside a menu_bar."""
        target = self._target()
        if target._suppressed:
            return None
        bar_id = target._node['id']
        if target._scope_id is not None:
            idx = target._scope_index
            target._scope_index = idx + 1
            item_id: tuple[Any, ...] = (
                bar_id, 'menu', target._scope_id, idx, title,
            )
        else:
            idx = target._node['child_index']
            target._node['child_index'] = idx + 1
            item_id = (bar_id, 'menu', idx, title)
        is_en = self._is_enabled(target, enabled)
        norm = overlays.normalize_items(items)
        width = max(44.0, self.ui.text_width(title) + 20.0)
        target._node['children'].append({
            'kind': 'menu_item',
            'id': item_id,
            'title': title,
            'width': width,
            'enabled': is_en,
        })
        target._last_widget_id = item_id
        target._last_widget_enabled = is_en
        if not is_en:
            return None
        return overlays.interact_menu_bar_item(
            self.ui, bar_id, item_id, self.ui.rects.get(item_id), norm,
        )

    def tabs(
        self,
        data: Any,
        key: str,
        items: list[Any] | tuple[Any, ...],
        height: float | None = None,
        expand: bool = False,
        enabled: bool = True,
        on_close: Callable[[Any], None] | None = None,
    ) -> Any:
        """Display a horizontal tab bar bound to data[key] and return value.

        With on_close, each tab shows a close cross: clicking it calls
        on_close(value) and does not change the active tab.
        """
        target = self._target()
        if target._suppressed:
            return prop.get_prop(data, key)
        owner_id = getattr(data, 'prop_id', id(data))
        wid = self._next_id(target, 'tabs', owner_id, key)
        is_en = self._is_enabled(target, enabled)
        norm = overlays.normalize_items(items)
        h = (
            self.ui.theme['row_height'] + 2.0
            if height is None
            else height
        )
        if is_en:
            prev_theme = self.ui.theme
            self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
            current = widgets.interact_tabs(
                self.ui, wid, self.ui.rects.get(wid), data, key, norm,
                expand=expand, on_close=on_close,
            )
            self.ui.theme = prev_theme
        else:
            current = prop.get_prop(data, key)
        self._add_leaf(
            target,
            wid,
            h,
            lambda rect, _rad: widgets.render_tabs(
                self.ui, wid, rect, data, key, norm, expand=expand,
                closable=on_close is not None,
            ),
            enabled=is_en,
        )
        return current

    def tree_view(
        self,
        data: Any,
        key: str,
        nodes: list[Any] | tuple[Any, ...],
        height: float | None = 180.0,
        name_key: str = 'name',
        label_key: str = 'label',
        children_key: str = 'children',
        icon_key: str | None = 'icon',
        checked_key: str | None = 'checked',
        default_open: bool = True,
        on_activate: Callable[[Any, Any], None] | None = None,
        selection_key: str | None = None,
        columns: list[Any] | tuple[Any, ...] | None = None,
        weights: list[float] | tuple[float, ...] | None = None,
        resizable: bool = True,
        header: bool = True,
        enabled: bool = True,
    ) -> bool:
        """Display a Blender Outliner-style collapsible tree view"""
        target = self._target()
        if target._suppressed:
            return False
        owner_id = getattr(data, 'prop_id', id(data))
        wid = self._next_id(target, 'tree', owner_id, key)
        is_en = self._is_enabled(target, enabled)
        changed = False
        if is_en:
            prev_theme = self.ui.theme
            self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
            changed = views.interact_tree_view(
                self.ui,
                wid,
                self.ui.rects.get(wid),
                nodes,
                data,
                key,
                name_key=name_key,
                label_key=label_key,
                children_key=children_key,
                checked_key=checked_key,
                default_open=default_open,
                on_activate=on_activate,
                selection_key=selection_key,
                columns=columns,
                weights=weights,
                resizable=resizable,
                header=header,
            )
            self.ui.theme = prev_theme
        self._add_leaf(
            target,
            wid,
            None if height is None else height,
            lambda rect, rad: views.render_tree_view(
                self.ui,
                wid,
                rect,
                nodes,
                data,
                key,
                name_key=name_key,
                label_key=label_key,
                children_key=children_key,
                icon_key=icon_key,
                checked_key=checked_key,
                default_open=default_open,
                selection_key=selection_key,
                columns=columns,
                weights=weights,
                resizable=resizable,
                header=header,
                radii=rad,
            ),
            enabled=is_en,
        )
        return changed

    def image(
        self,
        source: Any,
        height: float = 150.0,
        fit: str = 'contain',
        border: bool = True,
        opacity: float = 1.0,
        enabled: bool = True,
    ) -> None:
        """Display a cached image/texture (file path or Pyglet image)."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, 'img')
        is_en = self._is_enabled(target, enabled)
        self._add_leaf(
            target,
            wid,
            height,
            lambda rect, rad: widgets.render_image_widget(
                self.ui,
                wid,
                rect,
                source,
                fit=fit,
                border=border,
                opacity=opacity,
                radii=rad,
            ),
            enabled=is_en,
        )

    def column(
        self,
        spacing: float | None = None,
        align: bool = False,
        enabled: bool = True,
        weights: list[float] | tuple[float, ...] | None = None,
        resizable: bool = False,
        collapsible: bool | list[bool] | tuple[bool, ...] = False,
        panes_open: list[bool] | None = None,
        height: float | None = None,
    ) -> 'Layout':
        """Create a vertical sub-layout (optionally weighted/resizable)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, 'col')
        is_en = self._is_enabled(target, enabled)
        gap = self._resolve_gap(spacing, align)
        if resizable and spacing is None:
            gap = max(6.0, self.ui.theme['spacing'])
        node = {
            'kind': 'column',
            'id': cid,
            'spacing': gap,
            'align': False if resizable else align,
            'enabled': is_en,
            'weights': list(weights) if weights is not None else None,
            'resizable': resizable,
            'collapsible': collapsible,
            'panes_open': panes_open,
            'height': height,
            'child_index': 0,
            'children': [],
        }
        target._node['children'].append(node)
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return Layout(
            self.ui,
            node,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=is_en,
        )

    def row(
        self,
        spacing: float | None = None,
        columns: int | None = None,
        align: bool = False,
        enabled: bool = True,
        weights: list[float] | tuple[float, ...] | None = None,
        resizable: bool = False,
        collapsible: bool | list[bool] | tuple[bool, ...] = False,
        panes_open: list[bool] | None = None,
    ) -> 'Layout':
        """Create a horizontal sub-layout (optionally weighted/resizable)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, 'row')
        is_en = self._is_enabled(target, enabled)
        gap = self._resolve_gap(spacing, align)
        if resizable and spacing is None:
            gap = max(6.0, self.ui.theme['spacing'])
        node = {
            'kind': 'row',
            'id': cid,
            'spacing': gap,
            'columns': columns,
            'align': False if resizable else align,
            'enabled': is_en,
            'weights': list(weights) if weights is not None else None,
            'resizable': resizable,
            'collapsible': collapsible,
            'panes_open': panes_open,
            'child_index': 0,
            'children': [],
        }
        target._node['children'].append(node)
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return Layout(
            self.ui,
            node,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=is_en,
        )

    def split(
        self,
        factor: float = 0.4,
        spacing: float | None = None,
        align: bool = False,
        enabled: bool = True,
        resizable: bool = False,
        collapsible: bool | list[bool] | tuple[bool, ...] = False,
        panes_open: list[bool] | None = None,
    ) -> 'Layout':
        """Shortcut for a two-column weighted row."""
        f = max(0.05, min(0.95, factor))
        return self.row(
            spacing=spacing,
            align=align,
            enabled=enabled,
            weights=[f, 1.0 - f],
            resizable=resizable,
            collapsible=collapsible,
            panes_open=panes_open,
        )

    def box(
        self,
        padding: float | None = None,
        enabled: bool = True,
    ) -> 'Layout':
        """Create a bordered rounded group box sub-layout."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, 'box')
        is_en = self._is_enabled(target, enabled)
        pad = self.ui.theme['box_padding'] if padding is None else padding
        node = {
            'kind': 'box',
            'id': cid,
            'padding': pad,
            'spacing': self.ui.theme['spacing'],
            'enabled': is_en,
            'child_index': 0,
            'children': [],
        }
        target._node['children'].append(node)
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return Layout(
            self.ui,
            node,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=is_en,
        )

    def panel(
        self,
        title: str,
        default_open: bool = True,
        enabled: bool = True,
    ) -> 'Layout':
        """Create a collapsible panel; truthy when open, falsy when closed."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, 'panel', title)
        is_en = self._is_enabled(target, enabled)
        is_open = self.ui.get_panel_open(cid, default_open)
        clicked = (
            widgets.interact_click(self.ui, cid, self.ui.rects.get(cid))
            if is_en else False
        )
        if clicked:
            is_open = not is_open
            self.ui.panel_states[cid] = is_open
        node = {
            'kind': 'panel',
            'id': cid,
            'title': title,
            'is_open': is_open,
            'spacing': self.ui.theme['spacing'],
            'enabled': is_en,
            'child_index': 0,
            'children': [],
        }
        target._node['children'].append(node)
        target._last_widget_id = cid
        target._last_widget_enabled = is_en
        return Layout(
            self.ui,
            node,
            suppressed=not is_open,
            parent=target,
            in_overlay=target._in_overlay,
            enabled=is_en,
        )

    def open_popup(
        self,
        popup_id: Any,
        pos: tuple[float, float] | None = None,
    ) -> None:
        """Open a floating popup panel identified by popup_id."""
        self.ui.open_popup_at(popup_id, pos=pos)

    def close_popup(self) -> None:
        """Close the currently open popup panel."""
        self.ui.close_popup()

    def popup(
        self,
        popup_id: Any,
        width: float = 240.0,
        height: float | None = None,
        centered: bool = False,
        backdrop: bool = False,
        dismiss_on_outside: bool | None = None,
    ) -> 'Layout':
        """Return a truthy overlay sub-layout when popup_id is open."""
        target = self._target()
        if not self.ui.is_popup_open(popup_id):
            return self._suppressed_child(target)
        pos = self.ui.open_popup['pos']
        dismiss = (
            (not backdrop)
            if dismiss_on_outside is None
            else dismiss_on_outside
        )
        node = {
            'kind': 'popup',
            'id': popup_id,
            'pos': pos,
            'width': width,
            'height': height,
            'centered': centered,
            'backdrop': backdrop,
            'dismiss_on_outside': dismiss,
            'spacing': self.ui.theme['spacing'],
            'child_index': 0,
            'children': [],
        }
        self.ui.popup_nodes.append(node)
        return Layout(self.ui, node, parent=target, in_overlay=True)

    def context_menu(
        self,
        items: list[Any] | tuple[Any, ...],
        menu_id: Any = None,
    ) -> Any:
        """Attach a right-click context menu to the previous widget."""
        target = self._target()
        if target._suppressed:
            return None
        anchor_id = target._last_widget_id
        mid = menu_id if menu_id is not None else (anchor_id, 'ctx')
        norm = overlays.normalize_items(items)

        if (
            self.ui.right_pressed
            and anchor_id is not None
            and target._last_widget_enabled
            and self._is_enabled(target)
        ):
            rect = self.ui.rects.get(anchor_id)
            if rect is not None and self.ui.hit_test(rect, anchor_id):
                self.ui.open_context_menu(mid, norm)
        return self.ui.consume_menu_result(mid)

    def tooltip(self, text: str) -> None:
        """Attach a delayed hover tooltip to the previous widget."""
        target = self._target()
        if target._suppressed or not text:
            return
        anchor_id = target._last_widget_id
        if anchor_id is None:
            return
        rect = self.ui.rects.get(anchor_id)
        if rect is None:
            return
        if self.ui.hit_test(rect, anchor_id, allow_disabled=True):
            self.ui.register_tooltip(anchor_id, text)

    def dropped_files(self) -> list[str]:
        """Return OS file paths dropped on the previous widget or container"""
        target = self._target()
        if target._suppressed:
            return []
        anchor_id = target._last_widget_id
        if anchor_id is not None:
            if not target._last_widget_enabled or not self._is_enabled(target):
                return []
            self.ui.register_drop_zone()
            rect = self.ui.rects.get(anchor_id)
            if rect is None:
                return []
            return self.ui.consume_drop(rect, anchor_id)
        if not self._is_enabled(target):
            return []
        node_id = target._node.get('id')
        if node_id == ('root',):
            return self.ui.consume_drop(None, None)
        self.ui.register_drop_zone()
        rect = self.ui.rects.get(node_id)
        if rect is None:
            return []
        return self.ui.consume_drop(rect, node_id)

    def _attach_rect(
        self, target: Layout, allow_root: bool = False,
    ) -> tuple[Any, Rect | None]:
        """Resolve (anchor_id, rect) for the previous widget or container"""
        anchor_id = target._last_widget_id
        if anchor_id is not None:
            if not target._last_widget_enabled or not self._is_enabled(target):
                return (None, None)
            return (anchor_id, self.ui.rects.get(anchor_id))
        if not self._is_enabled(target):
            return (None, None)
        node_id = target._node.get('id')
        if node_id == ('root',):
            if not allow_root:
                return (None, None)
            return (
                node_id,
                (0.0, 0.0, self.ui.win_width, self.ui.win_height),
            )
        return (node_id, self.ui.rects.get(node_id))

    def drag_source(
        self,
        payload: Any,
        kind: str = 'item',
        label: str | None = None,
    ) -> bool:
        """Make the previous widget or container draggable with payload

        Returns True while this source is actively being dragged.
        """
        target = self._target()
        if target._suppressed:
            return False
        anchor_id, rect = self._attach_rect(target)
        if anchor_id is None:
            return False
        return self.ui.handle_drag_source(
            anchor_id, rect, payload, kind=kind, label=label,
        )

    def drop_target(
        self,
        accept: str | Iterable[str] | None = None,
    ) -> Any:
        """Accept an internal drag payload dropped on the previous widget

        Also works on an empty container when called before its children.
        Returns the dropped payload on mouse release, or None.
        """
        target = self._target()
        if target._suppressed:
            return None
        anchor_id, rect = self._attach_rect(target, allow_root=True)
        if anchor_id is None:
            return None
        return self.ui.handle_drop_target(anchor_id, rect, accept=accept)

    def _add_leaf(
        self,
        target: 'Layout',
        wid: Any,
        height: float | None,
        render_fn: Any,
        enabled: bool = True,
        hint_w: float | None = None,
    ) -> None:
        leaf: dict[str, Any] = {
            'kind': 'leaf',
            'id': wid,
            'height': height,
            'render': render_fn,
            'enabled': enabled,
        }
        if hint_w is not None:
            leaf['hint_w'] = hint_w
        target._node['children'].append(leaf)
        target._last_widget_id = wid
        target._last_widget_enabled = enabled

    def stretch(self, weight: float = 1.0) -> None:
        """Insert a flexible spacer absorbing remaining row or column space."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, 'stretch')
        target._node['children'].append({
            'kind': 'stretch',
            'id': wid,
            'weight': max(0.01, weight),
        })

    def shortcut(
        self,
        combo: str,
        when_typing: bool | None = None,
        enabled: bool = True,
    ) -> bool:
        """Return True on the frame the keyboard shortcut combo is pressed.

        Examples: ``layout.shortcut("ctrl+s")``, ``layout.shortcut("delete")``.
        Plain keys (without Ctrl/Cmd) are automatically ignored while typing in
        a text field unless ``when_typing=True``.
        """
        target = self._target()
        if target._suppressed or not self._is_enabled(target, enabled):
            return False
        if self.ui.open_menu is not None:
            return False
        if self.ui.open_popup is not None and not target._in_overlay:
            return False
        return self.ui.consume_shortcut(combo, when_typing=when_typing)

    def separator(
        self,
        height: float | None = None,
        line: bool = True,
    ) -> None:
        """Add vertical spacing with an optional thin divider line."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, 'sep')
        h = (
            self.ui.theme['separator_height']
            if height is None
            else height
        )
        self._add_leaf(
            target,
            wid,
            h,
            lambda rect, _rad: widgets.draw_separator(
                self.ui, wid, rect, line=line,
            ),
        )

    def label(
        self,
        text: str,
        align: str = 'left',
        height: float | None = None,
        muted: bool = False,
        enabled: bool = True,
    ) -> None:
        """Display a non-interactive text label."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, 'label')
        is_en = self._is_enabled(target, enabled)
        h = self.ui.theme['row_height'] if height is None else height

        def render(rect: Rect, _rad: Radii) -> None:
            col = (
                self.ui.theme['text_muted']
                if muted
                else self.ui.theme['text']
            )
            widgets.draw_label(
                self.ui, wid, rect, text, align=align, color=col,
            )

        hint_w = (
            max(40.0, self.ui.text_width(text) + 16.0)
            if target._node.get('kind') == 'row'
            else None
        )
        self._add_leaf(target, wid, h, render, enabled=is_en, hint_w=hint_w)

    def button(
        self,
        text: str = '',
        height: float | None = None,
        enabled: bool = True,
        width: float | None = None,
        icon: Any = None,
        color: Any = None,
        text_color: Any = None,
        selected: bool = False,
    ) -> bool:
        """Display a push button (with optional icon) and return clicked.

        color sets the button background (rgb or rgba floats). text_color
        sets the text color, black or white by default to read on color.
        selected draws a thick outline, to show the current item of a list
        of buttons.
        """
        target = self._target()
        if target._suppressed:
            return False
        wid = self._next_id(target, 'btn', text)
        is_en = self._is_enabled(target, enabled)
        h = self.ui.theme['row_height'] if height is None else height
        clicked = (
            widgets.interact_click(self.ui, wid, self.ui.rects.get(wid))
            if is_en else False
        )
        if width is not None:
            hint_w: float | None = width
        elif target._node.get('kind') != 'row':
            hint_w = None
        elif icon is not None and not text:
            hint_w = max(h + 4.0, 28.0)
        elif icon is not None:
            hint_w = max(
                74.0, self.ui.text_width(text) + 24.0 + max(12.0, h - 4.0),
            )
        else:
            hint_w = max(74.0, self.ui.text_width(text) + 24.0)
        self._add_leaf(
            target,
            wid,
            h,
            lambda rect, rad: widgets.render_button(
                self.ui, wid, rect, text, radii=rad, icon=icon,
                color=color, text_color=text_color, selected=selected,
            ),
            enabled=is_en,
            hint_w=hint_w,
        )
        return clicked

    def progress_bar(
        self,
        value: float,
        text: str | None = None,
        height: float | None = None,
        enabled: bool = True,
    ) -> None:
        """Display a read-only progress bar for values in [0.0, 1.0]."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, 'prog')
        is_en = self._is_enabled(target, enabled)
        h = self.ui.theme['row_height'] if height is None else height
        self._add_leaf(
            target,
            wid,
            h,
            lambda rect, rad: widgets.draw_progress_bar(
                self.ui, wid, rect, value, text=text, radii=rad,
            ),
            enabled=is_en,
        )

    def list_view(
        self,
        data: Any,
        key: str,
        items: list[Any] | tuple[Any, ...],
        height: float | None = 140.0,
        label_fn: Callable[[Any], str] | None = None,
        icon_key: str | None = 'icon',
        icon_fn: Callable[[Any], Any] | None = None,
        on_activate: Callable[[int, Any], None] | None = None,
        selection_key: str | None = None,
        enabled: bool = True,
    ) -> bool:
        """Display a Blender UIList-style scrollable selectable list."""
        target = self._target()
        if target._suppressed:
            return False
        owner_id = getattr(data, 'prop_id', id(data))
        wid = self._next_id(target, 'list', owner_id, key)
        is_en = self._is_enabled(target, enabled)
        changed = False
        if is_en:
            prev_theme = self.ui.theme
            self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
            changed = views.interact_list_view(
                self.ui,
                wid,
                self.ui.rects.get(wid),
                items,
                data,
                key,
                on_activate=on_activate,
                selection_key=selection_key,
            )
            self.ui.theme = prev_theme
        self._add_leaf(
            target,
            wid,
            None if height is None else height,
            lambda rect, rad: views.render_list_view(
                self.ui,
                wid,
                rect,
                items,
                data,
                key,
                label_fn=label_fn,
                icon_key=icon_key,
                icon_fn=icon_fn,
                selection_key=selection_key,
                radii=rad,
            ),
            enabled=is_en,
        )
        return changed

    def grid_view(
        self,
        data: Any,
        key: str,
        items: list[Any] | tuple[Any, ...],
        item_size: float | tuple[float, float] = (140.0, 100.0),
        spacing: float = 6.0,
        mode: str = 'grid',
        fit: str = 'contain',
        show_label: str = 'below',
        image_key: str = 'image',
        color_key: str = 'color',
        label_key: str = 'label',
        subtitle_key: str = 'subtitle',
        on_activate: Any = None,
        height: float | None = 260.0,
        selection_key: str | None = None,
        enabled: bool = True,
    ) -> bool:
        """Display a virtualized selectable grid or list of tiles."""
        target = self._target()
        if target._suppressed:
            return False
        owner_id = getattr(data, 'prop_id', id(data))
        wid = self._next_id(target, 'grid', owner_id, key)
        is_en = self._is_enabled(target, enabled)
        changed = False
        if is_en:
            prev_theme = self.ui.theme
            self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
            changed = views.interact_grid_view(
                self.ui,
                wid,
                self.ui.rects.get(wid),
                items,
                data,
                key,
                item_size=item_size,
                spacing=spacing,
                mode=mode,
                show_label=show_label,
                on_activate=on_activate,
                selection_key=selection_key,
            )
            self.ui.theme = prev_theme
        self._add_leaf(
            target,
            wid,
            None if height is None else height,
            lambda rect, rad: views.render_grid_view(
                self.ui,
                wid,
                rect,
                items,
                data,
                key,
                item_size=item_size,
                spacing=spacing,
                mode=mode,
                fit=fit,
                show_label=show_label,
                image_key=image_key,
                color_key=color_key,
                label_key=label_key,
                subtitle_key=subtitle_key,
                selection_key=selection_key,
                radii=rad,
            ),
            enabled=is_en,
        )
        return changed

    def table(
        self,
        data: Any,
        key: str,
        columns: list[Any] | tuple[Any, ...],
        rows: list[Any] | tuple[Any, ...],
        weights: list[float] | tuple[float, ...] | None = None,
        resizable: bool = True,
        sortable: bool = True,
        editable: bool | list[Any] | tuple[Any, ...] | set[Any] = False,
        height: float | None = 180.0,
        on_activate: Callable[[int, Any], None] | None = None,
        selection_key: str | None = None,
        enabled: bool = True,
    ) -> bool:
        """Display a sortable, resizable, editable multi-column table."""
        target = self._target()
        if target._suppressed:
            return False
        owner_id = getattr(data, 'prop_id', id(data))
        wid = self._next_id(target, 'table', owner_id, key)
        is_en = self._is_enabled(target, enabled)
        changed = False
        if is_en:
            prev_theme = self.ui.theme
            self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
            changed = views.interact_table(
                self.ui,
                wid,
                self.ui.rects.get(wid),
                columns,
                rows,
                data,
                key,
                weights=weights,
                resizable=resizable,
                sortable=sortable,
                editable=editable,
                on_activate=on_activate,
                selection_key=selection_key,
            )
            self.ui.theme = prev_theme
        self._add_leaf(
            target,
            wid,
            height,
            lambda rect, rad: views.render_table(
                self.ui,
                wid,
                rect,
                columns,
                rows,
                data,
                key,
                weights=weights,
                resizable=resizable,
                sortable=sortable,
                editable=editable,
                selection_key=selection_key,
                radii=rad,
            ),
            enabled=is_en,
        )
        return changed

    def _handle_prop_clipboard(
        self,
        wid: Any,
        rect: Rect | None,
        data: Any,
        key: str,
        value: Any,
        kind: str,
        min_val: int | float | None,
        max_val: int | float | None,
        items: Any,
        editable: bool,
        wheel: str,
    ) -> bool:
        """Handle Blender-style hover Ctrl+C / Ctrl+V on a property widget"""
        if (
            rect is None
            or not self.ui.pressed_keys
            or self.ui.focused_editor is not None
            or self.ui.open_menu is not None
            or not self.ui.hit_test(rect, wid)
        ):
            return False
        if self.ui.consume_key(graphics.KEY_C, graphics.MOD_ACCEL):
            self.ui.set_clipboard(prop.format_prop_clipboard(value, kind))
            return False
        if self.ui.consume_key(graphics.KEY_V, graphics.MOD_ACCEL):
            clip = self.ui.get_clipboard()
            ok, parsed = prop.parse_prop_clipboard(
                clip, value, kind,
                min_val=min_val, max_val=max_val,
                items=items, editable=editable, wheel=wheel,
            )
            if ok and parsed != value:
                prop.set_prop(data, key, parsed)
                self.ui.mark_modified(wid)
                return True
        return False

    def _handle_prop_reset(
        self,
        wid: Any,
        rect: Rect | None,
        data: Any,
        key: str,
        value: Any,
        default: Any,
    ) -> bool:
        """Handle Blender-style hover Delete/Backspace reset to default"""
        if (
            default is _NO_DEFAULT
            or rect is None
            or not self.ui.pressed_keys
            or self.ui.active_id is not None
            or self.ui.focused_editor is not None
            or self.ui.open_menu is not None
            or not self.ui.hit_test(rect, wid)
        ):
            return False
        if not (
            self.ui.consume_key(graphics.KEY_DELETE)
            or self.ui.consume_key(graphics.KEY_BACKSPACE)
        ):
            return False
        reset_val = _clone_default(default, value)
        if reset_val != value:
            prop.set_prop(data, key, reset_val)
            self.ui.mark_modified(wid)
            return True
        return False

    def prop(
        self,
        data: Any,
        key: str,
        label: str | None = None,
        widget: str | None = None,
        min_val: int | float | None = None,
        max_val: int | float | None = None,
        step: int | float | None = None,
        precision: int = 2,
        items: list[Any] | tuple[Any, ...] | None = None,
        expand: bool = False,
        width: float | str | None = None,
        height: float | None = _AUTO_HEIGHT,
        enabled: bool = True,
        placeholder: str = '',
        wheel: str = 'hsv',
        searchable: bool = False,
        editable: bool = False,
        default: Any = _NO_DEFAULT,
    ) -> bool:
        """Bind a data property directly to an interactive widget.

        wheel is the color wheel mode of widget='color': 'hsv' to pick a
        color, 'offset' to shift a color around 0, negative values included.
        Pass height=None on widget='text_area' to fill remaining vertical
        space. Pass default=... to allow hovering the widget and pressing
        Delete or Backspace to reset it to that value.
        """
        target = self._target()
        if target._suppressed:
            return False
        owner_id = getattr(data, 'prop_id', id(data))
        wid = self._next_id(target, 'prop', owner_id, key)
        is_en = self._is_enabled(target, enabled)
        value = prop.get_prop(data, key)
        kind = prop.resolve_widget(value, widget)
        lbl = prop.default_label(key) if label is None else label
        row_h = self.ui.theme['row_height']
        explicit_h = None if height is _AUTO_HEIGHT else height
        h = row_h if explicit_h is None else explicit_h
        prev_rect = self.ui.rects.get(wid)
        pasted = False
        if is_en:
            pasted = self._handle_prop_clipboard(
                wid, prev_rect, data, key, value, kind,
                min_val, max_val, items, editable, wheel,
            )
            if pasted:
                value = prop.get_prop(data, key)
            if self._handle_prop_reset(
                wid, prev_rect, data, key, value, default,
            ):
                pasted = True
                value = prop.get_prop(data, key)

        fixed_w: float | None = float(width) if isinstance(width, (int, float)) else None
        if kind in ('toggle', 'checkbox'):
            changed = (
                widgets.interact_prop_bool(
                    self.ui, wid, prev_rect, data, key,
                )
                if is_en else False
            )
            bool_w = fixed_w
            if bool_w is None:
                bool_w = max(
                    48.0,
                    round(self.ui.text_width(lbl) + (30.0 if kind == 'checkbox' else 24.0)),
                )
            self._add_leaf(
                target, wid, h,
                lambda rect, rad: widgets.render_prop_bool(
                    self.ui, wid, rect, data, key, lbl, kind, radii=rad,
                ),
                hint_w=bool_w,
                enabled=is_en,
            )
            return changed or pasted

        if kind in ('str', 'text_area'):
            is_area = kind == 'text_area'
            render_fn = (
                widgets.render_prop_text_area if is_area
                else widgets.render_prop_str
            )
            if is_area:
                leaf_h: float | None = (
                    110.0 if height is _AUTO_HEIGHT else height
                )
            else:
                leaf_h = h
            self._add_leaf(
                target, wid, leaf_h,
                lambda rect, rad: render_fn(
                    self.ui, wid, rect, data, key, lbl,
                    radii=rad, placeholder=placeholder,
                ),
                hint_w=fixed_w,
                enabled=is_en,
            )
            return (self.ui.was_modified(wid) or pasted) if is_en else False

        if kind in ('int', 'float', 'slider'):
            is_int = (
                isinstance(value, int) and not isinstance(value, bool)
                if kind == 'slider' else (kind == 'int')
            )
            if is_en:
                prev_theme = self.ui.theme
                self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
                changed = widgets.interact_prop_number(
                    self.ui, wid, prev_rect, data, key, is_int, kind,
                    min_val, max_val, step, precision,
                )
                self.ui.theme = prev_theme
            else:
                changed = False
            self._add_leaf(
                target, wid, h,
                lambda rect, rad: widgets.render_prop_number(
                    self.ui, wid, rect, data, key, lbl, is_int, kind,
                    min_val=min_val, max_val=max_val, precision=precision,
                    radii=rad,
                ),
                hint_w=fixed_w,
                enabled=is_en,
            )
            return changed or pasted

        if kind == 'vec':
            if is_en:
                prev_theme = self.ui.theme
                self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
                changed = widgets.interact_prop_vec(
                    self.ui, wid, prev_rect, data, key, lbl,
                    min_val, max_val, step, precision,
                )
                self.ui.theme = prev_theme
            else:
                changed = False
            self._add_leaf(
                target, wid, h,
                lambda rect, rad: widgets.render_prop_vec(
                    self.ui, wid, rect, data, key, lbl,
                    min_val=min_val, max_val=max_val, precision=precision,
                    radii=rad,
                ),
                hint_w=fixed_w,
                enabled=is_en,
            )
            return changed or pasted

        if kind == 'color':
            if wheel not in ('hsv', 'offset'):
                raise ValueError(f"wheel must be 'hsv' or 'offset': {wheel!r}")
            count = min(4, len(value))
            col_h = (
                widgets.color_expanded_height(count, lbl, row_h, explicit_h)
                if expand else row_h
            )
            if is_en:
                prev_theme = self.ui.theme
                self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
                changed = widgets.interact_prop_color(
                    self.ui, wid, prev_rect, data, key, lbl, expand,
                    wheel_h=explicit_h, wheel=wheel,
                )
                self.ui.theme = prev_theme
            else:
                changed = False
            self._add_leaf(
                target, wid, col_h,
                lambda rect, rad: widgets.render_prop_color(
                    self.ui, wid, rect, data, key, lbl,
                    expand=expand, radii=rad, wheel_h=explicit_h, wheel=wheel,
                ),
                hint_w=fixed_w,
                enabled=is_en,
            )
            if not expand and is_en:
                pop = self.popup((wid, 'color_pop'), width=220.0)
                if pop:
                    widgets.build_color_popup(
                        pop, data, key, parent_wid=wid, wheel=wheel,
                    )
            elif not expand and self.ui.is_popup_open((wid, 'color_pop')):
                self.ui.close_popup()
            return changed or pasted or self.ui.was_modified(wid)

        if kind == 'enum':
            if is_en:
                prev_theme = self.ui.theme
                self.ui.theme = self.ui.rect_themes.get(wid, prev_theme)
                changed = widgets.interact_prop_enum(
                    self.ui, wid, prev_rect, data, key, lbl, items,
                    expand=expand, searchable=searchable, editable=editable,
                )
                self.ui.theme = prev_theme
            else:
                changed = False
            enum_w = fixed_w
            if enum_w is None and not expand:
                norm_items = overlays.normalize_items(items)
                if width == 'max':
                    text_w = max(
                        (
                            self.ui.text_width(item_lbl)
                            for item_val, item_lbl, _ in norm_items
                            if item_val is not None and item_lbl != '---'
                        ),
                        default=0.0,
                    )
                    has_ico = any(item_ico is not None for _, _, item_ico in norm_items)
                    ico_w = (max(10.0, h - 8.0) + 5.0) if has_ico else 0.0
                else:
                    cur_val = prop.get_prop(data, key)
                    cur_lbl = '' if cur_val is None else str(cur_val)
                    cur_ico = None
                    for item_val, item_lbl, item_ico in norm_items:
                        if item_val == cur_val:
                            cur_lbl = item_lbl
                            cur_ico = item_ico
                            break
                    text_w = self.ui.text_width(cur_lbl)
                    ico_w = (max(10.0, h - 8.0) + 5.0) if cur_ico is not None else 0.0
                lbl_prefix = (self.ui.text_width(lbl) + 16.0) if lbl else 0.0
                enum_w = max(60.0, round(text_w + 34.0 + ico_w + lbl_prefix))
            self._add_leaf(
                target, wid, h,
                lambda rect, rad: widgets.render_prop_enum(
                    self.ui, wid, rect, data, key, lbl, items,
                    expand=expand, editable=editable,
                    placeholder=placeholder, radii=rad,
                ),
                hint_w=enum_w,
                enabled=is_en,
            )
            return changed or pasted

        raise ValueError(f'Unknown widget kind {kind!r}.')

    def props(
        self,
        data: Any,
        keys: Iterable[str] | None = None,
        specs: dict[str, Any] | None = None,
        exclude: Iterable[str] = (),
        enabled: bool = True,
    ) -> bool:
        """Render multiple properties from a dict or object in one call

        When keys is None, renders all auto-supported entries of data (dict
        keys or public object attributes), skipping unsupported values unless
        explicitly configured in specs. Each specs[key] can be a kwargs dict
        for prop(...) or a widget kind string shorthand (e.g. 'color').
        """
        target = self._target()
        if target._suppressed:
            return False
        skip = set(exclude)
        spec_map = specs or {}
        auto_mode = keys is None
        if keys is None:
            if isinstance(data, dict):
                key_list = list(data.keys())
            elif hasattr(data, '__dict__'):
                key_list = [k for k in vars(data) if not k.startswith('_')]
            else:
                seen: set[str] = set()
                key_list = []
                for cls in type(data).__mro__:
                    slots = cls.__dict__.get('__slots__', ())
                    if isinstance(slots, str):
                        slots = (slots,)
                    for sname in slots:
                        if (
                            not sname.startswith('_')
                            and sname not in seen
                            and hasattr(data, sname)
                        ):
                            seen.add(sname)
                            key_list.append(sname)
        else:
            key_list = list(keys)

        any_changed = False
        for key in key_list:
            if key in skip:
                continue
            raw_spec = spec_map.get(key)
            if isinstance(raw_spec, str):
                opts: dict[str, Any] = {'widget': raw_spec}
            elif isinstance(raw_spec, dict):
                opts = dict(raw_spec)
            else:
                opts = {}
            if auto_mode and opts.get('widget') is None:
                val = prop.get_prop(data, key)
                is_vec = (
                    isinstance(val, (list, tuple))
                    and 2 <= len(val) <= 4
                    and all(
                        isinstance(v, (int, float))
                        and not isinstance(v, bool)
                        for v in val
                    )
                )
                if not (isinstance(val, (bool, int, float, str)) or is_vec):
                    continue
            if not enabled:
                opts['enabled'] = False
            if self.prop(data, key, **opts):
                any_changed = True
        return any_changed
