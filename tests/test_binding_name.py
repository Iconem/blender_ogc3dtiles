"""The binding is imported under whichever name the installed wheel has (backend.import_binding), the wheel is
picked whatever its distribution is called, and the binding's request pool and one-hold hand-over are used
only when the wheel has them."""
import sys
import types

import pytest

sys.modules.setdefault("bpy", types.SimpleNamespace(app=types.SimpleNamespace(version=(4, 5, 2))))
from blender_ogc3dtiles.tileset import backend  # noqa: E402
from blender_ogc3dtiles.tileset import native_backend as nb  # noqa: E402


def _package(root, name):
    (root / name / "tiles").mkdir(parents=True)
    (root / name / "__init__.py").write_text("NAME = %r\n" % name)
    (root / name / "tiles" / "__init__.py").write_text("")
    (root / name / "tiles" / "selection.py").write_text("LOADED = True\n")


@pytest.fixture()
def names(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(backend, "BINDING_NAMES", ("zz3d_new", "zz3d_mid", "zz3d_old"))
    monkeypatch.setattr(backend, "_binding_name", [None])
    yield tmp_path
    for k in [k for k in sys.modules if k.startswith("zz3d_")]:
        del sys.modules[k]


def test_no_wheel(names):
    with pytest.raises(ModuleNotFoundError) as e:
        backend.import_binding()
    assert e.value.name in backend.BINDING_NAMES


def test_the_older_name_alone(names):
    _package(names, "zz3d_old")
    pkg = backend.import_binding(("tiles.selection",))
    assert pkg.NAME == "zz3d_old" and pkg.tiles.selection.LOADED
    assert backend._binding_name[0] == "zz3d_old"


def test_a_newer_name_wins_over_a_wheel_left_behind(names):
    _package(names, "zz3d_old")
    _package(names, "zz3d_mid")
    assert backend.import_binding().NAME == "zz3d_mid"
    _package(names, "zz3d_new")                 # installed later: the name that imported is kept for the session
    assert backend.import_binding().NAME == "zz3d_mid"


def test_a_wheel_that_does_not_load_is_not_skipped(names):
    (names / "zz3d_new").mkdir()
    (names / "zz3d_new" / "__init__.py").write_text("import zz3d_missing_dependency\n")
    _package(names, "zz3d_old")
    with pytest.raises(ModuleNotFoundError) as e:
        backend.import_binding()
    assert e.value.name == "zz3d_missing_dependency"


def test_forget_lets_a_later_install_in(names):
    with pytest.raises(ModuleNotFoundError):
        backend.import_binding()
    _package(names, "zz3d_new")
    backend.forget_failed_cesium_import()
    assert backend.import_binding().NAME == "zz3d_new"


def test_the_real_names():
    assert backend.BINDING_NAMES[-1] == "cesium"            # the wheels released so far


def test_wheel_picked_under_either_distribution_name():
    from blender_ogc3dtiles.wheel_install import pick_wheel
    for dist in ("cesium_python", "cesium_native_python"):
        assets = ["%s-0.1.0-cp313-cp313-%s.whl" % (dist, tag)
                  for tag in ("manylinux_2_28_x86_64", "win_amd64", "macosx_12_0_arm64")]
        assert pick_wheel(assets, "cp313", ("win_amd64",)) == assets[1]


class _Old:
    def load_tiles(self):
        """load_tiles(self: Tileset) -> None"""


class _New:
    def load_tiles(self, keep_gil=True):
        """load_tiles(self: Tileset, keep_gil: bool = True) -> None"""


def test_keep_gil_only_where_the_wheel_takes_it():
    assert nb._keeps_gil(_New()) and not nb._keeps_gil(_Old()) and not nb._keeps_gil(object())


def test_requests_in_flight(monkeypatch):
    monkeypatch.setattr(nb, "_POOLS", [])
    assert nb.requests_in_flight() is None
    pool = types.SimpleNamespace(active_requests=7, queued_requests=3)
    monkeypatch.setattr(nb, "_POOLS", [pool, types.SimpleNamespace(active_requests=1, queued_requests=0)])
    assert nb.requests_in_flight() == (8, 3)
