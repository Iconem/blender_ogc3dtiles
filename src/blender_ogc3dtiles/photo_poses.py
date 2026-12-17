"""photo_poses.py — photos with a known pose, read into one form  (no bpy).

A photo with a pose is what a photogrammetry project keeps of each picture: where the camera was, where it
looked, its field of view. Two sources are read here, into the same dict per photo:

* an Iconem platform scene (app.iconem.com): each media has a ``camera_model`` whose ``matrix`` is the camera's
  world matrix (three.js, column-major) in the scene's projected CRS, a vertical field of view in degrees and a
  view offset (``cx``, ``cy``, fractions of the width and height);
* a COLMAP text model (``cameras.txt``, ``images.txt``), in a projected CRS or in a frame of its own.

A photo: ``{"name", "matrix" (4x4, camera to its frame), "vfov" (radians), "width", "height", "cx", "cy",
"id", "image" (a path or URL, may be absent), "date", "credits"}``. The camera looks down its -Z with +Y up,
like a Blender camera. ``cx``, ``cy`` are the platform's: the view is moved by that fraction of the picture to
the right and down.

``to_ecef`` turns such a matrix in a UTM zone into one in ECEF: the camera's axes are carried through the
projection one metre at a time, which takes the grid's convergence and scale with them.
"""
from __future__ import annotations

import math
import re

import numpy as np

_A, _F = 6_378_137.0, 1.0 / 298.257223563
_K0 = 0.9996
MAX_PAGE = 100                # the platform refuses a longer page


# ── UTM ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def utm_zone(code) -> tuple | None:
    """(zone, south) of an EPSG code of WGS 84 / UTM (326xx north, 327xx south), None for any other."""
    m = re.fullmatch(r"(?:EPSG:)?(32[67])(\d\d)", str(code).strip().upper())
    if not m or not 1 <= int(m[2]) <= 60:
        return None
    return int(m[2]), m[1] == "327"


def utm_to_lonlat(e, n, zone: int, south: bool = False):
    """(lon, lat) in degrees of UTM eastings and northings (arrays or numbers): Krüger's series, under a
    millimetre inside a zone."""
    e, n = np.asarray(e, np.float64), np.asarray(n, np.float64)
    f = _F
    n1 = f / (2.0 - f)
    A = _A / (1.0 + n1) * (1.0 + n1 ** 2 / 4.0 + n1 ** 4 / 64.0)
    b1 = n1 / 2 - 2 * n1 ** 2 / 3 + 37 * n1 ** 3 / 96
    b2 = n1 ** 2 / 48 + n1 ** 3 / 15
    b3 = 17 * n1 ** 3 / 480
    d1 = 2 * n1 - 2 * n1 ** 2 / 3 - 2 * n1 ** 3
    d2 = 7 * n1 ** 2 / 3 - 8 * n1 ** 3 / 5
    d3 = 56 * n1 ** 3 / 15
    xi = (n - (10_000_000.0 if south else 0.0)) / (_K0 * A)
    eta = (e - 500_000.0) / (_K0 * A)
    xi1, eta1 = xi, eta
    for j, b in enumerate((b1, b2, b3), 1):
        xi1 = xi1 - b * np.sin(2 * j * xi) * np.cosh(2 * j * eta)
        eta1 = eta1 - b * np.cos(2 * j * xi) * np.sinh(2 * j * eta)
    chi = np.arcsin(np.sin(xi1) / np.cosh(eta1))
    lat = chi + d1 * np.sin(2 * chi) + d2 * np.sin(4 * chi) + d3 * np.sin(6 * chi)
    lon = math.radians(zone * 6 - 183) + np.arctan2(np.sinh(eta1), np.cos(xi1))
    return np.degrees(lon), np.degrees(lat)


def lonlat_to_ecef(lon, lat, h):
    lon, lat, h = np.radians(lon), np.radians(lat), np.asarray(h, np.float64)
    e2 = _F * (2.0 - _F)
    N = _A / np.sqrt(1.0 - e2 * np.sin(lat) ** 2)
    return np.stack([(N + h) * np.cos(lat) * np.cos(lon), (N + h) * np.cos(lat) * np.sin(lon),
                     (N * (1.0 - e2) + h) * np.sin(lat)], axis=-1)


