"""Overlays demo: scrollable frames, text_area, popups, list_view, JSON."""

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / "pyggy_overlays_state.json"


def make_default_data() -> dict[str, Any]:
    """Return 100% JSON-serializable application state."""
    return {
        "title": "Scene Alpha",
        "speed": 2.4,
        "enabled": True,
        "mode": "BEZIER",
        "position": [1.25, -0.5, 3.0],
        "scale": [1.0, 1.0],
        "tint": [0.82, 0.82, 0.82, 0.9],
        "ambient": [0.35, 0.42, 0.5],
        "notes": (
            "Multi-line notes inside a scrollable frame.\n"
            "Try Enter for new lines, Ctrl+A/C/X/V clipboard,\n"
            "or Save/Load JSON to test ui.invalidate()."
        ),
        "active_object": 0,
        "objects": [
            {"name": "Camera", "visible": True, "roughness": 0.2},
            {"name": "Key Light", "visible": True, "roughness": 0.1},
            {"name": "Hero Mesh", "visible": True, "roughness": 0.45},
            {"name": "Floor Plane", "visible": True, "roughness": 0.75},
            {"name": "Backdrop", "visible": False, "roughness": 0.9},
            {"name": "Fill Light", "visible": True, "roughness": 0.15},
            {"name": "Rim Light", "visible": True, "roughness": 0.15},
            {"name": "Prop Crate", "visible": True, "roughness": 0.65},
        ],
    }


