"""Custom Canvas demo: node graph and 2D stage lighting studio in tabs"""

import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

SAVE_PATH = Path(tempfile.gettempdir()) / 'pyggy_canvas_graph.json'

NODE_W = 180.0
NODE_H = 102.0
HEADER_H = 24.0
SOCKET_R = 6.0


def make_default_graph() -> dict[str, Any]:
    """Return a 100% JSON-serializable node graph dataset."""
    return {
        'selected': 'n3',
        'next_id': 5,
        'nodes': [
            {
                'id': 'n1',
                'kind': 'value',
                'title': 'value a',
                'pos': [40.0, 70.0],
                'value': 2.5,
                'op': 'add',
                'color': [0.32, 0.44, 0.54],
            },
            {
                'id': 'n2',
                'kind': 'value',
                'title': 'value b',
                'pos': [40.0, 210.0],
                'value': 4.0,
                'op': 'add',
                'color': [0.32, 0.44, 0.54],
            },
            {
                'id': 'n3',
                'kind': 'math',
                'title': 'math',
                'pos': [250.0, 140.0],
                'value': 0.0,
                'op': 'mul',
                'color': [0.46, 0.38, 0.30],
            },
            {
                'id': 'n4',
                'kind': 'output',
                'title': 'output',
                'pos': [460.0, 140.0],
                'value': 0.0,
                'op': 'add',
                'color': [0.36, 0.46, 0.36],
            },
        ],
        'links': [
            {'from_node': 'n1', 'to_node': 'n3', 'to_slot': 0},
            {'from_node': 'n2', 'to_node': 'n3', 'to_slot': 1},
            {'from_node': 'n3', 'to_node': 'n4', 'to_slot': 0},
        ],
    }


def _node_by_id(data: dict[str, Any], nid: str) -> dict[str, Any] | None:
    for node in data['nodes']:
        if node['id'] == nid:
            return node
    return None


def _input_count(node: dict[str, Any]) -> int:
    if node['kind'] == 'math':
        return 2
    if node['kind'] == 'output':
        return 1
    return 0


def _has_output(node: dict[str, Any]) -> bool:
    return node['kind'] != 'output'


def _in_socket_pos(node: dict[str, Any], slot: int) -> tuple[float, float]:
    nx, ny = float(node['pos'][0]), float(node['pos'][1])
    return (nx, ny + HEADER_H + 22.0 + slot * 28.0)


def _out_socket_pos(node: dict[str, Any]) -> tuple[float, float]:
    nx, ny = float(node['pos'][0]), float(node['pos'][1])
    return (nx + NODE_W, ny + HEADER_H + 36.0)


def evaluate_graph(data: dict[str, Any]) -> dict[str, float]:
    """Compute scalar output for each node with cycle protection."""
    nodes = {n['id']: n for n in data['nodes']}
    incoming: dict[tuple[str, int], str] = {}
    for link in data['links']:
        incoming[(link['to_node'], int(link['to_slot']))] = link['from_node']

    cache: dict[str, float] = {}
    visiting: set[str] = set()

    def eval_node(nid: str) -> float:
        if nid in cache:
            return cache[nid]
        if nid in visiting or nid not in nodes:
            return 0.0
        visiting.add(nid)
        node = nodes[nid]
        kind = node['kind']
        if kind == 'value':
            val = float(node['value'])
        elif kind == 'output':
            src = incoming.get((nid, 0))
            val = eval_node(src) if src else 0.0
        else:
            src_a = incoming.get((nid, 0))
            src_b = incoming.get((nid, 1))
            a = eval_node(src_a) if src_a else 0.0
            b = eval_node(src_b) if src_b else 0.0
            op = node['op']
            if op == 'add':
                val = a + b
            elif op == 'sub':
                val = a - b
            elif op == 'mul':
                val = a * b
            else:
                val = a / b if abs(b) > 1e-6 else 0.0
        visiting.remove(nid)
        cache[nid] = val
        return val

    for nid in nodes:
        eval_node(nid)
    return cache


HERO_R = 44.0


def make_default_stage() -> dict[str, Any]:
    """Return a JSON-serializable 2D studio lighting rig dataset"""
    return {
        'selected_light': 0,
        'next_light': 4,
        'lights': [
            {
                'id': 'l1',
                'on': True,
                'name': 'key',
                'kind': 'spot',
                'pos': [-185.0, -55.0],
                'target': [0.0, 0.0],
                'color': [1.0, 0.72, 0.36],
                'intensity': 1.25,
                'spread': 28.0,
                'range': 270.0,
            },
            {
                'id': 'l2',
                'on': True,
                'name': 'fill',
                'kind': 'spot',
                'pos': [190.0, -55.0],
                'target': [0.0, 0.0],
                'color': [0.34, 0.76, 1.0],
                'intensity': 0.85,
                'spread': 38.0,
                'range': 260.0,
            },
            {
                'id': 'l3',
                'on': True,
                'name': 'rim',
                'kind': 'point',
                'pos': [0.0, -138.0],
                'target': [0.0, 0.0],
                'color': [0.95, 0.32, 0.78],
                'intensity': 1.05,
                'spread': 32.0,
                'range': 220.0,
            },
        ],
    }


