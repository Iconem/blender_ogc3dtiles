"""
tileset/backend.py
------------------
Pluggable traversal backend.  Addon preferences expose a dropdown:

  CESIUM   → cesium-native-python  (github.com/calebbuffa/cesium-native-python)
             Real cesium-native: selection, implicit tiling, b3dm/i3dm/pnts/cmpt,
             Draco/meshopt/KTX2 decoding, LRU tile cache, sqlite HTTP cache.
             Implemented in native_backend.py against the binding's real API.

  PYTHON   → Pure-Python traversal (always available): frustum + distance
             culling, dynamic SSE, REPLACE gating, priority ordering.

  AUTO     → Try CESIUM first, silently fall back to PYTHON.

Both backends are driven by ui/__init__.py; the Python one returns Tile
objects from ``select(view, is_ready)``, the native one returns ``ReadyTile``s
(numpy payload, or a GLB file) through ``pop_ready()`` and render keys through
``update_view(...)``.
"""
from __future__ import annotations

import pathlib
import sys
from enum import Enum
from typing import Callable, NamedTuple

from .traversal import Tile, TilesetTraversal, ViewState


# ── Shared result (legacy, URI based) ─────────────────────────────────────────

class TraversalResult(NamedTuple):
    to_load: list    # content URIs to start fetching
    to_render: list  # content URIs that should be visible
    to_unload: list  # content URIs that can be hidden/removed


class BackendChoice(str, Enum):
    AUTO = "AUTO"
    CESIUM = "CESIUM"
    PYTHON = "PYTHON"


# ── Pure Python backend ───────────────────────────────────────────────────────

class PythonBackend:
    """Self-contained Python traversal — zero external dependencies."""

    name = "Pure Python"

    def __init__(self, max_sse: float = 16.0, max_tiles: int = 200,
                 detail_falloff: float = 600.0, max_dist: float = float("inf"),
                 foveated_cone: float = 0.3, foveated_relaxation: float = 0.0, **_ignored):
        self._traversal = TilesetTraversal(max_sse=max_sse, max_tiles=max_tiles,
                                           detail_falloff=detail_falloff, max_dist=max_dist,
                                           foveated_cone=foveated_cone,
                                           foveated_relaxation=foveated_relaxation)
        self._root = None

    def load_tileset(self, url: str, ion_token: str, options: dict) -> None:
        pass   # tileset.json is fetched by the operator; see set_root()

    def set_root(self, root: Tile) -> None:
        self._root = root
        self._traversal.root = root

    # full API ----------------------------------------------------------------
    def select(self, view: ViewState, is_ready: Callable[[Tile], bool]):
        """→ (load_tiles_by_priority, render_tiles, unload_tiles)"""
        if self._root is None:
            return [], [], []
        return self._traversal.update_view_state(view, is_ready)

    def last_selection(self):
        return self._traversal.last_selection

    # legacy API ---------------------------------------------------------------
    def update_view(self, cam_ecef, screen_height: int, fov_y_rad: float) -> TraversalResult:
        if self._root is None:
            return TraversalResult([], [], [])
        load, render, unload = self._traversal.update_view(cam_ecef, screen_height, fov_y_rad)
        return TraversalResult([t.content_uri for t in load if t.content_uri],
                               [t.content_uri for t in render if t.content_uri],
                               [t.content_uri for t in unload if t.content_uri])

    def tick(self) -> None:
        pass

    def teardown(self) -> None:
        self._root = None

    def set_max_sse(self, v: float) -> None:
        self._traversal.max_sse = v

    def set_max_tiles(self, v: int) -> None:
        self._traversal.max_tiles = v


# ── cesium-native backend (real binding API) ──────────────────────────────────

try:
    from .native_backend import CesiumNativeBackend  # noqa: F401
except Exception as _exc:   # numpy missing etc. — keep the module importable
    CesiumNativeBackend = None  # type: ignore[assignment,misc]
    _native_import_error = _exc
else:
    _native_import_error = None


# ── Availability probe ────────────────────────────────────────────────────────

# Blender 4.2-4.5 bundle MSVC runtime 14.29 in blender.crt and the loader keeps
# the copy already in the process; an extension module built with a newer STL
# (any current wheel with a dynamic CRT) then crashes in its first mutex.
# Wheels with a static CRT import no msvcp140 and are fine anywhere.
OLD_CRT_BLENDER_MAX = (5, 0, 0)        # Blender versions below this ship the 14.29 runtime


