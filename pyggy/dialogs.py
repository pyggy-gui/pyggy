"""Cross-platform native file and folder dialogs with zero core dependencies"""

import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

FilterSpec = str | Iterable[tuple[str, str | Iterable[str]]]
UNHANDLED = object()
_custom_backend: Callable[..., Any] | None = None


def register_dialog_backend(fn: Callable[..., Any] | None) -> None:
    """Register an optional UI-toolkit dialog handler (e.g. from pyggy.qt)"""
    global _custom_backend
    _custom_backend = fn


def _norm_pattern(token: str) -> str:
    tok = token.strip()
    if not tok:
        return ''
    if tok in ('*', '*.*'):
        return '*'
    if tok.startswith('*.'):
        return tok
    if tok.startswith('.'):
        return f'*{tok}'
    if '*' in tok:
        return tok
    return f'*.{tok}'


def _normalize_filters(
    filters: FilterSpec | None,
) -> list[tuple[str, list[str]]]:
    """Normalize filter specs into [(label, ['*.ext', ...]), ...]"""
    if not filters:
        return []
    if isinstance(filters, str):
        raw_items: Iterable[tuple[str, str | Iterable[str]]] = [
            ('Files', filters),
        ]
    else:
        raw_items = filters
    out: list[tuple[str, list[str]]] = []
    for label, pats in raw_items:
        if isinstance(pats, str):
            tokens = pats.replace(';', ' ').replace(',', ' ').split()
        else:
            tokens = []
            for p in pats:
                tokens.extend(
                    str(p).replace(';', ' ').replace(',', ' ').split(),
                )
        norm = [n for n in (_norm_pattern(t) for t in tokens) if n]
        if norm:
            out.append((str(label), norm))
    return out


def _start_path(
    directory: str | Path | None,
    default_name: str | None = None,
) -> str:
    base = Path(directory).expanduser() if directory else None
    if default_name:
        return str((base / default_name) if base else Path(default_name))
    return str(base) if base else ''


