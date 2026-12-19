"""index.json of a release (scripts/build_repo_index.py): the plain zip listed for what the zips with a wheel leave out."""
import importlib.util
import pathlib

_SRC = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "build_repo_index.py"
_spec = importlib.util.spec_from_file_location("build_repo_index", _SRC)
bri = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bri)

PLAIN = {"id": "x", "version": "1.0.0", "blender_version_min": "4.2.0", "archive_url": "./x-1.0.0.zip"}
WITH_WHEEL = ("windows-x64", "linux-x64", "macos-arm64")


def _wheel(lo, hi=None):
    out = []
    for p in WITH_WHEEL:
        e = {"id": "x", "version": "1.0.0", "blender_version_min": lo, "platforms": [p], "archive_url": f"./x-{lo}-{p}.zip"}
        if hi:
            e["blender_version_max"] = hi
        out.append(e)
    return out


def _fits(e, version, platform):
    v = tuple(int(x) for x in version.split("."))
    lo = tuple(int(x) for x in e["blender_version_min"].split("."))
    hi = tuple(int(x) for x in e["blender_version_max"].split(".")) if "blender_version_max" in e else (999,)
    return lo <= v < hi and platform in e.get("platforms", bri.PLATFORMS)


def test_alone_the_plain_zip_is_listed_as_it_is():
    assert bri.plain_entries(PLAIN, []) == [PLAIN]


def test_every_blender_and_platform_gets_exactly_one_zip():
    wheel = _wheel("5.0.0", "5.1.0") + _wheel("5.1.0")
    entries = wheel + bri.plain_entries(PLAIN, wheel)
    assert len(entries) == 9
    for version in ("4.2.0", "4.5.2", "5.0.0", "5.0.1", "5.1.0", "5.3.0", "6.0.0"):
        for platform in bri.PLATFORMS:
            fit = [e for e in entries if _fits(e, version, platform)]
            assert len(fit) == 1, (version, platform, fit)
            wheel_inside = fit[0]["archive_url"] != PLAIN["archive_url"]
            assert wheel_inside == (version >= "5.0.0" and platform in WITH_WHEEL)
    assert not [e for e in entries if _fits(e, "4.1.0", "windows-x64")]


def test_one_set_of_zips_with_a_wheel():
    wheel = _wheel("5.1.0")
    entries = wheel + bri.plain_entries(PLAIN, wheel)
    for version, platform, inside in (("5.0.0", "windows-x64", False), ("5.2.0", "windows-x64", True),
                                      ("5.2.0", "macos-x64", False)):
        fit = [e for e in entries if _fits(e, version, platform)]
        assert len(fit) == 1 and (fit[0]["archive_url"] != PLAIN["archive_url"]) == inside