def _light_hit_factor(light: dict[str, Any]) -> tuple[float, float, float]:
    """Return (strength, ux, uy) from hero sphere toward light"""
    if not light['on'] or float(light['intensity']) <= 0.01:
        return (0.0, 0.0, -1.0)
    lx, ly = float(light['pos'][0]), float(light['pos'][1])
    dist = math.hypot(lx, ly)
    if dist < 1e-3:
        return (0.0, 0.0, -1.0)
    ux, uy = lx / dist, ly / dist
    rng = max(40.0, float(light['range']))
    atten = max(0.0, 1.0 - max(0.0, dist - HERO_R) / (rng * 1.45))
    if light['kind'] == 'spot':
        tx, ty = float(light['target'][0]), float(light['target'][1])
        ax, ay = tx - lx, ty - ly
        alen = math.hypot(ax, ay)
        if alen > 1e-3:
            # Angle between spotlight axis and direction to hero (0, 0)
            dot = (ax * (-lx) + ay * (-ly)) / (alen * dist)
            dot = max(-1.0, min(1.0, dot))
            ang = math.degrees(math.acos(dot))
            half_cone = max(6.0, float(light['spread']))
            if ang > half_cone + 12.0:
                return (0.0, ux, uy)
            if ang > half_cone:
                atten *= 1.0 - (ang - half_cone) / 12.0
    strength = min(1.8, float(light['intensity']) * atten)
    return (strength, ux, uy)


