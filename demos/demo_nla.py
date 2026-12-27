"""Mini NLA video player and timeline demo (Pyglet or --qt, ffmpeg)"""

import atexit
import json
import shutil
import subprocess
import sys
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pyggy  # noqa: E402

TRACK_COUNT = 4
PREVIEW_MAX_W = 640
SAMPLE_DIR = Path(tempfile.gettempdir()) / 'pyggy_nla_samples'
VIDEO_EXTS = frozenset({
    '.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v', '.mpg', '.mpeg', '.gif',
})
CLIP_COLORS: tuple[tuple[float, float, float, float], ...] = (
    (0.28, 0.56, 0.84, 0.90),
    (0.32, 0.68, 0.46, 0.90),
    (0.76, 0.46, 0.28, 0.90),
    (0.62, 0.38, 0.78, 0.90),
)
SAMPLE_FILTERS: tuple[tuple[str, str], ...] = (
    ('testsrc', 'testsrc2=size=480x270:rate=24:duration=3'),
    ('smpte', 'smptebars=size=480x270:rate=24:duration=3'),
    ('rgb', 'rgbtestsrc=size=480x270:rate=24:duration=3'),
    (
        'life',
        'life=size=160x90:rate=24:duration=3,scale=480:270:flags=neighbor',
    ),
)


def _has_ffmpeg() -> bool:
    return shutil.which('ffmpeg') is not None


def _parse_fps(raw: str) -> float:
    if '/' in raw:
        num, den = raw.split('/', 1)
        try:
            d = float(den)
            return float(num) / d if d > 0.0 else 24.0
        except ValueError:
            return 24.0
    try:
        v = float(raw)
        return v if v > 0.0 else 24.0
    except ValueError:
        return 24.0


