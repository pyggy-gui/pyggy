"""pyggy: lightweight 100% Python immediate-mode UI library."""

from importlib import import_module
from typing import TYPE_CHECKING, Any

__version__ = '0.1.1'

if TYPE_CHECKING:
    from pyggy.canvas import Canvas
    from pyggy.dialogs import file_dialog
    from pyggy.icons import glyph_names, register_icon
    from pyggy.layout import Layout
    from pyggy.prop import get_prop, set_prop
    from pyggy.theme import (
        DEFAULT_THEME,
        bind_theme,
        load_theme,
        make_theme,
        save_theme,
    )
    from pyggy.ui import (
        App,
        UiContext,
        clipboard_get,
        clipboard_set,
        run,
    )

_EXPORTS: dict[str, tuple[str, str]] = {
    'App': ('pyggy.ui', 'App'),
    'Canvas': ('pyggy.canvas', 'Canvas'),
    'DEFAULT_THEME': ('pyggy.theme', 'DEFAULT_THEME'),
    'Layout': ('pyggy.layout', 'Layout'),
    'UiContext': ('pyggy.ui', 'UiContext'),
    'bind_theme': ('pyggy.theme', 'bind_theme'),
    'clipboard_get': ('pyggy.ui', 'clipboard_get'),
    'clipboard_set': ('pyggy.ui', 'clipboard_set'),
    'file_dialog': ('pyggy.dialogs', 'file_dialog'),
    'get_prop': ('pyggy.prop', 'get_prop'),
    'glyph_names': ('pyggy.icons', 'glyph_names'),
    'load_theme': ('pyggy.theme', 'load_theme'),
    'make_theme': ('pyggy.theme', 'make_theme'),
    'register_icon': ('pyggy.icons', 'register_icon'),
    'run': ('pyggy.ui', 'run'),
    'save_theme': ('pyggy.theme', 'save_theme'),
    'set_prop': ('pyggy.prop', 'set_prop'),
}

__all__ = sorted([*list(_EXPORTS.keys()), '__version__'])


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module 'pyggy' has no attribute {name!r}")
    mod_name, attr_name = target
    value = getattr(import_module(mod_name), attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return __all__