def to_ecef(matrix, zone: int, south: bool = False) -> np.ndarray:
    """A camera-to-UTM matrix (easting, northing, height) as a camera-to-ECEF matrix with unit axes."""
    M = np.asarray(matrix, np.float64)
    p = M[:3, 3]
    pts = np.vstack([p, p + np.eye(3)])                       # the place, and a metre east, north and up of it
    lon, lat = utm_to_lonlat(pts[:, 0], pts[:, 1], zone, south)
    X = lonlat_to_ecef(lon, lat, pts[:, 2])
    J = (X[1:] - X[0]).T                                      # grid axes in ECEF: grid north is not true north
    u, _s, vt = np.linalg.svd(J)
    R = (u @ vt) @ M[:3, :3]
    u, _s, vt = np.linalg.svd(R)                              # nearest rotation: the photo's own scale is dropped
    R = u @ vt
    if np.linalg.det(R) < 0:
        R = u @ np.diag([1.0, 1.0, -1.0]) @ vt
    out = np.eye(4)
    out[:3, :3], out[:3, 3] = R, X[0]
    return out


# ── Iconem platform ─────────────────────────────────────────────────────────────────────────────────────────────
_UUID = r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}"
_SCENE = re.compile(r"project/(?:(public|shared|linked|owned)/)?(" + _UUID + r")/scene/(" + _UUID + ")")


def parse_scene_url(url: str):
    """(server, type, project id, scene id) of a platform scene address, None when it is not one. The address is
    the one the browser shows on a scene of a public project."""
    m = _SCENE.search(url or "")
    if not m:
        return None
    host = re.match(r"https?://[^/#]+", url.strip())
    return (host[0] if host else "https://app.iconem.com"), m[1] or "public", m[2], m[3]


def scene_api(server: str, kind: str, project: str, scene: str) -> str:
    return f"{server}/api/project/{kind}/{project}/scene/{scene}"


def media_page_url(api: str, offset: int, limit: int = MAX_PAGE) -> str:
    return f"{api}/media?limit={int(limit)}&offset={int(offset)}&orderBy=name&order=asc"


def platform_photo(media: dict):
    """A photo of a platform media record, None when it has no camera model."""
    cm = media.get("camera_model") or {}
    m = cm.get("matrix")
    if not m or len(m) != 16 or not cm.get("vFOV") or not cm.get("width") or not cm.get("height"):
        return None
    M = np.asarray(m, np.float64).reshape(4, 4).T             # column-major, as three.js keeps its elements
    if not np.isfinite(M).all() or abs(np.linalg.det(M[:3, :3])) < 1e-12:
        return None
    return {"name": str(media.get("name") or media.get("id") or "photo"), "matrix": M,
            "vfov": math.radians(float(cm["vFOV"])), "width": int(cm["width"]), "height": int(cm["height"]),
            "cx": float(cm.get("cx") or 0.0), "cy": float(cm.get("cy") or 0.0), "id": str(media.get("id") or ""),
            "image": media.get("url") or "", "content_type": media.get("content_type") or "",
            "date": str(media.get("date") or "")[:10], "credits": str(media.get("credits") or "")}


def platform_photos(medias) -> list:
    return [p for p in map(platform_photo, medias or ()) if p is not None]


# ── COLMAP text model ───────────────────────────────────────────────────────────────────────────────────────────
# parameters before the principal point, by camera model: f, or fx fy
_COLMAP_FOCALS = {"SIMPLE_PINHOLE": 1, "SIMPLE_RADIAL": 1, "RADIAL": 1, "SIMPLE_RADIAL_FISHEYE": 1,
                  "RADIAL_FISHEYE": 1, "PINHOLE": 2, "OPENCV": 2, "OPENCV_FISHEYE": 2, "FULL_OPENCV": 2,
                  "FOV": 2, "THIN_PRISM_FISHEYE": 2}


def _lines(text: str):
    return [ln for ln in (raw.strip() for raw in text.splitlines()) if ln and not ln.startswith("#")]