def probe_video(path: Path) -> dict[str, Any] | None:
    """Inspect video metadata with ffprobe"""
    if not path.is_file() or shutil.which('ffprobe') is None:
        return None
    try:
        res = subprocess.run(
            [
                'ffprobe', '-v', 'error', '-select_streams', 'v:0',
                '-show_entries',
                'stream=width,height,r_frame_rate,nb_frames,duration',
                '-show_entries', 'format=duration',
                '-of', 'json', str(path),
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5.0,
            check=True,
        )
        info = json.loads(res.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None

    streams = info.get('streams') or []
    if not streams:
        return None
    st = streams[0]
    w = max(2, int(st.get('width') or 480))
    h = max(2, int(st.get('height') or 270))
    fps = _parse_fps(str(st.get('r_frame_rate') or '24/1'))
    dur_raw = st.get('duration') or (info.get('format') or {}).get('duration')
    nb_raw = st.get('nb_frames')
    frames = 0
    if nb_raw and str(nb_raw).isdigit():
        frames = int(nb_raw)
    if frames <= 0 and dur_raw:
        try:
            frames = max(1, int(round(float(dur_raw) * fps)))
        except ValueError:
            frames = 72
    if frames <= 0:
        frames = 72

    scale = min(1.0, PREVIEW_MAX_W / float(w))
    pw = max(2, int(round(w * scale)) & ~1)
    ph = max(2, int(round(h * scale)) & ~1)
    return {
        'width': w,
        'height': h,
        'fps': fps,
        'frames': frames,
        'pw': pw,
        'ph': ph,
    }


def generate_sample_clip(index: int) -> Path | None:
    """Generate a tiny cached MP4 sample clip using ffmpeg lavfi"""
    if not _has_ffmpeg():
        return None
    name, filt = SAMPLE_FILTERS[index % len(SAMPLE_FILTERS)]
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    out = SAMPLE_DIR / f'sample_{name}.mp4'
    if out.is_file() and out.stat().st_size > 1024:
        return out
    try:
        subprocess.run(
            [
                'ffmpeg', '-nostdin', '-y', '-v', 'error',
                '-f', 'lavfi', '-i', filt,
                '-c:v', 'libx264', '-preset', 'ultrafast',
                '-pix_fmt', 'yuv420p', str(out),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10.0,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out if out.is_file() else None


class ClipStream:
    """Sequential ffmpeg rawvideo decoder with an LRU frame cache"""

    def __init__(
        self,
        path: Path,
        meta: dict[str, Any],
        use_qt: bool,
        max_cache: int = 96,
    ) -> None:
        self.path = path
        self.meta = meta
        self.use_qt = use_qt
        self.max_cache = max_cache
        self.pw = int(meta['pw'])
        self.ph = int(meta['ph'])
        self.fps = float(meta['fps'])
        self.frames = max(1, int(meta['frames']))
        self._frame_bytes = self.pw * self.ph * 3
        self._proc: subprocess.Popen[bytes] | None = None
        self._next_frame = -1
        self._cache: OrderedDict[int, Any] = OrderedDict()

    def _to_image(self, raw: bytes) -> Any:
        if self.use_qt:
            from pyggy.qt import QtGui, _enum

            fmt = _enum(QtGui.QImage, 'Format', 'Format_RGB888')
            qimg = QtGui.QImage(raw, self.pw, self.ph, self.pw * 3, fmt)
            return QtGui.QPixmap.fromImage(qimg.copy())
        from pyglet import image as pg_image

        return pg_image.ImageData(
            self.pw, self.ph, 'RGB', raw, pitch=-self.pw * 3,
        )

    def _close_proc(self) -> None:
        proc = self._proc
        self._proc = None
        self._next_frame = -1
        if proc is None:
            return
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except OSError:
                pass
        try:
            proc.kill()
            proc.wait(timeout=1.0)
        except (OSError, subprocess.SubprocessError):
            pass

    def _open_at(self, frame_idx: int) -> None:
        self._close_proc()
        ts = max(0.0, frame_idx / max(1.0, self.fps))
        self._proc = subprocess.Popen(
            [
                'ffmpeg', '-nostdin', '-v', 'error',
                '-ss', f'{ts:.6f}',
                '-i', str(self.path),
                '-vf', f'scale={self.pw}:{self.ph}',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-',
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self._next_frame = frame_idx

    def _read_exact(self) -> bytes | None:
        if self._proc is None or self._proc.stdout is None:
            return None
        chunks: list[bytes] = []
        remaining = self._frame_bytes
        while remaining > 0:
            part = self._proc.stdout.read(remaining)
            if not part:
                return None
            chunks.append(part)
            remaining -= len(part)
        return b''.join(chunks)

    def _store(self, frame_idx: int, img: Any) -> None:
        self._cache[frame_idx] = img
        self._cache.move_to_end(frame_idx)
        while len(self._cache) > self.max_cache:
            self._cache.popitem(last=False)

    def get_frame(self, frame_idx: int) -> Any | None:
        """Return a decoded frame image for frame_idx"""
        idx = max(0, min(self.frames - 1, int(frame_idx)))
        cached = self._cache.get(idx)
        if cached is not None:
            self._cache.move_to_end(idx)
            return cached

        if (
            self._proc is None
            or idx < self._next_frame
            or idx - self._next_frame > 6
        ):
            self._open_at(idx)

        last_img: Any = None
        while self._next_frame <= idx:
            raw = self._read_exact()
            if raw is None:
                self._close_proc()
                break
            cur_f = self._next_frame
            self._next_frame += 1
            if cur_f == idx:
                last_img = self._to_image(raw)
                self._store(cur_f, last_img)
        if last_img is not None:
            return last_img
        # Fallback to nearest cached frame near EOF
        return next(reversed(self._cache.values()), None)

    def close(self) -> None:
        """Stop any running ffmpeg subprocess and clear cached frames"""
        self._close_proc()
        self._cache.clear()


def _format_tc(frame: int, fps: int) -> str:
    fps = max(1, fps)
    secs, rem = divmod(max(0, frame), fps)
    mins, secs = divmod(secs, 60)
    return f'{mins:02d}:{secs:02d}:{rem:02d}'


def _active_clip_at(
    clips: list[dict[str, Any]],
    frame: int,
) -> dict[str, Any] | None:
    """Return the highest-track unmuted clip covering frame"""
    best: dict[str, Any] | None = None
    for clip in clips:
        if clip.get('muted'):
            continue
        start = int(clip['start'])
        end = start + max(1, int(clip['duration']))
        if start <= frame < end:
            if best is None or int(clip['track']) >= int(best['track']):
                best = clip
    return best


def main() -> None:
    """Launch the NLA video player and timeline demo"""
    args = sys.argv[1:]
    use_qt = '--qt' in args
    cli_files = [Path(a) for a in args if not a.startswith('-')]

    streams: dict[str, ClipStream] = {}
    project: dict[str, Any] = {
        'fps': 24,
        'start': 0,
        'end': 180,
        'current': 0,
        'loop': True,
        'playing': False,
        'selected': None,
        'clips': [],
        'add_path': '',
        'status': 'space: play/pause  -  drop videos or click add clip',
        'next_sample': 0,
        'next_id': 1,
    }
    tl_view: dict[str, float] = {'zoom': 1.0, 'pan': 0.0}
    drag: dict[str, Any] = {}
    panes_open = [True, True]

    def close_all_streams() -> None:
        for stream in streams.values():
            stream.close()
        streams.clear()

    atexit.register(close_all_streams)

    def get_stream(path: Path) -> ClipStream | None:
        key = str(path.resolve())
        stream = streams.get(key)
        if stream is not None:
            return stream
        meta = probe_video(path)
        if meta is None:
            return None
        stream = ClipStream(path.resolve(), meta, use_qt=use_qt)
        streams[key] = stream
        return stream

    def add_clip(
        path: Path,
        start: int | None = None,
        track: int = 0,
    ) -> bool:
        stream = get_stream(path)
        if stream is None:
            project['status'] = f'cannot probe video: {path.name}'
            return False
        cid = int(project['next_id'])
        project['next_id'] = cid + 1
        st_f = int(project['current']) if start is None else int(start)
        dur = min(stream.frames, max(12, stream.frames))
        clip = {
            'id': cid,
            'name': path.stem,
            'path': str(path.resolve()),
            'track': max(0, min(TRACK_COUNT - 1, int(track))),
            'start': max(0, st_f),
            'in_frame': 0,
            'duration': dur,
            'max_frames': stream.frames,
            'opacity': 1.0,
            'muted': False,
            'color': CLIP_COLORS[(cid - 1) % len(CLIP_COLORS)],
        }
        project['clips'].append(clip)
        project['selected'] = cid
        end_f = clip['start'] + clip['duration']
        if end_f > project['end']:
            project['end'] = end_f
        project['status'] = f"added '{clip['name']}' ({stream.frames}f)"
        return True

    def add_sample_clip(
        start: int | None = None,
        track: int = 0,
    ) -> bool:
        idx = int(project['next_sample'])
        project['next_sample'] = idx + 1
        sample = generate_sample_clip(idx)
        if sample is None:
            project['status'] = 'ffmpeg not found - install ffmpeg for video'
            return False
        return add_clip(sample, start=start, track=track)

    def handle_drop(paths: list[str]) -> None:
        added = 0
        cursor = int(project['current'])
        for raw in paths:
            p = Path(raw)
            if p.suffix.lower() not in VIDEO_EXTS:
                continue
            if add_clip(p, start=cursor, track=added % TRACK_COUNT):
                cursor += int(project['clips'][-1]['duration'])
                added += 1
        if added == 0:
            project['status'] = 'drop video files (.mp4, .mov, .mkv, .webm)'

    # Populate initial clips from CLI or tiny generated ffmpeg samples
    if cli_files:
        cur = 0
        for idx, fp in enumerate(cli_files):
            if add_clip(fp, start=cur, track=idx % TRACK_COUNT):
                cur += int(project['clips'][-1]['duration'])
    elif _has_ffmpeg():
        add_sample_clip(start=0, track=0)
        add_sample_clip(start=72, track=0)
        add_sample_clip(start=48, track=1)
        if project['clips']:
            project['clips'][-1]['duration'] = 48
            project['selected'] = project['clips'][0]['id']

    playback_hooks: dict[str, Any] = {'sync': lambda: None}

    def set_playing(flag: bool) -> None:
        project['playing'] = bool(flag)
        playback_hooks['sync']()

    def selected_clip() -> dict[str, Any] | None:
        sid = project['selected']
        for clip in project['clips']:
            if clip['id'] == sid:
                return clip
        return None

    def draw_timeline(layout: pyggy.Layout) -> None:
        cv = layout.canvas(height=156, pan_zoom=False)
        theme = layout.ui.theme
        s_val = int(project['start'])
        e_val = max(s_val + 1, int(project['end']))
        span = max(1, e_val - s_val)
        gutter_w = 28.0
        pad_l = 16.0
        pad_r = 14.0
        ruler_h = 22.0
        tl_left = gutter_w + pad_l
        base_w = max(1.0, cv.width - tl_left - pad_r)
        tl_w = base_w * tl_view['zoom']
        lane_h = max(18.0, (cv.height - ruler_h - 6.0) / TRACK_COUNT)

        def frame_to_x(frame: float) -> float:
            return (
                tl_left + ((frame - s_val) / span) * tl_w - tl_view['pan']
            )

        def x_to_frame(lx: float) -> int:
            ratio = (lx + tl_view['pan'] - tl_left) / max(1.0, tl_w)
            return max(s_val, min(e_val, int(round(s_val + ratio * span))))

        def track_to_y(track: int) -> float:
            lane_idx = (TRACK_COUNT - 1) - max(0, min(TRACK_COUNT - 1, track))
            return ruler_h + 3.0 + lane_idx * lane_h

        def y_to_track(ly: float) -> int:
            lane_idx = int((ly - ruler_h - 3.0) // max(1.0, lane_h))
            lane_idx = max(0, min(TRACK_COUNT - 1, lane_idx))
            return (TRACK_COUNT - 1) - lane_idx

        # Zoom and pan
        if cv.hovered and cv.scroll_y != 0.0:
            factor = 1.2 if cv.scroll_y > 0.0 else 1.0 / 1.2
            new_z = max(0.5, min(10.0, tl_view['zoom'] * factor))
            if new_z != tl_view['zoom']:
                cur_r = (project['current'] - s_val) / span
                tl_view['zoom'] = new_z
                tl_w = base_w * new_z
                max_pan = max(0.0, tl_w - base_w)
                cur_px = cur_r * tl_w
                tl_view['pan'] = max(
                    0.0, min(max_pan, cur_px - base_w * 0.5),
                )
        if cv.hovered and cv.ui.middle_down and cv.delta_local[0] != 0.0:
            max_pan = max(0.0, tl_w - base_w)
            tl_view['pan'] = max(
                0.0, min(max_pan, tl_view['pan'] - cv.delta_local[0]),
            )

        # Hit test clips (top tracks first)
        mx, my = cv.mouse_local
        hit_clip: dict[str, Any] | None = None
        hit_mode = 'scrub'
        if cv.hovered and my >= ruler_h:
            for clip in sorted(
                project['clips'], key=lambda c: int(c['track']), reverse=True,
            ):
                x0 = frame_to_x(clip['start'])
                x1 = frame_to_x(clip['start'] + clip['duration'])
                cy = track_to_y(clip['track'])
                if x0 <= mx <= max(x0 + 6.0, x1) and cy <= my <= cy + lane_h:
                    hit_clip = clip
                    if abs(mx - x0) <= 7.0:
                        hit_mode = 'trim_l'
                    elif abs(mx - x1) <= 7.0:
                        hit_mode = 'trim_r'
                    else:
                        hit_mode = 'move'
                    break

        if not drag and hit_mode in ('trim_l', 'trim_r'):
            cv.ui.set_cursor('size_ew')
        elif drag.get('mode') in ('trim_l', 'trim_r'):
            cv.ui.set_cursor('size_ew')

        if cv.left_pressed:
            if hit_clip is not None:
                project['selected'] = hit_clip['id']
                drag.clear()
                drag.update({
                    'mode': hit_mode,
                    'clip_id': hit_clip['id'],
                    'start_frame': x_to_frame(mx),
                    'orig_start': int(hit_clip['start']),
                    'orig_in': int(hit_clip['in_frame']),
                    'orig_dur': int(hit_clip['duration']),
                })
            else:
                if my >= ruler_h:
                    project['selected'] = None
                drag.clear()
                drag['mode'] = 'scrub'
                project['current'] = x_to_frame(mx)

        if cv.left_dragging and drag:
            mode = drag.get('mode')
            if mode == 'scrub':
                project['current'] = x_to_frame(mx)
            else:
                clip = selected_clip()
                if clip is not None and clip['id'] == drag.get('clip_id'):
                    df = x_to_frame(mx) - int(drag['start_frame'])
                    max_f = int(clip['max_frames'])
                    if mode == 'move':
                        clip['start'] = max(0, int(drag['orig_start']) + df)
                        clip['track'] = y_to_track(my)
                    elif mode == 'trim_r':
                        avail = max(1, max_f - int(clip['in_frame']))
                        clip['duration'] = max(
                            4, min(avail, int(drag['orig_dur']) + df),
                        )
                    elif mode == 'trim_l':
                        orig_in = int(drag['orig_in'])
                        orig_dur = int(drag['orig_dur'])
                        lo = max(-orig_in, -int(drag['orig_start']))
                        hi = orig_dur - 4
                        clamped = max(lo, min(hi, df))
                        clip['start'] = int(drag['orig_start']) + clamped
                        clip['in_frame'] = orig_in + clamped
                        clip['duration'] = orig_dur - clamped

        if cv.left_released:
            drag.clear()

        # Ruler & track lanes
        cv.draw_rect(
            'ruler_bg', 0.0, 0.0, cv.width, ruler_h,
            color=theme['panel_header'], order=2, space='local',
        )
        cv.draw_line(
            'ruler_sep', 0.0, ruler_h, cv.width, ruler_h,
            color=theme['border'], thickness=1.0, order=4, space='local',
        )
        for t_idx in range(TRACK_COUNT):
            ty = track_to_y(t_idx)
            if t_idx % 2 == 1:
                cv.draw_rect(
                    ('lane_alt', t_idx), gutter_w, ty,
                    cv.width - gutter_w, lane_h,
                    color=theme['list_row_alt'], order=1, space='local',
                )
            cv.draw_line(
                ('lane_sep', t_idx), 0.0, ty + lane_h, cv.width, ty + lane_h,
                color=theme['separator'], thickness=1.0, order=3,
                space='local',
            )
            cv.draw_text(
                ('t_lbl', t_idx), f't{t_idx}', 6.0, ty + lane_h * 0.5,
                color=theme['text_muted'], align='left', size=8.5, order=5,
                space='local',
            )

        cv.draw_line(
            'gutter_sep', gutter_w, 0.0, gutter_w, cv.height,
            color=theme['border'], thickness=1.0, order=6, space='local',
        )

        # Ruler ticks
        num_ticks = max(4, min(32, int(tl_w / 70.0)))
        for idx in range(num_ticks + 1):
            tick_f = int(round(s_val + (idx / num_ticks) * span))
            tx = frame_to_x(tick_f)
            if tx < gutter_w - 4.0 or tx > cv.width + 10.0:
                continue
            cv.draw_line(
                ('tk', idx), tx, ruler_h - 6.0, tx, ruler_h,
                color=theme['text_muted'], thickness=1.0, order=7,
                space='local',
            )
            cv.draw_text(
                ('tkl', idx), str(tick_f), tx, ruler_h * 0.42,
                color=theme['text_muted'], align='center', size=8.0, order=8,
                space='local',
            )

        # Clip blocks
        sel_id = project['selected']
        for clip in project['clips']:
            cid = clip['id']
            x0 = frame_to_x(clip['start'])
            x1 = frame_to_x(clip['start'] + clip['duration'])
            bw = max(6.0, x1 - x0)
            by = track_to_y(clip['track']) + 2.0
            bh = max(12.0, lane_h - 4.0)
            if x0 + bw < gutter_w or x0 > cv.width:
                continue
            col = clip['color']
            if clip.get('muted'):
                col = (col[0] * 0.45, col[1] * 0.45, col[2] * 0.45, 0.45)
            is_sel = cid == sel_id
            border_c = theme['text_active'] if is_sel else theme['border']
            cv.draw_rect(
                ('clip', cid), x0, by, bw, bh,
                color=col, border_color=border_c,
                border=1.6 if is_sel else 1.0,
                radius=3.0, order=12, space='local',
            )
            if bw > 24.0:
                lbl = clip['name']
                if clip.get('muted'):
                    lbl = f'[m] {lbl}'
                cv.draw_text(
                    ('clbl', cid), lbl, x0 + 6.0, by + bh * 0.5,
                    color=theme['text_on_accent'], align='left', size=8.5,
                    order=14, space='local',
                )

        # Playhead
        px = frame_to_x(project['current'])
        if gutter_w <= px <= cv.width:
            cv.draw_line(
                'playhead', px, 0.0, px, cv.height,
                color=theme['accent'], thickness=2.0, order=22, space='local',
            )
            cv.draw_rect(
                'ph_head', px - 14.0, 2.0, 28.0, ruler_h - 4.0,
                color=theme['accent'], radius=3.0, order=23, space='local',
            )
            cv.draw_text(
                'ph_txt', str(project['current']), px, ruler_h * 0.5,
                color=theme['text_on_accent'], align='center', size=8.0,
                order=24, space='local',
            )

    def draw_ui(layout: pyggy.Layout) -> None:
        s_val = int(project['start'])
        e_val = max(s_val + 1, int(project['end']))
        project['end'] = e_val
        project['current'] = max(s_val, min(e_val, int(project['current'])))

        # Shortcuts
        if layout.shortcut('space'):
            set_playing(not project['playing'])
        if layout.shortcut('left'):
            set_playing(False)
            project['current'] = max(s_val, project['current'] - 1)
        if layout.shortcut('right'):
            set_playing(False)
            project['current'] = min(e_val, project['current'] + 1)
        if layout.shortcut('home'):
            project['current'] = s_val
        if layout.shortcut('end'):
            project['current'] = e_val
        if layout.shortcut('f'):
            tl_view['zoom'] = 1.0
            tl_view['pan'] = 0.0
        if layout.shortcut('delete') and selected_clip() is not None:
            sid = project['selected']
            project['clips'] = [c for c in project['clips'] if c['id'] != sid]
            project['selected'] = None

        # Top toolbar
        tb = layout.row(align=True)
        if tb.button('add clip', icon='file_new'):
            layout.open_popup('add_clip')
        if tb.button(
            'remove', icon='trash', enabled=selected_clip() is not None,
        ):
            sid = project['selected']
            project['clips'] = [c for c in project['clips'] if c['id'] != sid]
            project['selected'] = None
        tb.stretch()

        if tb.button(icon='left'):
            project['current'] = s_val
        tb.tooltip('jump to start (home)')
        play_ico = 'pause' if project['playing'] else 'play'
        if tb.button(icon=play_ico, selected=project['playing']):
            set_playing(not project['playing'])
        tb.tooltip('play / pause (space)')
        if tb.button(icon='stop'):
            set_playing(False)
            project['current'] = s_val
        tb.tooltip('stop')

        tc = _format_tc(project['current'], int(project['fps']))
        tb.label(
            f"  {tc}  -  f {project['current']}/{e_val}  "
            f"({int(project['fps'])} fps)  ",
            muted=True,
        )
        if tb.button(icon='expand'):
            tl_view['zoom'] = 1.0
            tl_view['pan'] = 0.0
        tb.tooltip('fit timeline (f)')

        # Main viewport + collapsible properties panel
        mid = layout.row(
            weights=[0.74, 0.26],
            resizable=True,
            collapsible=[False, True],
            panes_open=panes_open,
        )

        # Video viewport
        vp = mid.frame(border=True, height=None)
        active = _active_clip_at(project['clips'], int(project['current']))
        if active is not None:
            stream = get_stream(Path(active['path']))
            local_f = (
                int(active['in_frame'])
                + (int(project['current']) - int(active['start']))
            )
            frame_img = (
                stream.get_frame(local_f) if stream is not None else None
            )
            if frame_img is not None:
                vp.image(
                    frame_img, height=None, fit='contain',
                    border=False, opacity=float(active['opacity']),
                )
            else:
                vp.stretch()
                vp.label('frame unavailable', align='center', muted=True)
                vp.stretch()
        else:
            vp.stretch()
            vp.label(
                f"no clip at frame {project['current']}",
                align='center', muted=True,
            )
            vp.stretch()

        # Properties panel
        props = mid.frame(scrollable=True, border=True, height=None)
        clip = selected_clip()
        if clip is not None:
            props.label('clip properties')
            props.separator()
            props.prop(clip, 'name', label='name')
            props.prop(
                clip, 'track', label='track',
                min_val=0, max_val=TRACK_COUNT - 1,
            )
            props.prop(clip, 'start', label='start', min_val=0, max_val=99999)
            max_f = max(1, int(clip['max_frames']))
            props.prop(
                clip, 'in_frame', label='in', min_val=0, max_val=max_f - 1,
            )
            max_dur = max(1, max_f - int(clip['in_frame']))
            if clip['duration'] > max_dur:
                clip['duration'] = max_dur
            props.prop(
                clip, 'duration', label='length', min_val=1, max_val=max_dur,
            )
            props.prop(
                clip, 'opacity', label='opacity', widget='slider',
                min_val=0.0, max_val=1.0,
            )
            props.prop(clip, 'muted', label='muted', widget='checkbox')
            props.prop(clip, 'color', label='color', widget='color')
            props.separator()
            stream = streams.get(clip['path'])
            if stream is not None:
                m = stream.meta
                props.label(Path(clip['path']).name, muted=True)
                props.label(
                    f"{m['width']}x{m['height']}  -  "
                    f"{m['fps']:.2f} fps  -  {m['frames']}f",
                    muted=True,
                )
        else:
            props.label('timeline')
            props.separator()
            props.prop(project, 'fps', label='fps', min_val=1, max_val=120)
            props.prop(
                project, 'start', label='start', min_val=0, max_val=99999,
            )
            props.prop(
                project, 'end', label='end',
                min_val=s_val + 1, max_val=99999,
            )
            props.prop(project, 'loop', label='loop', widget='checkbox')
            props.separator()
            props.label(project['status'], muted=True)

        # Bottom NLA timeline
        draw_timeline(layout)

        # Add clip popup
        pop = layout.popup('add_clip', width=440, centered=True, backdrop=True)
        if pop:
            pop.label('add video clip')
            p_row = pop.row(weights=[0.80, 0.20])
            p_row.prop(
                project, 'add_path', label='',
                placeholder='/path/to/video.mp4 (or drop onto window)',
            )
            if p_row.button('browse', icon='folder'):
                picked = pyggy.file_dialog(
                    'open',
                    title='Select video clip',
                    filters=[('Videos', sorted(VIDEO_EXTS))],
                )
                if isinstance(picked, str) and picked:
                    project['add_path'] = picked
            pop_row = pop.row(align=True)
            if pop_row.button('generate sample', icon='plus'):
                add_sample_clip()
                layout.close_popup()
            pop_row.stretch()
            if pop_row.button('cancel'):
                layout.close_popup()
            if pop_row.button('add', icon='check'):
                raw = project['add_path'].strip()
                if raw and add_clip(Path(raw).expanduser()):
                    project['add_path'] = ''
                    layout.close_popup()

    def step_frame() -> None:
        if not project['playing']:
            return
        s_val = int(project['start'])
        e_val = max(s_val + 1, int(project['end']))
        nxt = int(project['current']) + 1
        if nxt > e_val:
            if project['loop']:
                nxt = s_val
            else:
                set_playing(False)
                return
        project['current'] = nxt

    if use_qt:
        from pyggy.qt import PyggyWidget, QtCore, QtWidgets

        qt_app = (
            QtWidgets.QApplication.instance()
            or QtWidgets.QApplication([])
        )
        win = QtWidgets.QMainWindow()
        win.setWindowTitle('pyggy - nla player (Qt)')
        win.resize(960, 620)
        view = PyggyWidget(draw_ui, on_file_drop=handle_drop)
        win.setCentralWidget(view)

        timer = QtCore.QTimer(win)

        def on_qt_tick() -> None:
            step_frame()
            view.refresh()

        timer.timeout.connect(on_qt_tick)

        def sync_qt() -> None:
            if project['playing']:
                ms = max(8, int(round(1000.0 / max(1, int(project['fps'])))))
                timer.start(ms)
            else:
                timer.stop()

        playback_hooks['sync'] = sync_qt
        win.show()
        try:
            exec_fn = getattr(qt_app, 'exec', None) or qt_app.exec_
            exec_fn()
        finally:
            timer.stop()
            close_all_streams()
        return

    app = pyggy.App(
        draw_ui,
        title='pyggy - nla player',
        width=960,
        height=620,
        on_file_drop=handle_drop,
    )
    import pyglet

    def on_pg_tick(_dt: float) -> None:
        step_frame()
        app.refresh()

    def sync_pg() -> None:
        pyglet.clock.unschedule(on_pg_tick)
        if project['playing']:
            interval = 1.0 / max(1, int(project['fps']))
            pyglet.clock.schedule_interval(on_pg_tick, interval)

    playback_hooks['sync'] = sync_pg
    try:
        app.run()
    finally:
        pyglet.clock.unschedule(on_pg_tick)
        close_all_streams()


if __name__ == '__main__':
    main()
