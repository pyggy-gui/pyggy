"""Multi-view demo: one single app_data dict rendered as many widget types.

Zero signals, zero controllers, zero manual widget-to-widget sync:
- ``interpolation``: dropdown (View 1) + expanded radio (View 4) + live curve
- ``active_key``:    dropdown (View 1) + list_view (View 3) + canvas dots
- ``kf["enabled"]``: checkbox (View 1) + toggle button (View 3) + curve skip
- ``kf["value"]``:   slider (Views 1/3) + progress_bar & drag num (View 4) + Y
- ``kf["time"]``:    slider (View 1) + X position on Curve Canvas (View 2)
"""

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / "pyggy_multiview_clip.json"
INTERP_MODES = ["SMOOTH", "LINEAR", "STEP"]


def make_default_data() -> dict[str, Any]:
    """Return a single 100% JSON-serializable animation clip dataset."""
    return {
        "clip_name": "Camera Bounce",
        "interpolation": "SMOOTH",
        "playhead": 35.0,
        "duration": 100.0,
        "active_key": 1,
        "right_tab": "Bars",
        "keys": [
            {
                "label": "Start",
                "time": 0.0,
                "value": 0.12,
                "color": [0.45, 0.72, 0.88],
                "enabled": True,
            },
            {
                "label": "Peak",
                "time": 35.0,
                "value": 0.90,
                "color": [0.92, 0.72, 0.35],
                "enabled": True,
            },
            {
                "label": "Dip",
                "time": 68.0,
                "value": 0.32,
                "color": [0.80, 0.46, 0.58],
                "enabled": True,
            },
            {
                "label": "Settle",
                "time": 100.0,
                "value": 0.65,
                "color": [0.52, 0.80, 0.56],
                "enabled": True,
            },
        ],
    }