def colmap_cameras(text: str) -> dict:
    """``cameras.txt``: camera id -> (width, height, fy, cx, cy). Lens distortion is not kept."""
    out = {}
    for ln in _lines(text):
        t = ln.split()
        nf = _COLMAP_FOCALS.get(t[1])
        if nf is None or len(t) < 4 + nf + 2:
            continue
        w, h = int(t[2]), int(t[3])
        par = [float(v) for v in t[4:]]
        out[int(t[0])] = (w, h, par[nf - 1], par[nf], par[nf + 1])
    return out


def _quat(w, x, y, z) -> np.ndarray:
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


_FLIP = np.diag([1.0, -1.0, -1.0])        # COLMAP's camera looks down +Z with +Y down


def colmap_photos(cameras_txt: str, images_txt: str, shift=None) -> list:
    """The photos of a COLMAP text model, in the model's frame. ``shift``: three numbers taken away from the
    model's coordinates when it was written (the platform's ``shift.txt`` holds what it added: pass its
    opposite)."""
    cams = colmap_cameras(cameras_txt)
    out = []
    for ln in _lines(images_txt):
        t = ln.split()
        if len(t) < 10 or not re.fullmatch(r"\d+", t[0]) or not re.fullmatch(r"\d+", t[8]):
            continue                                          # the line of 2D points under each image
        try:
            q = [float(v) for v in t[1:5]]
            tr = np.array([float(v) for v in t[5:8]])
        except ValueError:
            continue
        cam = cams.get(int(t[8]))
        if cam is None:
            continue
        w, h, fy, cx, cy = cam
        R = _quat(*q)                                         # world to camera
        M = np.eye(4)
        M[:3, :3] = R.T @ _FLIP
        M[:3, 3] = -R.T @ tr
        if shift is not None:
            M[:3, 3] += np.asarray(shift, np.float64)
        name = " ".join(t[9:])
        out.append({"name": name, "matrix": M, "vfov": 2.0 * math.atan(h / (2.0 * fy)), "width": w, "height": h,
                    "cx": (w / 2.0 - cx) / w, "cy": (h / 2.0 - cy) / h, "id": t[0], "image": name,
                    "content_type": "", "date": "", "credits": ""})
    return out


# ── for Blender ─────────────────────────────────────────────────────────────────────────────────────────────────
def lens_and_shift(photo: dict, sensor: float = 36.0) -> tuple:
    """(focal length in mm, shift_x, shift_y) of a Blender camera with sensor fit Auto and that sensor width:
    the picture's longer side fills the sensor, and a shift of 1 is that side."""
    w, h = photo["width"], photo["height"]
    t = math.tan(photo["vfov"] / 2.0)
    longer = max(w, h)
    lens = sensor / (2.0 * t * longer / h)
    return lens, photo["cx"] * w / longer, -photo["cy"] * h / longer


def pick(photos: list, limit: int) -> list:
    """At most ``limit`` photos, evenly spread over the list (0: all)."""
    n = len(photos)
    if limit <= 0 or n <= limit:
        return list(photos)
    return [photos[int(i * n / limit)] for i in range(limit)]


def height_offset(record: dict) -> float:
    """Metres to raise a platform scene by, for it to meet Google 3D Tiles and every tileset at its true height.
    The platform stores the other way round, how far its viewer raises Google's tiles to meet the scene, and
    3dtiled's tilesets of tilesets apply it to the scene's datasets with the same change of sign. Without one, the
    offset typed for the viewer's Cesium mode, which moves the scene itself (3dtiled's order too).

    A dataset's own matrix (``settings.shift``, the other half of what 3dtiled applies) has no part here: it puts
    the dataset in the scene's frame, and the photos were placed in that frame."""
    def number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and bool(np.isfinite(v))

    settings = record.get("settings") or {}
    tiles = settings.get("tiles") or {}
    off = tiles.get("google3DTilesOffset")
    if number(off) and off and tiles.get("google3DTilesUseCrsTransform") is not False:
        return -float(off)
    cesium = settings.get("cesium") or {}
    typed = cesium.get("offsetCesiumTerrainToPointcloud")
    return float(typed) if cesium.get("useCesium") and number(typed) else 0.0
