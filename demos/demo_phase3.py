"""Phase 3 demo: interactive custom Canvas node graph + inspector sidebar."""

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / "pyggy_phase3_graph.json"

NODE_W = 160.0
NODE_H = 86.0
HEADER_H = 24.0
SOCKET_R = 6.0


def make_default_graph() -> dict[str, Any]:
    """Return a 100% JSON-serializable node graph dataset."""
    return {
        "selected": "n3",
        "next_id": 5,
        "nodes": [
            {
                "id": "n1",
                "kind": "value",
                "title": "Value A",
                "pos": [40.0, 70.0],
                "value": 2.5,
                "op": "ADD",
                "color": [0.32, 0.44, 0.54],
            },
            {
                "id": "n2",
                "kind": "value",
                "title": "Value B",
                "pos": [40.0, 210.0],
                "value": 4.0,
                "op": "ADD",
                "color": [0.32, 0.44, 0.54],
            },
            {
                "id": "n3",
                "kind": "math",
                "title": "Math",
                "pos": [250.0, 140.0],
                "value": 0.0,
                "op": "MUL",
                "color": [0.46, 0.38, 0.30],
            },
            {
                "id": "n4",
                "kind": "output",
                "title": "Output",
                "pos": [460.0, 140.0],
                "value": 0.0,
                "op": "ADD",
                "color": [0.36, 0.46, 0.36],
            },
        ],
        "links": [
            {"from_node": "n1", "to_node": "n3", "to_slot": 0},
            {"from_node": "n2", "to_node": "n3", "to_slot": 1},
            {"from_node": "n3", "to_node": "n4", "to_slot": 0},
        ],
    }


def _node_by_id(data: dict[str, Any], nid: str) -> dict[str, Any] | None:
    for node in data["nodes"]:
        if node["id"] == nid:
            return node
    return None


def _input_count(node: dict[str, Any]) -> int:
    if node["kind"] == "math":
        return 2
    if node["kind"] == "output":
        return 1
    return 0


def _has_output(node: dict[str, Any]) -> bool:
    return node["kind"] != "output"


def _in_socket_pos(node: dict[str, Any], slot: int) -> tuple[float, float]:
    nx, ny = float(node["pos"][0]), float(node["pos"][1])
    return (nx, ny + HEADER_H + 20.0 + slot * 24.0)


def _out_socket_pos(node: dict[str, Any]) -> tuple[float, float]:
    nx, ny = float(node["pos"][0]), float(node["pos"][1])
    return (nx + NODE_W, ny + HEADER_H + 30.0)


def evaluate_graph(data: dict[str, Any]) -> dict[str, float]:
    """Compute scalar output for each node with cycle protection."""
    nodes = {n["id"]: n for n in data["nodes"]}
    incoming: dict[tuple[str, int], str] = {}
    for link in data["links"]:
        incoming[(link["to_node"], int(link["to_slot"]))] = link["from_node"]

    cache: dict[str, float] = {}
    visiting: set[str] = set()

    def eval_node(nid: str) -> float:
        if nid in cache:
            return cache[nid]
        if nid in visiting or nid not in nodes:
            return 0.0
        visiting.add(nid)
        node = nodes[nid]
        kind = node["kind"]
        if kind == "value":
            val = float(node["value"])
        elif kind == "output":
            src = incoming.get((nid, 0))
            val = eval_node(src) if src else 0.0
        else:
            src_a = incoming.get((nid, 0))
            src_b = incoming.get((nid, 1))
            a = eval_node(src_a) if src_a else 0.0
            b = eval_node(src_b) if src_b else 0.0
            op = node["op"]
            if op == "ADD":
                val = a + b
            elif op == "SUB":
                val = a - b
            elif op == "MUL":
                val = a * b
            else:
                val = a / b if abs(b) > 1e-6 else 0.0
        visiting.remove(nid)
        cache[nid] = val
        return val

    for nid in nodes:
        eval_node(nid)
    return cache


def _header_rgba(node: dict[str, Any]) -> tuple[int, int, int, int]:
    c = node["color"]
    return (
        int(round(max(0.0, min(1.0, float(c[0]))) * 255)),
        int(round(max(0.0, min(1.0, float(c[1]))) * 255)),
        int(round(max(0.0, min(1.0, float(c[2]))) * 255)),
        255,
    )