def _sorted_enabled_keys(data: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(
        (k for k in data["keys"] if k["enabled"]),
        key=lambda k: float(k["time"]),
    )


def evaluate_curve(data: dict[str, Any], t: float) -> float:
    """Evaluate curve value in [0.0, 1.0] using the active interpolation."""
    active = _sorted_enabled_keys(data)
    if not active:
        return 0.0
    if t <= float(active[0]["time"]):
        return float(active[0]["value"])
    if t >= float(active[-1]["time"]):
        return float(active[-1]["value"])
    mode = str(data.get("interpolation", "SMOOTH"))
    for idx in range(len(active) - 1):
        k0, k1 = active[idx], active[idx + 1]
        t0, t1 = float(k0["time"]), float(k1["time"])
        if t0 <= t <= t1:
            if mode == "STEP":
                return float(k0["value"])
            span = max(1e-6, t1 - t0)
            u = (t - t0) / span
            if mode == "SMOOTH":
                u = u * u * (3.0 - 2.0 * u)
            return float(k0["value"]) * (1.0 - u) + float(k1["value"]) * u
    return float(active[-1]["value"])


def _rgb255(
    color: list[float], alpha: int = 255,
) -> tuple[int, int, int, int]:
    return (
        int(round(max(0.0, min(1.0, float(color[0]))) * 255)),
        int(round(max(0.0, min(1.0, float(color[1]))) * 255)),
        int(round(max(0.0, min(1.0, float(color[2]))) * 255)),
        alpha,
    )


def main() -> None:
    """Launch the synchronized 4-view single-data demo."""
    app_data = make_default_data()
    theme = pyggy.make_theme()
    ui_state: dict[str, Any] = {
        "drag_key": None,
        "scrub_playhead": False,
        "status": "Edit in ANY view — dropdown, radio, sliders & canvas sync.",
    }
    app_ref: dict[str, pyggy.App | None] = {"app": None}

    def draw_curve_canvas(canvas: pyggy.Canvas) -> None:
        pad_l, pad_r, pad_t, pad_b = 34.0, 22.0, 28.0, 28.0
        plot_w = max(40.0, canvas.width - pad_l - pad_r)
        plot_h = max(40.0, canvas.height - pad_t - pad_b)
        dur = max(1.0, float(app_data["duration"]))

        def tv_to_local(t: float, v: float) -> tuple[float, float]:
            lx = pad_l + (t / dur) * plot_w
            ly = pad_t + (1.0 - v) * plot_h
            return (lx, ly)

        def local_to_tv(lx: float, ly: float) -> tuple[float, float]:
            t = max(0.0, min(dur, ((lx - pad_l) / plot_w) * dur))
            v = max(0.0, min(1.0, 1.0 - (ly - pad_t) / plot_h))
            return (round(t, 1), round(v, 3))

        keys: list[dict[str, Any]] = app_data["keys"]

        if canvas.left_pressed:
            mx, my = canvas.mouse_local
            hit_idx = None
            for idx, kf in enumerate(keys):
                kx, ky = tv_to_local(float(kf["time"]), float(kf["value"]))
                if (mx - kx) ** 2 + (my - ky) ** 2 <= 12.0 ** 2:
                    hit_idx = idx
                    break
            if hit_idx is not None:
                app_data["active_key"] = hit_idx
                ui_state["drag_key"] = hit_idx
                ui_state["scrub_playhead"] = False
            elif my <= pad_t + 14.0 or pad_l <= mx <= pad_l + plot_w:
                ui_state["scrub_playhead"] = True
                ui_state["drag_key"] = None
                t_val, _ = local_to_tv(mx, my)
                app_data["playhead"] = t_val

        if canvas.left_dragging:
            mx, my = canvas.mouse_local
            t_val, v_val = local_to_tv(mx, my)
            if ui_state["drag_key"] is not None:
                idx = int(ui_state["drag_key"])
                if 0 <= idx < len(keys):
                    keys[idx]["time"] = t_val
                    keys[idx]["value"] = v_val
            elif ui_state["scrub_playhead"]:
                app_data["playhead"] = t_val

        if canvas.left_released:
            ui_state["drag_key"] = None
            ui_state["scrub_playhead"] = False

        for i in range(5):
            frac = i / 4.0
            gx, gy = tv_to_local(frac * dur, frac)
            canvas.draw_line(
                ("gh", i), pad_l, gy, pad_l + plot_w, gy,
                color=theme["canvas_grid_major"], thickness=1.0,
                order=5, space="local",
            )
            canvas.draw_line(
                ("gv", i), gx, pad_t, gx, pad_t + plot_h,
                color=theme["canvas_grid_major"], thickness=1.0,
                order=5, space="local",
            )
            canvas.draw_text(
                ("yl", i), f"{frac:.2f}", pad_l - 6.0, gy,
                color=theme["text_muted"], align="right", size=8.0,
                order=10, space="local",
            )
            canvas.draw_text(
                ("xl", i), f"{int(frac * dur)}f", gx, pad_t + plot_h + 13.0,
                color=theme["text_muted"], align="center", size=8.0,
                order=10, space="local",
            )

        # Curve rendered according to app_data["interpolation"]
        active = _sorted_enabled_keys(app_data)
        mode = str(app_data.get("interpolation", "SMOOTH"))
        curve_col = (212, 212, 212, 235)
        for idx in range(len(active) - 1):
            k0, k1 = active[idx], active[idx + 1]
            x0, y0 = tv_to_local(float(k0["time"]), float(k0["value"]))
            x1, y1 = tv_to_local(float(k1["time"]), float(k1["value"]))
            if mode == "SMOOTH":
                canvas.draw_bezier(
                    ("seg", idx), x0, y0, x1, y1,
                    color=curve_col, thickness=2.2, order=15, space="local",
                )
            elif mode == "LINEAR":
                canvas.draw_line(
                    ("lin", idx), x0, y0, x1, y1,
                    color=curve_col, thickness=2.2, order=15, space="local",
                )
            else:
                canvas.draw_line(
                    ("sth", idx), x0, y0, x1, y0,
                    color=curve_col, thickness=2.2, order=15, space="local",
                )
                canvas.draw_line(
                    ("stv", idx), x1, y0, x1, y1,
                    color=curve_col, thickness=2.2, order=15, space="local",
                )

        pt = float(app_data["playhead"])
        pv = evaluate_curve(app_data, pt)
        px, py = tv_to_local(pt, pv)
        canvas.draw_line(
            "ph_line", px, pad_t - 6.0, px, pad_t + plot_h,
            color=(235, 235, 235, 190), thickness=1.5, order=18, space="local",
        )
        canvas.draw_circle(
            "ph_dot", px, py, 4.5, color=(250, 250, 250, 255),
            border_color=(24, 24, 24, 255), border=1.0,
            order=26, space="local",
        )
        hdr = f"{app_data['clip_name']}  [{mode}]  t={pt:.1f}  val={pv:.2f}"
        canvas.draw_text(
            "ph_hdr", hdr, pad_l, 13.0, color=theme["text"], size=9.5,
            order=30, space="local",
        )

        sel_idx = int(app_data["active_key"])
        for idx, kf in enumerate(keys):
            kx, ky = tv_to_local(float(kf["time"]), float(kf["value"]))
            is_sel = idx == sel_idx
            alpha = 255 if kf["enabled"] else 85
            col = _rgb255(kf["color"], alpha=alpha)
            bcol = (255, 255, 255, 255) if is_sel else (22, 22, 22, 255)
            canvas.draw_circle(
                ("kf", idx), kx, ky, 7.5 if is_sel else 6.0,
                color=col, border_color=bcol,
                border=2.0 if is_sel else 1.2,
                order=28 if is_sel else 24, space="local",
            )
            canvas.draw_text(
                ("kfl", idx), str(kf["label"]), kx, ky - 14.0,
                color=theme["text_active"] if is_sel else theme["text_muted"],
                align="center", size=8.5, order=30, space="local",
            )

    def draw_ui(layout: pyggy.Layout) -> None:
        left = layout.frame(
            x=12, y=12, width=370, height=None, scrollable=True, border=True,
        )

        bar = left.row(align=True)
        if bar.button("Save JSON"):
            SAVE_PATH.write_text(
                json.dumps(app_data, indent=2) + "\n", encoding="utf-8",
            )
            ui_state["status"] = f"Saved single app_data -> {SAVE_PATH.name}"
        if bar.button("Load JSON") and SAVE_PATH.exists():
            app_data.clear()
            app_data.update(json.loads(SAVE_PATH.read_text(encoding="utf-8")))
            if app_ref["app"] is not None:
                app_ref["app"].invalidate()
            ui_state["status"] = f"Loaded {SAVE_PATH.name} + invalidate()."
        if bar.button("Reset"):
            app_data.clear()
            app_data.update(make_default_data())
            if app_ref["app"] is not None:
                app_ref["app"].invalidate()
            ui_state["status"] = "Reset clip to defaults."

        keys = app_data["keys"]
        idx = max(0, min(int(app_data["active_key"]), len(keys) - 1))
        app_data["active_key"] = idx
        kf = keys[idx]
        key_choices = [
            (i, f"{i + 1}. {k['label']}") for i, k in enumerate(keys)
        ]

        # --- View 1: Inspector (dropdowns, sliders, checkbox, color) ---
        if p := left.panel("View 1: Inspector (Dropdowns & Sliders)"):
            p.prop(app_data, "clip_name", label="Clip")
            p.prop(
                app_data, "interpolation", label="Curve Mode",
                widget="enum", items=INTERP_MODES,
            )
            col = p.column(align=True)
            col.prop(
                app_data, "playhead", label="Playhead",
                widget="slider", min_val=0.0, max_val=app_data["duration"],
                precision=1,
            )
            cur_val = evaluate_curve(app_data, float(app_data["playhead"]))
            col.progress_bar(cur_val, text=f"Output  {cur_val:.2f}")

            p.separator()
            p.prop(
                app_data, "active_key", label="Active Key",
                widget="enum", items=key_choices,
            )
            p.prop(kf, "label", label="Key Label")
            kcol = p.column(align=True)
            kcol.prop(
                kf, "time", label="Time", widget="slider",
                min_val=0.0, max_val=app_data["duration"], precision=1,
            )
            kcol.prop(
                kf, "value", label="Value", widget="slider",
                min_val=0.0, max_val=1.0, precision=2,
            )
            p.prop(kf, "color", label="Dot Color", widget="color")
            p.prop(kf, "enabled", label="Enabled", widget="checkbox")

        # --- View 3: All Keys (list_view + toggles + sliders) ---
        if p := left.panel("View 3: List & Toggles (Same Data)"):
            p.list_view(
                keys, app_data, "active_key", height=106,
                label_fn=lambda k: (
                    f"{k['label']}  (t={k['time']:.1f}, v={k['value']:.2f})"
                    + ("" if k["enabled"] else " [off]")
                ),
            )
            p.separator()
            for item in keys:
                row = p.split(factor=0.28, align=True)
                row.prop(item, "enabled", label=str(item["label"]))
                row.prop(
                    item, "value", label="", widget="slider",
                    min_val=0.0, max_val=1.0, precision=2,
                )

        left.box().label(ui_state["status"], muted=True)

        # --- View 2 (Top-Right): Interactive Curve Canvas ---
        cv = layout.canvas(
            x=394, y=12, width=None, height=290, pan_zoom=False,
        )
        draw_curve_canvas(cv)

        # --- View 4 (Bottom-Right): Radio Enum + Draggable Numbers + Bars ---
        bot = layout.frame(
            x=394, y=314, width=None, height=None,
            scrollable=True, border=True,
        )
        tab = bot.tabs(
            app_data, "right_tab", ["Bars", "Raw JSON"],
        )
        if tab == "Bars":
            # Same "interpolation" key as View 1 dropdown, shown as radio!
            bot.prop(
                app_data, "interpolation", label="Curve Mode",
                widget="enum", items=INTERP_MODES, expand=True,
            )
            # Same "active_key" as View 1 dropdown & View 3 list, as radio!
            bot.prop(
                app_data, "active_key", label="Select Key",
                widget="enum",
                items=[(i, str(k["label"])) for i, k in enumerate(keys)],
                expand=True,
            )
            bot.separator()
            # Same kf["value"] shown as draggable number + progress bar!
            for item in keys:
                row = bot.split(factor=0.34, align=True)
                row.prop(
                    item, "value", label=str(item["label"]),
                    min_val=0.0, max_val=1.0, step=0.01, precision=2,
                )
                val = float(item["value"]) if item["enabled"] else 0.0
                row.progress_bar(
                    val, text=f"{val:.2f}" if item["enabled"] else "disabled",
                )
        else:
            bot.label(
                "100% pure JSON (zero UI state or Pyglet objects):",
                muted=True,
            )
            for line in json.dumps(app_data, indent=2).splitlines():
                bot.label(line, height=16.0)

    app = pyggy.App(
        draw_ui,
        title="pyggy - Multi-View Single Data Demo",
        width=940,
        height=630,
        theme=theme,
    )
    app_ref["app"] = app
    app.run()


if __name__ == "__main__":
    main()