def pyd_imports(path, names=(b"MSVCP140.dll", b"VCRUNTIME140.dll")) -> list:
    """Names from ``names`` found in the module's import table (verbatim ASCII
    strings in a PE file; a plain scan is enough and needs no PE parser)."""
    try:
        data = pathlib.Path(path).read_bytes()
    except OSError:
        return []
    low = data.lower()
    return [n.decode() for n in names if n.lower() in low]


def host_crt_too_old() -> bool:
    """True on Windows inside a Blender older than 5.0 (bundled runtime 14.29)."""
    if sys.platform != "win32":
        return False
    try:
        import bpy  # noqa: PLC0415
        return tuple(bpy.app.version) < OLD_CRT_BLENDER_MAX
    except Exception:          # noqa: BLE001 — no bpy (tests)
        return False


# cesium-native-python's import name. The wheels released so far import as ``cesium``; the name is being changed
# upstream (the distribution is cesium-native-python, the maintainer would rather not take a company's bare
# name), so the add-on takes whichever the installed wheel has, the newer names first: an older wheel left in
# site-packages beside a newer one then loses.
BINDING_NAMES = ("cesium_native", "cesna", "cesium")
_binding_name = [None]          # the name that imported, once one has


def import_binding(submodules=()):
    """The binding's top package under whichever import name the installed wheel has, with ``submodules``
    (``"tiles.selection"``...) imported. Raises ModuleNotFoundError (its ``name`` in BINDING_NAMES) when no
    wheel is installed, and whatever the import raised when one is there and does not load."""
    import importlib  # noqa: PLC0415
    missing = None
    for name in ((_binding_name[0],) if _binding_name[0] else BINDING_NAMES):
        try:
            pkg = _import_bundled(name) or importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name != name:
                raise
            missing = exc
            continue
        for sub in submodules:
            importlib.import_module(name + "." + sub)
        _binding_name[0] = name
        return pkg
    raise missing


def _import_bundled(name):
    """In a build that carries the wheel: the binding Blender installed with the extension, even when an older
    one sits earlier on the path. A wheel installed from the preferences of an earlier, Python-only build can
    be in the user's scripts/modules folder (a Blender the user can't write to), which Python searches before
    the extensions' own site-packages; this build has no button to replace it. None when not such a build, when
    the binding is already imported, or when there is no bundled one."""
    if name in sys.modules or not is_packaged():
        return None
    import importlib.machinery  # noqa: PLC0415
    import importlib.util  # noqa: PLC0415
    own = [p for p in sys.path if p.replace("\\", "/").rstrip("/").endswith("site-packages")
           and "/.local/" in p.replace("\\", "/")]
    spec = importlib.machinery.PathFinder.find_spec(name, own) if own else None
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def probe_cesium() -> tuple:
    """(available, status_message) — importability plus the Windows runtime check."""
    if sys.version_info < (3, 11):
        return False, f"Python {sys.version_info.major}.{sys.version_info.minor} — needs 3.11+ (Blender 4.2+)"
    try:
        cesium = import_binding()
        if host_crt_too_old():
            _n = import_binding(("_native",))._native
            dyn = pyd_imports(getattr(_n, "__file__", ""))
            if dyn:
                return False, ("this wheel needs the MSVC runtime " + ", ".join(dyn) +
                               " newer than the one Blender < 5.0 bundles (14.29): use a "
                               "static-CRT wheel or Blender 5.x")
        import_binding(("tiles.selection",))
        ver = getattr(cesium, "__version__", "0.1.0")
        if CesiumNativeBackend is None:
            _retry_native_backend()
        if CesiumNativeBackend is None:
            return False, f"cesium-native-python {ver} found but backend unavailable: {_native_import_error}"
        return True, f"cesium-native-python {ver} ✓"
    except ImportError as exc:
        if isinstance(exc, ModuleNotFoundError) and exc.name in BINDING_NAMES:
            return False, ("Not installed: the wheel bundled with this extension is missing, reinstall the extension"
                           if is_packaged() else "Not installed: use 'Install cesium-native-python library' "
                           "(add-on preferences)")
        _print_import_error_once()
        return False, f"Installed but does not load: {type(exc).__name__}: {exc}"
    except Exception as exc:    # noqa: BLE001
        _print_import_error_once()
        return False, f"Installed but does not load: {type(exc).__name__}: {exc}"


