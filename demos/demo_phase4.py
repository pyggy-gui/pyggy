"""Phase 4 demo: menu_bar, tree_view (Outliner), tabs, and image/canvas."""

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import pyglet

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / "pyggy_phase4_studio.json"


def make_procedural_image(
    width: int = 256,
    height: int = 160,
    tint: list[float] | None = None,
) -> pyglet.image.ImageData:
    """Generate a crisp RGBA checkerboard + gradient preview texture."""
    tr, tg, tb = tint[:3] if tint else (0.85, 0.85, 0.85)
    buf = bytearray(width * height * 4)
    idx = 0
    for y in range(height):
        gy = y / max(1, height - 1)
        for x in range(width):
            gx = x / max(1, width - 1)
            checker = 1.0 if ((x // 16) + (y // 16)) % 2 == 0 else 0.78
            r_val = (0.20 + 0.75 * gx) * tr * checker * 255
            g_val = (0.20 + 0.75 * gy) * tg * checker * 255
            b_val = (0.35 + 0.55 * (1.0 - gx)) * tb * checker * 255
            r = int(min(255, max(0, r_val)))
            g = int(min(255, max(0, g_val)))
            b = int(min(255, max(0, b_val)))
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = 255
            idx += 4
    return pyglet.image.ImageData(width, height, "RGBA", bytes(buf))


def make_default_data() -> dict[str, Any]:
    """Return 100% JSON-serializable studio state."""
    return {
        "active_tab": "Item",
        "selected_id": "hero",
        "image_fit": "contain",
        "opacity": 255,
        "tint": [0.9, 0.9, 0.9],
        "notes": "Select nodes in the Outliner tree or switch tabs.",
        "next_id": 10,
        "tree": [
            {
                "id": "scene",
                "name": "Scene Collection",
                "visible": True,
                "locked": True,
                "pos": [0.0, 0.0, 0.0],
                "children": [
                    {
                        "id": "cam",
                        "name": "Main Camera",
                        "visible": True,
                        "locked": False,
                        "pos": [0.0, -6.0, 2.5],
                        "children": [],
                    },
                    {
                        "id": "lights",
                        "name": "Lighting",
                        "visible": True,
                        "locked": False,
                        "pos": [0.0, 0.0, 0.0],
                        "children": [
                            {
                                "id": "key",
                                "name": "Key Light",
                                "visible": True,
                                "locked": False,
                                "pos": [4.0, -2.0, 5.0],
                                "children": [],
                            },
                            {
                                "id": "rim",
                                "name": "Rim Light",
                                "visible": True,
                                "locked": False,
                                "pos": [-3.5, 4.0, 3.0],
                                "children": [],
                            },
                        ],
                    },
                    {
                        "id": "assets",
                        "name": "Assets",
                        "visible": True,
                        "locked": False,
                        "pos": [0.0, 0.0, 0.0],
                        "children": [
                            {
                                "id": "hero",
                                "name": "Hero Mesh",
                                "visible": True,
                                "locked": False,
                                "pos": [0.0, 0.0, 1.0],
                                "children": [],
                            },
                            {
                                "id": "floor",
                                "name": "Floor Plane",
                                "visible": True,
                                "locked": True,
                                "pos": [0.0, 0.0, 0.0],
                                "children": [],
                            },
                            {
                                "id": "card",
                                "name": "Texture Card",
                                "visible": True,
                                "locked": False,
                                "pos": [2.0, 1.5, 0.5],
                                "children": [],
                            },
                        ],
                    },
                ],
            },
        ],
    }


def _find_node(
    nodes: list[dict[str, Any]], target_id: str,
) -> dict[str, Any] | None:
    for node in nodes:
        if node["id"] == target_id:
            return node
        found = _find_node(node.get("children", []), target_id)
        if found is not None:
            return found
    return None


def main() -> None:
    """Launch the Phase 4 demo showcasing menu_bar, tree_view, tabs, image."""
    app_data = make_default_data()
    theme = pyggy.make_theme()
    ui_state: dict[str, Any] = {
        "status": "Use the top menu bar, Outliner tree, tabs, or canvas.",
        "tex_tint": None,
        "tex_img": None,
        "reset_canvas": False,
    }
    app_ref: dict[str, pyggy.App | None] = {"app": None}

    def get_preview_image() -> pyglet.image.ImageData:
        key = tuple(round(float(c), 2) for c in app_data["tint"])
        if ui_state["tex_tint"] != key or ui_state["tex_img"] is None:
            ui_state["tex_img"] = make_procedural_image(tint=app_data["tint"])
            ui_state["tex_tint"] = key
        return ui_state["tex_img"]

    def add_child_to_selected() -> None:
        parent = _find_node(app_data["tree"], str(app_data["selected_id"]))
        if parent is None:
            parent = app_data["tree"][0]
        nid = f"item_{app_data['next_id']}"
        app_data["next_id"] += 1
        parent.setdefault("children", []).append({
            "id": nid,
            "name": f"New Item {app_data['next_id'] - 1}",
            "visible": True,
            "locked": False,
            "pos": [0.0, 0.0, 0.0],
            "children": [],
        })
        app_data["selected_id"] = nid
        ui_state["status"] = f"Added {nid} under {parent['name']}."

    def draw_ui(layout: pyggy.Layout) -> None:
        # Top edge-to-edge menu bar
        mb = layout.menu_bar()
        file_act = mb.menu(
            "File",
            ["New Scene", "---", "Save JSON", "Load JSON", "---", "Quit"],
        )
        if file_act == "New Scene":
            app_data.clear()
            app_data.update(make_default_data())
            if app_ref["app"] is not None:
                app_ref["app"].invalidate()
            ui_state["status"] = "Created fresh scene."
        elif file_act == "Save JSON":
            SAVE_PATH.write_text(
                json.dumps(app_data, indent=2) + "\n", encoding="utf-8",
            )
            ui_state["status"] = f"Saved to {SAVE_PATH.name}."
        elif file_act == "Load JSON" and SAVE_PATH.exists():
            app_data.clear()
            app_data.update(json.loads(SAVE_PATH.read_text(encoding="utf-8")))
            if app_ref["app"] is not None:
                app_ref["app"].invalidate()
            ui_state["status"] = f"Reloaded {SAVE_PATH.name}."
        elif file_act == "Quit" and app_ref["app"] is not None:
            app_ref["app"].window.close()

        edit_act = mb.menu("Edit", ["Add Child Item", "---", "Reset Tint"])
        if edit_act == "Add Child Item":
            add_child_to_selected()
        elif edit_act == "Reset Tint":
            app_data["tint"] = [0.9, 0.9, 0.9]
            ui_state["status"] = "Reset image tint."

        view_act = mb.menu(
            "View",
            [
                "Fit: Contain", "Fit: Cover", "Fit: Stretch",
                "---", "Reset View",
            ],
        )
        if view_act == "Fit: Contain":
            app_data["image_fit"] = "contain"
        elif view_act == "Fit: Cover":
            app_data["image_fit"] = "cover"
        elif view_act == "Fit: Stretch":
            app_data["image_fit"] = "stretch"
        elif view_act == "Reset View":
            ui_state["reset_canvas"] = True

        # Left Outliner + Tabbed Inspector frame
        left = layout.frame(
            x=12, y=38, width=340, height=None, scrollable=True, border=True,
        )

        if p := left.panel("Outliner (tree_view)"):
            p.tree_view(
                app_data["tree"], app_data, "selected_id", height=188,
            )
            p.tooltip("Click chevron to fold, row to select, right-click menu")
            if p.context_menu(["Add Child"]) == "Add Child":
                add_child_to_selected()
            if p.button("+ Add Child to Selected"):
                add_child_to_selected()

        if p := left.panel("Inspector (tabs + image)"):
            tab = p.tabs(app_data, "active_tab", ["Item", "Preview", "Notes"])
            if tab == "Item":
                sel_id = str(app_data["selected_id"])
                sel = _find_node(app_data["tree"], sel_id)
                if sel is not None:
                    sel.setdefault("locked", False)
                    p.prop(
                        sel, "locked", label="Lock Item", widget="checkbox",
                    )
                    fields = p.column()
                    fields.enabled = not sel["locked"]
                    fields.prop(sel, "name", label="Name")
                    fields.prop(sel, "pos", label="Position", step=0.1)
                    fields.prop(
                        sel, "visible", label="Visible", widget="checkbox",
                    )
                    can_reset = (
                        not sel["locked"]
                        and any(float(v) != 0.0 for v in sel["pos"])
                    )
                    if p.button("Reset Position", enabled=can_reset):
                        sel["pos"] = [0.0, 0.0, 0.0]
                        ui_state["status"] = (
                            f"Reset position of {sel['name']}."
                        )
                    if not can_reset:
                        p.tooltip("Unlock item or move it from (0, 0, 0)")
            elif tab == "Preview":
                p.image(
                    get_preview_image(),
                    height=140,
                    fit=str(app_data["image_fit"]),
                    opacity=int(app_data["opacity"]),
                )
                p.prop(
                    app_data, "image_fit", label="Fit", widget="enum",
                    items=["contain", "cover", "stretch"], expand=True,
                )
                p.prop(app_data, "tint", label="Tint", widget="color")
                p.prop(
                    app_data, "opacity", label="Opacity",
                    widget="slider", min_val=30, max_val=255, step=1,
                )
            elif tab == "Notes":
                p.prop(
                    app_data, "notes", label="",
                    widget="text_area", height=120,
                )

        left.box().label(ui_state["status"], muted=True)

        # Right Canvas displaying the image texture with pan/zoom
        cv = layout.canvas(
            x=364, y=38, width=None, height=None, pan_zoom=True,
        )
        if ui_state["reset_canvas"]:
            cv.reset_view()
            ui_state["reset_canvas"] = False
        cv.draw_grid(step=32.0, major_every=4)
        cv.draw_rect(
            "img_card", 70.0, 70.0, 400.0, 268.0,
            color=theme["panel_bg"], border_color=theme["border"],
            border=1.0, radius=5.0, order=15,
        )
        cv.draw_text(
            "img_title", "Canvas Image Viewer (pan & zoom)",
            82.0, 84.0, color=theme["text_muted"], order=25,
        )
        cv.draw_image(
            "preview", get_preview_image(), 82.0, 100.0, 376.0, 226.0,
            opacity=int(app_data["opacity"]), order=20,
        )
        hud = (
            f"Zoom: {int(round(cv.zoom * 100))}%  |  "
            f"Fit: {app_data['image_fit']}"
        )
        cv.draw_rect(
            "hud_bg", cv.width - 210.0, cv.height - 34.0, 200.0, 24.0,
            color=(28, 28, 28, 215), border_color=theme["border"],
            border=1.0, radius=4.0, order=45, space="local",
        )
        cv.draw_text(
            "hud_txt", hud, cv.width - 110.0, cv.height - 22.0,
            color=theme["text_muted"], align="center", size=9.0,
            order=46, space="local",
        )

    app = pyggy.App(
        draw_ui,
        title="pyggy - Phase 4 Studio (menu_bar, tree_view, tabs, image)",
        width=960,
        height=600,
        theme=theme,
    )
    app_ref["app"] = app
    app.run()


if __name__ == "__main__":
    main()
