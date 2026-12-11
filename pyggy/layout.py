"""Geometry layout layer (layout): pure Top-Left (0, 0) single-pass tree.

Supports both flat Blender-style sub-layouts (``col = layout.column();
col.prop(...)``) and optional ``with`` blocks (``with layout.row(): ...``)
without OpenGL dependencies.
"""

from typing import Any

from pyggy import prop, widgets

Rect = tuple[float, float, float, float]
CornerMask = tuple[bool, bool, bool, bool]
Radii = tuple[float, float, float, float]

_ALL_CORNERS: CornerMask = (True, True, True, True)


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


def _solve_children_column(
    children: list[dict[str, Any]],
    x: float,
    y: float,
    w: float,
    gap: float,
    align: bool,
    corner_mask: CornerMask,
    box_depth: int,
    ui: Any,
) -> float:
    """Lay out children vertically and return their combined height."""
    total = len(children)
    if total == 0:
        return 0.0
    cy = y
    for idx, child in enumerate(children):
        mask = _child_mask(corner_mask, align, False, idx, total)
        ch = solve_node(child, x, cy, w, mask, box_depth, ui)
        cy += ch + gap
    return max(0.0, cy - gap - y)


def solve_node(
    node: dict[str, Any],
    x: float,
    y: float,
    w: float,
    corner_mask: CornerMask,
    box_depth: int,
    ui: Any,
) -> float:
    """Resolve Top-Left geometry for node, store ui.rects, and render."""
    theme = ui.theme
    r = float(theme["corner_radius"])
    kind = node["kind"]

    if kind == "leaf":
        h = node["height"]
        rect = (x, y, w, h)
        ui.rects[node["id"]] = rect
        node["render"](rect, _mask_to_radii(corner_mask, r))
        return h

    if kind == "column":
        return _solve_children_column(
            node["children"],
            x,
            y,
            w,
            node["spacing"],
            node["align"],
            corner_mask,
            box_depth,
            ui,
        )

    if kind == "row":
        children = node["children"]
        total = len(children)
        if total == 0:
            return 0.0
        gap = node["spacing"]
        cols = max(total, node["columns"] or total)
        item_w = max(1.0, (w - gap * (cols - 1)) / cols)
        cx = x
        max_h = 0.0
        for idx, child in enumerate(children):
            cw = max(1.0, x + w - cx) if idx == cols - 1 else item_w
            mask = _child_mask(corner_mask, node["align"], True, idx, total)
            ch = solve_node(child, cx, y, cw, mask, box_depth, ui)
            cx += item_w + gap
            max_h = max(max_h, ch)
        return max_h

    if kind == "split":
        children = node["children"]
        gap = node["spacing"]
        factor = node["factor"]
        left_w = max(1.0, (w - gap) * factor)
        right_w = max(1.0, w - gap - left_w)
        total = max(2, len(children))
        max_h = 0.0
        for idx, child in enumerate(children):
            cx = x if idx == 0 else x + left_w + gap
            cw = left_w if idx == 0 else right_w
            mask = _child_mask(corner_mask, node["align"], True, idx, total)
            ch = solve_node(child, cx, y, cw, mask, box_depth, ui)
            max_h = max(max_h, ch)
        return max_h

    if kind == "box":
        pad = node["padding"]
        inner_h = _solve_children_column(
            node["children"],
            x + pad,
            y + pad,
            max(1.0, w - 2.0 * pad),
            node["spacing"],
            False,
            _ALL_CORNERS,
            box_depth + 1,
            ui,
        )
        total_h = inner_h + 2.0 * pad
        widgets.draw_box_bg(
            ui,
            node["id"],
            (x, y, w, total_h),
            depth=box_depth,
            radii=_mask_to_radii(corner_mask, r),
        )
        return total_h

    if kind == "panel":
        hdr_h = float(theme["panel_header_height"])
        hdr_rect = (x, y, w, hdr_h)
        ui.rects[node["id"]] = hdr_rect
        is_open = node["is_open"]
        widgets.render_panel_header(
            ui, node["id"], hdr_rect, node["title"], is_open,
        )
        if not is_open:
            return hdr_h
        pad = float(theme["padding"])
        border = float(theme["border_width"])
        body_y = y + hdr_h - border
        inner_h = _solve_children_column(
            node["children"],
            x + pad,
            body_y + pad,
            max(1.0, w - 2.0 * pad),
            node["spacing"],
            False,
            _ALL_CORNERS,
            box_depth + 1,
            ui,
        )
        body_h = inner_h + 2.0 * pad
        widgets.draw_box_bg(
            ui,
            (node["id"], "body"),
            (x, body_y, w, body_h),
            depth=box_depth,
            bg_color=theme["panel_bg"],
            radii=(0.0, 0.0, r, r),
        )
        return hdr_h + body_h - border

    return 0.0