def main() -> None:
    """Launch the tabbed canvas demo (node graph + 2D stage lighting)"""
    app_data = make_default_graph()
    stage_data = make_default_stage()
    theme = pyggy.make_theme()
    # Transient UI interaction state stays strictly outside app_data
    ui_state: dict[str, Any] = {
        'tab': 'graph',
        'drag_node': None,
        'wire_from': None,
        'spawn_pos': (180.0, 120.0),
        'status': 'ready. right-click canvas to add.',
        'reset_pending': False,
        'stage_init': False,
        'stage_drag': None,
        'stage_reset_pending': False,
    }

    def add_node(kind: str, wx: float, wy: float) -> None:
        nid = f"n{app_data['next_id']}"
        app_data['next_id'] += 1
        is_val = kind == 'value'
        app_data['nodes'].append({
            'id': nid,
            'kind': kind,
            'title': f'value {nid}' if is_val else f'math {nid}',
            'pos': [round(wx, 1), round(wy, 1)],
            'value': 1.0,
            'op': 'add',
            'color': [0.32, 0.44, 0.54] if is_val else [0.46, 0.38, 0.30],
        })
        app_data['selected'] = nid
        ui_state['status'] = f'added {kind} node ({nid}).'

    def delete_node(nid: str) -> None:
        app_data['nodes'] = [n for n in app_data['nodes'] if n['id'] != nid]
        app_data['links'] = [
            lk for lk in app_data['links']
            if lk['from_node'] != nid and lk['to_node'] != nid
        ]
        if app_data['selected'] == nid:
            app_data['selected'] = (
                app_data['nodes'][0]['id'] if app_data['nodes'] else ''
            )
        ui_state['status'] = f'deleted node {nid}.'

    def draw_node_canvas(canvas: pyggy.Canvas) -> None:
        if ui_state['reset_pending']:
            canvas.reset_view(pan_x=0.0, pan_y=0.0, zoom=1.0)
            ui_state['reset_pending'] = False

        values = evaluate_graph(app_data)
        nodes: list[dict[str, Any]] = app_data['nodes']
        links: list[dict[str, Any]] = app_data['links']

        # Record world coordinates on right-click for spawning new nodes
        if canvas.right_pressed:
            ui_state['spawn_pos'] = canvas.mouse_world

        # Handle pointer interactions (output wire start, or node drag)
        if canvas.left_pressed:
            hit_socket = False
            for node in reversed(nodes):
                if _has_output(node):
                    sx, sy = _out_socket_pos(node)
                    if canvas.hit_world_circle(sx, sy, SOCKET_R + 5.0):
                        ui_state['wire_from'] = node['id']
                        ui_state['drag_node'] = None
                        hit_socket = True
                        break
            if not hit_socket:
                hit_node = None
                for node in reversed(nodes):
                    nx, ny = float(node['pos'][0]), float(node['pos'][1])
                    if canvas.hit_world_rect(nx, ny, NODE_W, NODE_H):
                        hit_node = node['id']
                        break
                ui_state['drag_node'] = hit_node
                if hit_node is not None:
                    app_data['selected'] = hit_node

        if canvas.left_dragging and ui_state['drag_node'] is not None:
            node = _node_by_id(app_data, ui_state['drag_node'])
            if node is not None:
                dx, dy = canvas.delta_world
                node['pos'] = [
                    round(float(node['pos'][0]) + dx, 1),
                    round(float(node['pos'][1]) + dy, 1),
                ]

        if canvas.left_released:
            if ui_state['wire_from'] is not None:
                src_id = ui_state['wire_from']
                for node in reversed(nodes):
                    if node['id'] == src_id:
                        continue
                    for slot in range(_input_count(node)):
                        ix, iy = _in_socket_pos(node, slot)
                        if canvas.hit_world_circle(ix, iy, SOCKET_R + 7.0):
                            links[:] = [
                                lk for lk in links
                                if not (
                                    lk['to_node'] == node['id']
                                    and int(lk['to_slot']) == slot
                                )
                            ]
                            links.append({
                                'from_node': src_id,
                                'to_node': node['id'],
                                'to_slot': slot,
                            })
                            ui_state['status'] = (
                                f"connected {src_id} -> {node['id']}[{slot}]."
                            )
                            break
            ui_state['drag_node'] = None
            ui_state['wire_from'] = None

        # Draw infinite pan/zoom background grid
        canvas.draw_grid(step=32.0, major_every=4)

        # Draw existing Bezier links
        for idx, lk in enumerate(links):
            src = _node_by_id(app_data, lk['from_node'])
            dst = _node_by_id(app_data, lk['to_node'])
            if src is None or dst is None:
                continue
            x1, y1 = _out_socket_pos(src)
            x2, y2 = _in_socket_pos(dst, int(lk['to_slot']))
            canvas.draw_bezier(
                ('lk', idx), x1, y1, x2, y2,
                color=(0.74, 0.74, 0.74, 0.9), thickness=2.0, order=14,
            )

        # Draw live wire preview while dragging from an output socket
        if ui_state['wire_from'] is not None:
            src = _node_by_id(app_data, ui_state['wire_from'])
            if src is not None:
                x1, y1 = _out_socket_pos(src)
                mx, my = canvas.mouse_world
                canvas.draw_bezier(
                    'wire_preview', x1, y1, mx, my,
                    color=(0.92, 0.92, 0.92, 1.0), thickness=2.0, order=28,
                )

        # Draw nodes and sockets
        for idx, node in enumerate(nodes):
            nid = node['id']
            nx, ny = float(node['pos'][0]), float(node['pos'][1])
            selected = nid == app_data['selected']
            base_ord = 20 + (8 if selected else 0)
            border_col = (
                theme['focus_border'] if selected else theme['border']
            )

            # Node body & colored header
            canvas.draw_rect(
                (nid, 'body'), nx, ny, NODE_W, NODE_H,
                color=theme['panel_bg'],
                border_color=border_col,
                border=1.5 if selected else 1.0,
                radius=5.0,
                order=base_ord,
            )
            canvas.draw_rect(
                (nid, 'hdr'), nx + 1.0, ny + 1.0, NODE_W - 2.0, HEADER_H,
                color=node['color'],
                radius=(4.0, 4.0, 0.0, 0.0),
                order=base_ord + 1,
            )
            canvas.draw_text(
                (nid, 'title'), node['title'],
                nx + 10.0, ny + HEADER_H * 0.5 + 1.0,
                color=(0.96, 0.96, 0.96, 1.0), order=base_ord + 3,
            )

            # Embedded live widgets inside each node (like Blender Node Editor)
            val = values.get(nid, 0.0)
            with canvas.layout(
                nid,
                nx + 10.0,
                ny + HEADER_H + 10.0,
                NODE_W - 20.0,
                order=base_ord + 4,
            ) as nl:
                if node['kind'] == 'value':
                    nl.prop(
                        node, 'value', label='val', widget='slider',
                        min_val=-10.0, max_val=10.0, step=0.1,
                    )
                    nl.prop(node, 'color', label='hdr', widget='color')
                elif node['kind'] == 'math':
                    nl.prop(
                        node, 'op', label='op', widget='enum',
                        items=['add', 'sub', 'mul', 'div'],
                    )
                    nl.label(f'= {val:.2f}', align='center', muted=True)
                else:
                    nl.label(f'Result: {val:.2f}', align='center')
                    nl.progress_bar(max(0.0, min(1.0, val / 20.0)))

            if not nl:
                detail = (
                    f"{node['op']} = {val:.2f}"
                    if node['kind'] == 'math'
                    else f'{val:.2f}'
                )
                canvas.draw_text(
                    (nid, 'val'), detail,
                    nx + NODE_W * 0.5, ny + HEADER_H + 38.0,
                    color=theme['text'], align='center', order=base_ord + 3,
                )

            # Input sockets
            for slot in range(_input_count(node)):
                sx, sy = _in_socket_pos(node, slot)
                hot = canvas.hit_world_circle(sx, sy, SOCKET_R + 5.0)
                col = (0.9, 0.9, 0.9, 1.0) if hot else (0.59, 0.59, 0.59, 1.0)
                canvas.draw_circle(
                    (nid, 'in', slot), sx, sy, SOCKET_R,
                    color=col,
                    border_color=(0.094, 0.094, 0.094, 1.0),
                    border=1.2,
                    order=base_ord + 4,
                )

            # Output socket
            if _has_output(node):
                sx, sy = _out_socket_pos(node)
                hot = canvas.hit_world_circle(sx, sy, SOCKET_R + 5.0)
                col = (0.94, 0.94, 0.94, 1.0) if hot else (
                    0.78, 0.78, 0.78, 1.0,
                )
                canvas.draw_circle(
                    (nid, 'out'), sx, sy, SOCKET_R,
                    color=col,
                    border_color=(0.094, 0.094, 0.094, 1.0),
                    border=1.2,
                    order=base_ord + 4,
                )

        # Local-space HUD badge (always pinned at bottom-right of canvas)
        hud_w, hud_h = 220.0, 24.0
        hx = canvas.width - hud_w - 10.0
        hy = canvas.height - hud_h - 10.0
        canvas.draw_rect(
            'hud_bg', hx, hy, hud_w, hud_h,
            color=(0.11, 0.11, 0.11, 0.84), border_color=theme['border'],
            border=1.0, radius=4.0, order=45, space='local',
        )
        hud_txt = (
            f'zoom: {int(round(canvas.zoom * 100))}%  |  '
            f'pan: {int(canvas.pan_x)}, {int(canvas.pan_y)}'
        )
        canvas.draw_text(
            'hud_txt', hud_txt,
            hx + hud_w * 0.5, hy + hud_h * 0.5,
            color=theme['text_muted'], align='center',
            size=9.0, order=46, space='local',
        )

    def _add_stage_light(kind: str) -> None:
        num = int(stage_data['next_light'])
        stage_data['next_light'] = num + 1
        ang = (num * 1.15) % (2.0 * math.pi)
        px = round(math.cos(ang) * 180.0, 1)
        py = round(math.sin(ang) * 120.0 - 40.0, 1)
        palette = [
            [0.40, 0.92, 0.58],
            [1.0, 0.45, 0.35],
            [0.55, 0.58, 1.0],
            [1.0, 0.88, 0.35],
        ]
        stage_data['lights'].append({
            'id': f'l{num}',
            'on': True,
            'name': f'{kind} {num}',
            'kind': kind,
            'pos': [px, py],
            'target': [0.0, 0.0],
            'color': list(palette[num % len(palette)]),
            'intensity': 1.0,
            'spread': 30.0,
            'range': 240.0,
        })
        stage_data['selected_light'] = len(stage_data['lights']) - 1

    def _delete_stage_light(row: dict[str, Any]) -> None:
        lights = stage_data['lights']
        if row in lights:
            lights.remove(row)
        sel = stage_data['selected_light']
        if not lights:
            stage_data['selected_light'] = None
        elif not isinstance(sel, int) or sel >= len(lights):
            stage_data['selected_light'] = len(lights) - 1

    def draw_stage_canvas(canvas: pyggy.Canvas) -> None:
        if not ui_state['stage_init'] or ui_state['stage_reset_pending']:
            canvas.reset_view(
                round(canvas.width * 0.5),
                round(canvas.height * 0.40),
                1.0,
            )
            ui_state['stage_init'] = True
            ui_state['stage_reset_pending'] = False

        lights = stage_data['lights']
        sel_idx = stage_data.get('selected_light')
        if isinstance(sel_idx, int) and not (0 <= sel_idx < len(lights)):
            sel_idx = None
            stage_data['selected_light'] = None

        # Direct manipulation: drag light fixtures or spotlight aim targets
        if canvas.left_pressed:
            hit = None
            for idx in range(len(lights) - 1, -1, -1):
                lt = lights[idx]
                lx, ly = float(lt['pos'][0]), float(lt['pos'][1])
                if canvas.hit_world_circle(lx, ly, 16.0):
                    hit = ('pos', idx)
                    break
                if lt['kind'] == 'spot':
                    tx, ty = float(lt['target'][0]), float(lt['target'][1])
                    if canvas.hit_world_circle(tx, ty, 12.0):
                        hit = ('target', idx)
                        break
            if hit is not None:
                ui_state['stage_drag'] = hit
                stage_data['selected_light'] = hit[1]
                sel_idx = hit[1]
            else:
                stage_data['selected_light'] = None
                sel_idx = None

        drag = ui_state['stage_drag']
        if canvas.left_dragging and drag is not None:
            mode, idx = drag
            if 0 <= idx < len(lights):
                dx, dy = canvas.delta_world
                pt = lights[idx][mode]
                pt[0] = round(float(pt[0]) + dx, 1)
                pt[1] = round(float(pt[1]) + dy, 1)

        if canvas.left_released or not canvas.left_down:
            ui_state['stage_drag'] = None

        # 1. Studio floor grid, range rings, crosshairs, and cyclorama arc
        canvas.draw_grid(step=45.0, major_every=4, order=2)
        for ring_i, rad in enumerate((95.0, 180.0, 265.0)):
            canvas.draw_circle(
                ('ring', ring_i), 0.0, 0.0, rad,
                color=(0.0, 0.0, 0.0, 0.0),
                border_color=(0.30, 0.34, 0.40, 0.34),
                border=1.0,
                order=3,
            )
            canvas.draw_text(
                ('ring_lbl', ring_i), f'{ring_i + 1}m',
                rad + 6.0, -4.0,
                color=(0.45, 0.49, 0.56, 0.65),
                size=8.5, order=4,
            )
        cyc_steps = 24
        for ci in range(cyc_steps):
            a0 = math.radians(-155.0 + ci * (130.0 / cyc_steps))
            a1 = math.radians(-155.0 + (ci + 1) * (130.0 / cyc_steps))
            canvas.draw_line(
                ('cyc_wall', ci),
                math.cos(a0) * 290.0, math.sin(a0) * 192.0,
                math.cos(a1) * 290.0, math.sin(a1) * 192.0,
                thickness=2.5, color=(0.42, 0.47, 0.56, 0.55), order=4,
            )
        canvas.draw_text(
            'cyc_lbl', 'cyclorama backdrop',
            0.0, -206.0, color=(0.50, 0.55, 0.63, 0.72),
            align='center', size=9.0, order=4,
        )

        # 2. Volumetric spotlight cones & radial glow halos
        for lt in lights:
            if not lt['on'] or float(lt['intensity']) <= 0.01:
                continue
            lid = lt['id']
            lx, ly = float(lt['pos'][0]), float(lt['pos'][1])
            r, g, b = (
                max(0.0, min(1.0, float(lt['color'][0]))),
                max(0.0, min(1.0, float(lt['color'][1]))),
                max(0.0, min(1.0, float(lt['color'][2]))),
            )
            pwr = min(1.8, float(lt['intensity']))
            rng = max(60.0, float(lt['range']))

            if lt['kind'] == 'spot':
                tx, ty = float(lt['target'][0]), float(lt['target'][1])
                base_ang = math.atan2(ty - ly, tx - lx)
                half = math.radians(max(8.0, float(lt['spread'])))
                rays = 15
                for ri in range(rays):
                    t = (ri / (rays - 1)) * 2.0 - 1.0
                    ang = base_ang + t * half
                    ex = lx + math.cos(ang) * rng
                    ey = ly + math.sin(ang) * rng
                    edge = abs(t) > 0.95
                    alpha = (0.42 if edge else 0.07) * min(1.2, pwr)
                    canvas.draw_line(
                        (lid, 'ray', ri), lx, ly, ex, ey,
                        thickness=1.4 if edge else 4.0,
                        color=(r, g, b, alpha),
                        order=7,
                    )
                for step_i, frac in enumerate((0.28, 0.54, 0.80)):
                    px = lx + math.cos(base_ang) * rng * frac
                    py = ly + math.sin(base_ang) * rng * frac
                    pr = max(14.0, rng * frac * math.sin(half) * 0.95)
                    pa = (0.12 - step_i * 0.03) * min(1.2, pwr)
                    canvas.draw_circle(
                        (lid, 'pool', step_i), px, py, pr,
                        color=(r, g, b, pa),
                        order=6,
                    )
            else:
                for step_i, frac in enumerate((1.0, 0.72, 0.46, 0.24)):
                    pa = (0.04 + step_i * 0.045) * min(1.2, pwr)
                    canvas.draw_circle(
                        (lid, 'glow', step_i), lx, ly, rng * frac * 0.72,
                        color=(r, g, b, pa),
                        order=6,
                    )

        # 3. Dynamic cast shadows behind central hero sphere
        for lt in lights:
            strength, ux, uy = _light_hit_factor(lt)
            if strength <= 0.04:
                continue
            lid = lt['id']
            for sh_i, dist_s in enumerate((26.0, 52.0, 78.0)):
                sx = -ux * dist_s
                sy = -uy * dist_s
                sr = HERO_R * (0.94 - sh_i * 0.14)
                sa = min(0.32, strength * (0.18 - sh_i * 0.045))
                canvas.draw_circle(
                    (lid, 'shad', sh_i), sx, sy, sr,
                    color=(0.02, 0.02, 0.03, sa),
                    order=10,
                )

        # 4. Central hero sphere shaded in real time by all active lights
        amb_r, amb_g, amb_b = 0.14, 0.15, 0.18
        for lt in lights:
            strength, _, _ = _light_hit_factor(lt)
            if strength <= 0.02:
                continue
            amb_r += float(lt['color'][0]) * strength * 0.12
            amb_g += float(lt['color'][1]) * strength * 0.12
            amb_b += float(lt['color'][2]) * strength * 0.12
        canvas.draw_circle(
            'hero_base', 0.0, 0.0, HERO_R,
            color=(
                min(0.65, amb_r),
                min(0.65, amb_g),
                min(0.65, amb_b),
                1.0,
            ),
            border_color=(0.45, 0.48, 0.55, 0.75),
            border=1.5,
            order=14,
        )
        for lt in lights:
            strength, ux, uy = _light_hit_factor(lt)
            if strength <= 0.03:
                continue
            lid = lt['id']
            r, g, b = (
                max(0.0, min(1.0, float(lt['color'][0]))),
                max(0.0, min(1.0, float(lt['color'][1]))),
                max(0.0, min(1.0, float(lt['color'][2]))),
            )
            # Soft diffuse side highlight
            canvas.draw_circle(
                (lid, 'diff'), ux * 11.0, uy * 11.0, HERO_R * 0.64,
                color=(r, g, b, min(0.32, strength * 0.22)),
                order=15,
            )
            # Crisp specular kick toward light direction
            canvas.draw_circle(
                (lid, 'spec'), ux * 20.0, uy * 20.0, HERO_R * 0.20,
                color=(
                    min(1.0, r + 0.35),
                    min(1.0, g + 0.35),
                    min(1.0, b + 0.35),
                    min(0.68, strength * 0.42),
                ),
                order=16,
            )
        canvas.draw_text(
            'hero_lbl', 'subject',
            0.0, HERO_R + 14.0,
            color=theme['text_muted'], align='center', size=9.0, order=17,
        )

        # 5. Draggable light fixture markers & spotlight aim reticles
        for idx, lt in enumerate(lights):
            lid = lt['id']
            lx, ly = float(lt['pos'][0]), float(lt['pos'][1])
            sel = idx == sel_idx
            r, g, b = (
                max(0.0, min(1.0, float(lt['color'][0]))),
                max(0.0, min(1.0, float(lt['color'][1]))),
                max(0.0, min(1.0, float(lt['color'][2]))),
            )
            bulb_col = (r, g, b, 1.0) if lt['on'] else (0.30, 0.30, 0.32, 0.9)
            if lt['kind'] == 'spot':
                tx, ty = float(lt['target'][0]), float(lt['target'][1])
                canvas.draw_line(
                    (lid, 'aim'), lx, ly, tx, ty,
                    thickness=1.0,
                    color=(r, g, b, 0.48 if sel else 0.24),
                    order=20,
                )
                canvas.draw_circle(
                    (lid, 'tgt'), tx, ty, 7.0 if sel else 5.5,
                    color=(0.08, 0.09, 0.11, 0.7),
                    border_color=(r, g, b, 0.95),
                    border=1.5 if sel else 1.0,
                    order=22,
                )
            if sel:
                canvas.draw_circle(
                    (lid, 'sel_ring'), lx, ly, 18.0,
                    color=(0.0, 0.0, 0.0, 0.0),
                    border_color=theme['focus_border'],
                    border=1.8,
                    order=23,
                )
            canvas.draw_circle(
                (lid, 'bulb'), lx, ly, 12.0,
                color=bulb_col,
                border_color=(0.95, 0.95, 0.95, 0.9) if sel else (
                    0.12, 0.12, 0.14, 0.95,
                ),
                border=1.6,
                order=24,
            )
            canvas.draw_text(
                (lid, 'lbl'), lt['name'],
                lx, ly - 22.0,
                color=theme['text'] if sel else theme['text_muted'],
                align='center', size=9.5, order=25,
            )

        # 6. Floating world-space color wheel beside the selected light
        if sel_idx is not None and 0 <= sel_idx < len(lights):
            sel_lt = lights[sel_idx]
            lx, ly = float(sel_lt['pos'][0]), float(sel_lt['pos'][1])
            pop_w = 176.0
            pop_h = 224.0
            on_left = lx < 0.0
            px = (lx - pop_w - 30.0) if on_left else (lx + 30.0)
            py = ly - pop_h * 0.45
            anchor_x = (px + pop_w) if on_left else px
            if canvas.zoom >= 0.45:
                canvas.draw_line(
                    'sel_leader', lx, ly, anchor_x, ly,
                    thickness=1.2, color=theme['focus_border'], order=32,
                )
                canvas.draw_rect(
                    'sel_pop_bg', px - 8.0, py - 8.0,
                    pop_w + 16.0, pop_h + 16.0,
                    color=(0.12, 0.13, 0.15, 0.92),
                    border_color=theme['focus_border'],
                    border=1.2,
                    radius=6.0,
                    order=33,
                )
            with canvas.layout(
                ('light_ctrl', sel_lt['id']),
                px, py, pop_w,
                order=35, min_zoom=0.45,
            ) as nl:
                nl.prop(
                    sel_lt, 'color', label=f"{sel_lt['name']} color",
                    widget='color', expand=True, height=106,
                )
                nl.prop(
                    sel_lt, 'intensity', label='power',
                    widget='slider', min_val=0.0, max_val=2.0, step=0.05,
                )
                if sel_lt['kind'] == 'spot':
                    nl.prop(
                        sel_lt, 'spread', label='cone',
                        widget='slider', min_val=12.0, max_val=70.0, step=1.0,
                    )
                else:
                    nl.prop(
                        sel_lt, 'range', label='range',
                        widget='slider', min_val=100.0, max_val=360.0,
                        step=5.0,
                    )

        # 7. Pinned local-space top-right actions HUD
        top_w = 228.0
        with canvas.layout(
            'stage_top_hud',
            max(10.0, canvas.width - top_w - 10.0), 10.0, top_w,
            space='local', order=46,
        ) as hud:
            hrow = hud.row(align=True)
            if hrow.button('spot', icon='plus'):
                _add_stage_light('spot')
            if hrow.button('point', icon='plus'):
                _add_stage_light('point')
            if hrow.button('reset', icon='refresh'):
                stage_data.clear()
                stage_data.update(make_default_stage())
                ui_state['stage_reset_pending'] = True

        # 8. Pinned local-space light rig table HUD (bottom-left)
        tbl_w = min(560.0, max(320.0, canvas.width - 250.0))
        tbl_h = 148.0
        tx0 = 12.0
        ty0 = max(44.0, canvas.height - tbl_h - 12.0)
        canvas.draw_rect(
            'rig_hud_bg', tx0 - 6.0, ty0 - 6.0, tbl_w + 12.0, tbl_h + 12.0,
            color=(0.10, 0.11, 0.13, 0.88),
            border_color=theme['border'],
            border=1.0,
            radius=6.0,
            order=44,
            space='local',
        )
        with canvas.layout(
            'rig_table_hud', tx0, ty0, tbl_w, space='local', order=46,
        ) as thud:
            thud.table(
                stage_data,
                'selected_light',
                columns=[
                    ('on', 'on', 'center'),
                    'name',
                    {'key': 'kind', 'items': ['spot', 'point']},
                    {
                        'key': 'intensity',
                        'label': 'power',
                        'widget': 'slider',
                        'min_val': 0.0,
                        'max_val': 2.0,
                    },
                    {
                        'key': 'spread',
                        'label': 'cone',
                        'widget': 'slider',
                        'min_val': 12.0,
                        'max_val': 70.0,
                    },
                    {
                        'key': 'del',
                        'label': '',
                        'widget': 'button',
                        'text': 'x',
                        'on_click': _delete_stage_light,
                    },
                ],
                rows=lights,
                weights=[0.38, 0.90, 0.80, 1.35, 1.25, 0.36],
                editable=True,
                height=tbl_h,
            )

        # 9. Pinned local-space zoom/pan readout (bottom-right)
        hud_w, hud_h = 220.0, 24.0
        hx = canvas.width - hud_w - 10.0
        hy = canvas.height - hud_h - 10.0
        canvas.draw_rect(
            'stage_hud_bg', hx, hy, hud_w, hud_h,
            color=(0.11, 0.11, 0.11, 0.84), border_color=theme['border'],
            border=1.0, radius=4.0, order=45, space='local',
        )
        hud_txt = (
            f'zoom: {int(round(canvas.zoom * 100))}%  |  '
            f'pan: {int(canvas.pan_x)}, {int(canvas.pan_y)}'
        )
        canvas.draw_text(
            'stage_hud_txt', hud_txt,
            hx + hud_w * 0.5, hy + hud_h * 0.5,
            color=theme['text_muted'], align='center',
            size=9.0, order=46, space='local',
        )

    def draw_ui(layout: pyggy.Layout) -> None:
        tab = layout.tabs(
            ui_state,
            'tab',
            [
                ('graph', 'node graph', 'expand'),
                ('stage', 'stage lighting', 'star'),
            ],
        )

        if tab == 'stage':
            with layout.id_scope('tab_stage'):
                stage_cv = layout.canvas(
                    x=12, y=42, width=None, height=None, pan_zoom=True,
                )
                draw_stage_canvas(stage_cv)
            return

        with layout.id_scope('tab_graph'):
            # Left sidebar inspector
            side = layout.frame(
                x=12, y=42, width=296, height=None,
                scrollable=True, border=True,
            )

            bar = side.row(align=True)
            if bar.button('save'):
                SAVE_PATH.write_text(
                    json.dumps(app_data, indent=2) + '\n', encoding='utf-8',
                )
                ui_state['status'] = f'saved graph to {SAVE_PATH.name}.'
            if bar.button('load'):
                if SAVE_PATH.exists():
                    loaded = json.loads(SAVE_PATH.read_text(encoding='utf-8'))
                    app_data.clear()
                    app_data.update(loaded)
                    layout.ui.invalidate()
                    ui_state['status'] = f'loaded {SAVE_PATH.name}.'
                else:
                    ui_state['status'] = 'click save first.'
            if bar.button('reset'):
                app_data.clear()
                app_data.update(make_default_graph())
                ui_state['reset_pending'] = True
                layout.ui.invalidate()
                ui_state['status'] = 'reset graph and canvas view.'

            if p := side.panel('selected node'):
                sel = _node_by_id(app_data, str(app_data['selected']))
                if sel is None:
                    p.label('click a node on the canvas.', muted=True)
                else:
                    p.prop(sel, 'title')
                    p.prop(
                        sel, 'pos', label='position', step=1.0, precision=1,
                    )
                    p.prop(sel, 'color', label='header', widget='color')
                    if sel['kind'] == 'value':
                        p.prop(
                            sel, 'value',
                            widget='slider', min_val=-20.0, max_val=20.0,
                        )
                    elif sel['kind'] == 'math':
                        p.prop(
                            sel, 'op', widget='enum',
                            items=['add', 'sub', 'mul', 'div'], expand=True,
                        )
                    if sel['kind'] != 'output':
                        p.separator()
                        if p.button('delete node'):
                            delete_node(sel['id'])

            if p := side.panel('graph actions'):
                row = p.row(align=True)
                if row.button('+ value'):
                    add_node('value', 120.0, 320.0)
                if row.button('+ math'):
                    add_node('math', 320.0, 280.0)
                if p.button('reset canvas view'):
                    ui_state['reset_pending'] = True
                p.tooltip('reset pan=(0, 0) and zoom=100%')

            if p := side.panel('tips'):
                p.label('drag nodes with left mouse.', muted=True)
                p.label('drag output -> input to link.', muted=True)
                p.label('middle / alt+left drag to pan.', muted=True)
                p.label('scroll wheel zooms at cursor.', muted=True)
                p.label('right-click canvas to add nodes.', muted=True)

            side.box().label(ui_state['status'], muted=True)

            # Right custom clipped pan/zoom Canvas
            canvas = layout.canvas(
                x=320, y=42, width=None, height=None, pan_zoom=True,
            )
            draw_node_canvas(canvas)

            choice = layout.context_menu(
                ['add value node', 'add math node', 'reset view'],
            )
            if choice == 'add value node':
                wx, wy = ui_state['spawn_pos']
                add_node('value', wx, wy)
            elif choice == 'add math node':
                wx, wy = ui_state['spawn_pos']
                add_node('math', wx, wy)
            elif choice == 'reset view':
                ui_state['reset_pending'] = True

    if '--qt' in sys.argv:
        from pyggy import qt as pyggy_qt
        pyggy_qt.run(
            draw_ui,
            title='pyggy - canvas showcase (Qt)',
            width=980,
            height=600,
            theme=theme,
        )
    else:
        app = pyggy.App(
            draw_ui,
            title='pyggy - canvas showcase',
            width=980,
            height=600,
            theme=theme,
        )
        app.run()


if __name__ == '__main__':
    main()
