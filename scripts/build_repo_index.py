"""index.json of a release: what makes it a repository Blender reads, for installs and updates from Blender.

    python scripts/build_repo_index.py --blender /path/to/blender --zips dist/all [--out index.json]

``--zips`` holds the release's zips: the plain one (<id>-<version>.zip) and, when they were built, the ones with
the cesium-native wheel inside (<id>-<version>-<python>-<platform>.zip, scripts/build_platform_zips.py). Blender
allows several entries for one extension as long as no two fit the same Blender: it offers each user the one whose
platform and Blender version match theirs. So the index lists

* each zip with the wheel inside, for its platform and its Blender versions (its manifest says which), and
* the plain zip for everything else: once for the Blender versions before the first zip with a wheel, and once
  for each of their version ranges, on the platforms that have no wheel there.

The plain zip is one file listed several times: the entries differ by ``blender_version_min``, ``blender_version_max``
and ``platforms`` only, which Blender reads from the index to choose; the zip's own manifest accepts all of them.
Without zips with a wheel the index is the plain zip alone, as `blender --command extension server-generate`
writes it.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import tempfile

# every platform Blender names (a build for one that Blender does not ship can still be made by hand)
PLATFORMS = ("windows-x64", "windows-arm64", "linux-x64", "linux-arm64", "macos-arm64", "macos-x64")
WHEEL_ZIP = re.compile(r"-cp\d+-[a-z]+_[a-z0-9]+\.zip$")


def _version(text):
    return tuple(int(x) for x in text.split("."))


def _generate(blender: str, zips) -> list:
    """The entries `server-generate` writes for these zips (it checks that no two overlap)."""
    with tempfile.TemporaryDirectory() as tmp:
        for z in zips:
            shutil.copy2(z, tmp)
        subprocess.run([blender, "-b", "--command", "extension", "server-generate", "--repo-dir", tmp], check=True)
        return json.loads((pathlib.Path(tmp) / "index.json").read_text(encoding="utf-8"))


def plain_entries(plain: dict, wheel: list) -> list:
    """The plain zip's entries beside the ``wheel`` ones: every Blender and platform that those leave out."""
    if not wheel:
        return [plain]
    floor = plain.get("blender_version_min", "4.2.0")
    ranges = {}                                      # (min, max or None) -> platforms with a wheel there
    for e in wheel:
        ranges.setdefault((e["blender_version_min"], e.get("blender_version_max")), set()).update(e["platforms"])
    ordered = sorted(ranges, key=lambda r: _version(r[0]))
    out = []

    def entry(lo, hi, platforms=None):
        e = {k: v for k, v in plain.items() if k not in ("blender_version_max", "platforms")}
        e["blender_version_min"] = lo
        if hi is not None:
            e["blender_version_max"] = hi            # exclusive
        if platforms is not None:
            e["platforms"] = platforms
        out.append(e)

    if _version(floor) < _version(ordered[0][0]):
        entry(floor, ordered[0][0])
    for k, (lo, hi) in enumerate(ordered):
        nxt = ordered[k + 1][0] if k + 1 < len(ordered) else None
        if hi is None and nxt is not None:
            raise SystemExit(f"zips with a wheel overlap: {lo}+ and {nxt}+")
        rest = [p for p in PLATFORMS if p not in ranges[(lo, hi)]]
        if rest:
            entry(lo, hi, rest)
        if hi is not None and (nxt is None or _version(hi) < _version(nxt)):
            entry(hi, nxt)                           # a gap between two ranges, or after the last
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--blender", required=True)
    ap.add_argument("--zips", required=True, help="folder with the release's zips")
    ap.add_argument("--out", default="index.json")
    a = ap.parse_args()
    zips = sorted(pathlib.Path(a.zips).glob("*.zip"))
    wheel_zips = [z for z in zips if WHEEL_ZIP.search(z.name)]
    plain_zips = [z for z in zips if z not in wheel_zips]
    if len(plain_zips) != 1:
        raise SystemExit(f"expected one plain zip in {a.zips}, found {[z.name for z in plain_zips]}")
    index = _generate(a.blender, plain_zips)
    wheel = _generate(a.blender, wheel_zips)["data"] if wheel_zips else []
    index["data"] = wheel + plain_entries(index["data"][0], wheel)
    pathlib.Path(a.out).write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8", newline="\n")
    for e in index["data"]:
        print(f'{e["archive_url"]:62s} Blender {e["blender_version_min"]} to {e.get("blender_version_max", "any")}'
              f'  {", ".join(e.get("platforms", ["every platform"]))}')


if __name__ == "__main__":
    main()
