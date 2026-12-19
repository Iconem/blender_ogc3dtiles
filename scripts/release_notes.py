"""The text of a GitHub release page: how to install, then what changed in that version.

    python scripts/release_notes.py v0.6.16 Iconem/blender_ogc3dtiles > notes.md

What changed is the version's section of site/content/docs/changelog.md, with its links to the docs made absolute.
Used by .github/workflows/release.yml on every tag; by hand, with `gh release edit <tag> --notes-file notes.md`.
"""
import pathlib
import re
import sys

DOCS = "https://blender-3dtiles.iconem.com"
CHANGELOG = pathlib.Path(__file__).resolve().parent.parent / "site" / "content" / "docs" / "changelog.md"


def changes(version: str, text: str) -> str:
    """The lines under '## <version> (date)', up to the next version."""
    m = re.search(rf"^## {re.escape(version)}\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if m is None:
        return ""
    body = m.group(1).strip()
    body = re.sub(r"\]\((/[^)\s]*)\)", lambda k: f"]({DOCS}{k.group(1)})", body)     # [Labs](/features/labs#x)
    # one line per item: GitHub keeps the line breaks of a release page, the changelog is wrapped at 120
    return re.sub(r"\n[ \t]+(?=\S)", " ", body)


def notes(tag: str, repo: str) -> str:
    version = tag.lstrip("v")
    zip_name = f"ogc_3dtiles_streaming-{version}.zip"
    out = [
        "## Install",
        "",
        "For Blender 4.2 and later (tested on 4.5 LTS, 5.1, 5.2 LTS and 5.3).",
        "",
        "- **With updates, from Blender:** Preferences > Get Extensions > Repositories > + > Add Remote Repository, "
        f"with the URL `https://github.com/{repo}/releases/latest/download/index.json`. Then search *OGC 3D Tiles* "
        "in Get Extensions. On Blender 5.0 and later for Windows x64, Linux x64 and macOS ARM, Blender takes the "
        "zip with the cesium-native backend inside: nothing else to install.",
        f"- **One zip with the backend inside:** `ogc_3dtiles_streaming-{version}-cp313-<platform>.zip` for Blender "
        "5.1 and later, `-cp311-` for Blender 5.0 (Windows x64, Linux x64, macOS ARM). Preferences > Get "
        "Extensions > Install from Disk, and nothing else to install.",
        f"- **The plain zip**, `{zip_name}`, for Blender 4.2 to 4.5 and other platforms (also what the repository "
        "serves there): Install from Disk, then *Install cesium-native-python library* in the add-on's preferences "
        "for the cesium-native backend (recommended).",
        "",
        f"More in the [installation guide]({DOCS}/guide/installation).",
        "",
        "## What changed",
        "",
        changes(version, CHANGELOG.read_text(encoding="utf-8")) or
        f"See the [changelog]({DOCS}/changelog).",
        "",
        f"Every version: [changelog]({DOCS}/changelog).",
    ]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(notes(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "Iconem/blender_ogc3dtiles"))