def main() -> None:
    """Launch the Phase 3 interactive node-graph canvas demo."""
    app_data = make_default_graph()
    theme = pyggy.make_theme()
    # Transient UI interaction state stays strictly outside app_data
    ui_state: dict[str, Any] = {
        "drag_node": None,
        "wire_from": None,
        "spawn_pos": (180.0, 120.0),
        "status": "Ready. Right-click canvas to add.",
        "reset_pending": False,
    }
    app_ref: dict[str, pyggy.App | None] = {"app": None}

    def add_node(kind: str, wx: float, wy: float) -> None:
        nid = f"n{app_data['next_id']}"
        app_data["next_id"] += 1
        is_val = kind == "value"
        app_data["nodes"].append({
            "id": nid,
            "kind": kind,
            "title": f"Value {nid}" if is_val else f"Math {nid}",
            "pos": [round(wx, 1), round(wy, 1)],
            "value": 1.0,
            "op": "ADD",
            "color": [0.32, 0.44, 0.54] if is_val else [0.46, 0.38, 0.30],
        })
        app_data["selected"] = nid
        ui_state["status"] = f"Added {kind} node ({nid})."

    def delete_node(nid: str) -> None:
        app_data["nodes"] = [n for n in app_data["nodes"] if n["id"] != nid]
        app_data["links"] = [
            lk for lk in app_data["links"]
            if lk["from_node"] != nid and lk["to_node"] != nid
        ]
        if app_data["selected"] == nid:
            app_data["selected"] = (
                app_data["nodes"][0]["id"] if app_data["nodes"] else ""
            )
        ui_state["status"] = f"Deleted node {nid}."

    def draw_node_canvas(canvas: pyggy.Canvas) -> None:
        if ui_state["reset_pending"]:
            canvas.reset_view(pan_x=0.0, pan_y=0.0, zoom=1.0)
            ui_state["reset_pending"] = False

        values = evaluate_graph(app_data)
        nodes: list[dict[str, Any]] = app_data["nodes"]
        links: list[dict[str, Any]] = app_data["links"]

        # Record world coordinates on right-click for spawning new nodes
        if canvas.right_pressed:
            ui_state["spawn_pos"] = canvas.mouse_world

        # Handle pointer interactions (output wire start, or node drag)
        if canvas.left_pressed:
            hit_socket = False
            for node in reversed(nodes):
                if _has_output(node):
                    sx, sy = _out_socket_pos(node)
                    if canvas.hit_world_circle(sx, sy, SOCKET_R + 5.0):
                        ui_state["wire_from"] = node["id"]
                        ui_state["drag_node"] = None
                        hit_socket = True
                        break
            if not hit_socket:
                hit_node = None
                for node in reversed(nodes):
                    nx, ny = float(node["pos"][0]), float(node["pos"][1])
                    if canvas.hit_world_rect(nx, ny, NODE_W, NODE_H):
                        hit_node = node["id"]
                        break
                ui_state["drag_node"] = hit_node
                if hit_node is not None:
                    app_data["selected"] = hit_node

        if canvas.left_dragging and ui_state["drag_node"] is not None:
            node = _node_by_id(app_data, ui_state["drag_node"])
            if node is not None:
                dx, dy = canvas.delta_world
                node["pos"] = [
                    round(float(node["pos"][0]) + dx, 1),
                    round(float(node["pos"][1]) + dy, 1),
                ]

        if canvas.left_released:
            if ui_state["wire_from"] is not None:
                src_id = ui_state["wire_from"]
                for node in reversed(nodes):
                    if node["id"] == src_id:
                        continue
                    for slot in range(_input_count(node)):
                        ix, iy = _in_socket_pos(node, slot)
                        if canvas.hit_world_circle(ix, iy, SOCKET_R + 7.0):
                            links[:] = [
                                lk for lk in links
                                if not (
                                    lk["to_node"] == node["id"]
                                    and int(lk["to_slot"]) == slot
                                )
                            ]
                            links.append({
                                "from_node": src_id,
                                "to_node": node["id"],
                                "to_slot": slot,
                            })
                            ui_state["status"] = (
                                f"Connected {src_id} -> {node['id']}[{slot}]."
                            )
                            break
            ui_state["drag_node"] = None
            ui_state["wire_from"] = None

        # Draw infinite pan/zoom background grid
        canvas.draw_grid(step=32.0, major_every=4)

        # Draw existing Bezier links
        for idx, lk in enumerate(links):
            src = _node_by_id(app_data, lk["from_node"])
            dst = _node_by_id(app_data, lk["to_node"])
            if src is None or dst is None:
                continue
            x1, y1 = _out_socket_pos(src)
            x2, y2 = _in_socket_pos(dst, int(lk["to_slot"]))
            canvas.draw_bezier(
                ("lk", idx), x1, y1, x2, y2,
                color=(188, 188, 188, 230), thickness=2.0, order=14,
            )

        # Draw live wire preview while dragging from an output socket
        if ui_state["wire_from"] is not None:
            src = _node_by_id(app_data, ui_state["wire_from"])
            if src is not None:
                x1, y1 = _out_socket_pos(src)
                mx, my = canvas.mouse_world
                canvas.draw_bezier(
                    "wire_preview", x1, y1, mx, my,
                    color=(235, 235, 235, 255), thickness=2.0, order=28,
                )

        # Draw nodes and sockets
        for idx, node in enumerate(nodes):
            nid = node["id"]
            nx, ny = float(node["pos"][0]), float(node["pos"][1])
            selected = nid == app_data["selected"]
            base_ord = 20 + (8 if selected else 0)
            border_col = (
                theme["focus_border"] if selected else theme["border"]
            )

            # Node body & colored header
            canvas.draw_rect(
                (nid, "body"), nx, ny, NODE_W, NODE_H,
                color=theme["panel_bg"],
                border_color=border_col,
                border=1.5 if selected else 1.0,
                radius=5.0,
                order=base_ord,
            )
            canvas.draw_rect(
                (nid, "hdr"), nx + 1.0, ny + 1.0, NODE_W - 2.0, HEADER_H,
                color=_header_rgba(node),
                radius=(4.0, 4.0, 0.0, 0.0),
                order=base_ord + 1,
            )
            canvas.draw_text(
                (nid, "title"), node["title"],
                nx + 10.0, ny + HEADER_H * 0.5 + 1.0,
                color=(245, 245, 245, 255), order=base_ord + 3,
            )

            # Node body value/operation readout
            val = values.get(nid, 0.0)
            if node["kind"] == "math":
                detail = f"{node['op']}  =  {val:.2f}"
            else:
                detail = f"Value: {val:.2f}"
            canvas.draw_text(
                (nid, "val"), detail,
                nx + NODE_W * 0.5, ny + HEADER_H + 31.0,
                color=theme["text"], align="center", order=base_ord + 3,
            )

            # Input sockets
            for slot in range(_input_count(node)):
                sx, sy = _in_socket_pos(node, slot)
                hot = canvas.hit_world_circle(sx, sy, SOCKET_R + 5.0)
                col = (230, 230, 230, 255) if hot else (150, 150, 150, 255)
                canvas.draw_circle(
                    (nid, "in", slot), sx, sy, SOCKET_R,
                    color=col,
                    border_color=(24, 24, 24, 255),
                    border=1.2,
                    order=base_ord + 4,
                )

            # Output socket
            if _has_output(node):
                sx, sy = _out_socket_pos(node)
                hot = canvas.hit_world_circle(sx, sy, SOCKET_R + 5.0)
                col = (240, 240, 240, 255) if hot else (200, 200, 200, 255)
                canvas.draw_circle(
                    (nid, "out"), sx, sy, SOCKET_R,
                    color=col,
                    border_color=(24, 24, 24, 255),
                    border=1.2,
                    order=base_ord + 4,
                )

        # Local-space HUD badge (always pinned at bottom-right of canvas)
        hud_w, hud_h = 220.0, 24.0
        hx = canvas.width - hud_w - 10.0
        hy = canvas.height - hud_h - 10.0
        canvas.draw_rect(
            "hud_bg", hx, hy, hud_w, hud_h,
            color=(28, 28, 28, 215), border_color=theme["border"],
            border=1.0, radius=4.0, order=45, space="local",
        )
        hud_txt = (
            f"Zoom: {int(round(canvas.zoom * 100))}%  |  "
            f"Pan: {int(canvas.pan_x)}, {int(canvas.pan_y)}"
        )
        canvas.draw_text(
            "hud_txt", hud_txt,
            hx + hud_w * 0.5, hy + hud_h * 0.5,
            color=theme["text_muted"], align="center",
            size=9.0, order=46, space="local",
        )

    def draw_ui(layout: pyggy.Layout) -> None:
        # Left sidebar inspector
        side = layout.frame(
            x=12, y=12, width=296, height=None, scrollable=True, border=True,
        )

        bar = side.row(align=True)
        if bar.button("Save"):
            SAVE_PATH.write_text(
                json.dumps(app_data, indent=2) + "\n", encoding="utf-8",
            )
            ui_state["status"] = f"Saved graph to {SAVE_PATH.name}."
        if bar.button("Load"):
            if SAVE_PATH.exists():
                loaded = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
                app_data.clear()
                app_data.update(loaded)
                if app_ref["app"] is not None:
                    app_ref["app"].invalidate()
                ui_state["status"] = f"Loaded {SAVE_PATH.name}."
            else:
                ui_state["status"] = "Click Save first."
        if bar.button("Reset"):
            app_data.clear()
            app_data.update(make_default_graph())
            ui_state["reset_pending"] = True
            if app_ref["app"] is not None:
                app_ref["app"].invalidate()
            ui_state["status"] = "Reset graph and canvas view."

        if p := side.panel("Selected Node"):
            sel = _node_by_id(app_data, str(app_data["selected"]))
            if sel is None:
                p.label("Click a node on the canvas.", muted=True)
            else:
                p.prop(sel, "title", label="Title")
                p.prop(sel, "pos", label="Position", step=1.0, precision=1)
                p.prop(sel, "color", label="Header", widget="color")
                if sel["kind"] == "value":
                    p.prop(
                        sel, "value", label="Value",
                        widget="slider", min_val=-20.0, max_val=20.0,
                    )
                elif sel["kind"] == "math":
                    p.prop(
                        sel, "op", label="Op", widget="enum",
                        items=["ADD", "SUB", "MUL", "DIV"], expand=True,
                    )
                if sel["kind"] != "output":
                    p.separator()
                    if p.button("Delete Node"):
                        delete_node(sel["id"])

        if p := side.panel("Graph Actions"):
            row = p.row(align=True)
            if row.button("+ Value"):
                add_node("value", 120.0, 320.0)
            if row.button("+ Math"):
                add_node("math", 320.0, 280.0)
            if p.button("Reset Canvas View"):
                ui_state["reset_pending"] = True
            p.tooltip("Reset pan=(0, 0) and zoom=100%")

        if p := side.panel("Tips"):
            p.label("Drag nodes with Left Mouse.", muted=True)
            p.label("Drag output -> input to link.", muted=True)
            p.label("Middle / Alt+Left drag to pan.", muted=True)
            p.label("Scroll wheel zooms at cursor.", muted=True)
            p.label("Right-click canvas to add nodes.", muted=True)

        side.box().label(ui_state["status"], muted=True)

        # Right custom clipped pan/zoom Canvas
        canvas = layout.canvas(
            x=320, y=12, width=None, height=None, pan_zoom=True,
        )
        draw_node_canvas(canvas)

        choice = layout.context_menu(
            ["Add Value Node", "Add Math Node", "Reset View"],
        )
        if choice == "Add Value Node":
            wx, wy = ui_state["spawn_pos"]
            add_node("value", wx, wy)
        elif choice == "Add Math Node":
            wx, wy = ui_state["spawn_pos"]
            add_node("math", wx, wy)
        elif choice == "Reset View":
            ui_state["reset_pending"] = True

    app = pyggy.App(
        draw_ui,
        title="pyggy - Phase 3 Custom Canvas (Node Graph)",
        width=980,
        height=600,
        theme=theme,
    )
    app_ref["app"] = app
    app.run()


if __name__ == "__main__":
    main()