def forget_failed_cesium_import() -> None:
    """Let the next ``import cesium`` try again after a failed one (a wheel installed meanwhile). Once the
    native module has loaded it stays: it registers its submodules (``cesium._native.tiles``...) in
    ``sys.modules`` and can't be loaded twice, so dropping them would break every later import."""
    import importlib  # noqa: PLC0415
    for name in BINDING_NAMES:
        if name + "._native" not in sys.modules:
            for k in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
                del sys.modules[k]
    if not any(name + "._native" in sys.modules for name in BINDING_NAMES):
        _binding_name[0] = None
    importlib.invalidate_caches()


def _retry_native_backend() -> None:
    """The add-on loaded before the wheel was installed: import the native backend now."""
    global CesiumNativeBackend, _native_import_error
    try:
        from .native_backend import CesiumNativeBackend as cls  # noqa: PLC0415
    except Exception as exc:   # noqa: BLE001
        _native_import_error = exc
    else:
        CesiumNativeBackend, _native_import_error = cls, None


def is_packaged() -> bool:
    """A build that carries the cesium-native wheel inside the zip (extensions.blender.org, the per-platform
    release zips): Blender installs the wheel with the extension, and there is no downloader module."""
    import importlib.util  # noqa: PLC0415
    root = __package__.rsplit(".", 1)[0] if __package__ and "." in __package__ else None
    try:
        return root is not None and importlib.util.find_spec(root + ".wheel_install") is None
    except (ImportError, ValueError):
        return False


_import_error_printed = [False]


def _print_import_error_once() -> None:
    """The full traceback of a failed ``import cesium`` in the system console, once per session, so a wheel
    that is there but does not load (missing library, wrong platform, signing) can be diagnosed."""
    if _import_error_printed[0]:
        return
    _import_error_printed[0] = True
    import traceback  # noqa: PLC0415
    print("[3DTiles] cesium-native-python is installed but does not import:")
    traceback.print_exc()
    print("[3DTiles] sys.path:", sys.path)


# ── Factory ───────────────────────────────────────────────────────────────────

def make_backend(choice, max_sse: float = 16.0, max_tiles: int = 200,
                 detail_falloff: float = 600.0, max_dist: float = float("inf"),
                 cache_dir: str | None = None, **kw):
    """AUTO → cesium-native if importable else Python; CESIUM → raises ImportError
    when unavailable; PYTHON → always Python."""
    choice = BackendChoice(choice)

    if choice == BackendChoice.PYTHON:
        print("[3DTiles] Backend: Pure Python")
        return PythonBackend(max_sse=max_sse, max_tiles=max_tiles,
                             detail_falloff=detail_falloff, max_dist=max_dist, **kw)

    ok, msg = probe_cesium()
    if choice == BackendChoice.CESIUM and not ok:
        raise ImportError(f"cesium-native-python is not available: {msg}")
    if ok:
        print("[3DTiles] Backend: cesium-native-python")
        return CesiumNativeBackend(max_sse=max_sse, cache_dir=cache_dir,
                                   max_cached_mb=kw.get("max_cached_mb", 512),
                                   max_simultaneous_loads=kw.get("max_simultaneous_loads", 20),
                                   max_dist=max_dist, detail_falloff=detail_falloff,
                                   direct_mesh=kw.get("direct_mesh", True),
                                   cache_network_files=kw.get("cache_network_files", False),
                                   read_metadata=kw.get("read_metadata", False),
                                   voxel_grids=kw.get("voxel_grids", False),
                                   voxel_exaggeration=kw.get("voxel_exaggeration", 1.0))
    print(f"[3DTiles] Backend: Pure Python (cesium-native unavailable: {msg})")
    return PythonBackend(max_sse=max_sse, max_tiles=max_tiles,
                         detail_falloff=detail_falloff, max_dist=max_dist, **kw)


def get_available_backends() -> list:
    ok, status = probe_cesium()
    cesium_label = "cesium-native-python  ✓" if ok else f"cesium-native  [{status}]"
    return [
        ("AUTO", "Auto", "Use cesium-native if available, else Pure Python"),
        ("CESIUM", cesium_label, "Full cesium-native: implicit tiling, ion, all content types"),
        ("PYTHON", "Pure Python", "No dependencies — always available"),
    ]