def main() -> None:
    """Launch the overlays and scrolling interactive showcase."""
    app_data = make_default_data()
    theme = pyggy.make_theme()
    status = {"message": f"JSON file: {SAVE_PATH}"}
    app_ref: dict[str, pyggy.App | None] = {"app": None}

    def save_json() -> None:
        SAVE_PATH.write_text(
            json.dumps(app_data, indent=2) + "\n", encoding="utf-8",
        )
        status["message"] = f"Saved app_data to {SAVE_PATH.name}."

    def load_json() -> None:
        if not SAVE_PATH.exists():
            status["message"] = "No saved JSON file yet; click Save first."
            return
        loaded = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
        app_data.clear()
        app_data.update(loaded)
        if app_ref["app"] is not None:
            app_ref["app"].invalidate()
        status["message"] = f"Reloaded {SAVE_PATH.name} + ui.invalidate()."

    def draw_ui(layout: pyggy.Layout) -> None:
        # Left scrollable frame (clipped via ScissorGroup + vertical scrollbar)
        left = layout.frame(
            x=12, y=12, width=380, height=None, scrollable=True, border=True,
        )

        bar = left.row(align=True)
        if bar.button("Save JSON"):
            save_json()
        bar.tooltip("Write app_data directly to JSON (zero UI state)")
        if bar.button("Load JSON"):
            load_json()
        bar.tooltip("Reload JSON and call ui.invalidate() to resync text")
        if bar.button("Reset"):
            app_data.clear()
            app_data.update(make_default_data())
            if app_ref["app"] is not None:
                app_ref["app"].invalidate()
            status["message"] = "Reset app_data and called ui.invalidate()."

        if p := left.panel("Transform & Material"):
            p.prop(app_data, "title", label="Scene")
            p.prop(app_data, "position", label="Position", step=0.1)
            p.tooltip("Drag any axis horizontally or click to type")
            p.prop(app_data, "scale", label="Scale", min_val=0.01, step=0.05)
            p.prop(app_data, "tint", label="Tint (Popup)", widget="color")
            p.tooltip("Click color swatch to open RGBA slider popup")
            p.prop(
                app_data, "mode", label="Curve", widget="enum",
                items=["LINEAR", "BEZIER", "STEP"],
            )

        if p := left.panel("Notes (text_area)"):
            p.prop(
                app_data, "notes", label="", widget="text_area", height=120,
            )
            p.tooltip("Multi-line editor with nested scissor clip & clipboard")

        if p := left.panel("Inline Color (expand=True)"):
            p.prop(
                app_data, "ambient", label="Ambient RGB",
                widget="color", expand=True,
            )

        if p := left.panel("Scroll Test Section"):
            p.label(
                "Scroll the left frame with wheel or thumb drag.",
                muted=True,
            )
            p.prop(
                app_data, "speed", widget="slider", min_val=0.0, max_val=10.0,
            )
            p.prop(app_data, "enabled", widget="checkbox")

        # Right scrollable frame: list_view, context_menu, popup, status
        right = layout.frame(
            x=404, y=12, width=None, height=None, scrollable=True, border=True,
        )

        if p := right.panel("Scene Objects (list_view + Right-Click)"):
            objs: list[dict[str, Any]] = app_data["objects"]
            p.list_view(
                objs,
                app_data,
                "active_object",
                height=168,
                label_fn=lambda o: (
                    f"{o['name']}" if o["visible"] else f"{o['name']} (hidden)"
                ),
            )
            p.tooltip("Click to select, scroll, or right-click for menu")

            action = p.context_menu(["Duplicate", "Toggle Visible", "Delete"])
            idx = int(app_data["active_object"])
            if action == "Duplicate" and 0 <= idx < len(objs):
                copy_item = dict(objs[idx])
                copy_item["name"] = f"{copy_item['name']} Copy"
                objs.insert(idx + 1, copy_item)
                app_data["active_object"] = idx + 1
                status["message"] = f"Duplicated {objs[idx]['name']}."
            elif action == "Toggle Visible" and 0 <= idx < len(objs):
                objs[idx]["visible"] = not objs[idx]["visible"]
                status["message"] = f"Toggled {objs[idx]['name']} visibility."
            elif action == "Delete" and len(objs) > 1 and 0 <= idx < len(objs):
                removed = objs.pop(idx)
                app_data["active_object"] = min(idx, len(objs) - 1)
                status["message"] = f"Deleted {removed['name']}."

            act = p.row(align=True)
            if act.button("Add Object"):
                objs.append({
                    "name": f"Object {len(objs) + 1}",
                    "visible": True,
                    "roughness": 0.5,
                })
                app_data["active_object"] = len(objs) - 1
                status["message"] = "Added new object."
            if act.button("Remove") and len(objs) > 1:
                idx = min(int(app_data["active_object"]), len(objs) - 1)
                removed = objs.pop(idx)
                app_data["active_object"] = max(0, idx - 1)
                status["message"] = f"Removed {removed['name']}."

            idx = max(0, min(int(app_data["active_object"]), len(objs) - 1))
            app_data["active_object"] = idx
            selected = objs[idx]
            p.separator()
            p.prop(selected, "name", label="Name")
            p.prop(
                selected, "roughness", label="Roughness",
                widget="slider", min_val=0.0, max_val=1.0,
            )
            p.prop(selected, "visible", label="Visible", widget="checkbox")

        if p := right.panel("Overlays (Popup & Context Menu)"):
            row = p.row(align=True)
            if row.button("Open Quick Popup"):
                layout.open_popup("quick_popup")
            row.tooltip("Opens a floating overlay panel above all frames")
            row.button("Right-Click Me")
            ctx_choice = row.context_menu(
                ["Reset Speed", "Clear Notes", "Print JSON"],
            )
            if ctx_choice == "Reset Speed":
                app_data["speed"] = 1.0
                status["message"] = "Context menu: speed reset to 1.0."
            elif ctx_choice == "Clear Notes":
                app_data["notes"] = ""
                if app_ref["app"] is not None:
                    app_ref["app"].invalidate()
                status["message"] = "Context menu: cleared notes."
            elif ctx_choice == "Print JSON":
                print(json.dumps(app_data, indent=2))
                status["message"] = "Printed JSON to stdout."

        right.box().label(status["message"], muted=True)

        # Floating popup panel rendered on overlay layer when open
        if pop := layout.popup("quick_popup", width=250):
            pop.label("Quick Overlay Popup", muted=True)
            pop.prop(
                app_data, "speed", label="Speed",
                widget="slider", min_val=0.0, max_val=10.0,
            )
            pop.prop(app_data, "enabled", label="Enabled", widget="checkbox")
            pop.prop(
                app_data, "mode", label="Mode", widget="enum",
                items=["LINEAR", "BEZIER", "STEP"], expand=True,
            )
            if pop.button("Close Popup"):
                layout.close_popup()

    app = pyggy.App(
        draw_ui,
        title="pyggy - Overlays & Scroll Demo",
        width=860,
        height=600,
        theme=theme,
    )
    app_ref["app"] = app
    app.run()


if __name__ == "__main__":
    main()