class Layout:
    """Blender-inspired sub-layout handle supporting flat and ``with`` APIs."""

    def __init__(
        self,
        ui: Any,
        node: dict[str, Any] | None = None,
        suppressed: bool = False,
        parent: "Layout | None" = None,
    ) -> None:
        self.ui = ui
        self._node: dict[str, Any] = node if node is not None else {}
        self._suppressed = suppressed
        self._parent = parent
        self._with_depth = 0

    def reset(self, width: float, height: float) -> None:
        """Create a fresh root column node for a new frame."""
        pad = float(self.ui.theme["padding"])
        self._suppressed = False
        self._with_depth = 0
        self.ui._with_stack.clear()
        self._node = {
            "kind": "column",
            "id": ("root",),
            "x": pad,
            "y": pad,
            "w": max(1.0, width - 2.0 * pad),
            "h": max(1.0, height - 2.0 * pad),
            "spacing": float(self.ui.theme["spacing"]),
            "align": False,
            "child_index": 0,
            "children": [],
        }

    def solve(self) -> None:
        """Run the single-pass Top-Left solver and render all primitives."""
        n = self._node
        solve_node(n, n["x"], n["y"], n["w"], _ALL_CORNERS, 0, self.ui)

    def __bool__(self) -> bool:
        """False for collapsed panels so ``if p := layout.panel():`` works."""
        return not self._suppressed

    def __enter__(self) -> "Layout":
        self._with_depth += 1
        self.ui._with_stack.append(self)
        return self

    def __exit__(self, *_exc: object) -> None:
        self._with_depth -= 1
        if self.ui._with_stack and self.ui._with_stack[-1] is self:
            self.ui._with_stack.pop()

    def _is_ancestor_of(self, other: "Layout") -> bool:
        cur: Layout | None = other
        while cur is not None:
            if cur is self:
                return True
            cur = cur._parent
        return False

    def _target(self) -> "Layout":
        """Resolve active target, honoring nested ``with`` blocks if used."""
        stack = self.ui._with_stack
        if stack and self._is_ancestor_of(stack[-1]):
            return stack[-1]
        return self

    def _next_id(self, target: "Layout", *extra: Any) -> tuple[Any, ...]:
        node = target._node
        idx = node["child_index"]
        node["child_index"] = idx + 1
        return (node["id"], idx, *extra)

    def _suppressed_child(self, target: "Layout") -> "Layout":
        return Layout(
            self.ui,
            {"kind": "column", "id": (), "children": [], "child_index": 0},
            suppressed=True,
            parent=target,
        )

    def _resolve_gap(self, spacing: float | None, align: bool) -> float:
        if spacing is not None:
            return float(spacing)
        if align:
            return -float(self.ui.theme["border_width"])
        return float(self.ui.theme["spacing"])

    def column(
        self,
        spacing: float | None = None,
        align: bool = False,
    ) -> "Layout":
        """Create a vertical sub-layout (flat or ``with``)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, "col")
        node = {
            "kind": "column",
            "id": cid,
            "spacing": self._resolve_gap(spacing, align),
            "align": align,
            "child_index": 0,
            "children": [],
        }
        target._node["children"].append(node)
        return Layout(self.ui, node, parent=target)

    def row(
        self,
        spacing: float | None = None,
        columns: int | None = None,
        align: bool = False,
    ) -> "Layout":
        """Create a horizontal equal-width sub-layout (flat or ``with``)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, "row")
        node = {
            "kind": "row",
            "id": cid,
            "spacing": self._resolve_gap(spacing, align),
            "columns": columns,
            "align": align,
            "child_index": 0,
            "children": [],
        }
        target._node["children"].append(node)
        return Layout(self.ui, node, parent=target)

    def split(
        self,
        factor: float = 0.4,
        spacing: float | None = None,
        align: bool = False,
    ) -> "Layout":
        """Create a two-column split sub-layout (flat or ``with``)."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, "split")
        node = {
            "kind": "split",
            "id": cid,
            "factor": max(0.05, min(0.95, float(factor))),
            "spacing": self._resolve_gap(spacing, align),
            "align": align,
            "child_index": 0,
            "children": [],
        }
        target._node["children"].append(node)
        return Layout(self.ui, node, parent=target)

    def box(self, padding: float | None = None) -> "Layout":
        """Create a bordered rounded group box sub-layout."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, "box")
        pad = (
            float(self.ui.theme["box_padding"])
            if padding is None
            else float(padding)
        )
        node = {
            "kind": "box",
            "id": cid,
            "padding": pad,
            "spacing": float(self.ui.theme["spacing"]),
            "child_index": 0,
            "children": [],
        }
        target._node["children"].append(node)
        return Layout(self.ui, node, parent=target)

    def panel(
        self,
        title: str,
        default_open: bool = True,
    ) -> "Layout":
        """Create a collapsible panel; truthy when open, falsy when closed."""
        target = self._target()
        if target._suppressed:
            return self._suppressed_child(target)
        cid = self._next_id(target, "panel", title)
        is_open = self.ui.get_panel_open(cid, default_open)
        if widgets.interact_click(self.ui, cid, self.ui.rects.get(cid)):
            is_open = not is_open
            self.ui.panel_states[cid] = is_open
        node = {
            "kind": "panel",
            "id": cid,
            "title": title,
            "is_open": is_open,
            "spacing": float(self.ui.theme["spacing"]),
            "child_index": 0,
            "children": [],
        }
        target._node["children"].append(node)
        return Layout(self.ui, node, suppressed=not is_open, parent=target)

    def _add_leaf(
        self,
        target: "Layout",
        wid: Any,
        height: float,
        render_fn: Any,
    ) -> None:
        target._node["children"].append({
            "kind": "leaf",
            "id": wid,
            "height": height,
            "render": render_fn,
        })

    def separator(
        self,
        height: float | None = None,
        line: bool = True,
    ) -> None:
        """Add vertical spacing with an optional thin divider line."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, "sep")
        h = (
            float(self.ui.theme["separator_height"])
            if height is None
            else float(height)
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
        align: str = "left",
        height: float | None = None,
        muted: bool = False,
    ) -> None:
        """Display a non-interactive text label."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, "label")
        h = (
            float(self.ui.theme["row_height"])
            if height is None
            else float(height)
        )

        def render(rect: Rect, _rad: Radii) -> None:
            col = (
                self.ui.theme["text_muted"]
                if muted
                else self.ui.theme["text"]
            )
            widgets.draw_label(
                self.ui, wid, rect, text, align=align, color=col,
            )

        self._add_leaf(target, wid, h, render)

    def button(self, text: str, height: float | None = None) -> bool:
        """Display a push button and return True when clicked."""
        target = self._target()
        if target._suppressed:
            return False
        wid = self._next_id(target, "btn", text)
        h = (
            float(self.ui.theme["row_height"])
            if height is None
            else float(height)
        )
        clicked = widgets.interact_click(
            self.ui, wid, self.ui.rects.get(wid),
        )
        self._add_leaf(
            target,
            wid,
            h,
            lambda rect, rad: widgets.render_button(
                self.ui, wid, rect, text, radii=rad,
            ),
        )
        return clicked

    def progress_bar(
        self,
        value: float,
        text: str | None = None,
        height: float | None = None,
    ) -> None:
        """Display a read-only progress bar for values in [0.0, 1.0]."""
        target = self._target()
        if target._suppressed:
            return
        wid = self._next_id(target, "prog")
        h = (
            float(self.ui.theme["row_height"])
            if height is None
            else float(height)
        )
        self._add_leaf(
            target,
            wid,
            h,
            lambda rect, rad: widgets.draw_progress_bar(
                self.ui, wid, rect, value, text=text, radii=rad,
            ),
        )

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
        height: float | None = None,
    ) -> bool:
        """Bind a data property directly to an interactive widget."""
        target = self._target()
        if target._suppressed:
            return False
        wid = self._next_id(target, "prop", id(data), key)
        value = prop.get_prop(data, key)
        kind = prop.resolve_widget(value, widget)
        lbl = prop.default_label(key) if label is None else label
        h = (
            float(self.ui.theme["row_height"])
            if height is None
            else float(height)
        )
        prev_rect = self.ui.rects.get(wid)

        if kind in ("toggle", "checkbox"):
            changed = widgets.interact_prop_bool(
                self.ui, wid, prev_rect, data, key,
            )
            self._add_leaf(
                target,
                wid,
                h,
                lambda rect, rad: widgets.render_prop_bool(
                    self.ui, wid, rect, data, key, lbl, kind, radii=rad,
                ),
            )
            return changed

        if kind == "str":
            self._add_leaf(
                target,
                wid,
                h,
                lambda rect, rad: widgets.render_prop_str(
                    self.ui, wid, rect, data, key, lbl, radii=rad,
                ),
            )
            return self.ui.was_modified(wid)

        if kind in ("int", "float", "slider"):
            is_int = isinstance(value, int) and not isinstance(value, bool)
            if kind == "int":
                is_int = True
            elif kind == "float":
                is_int = False
            changed = widgets.interact_prop_number(
                self.ui,
                wid,
                prev_rect,
                data,
                key,
                is_int,
                kind,
                min_val,
                max_val,
                step,
                precision,
            )
            self._add_leaf(
                target,
                wid,
                h,
                lambda rect, rad: widgets.render_prop_number(
                    self.ui,
                    wid,
                    rect,
                    data,
                    key,
                    lbl,
                    is_int,
                    kind,
                    min_val=min_val,
                    max_val=max_val,
                    precision=precision,
                    radii=rad,
                ),
            )
            return changed

        if kind == "enum":
            changed = widgets.interact_prop_enum(
                self.ui,
                wid,
                prev_rect,
                data,
                key,
                lbl,
                items,
                expand=expand,
            )
            self._add_leaf(
                target,
                wid,
                h,
                lambda rect, rad: widgets.render_prop_enum(
                    self.ui,
                    wid,
                    rect,
                    data,
                    key,
                    lbl,
                    items,
                    expand=expand,
                    radii=rad,
                ),
            )
            return changed

        raise ValueError(f"Unknown widget kind {kind!r}.")