def _run_cli(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout


def _zenity_dialog(
    mode: str,
    title: str,
    directory: str | Path | None,
    default_name: str | None,
    filters: list[tuple[str, list[str]]],
    multiple: bool,
) -> Any:
    if shutil.which('zenity') is None:
        return UNHANDLED
    cmd = ['zenity', '--file-selection', f'--title={title}', '--separator=\n']
    if mode == 'dir':
        cmd.append('--directory')
    elif mode == 'save':
        cmd.append('--save')
    elif multiple:
        cmd.append('--multiple')

    if mode == 'save':
        start = _start_path(directory, default_name)
        if start:
            cmd.append(f'--filename={start}')
    elif directory:
        d_str = str(Path(directory).expanduser())
        if not d_str.endswith(os.sep):
            d_str += os.sep
        cmd.append(f'--filename={d_str}')

    if mode != 'dir' and filters:
        for lbl, pats in filters:
            cmd.append(f"--file-filter={lbl} | {' '.join(pats)}")
        if not any('*' in pats for _, pats in filters):
            cmd.append('--file-filter=All files | *')

    try:
        code, out = _run_cli(cmd)
    except OSError:
        return UNHANDLED
    if code == 1:
        return [] if multiple else None
    if code != 0:
        return UNHANDLED
    lines = [ln for ln in out.splitlines() if ln]
    if multiple:
        return lines
    return lines[0] if lines else None


def _kdialog_dialog(
    mode: str,
    title: str,
    directory: str | Path | None,
    default_name: str | None,
    filters: list[tuple[str, list[str]]],
    multiple: bool,
) -> Any:
    if shutil.which('kdialog') is None:
        return UNHANDLED
    cmd = ['kdialog', '--title', title]
    start = _start_path(
        directory, default_name if mode == 'save' else None,
    ) or str(Path.cwd())
    k_filter = ''
    if filters:
        parts = [f"{lbl} ({' '.join(pats)})" for lbl, pats in filters]
        if not any('*' in pats for _, pats in filters):
            parts.append('All files (*)')
        k_filter = '\n'.join(parts)

    if mode == 'dir':
        cmd.extend(['--getexistingdirectory', start])
    elif mode == 'save':
        cmd.extend(['--getsavefilename', start])
        if k_filter:
            cmd.append(k_filter)
    else:
        cmd.extend(['--getopenfilename', start])
        if k_filter:
            cmd.append(k_filter)
        if multiple:
            cmd.extend(['--multiple', '--separate-output'])

    try:
        code, out = _run_cli(cmd)
    except OSError:
        return UNHANDLED
    if code == 1:
        return [] if multiple else None
    if code != 0:
        return UNHANDLED
    lines = [ln for ln in out.splitlines() if ln]
    if multiple:
        return lines
    return lines[0] if lines else None


def _as_escape(text: str) -> str:
    clean = text.replace('\r', ' ').replace('\n', ' ')
    return clean.replace('\\', '\\\\').replace('"', '\\"')


def _macos_dialog(
    mode: str,
    title: str,
    directory: str | Path | None,
    default_name: str | None,
    filters: list[tuple[str, list[str]]],
    multiple: bool,
) -> Any:
    if sys.platform != 'darwin' or shutil.which('osascript') is None:
        return UNHANDLED
    prompt = _as_escape(title)
    loc = ''
    if directory:
        d_path = Path(directory).expanduser().resolve()
        if d_path.is_dir():
            d_esc = _as_escape(str(d_path))
            loc = f' default location (POSIX file "{d_esc}")'

    if mode == 'dir':
        script = f'POSIX path of (choose folder with prompt "{prompt}"{loc})'
    elif mode == 'save':
        d_name = (
            f' default name "{_as_escape(default_name)}"'
            if default_name
            else ''
        )
        script = (
            f'POSIX path of (choose file name with prompt "{prompt}"'
            f'{loc}{d_name})'
        )
    else:
        has_any = any('*' in pats for _, pats in filters)
        exts: list[str] = []
        if not has_any:
            for _, pats in filters:
                for pat in pats:
                    if (
                        pat.startswith('*.')
                        and len(pat) > 2
                        and '*' not in pat[2:]
                    ):
                        exts.append(pat[2:])
        of_type = ''
        if exts:
            quoted = ', '.join(f'"{_as_escape(e)}"' for e in exts)
            of_type = f' of type {{{quoted}}}'
        if multiple:
            script = (
                f'set picked to choose file with prompt "{prompt}"'
                f'{loc}{of_type} with multiple selections allowed\n'
                'set out to ""\n'
                'repeat with f in picked\n'
                'set out to out & (POSIX path of f) & linefeed\n'
                'end repeat\n'
                'return out'
            )
        else:
            script = (
                f'POSIX path of (choose file with prompt "{prompt}"'
                f'{loc}{of_type})'
            )

    try:
        code, out = _run_cli(['osascript', '-e', script])
    except OSError:
        return UNHANDLED
    if code == 1:
        return [] if multiple else None
    if code != 0:
        return UNHANDLED
    lines = [ln for ln in out.splitlines() if ln]
    if multiple:
        return lines
    return lines[0] if lines else None


def _tkinter_dialog(
    mode: str,
    title: str,
    directory: str | Path | None,
    default_name: str | None,
    filters: list[tuple[str, list[str]]],
    multiple: bool,
) -> Any:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception:
        return UNHANDLED

    try:
        root = tk.Tk()
    except Exception:
        return UNHANDLED
    root.withdraw()
    try:
        root.attributes('-topmost', True)
    except Exception:
        pass
    try:
        kwargs: dict[str, Any] = {'title': title}
        if directory:
            kwargs['initialdir'] = str(Path(directory).expanduser())
        if mode == 'dir':
            res = filedialog.askdirectory(**kwargs)
            return str(res) if res else None
        if filters:
            ftypes = [
                (lbl, ' '.join('*.*' if p == '*' else p for p in pats))
                for lbl, pats in filters
            ]
            if not any('*' in pats for _, pats in filters):
                ftypes.append(('All files', '*.*'))
            kwargs['filetypes'] = ftypes
        if mode == 'save':
            if default_name:
                kwargs['initialfile'] = default_name
            res = filedialog.asksaveasfilename(**kwargs)
            return str(res) if res else None
        if multiple:
            res_list = filedialog.askopenfilenames(**kwargs)
            return [str(p) for p in res_list if p]
        res = filedialog.askopenfilename(**kwargs)
        return str(res) if res else None
    finally:
        root.destroy()


def _dispatch(
    mode: str,
    title: str,
    directory: str | Path | None,
    default_name: str | None,
    filters: FilterSpec | None,
    multiple: bool,
) -> Any:
    norm_f = _normalize_filters(filters)
    if _custom_backend is not None:
        res = _custom_backend(
            mode, title, directory, default_name, norm_f, multiple,
        )
        if res is not UNHANDLED:
            return res

    if sys.platform == 'darwin':
        backends = (_macos_dialog, _tkinter_dialog)
    elif sys.platform == 'win32':
        backends = (_tkinter_dialog,)
    else:
        desktop = os.environ.get('XDG_CURRENT_DESKTOP', '').lower()
        if 'kde' in desktop:
            backends = (_kdialog_dialog, _zenity_dialog, _tkinter_dialog)
        else:
            backends = (_zenity_dialog, _kdialog_dialog, _tkinter_dialog)

    for fn in backends:
        res = fn(mode, title, directory, default_name, norm_f, multiple)
        if res is not UNHANDLED:
            return res
    return [] if multiple else None


_DEFAULT_TITLES = {
    'open': 'Open file',
    'save': 'Save file',
    'dir': 'Select folder',
}


def file_dialog(
    mode: str = 'open',
    title: str | None = None,
    directory: str | Path | None = None,
    default_name: str | None = None,
    filters: FilterSpec | None = None,
    multiple: bool = False,
) -> str | list[str] | None:
    """Open a native OS file or folder dialog ('open', 'save', or 'dir')"""
    if mode not in _DEFAULT_TITLES:
        raise ValueError(
            f"Unknown mode {mode!r}; expected 'open', 'save', or 'dir'",
        )
    eff_title = _DEFAULT_TITLES[mode] if title is None else title
    return _dispatch(
        mode,
        eff_title,
        directory,
        default_name if mode == 'save' else None,
        filters if mode != 'dir' else None,
        bool(multiple) if mode == 'open' else False,
    )


__all__ = ['file_dialog']
