"""Dialog layout demo showcasing layout.stretch(), weights, and enabled."""

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402


def main() -> None:
    """Launch a dialog-style window with bottom-right pinned action bar."""
    app_data: dict[str, Any] = {
        "output_path": "/shows/sh010/render/sh010_v001.exr",
        "format": "EXR",
        "fps": 24,
        "quality": 90,
        "use_range": True,
        "frame_start": 1001,
        "frame_end": 1120,
        "overwrite": False,
        "notes": "",
    }
    ui_state: dict[str, Any] = {
        "status": "Resize window or fold panels: footer stays pinned!",
    }
    app_ref: dict[str, pyggy.App | None] = {"app": None}

    def draw_ui(layout: pyggy.Layout) -> None:
        p = layout.panel("Export Settings")
        path_row = p.row(weights=[4, 1], align=True)
        path_row.prop(
            app_data,
            "output_path",
            label="",
            placeholder="Output file path...",
        )
        if path_row.button("Reset"):
            app_data["output_path"] = "/shows/sh010/render/sh010_v001.exr"
            ui_state["status"] = "Reset output path."

        p.prop(
            app_data,
            "format",
            label="Format",
            widget="enum",
            items=["EXR", "PNG", "MP4"],
            expand=True,
        )
        p.prop(
            app_data,
            "quality",
            label="Quality",
            widget="slider",
            min_val=10,
            max_val=100,
            step=1,
            enabled=app_data["format"] != "EXR",
        )
        if app_data["format"] == "EXR":
            p.tooltip(
                "EXR is lossless; quality only applies to PNG/MP4",
            )

        p2 = layout.panel("Frame Range")
        p2.prop(
            app_data, "use_range", label="Custom Frame Range",
            widget="checkbox",
        )
        rng = p2.row(align=True, enabled=bool(app_data["use_range"]))
        rng.prop(app_data, "frame_start", label="Start", step=1)
        rng.prop(app_data, "frame_end", label="End", step=1)
        p2.prop(app_data, "fps", label="FPS", min_val=1, max_val=120, step=1)

        p3 = layout.panel("Options", default_open=False)
        p3.prop(
            app_data, "overwrite", label="Overwrite Existing",
            widget="checkbox",
        )
        p3.prop(
            app_data,
            "notes",
            label="Notes",
            widget="text_area",
            height=64,
            placeholder="Optional render notes...",
        )

        # Push footer cleanly to the bottom of the window
        layout.stretch()
        layout.separator()

        bar = layout.row(align=True)
        bar.label(str(ui_state["status"]), muted=True)
        bar.stretch()
        if bar.button("Cancel") and app_ref["app"] is not None:
            app_ref["app"].close()
        can_export = bool(str(app_data["output_path"]).strip())
        if (
            bar.button("Export", enabled=can_export)
            or layout.shortcut("ctrl+s", enabled=can_export)
        ):
            ui_state["status"] = (
                f"Exported {app_data['format']} "
                f"({app_data['frame_start']}-{app_data['frame_end']})"
            )
            print("Export:", app_data)
        if not can_export:
            bar.tooltip("Enter an output path first")
        else:
            bar.tooltip("Export (Ctrl+S) — press Tab to move between fields")

    app = pyggy.App(
        draw_ui,
        title="pyggy - Export Dialog Demo",
        width=520,
        height=400,
    )
    app_ref["app"] = app
    app.run()


if __name__ == "__main__":
    main()
