"""Photos with a pose: UTM, the platform's camera model, COLMAP text models."""
import math

import numpy as np

from blender_ogc3dtiles import photo_poses as pp


def test_utm_zone_of_an_epsg_code():
    assert pp.utm_zone("32634") == (34, False)
    assert pp.utm_zone("EPSG:32721") == (21, True)
    assert pp.utm_zone(32631) == (31, False)
    assert pp.utm_zone("2154") is None and pp.utm_zone("32661") is None and pp.utm_zone("") is None


def test_utm_to_lonlat_matches_proj():
    # pyproj 32634 -> 4326 of this point: 21.969642332830254, 32.90154871744107
    lon, lat = pp.utm_to_lonlat(590682.2004727283, 3640789.5460723424, 34)
    assert abs(lon - 21.969642332830254) < 1e-8 and abs(lat - 32.90154871744107) < 1e-8
    lon, lat = pp.utm_to_lonlat(500000.0, 10_000_000.0, 21, south=True)     # the equator on the central meridian
    assert abs(lon + 57.0) < 1e-9 and abs(lat) < 1e-9


def _photo(matrix, vfov=40.0, w=800, h=600, cx=0.0, cy=0.0):
    return {"id": "a", "name": "p", "url": "u", "content_type": "image/jpeg", "date": "1963-01-01T00:00:00.000Z",
            "camera_model": {"matrix": list(np.asarray(matrix, float).T.ravel()), "vFOV": vfov, "width": w,
                             "height": h, "cx": cx, "cy": cy}}


def test_platform_photo_reads_a_column_major_matrix():
    M = np.eye(4)
    M[:3, 3] = (590000.0, 3640000.0, 12.0)
    p = pp.platform_photo(_photo(M))
    assert np.allclose(p["matrix"], M) and p["date"] == "1963-01-01"
    assert abs(p["vfov"] - math.radians(40.0)) < 1e-12
    assert pp.platform_photo({"name": "no pose"}) is None
    assert pp.platform_photos([_photo(M), {"camera_model": None}]) and len(pp.platform_photos([{}, {}])) == 0


def test_to_ecef_keeps_up_and_turns_grid_north_to_true_north():
    M = np.eye(4)                                   # x east, y north, z up: a camera looking straight down
    M[:3, 3] = (590682.2, 3640789.5, 30.0)          # 0.97 degree east of zone 34's central meridian
    E = pp.to_ecef(M, 34)
    lon, lat = pp.utm_to_lonlat(M[0, 3], M[1, 3], 34)
    up = np.array([math.cos(math.radians(lat)) * math.cos(math.radians(lon)),
                   math.cos(math.radians(lat)) * math.sin(math.radians(lon)), math.sin(math.radians(lat))])
    assert np.allclose(E[:3, :3].T @ E[:3, :3], np.eye(3), atol=1e-12)
    assert E[:3, 2] @ up > 1.0 - 1e-9                # the grid's up is the ellipsoid's
    east = np.array([-math.sin(math.radians(lon)), math.cos(math.radians(lon)), 0.0])
    conv = math.degrees(math.atan2(E[:3, 1] @ east, E[:3, 1] @ np.cross(up, east)))
    expect = math.degrees(math.atan(math.tan(math.radians(lon - 21.0)) * math.sin(math.radians(lat))))
    assert abs(conv - expect) < 1e-3 and abs(conv) > 0.5          # grid north leans east of true north here
    assert np.allclose(E[:3, 3], pp.lonlat_to_ecef(lon, lat, 30.0), atol=1e-6)


def test_colmap_model_gives_blender_cameras():
    cams = "# comment\n1 PINHOLE 4000 3000 3200 3300 2100 1400\n2 SIMPLE_RADIAL 800 600 700 400 300 0.01\n"
    imgs = ("1 1 0 0 0 1 2 3 1 a.jpg\n10 20 -1 30 40 -1\n"
            "2 0.7071067811865476 0 0.7071067811865476 0 0 0 0 2 dir/b c.jpg\n\n")
    a, b = pp.colmap_photos(cams, imgs)
    # world to camera R = I, t = (1, 2, 3): the camera is at (-1, -2, -3), looking down the world's +Z
    assert np.allclose(a["matrix"][:3, 3], (-1, -2, -3))
    assert np.allclose(a["matrix"][:3, :3] @ (0, 0, -1), (0, 0, 1))        # Blender's -Z is COLMAP's forward
    assert np.allclose(a["matrix"][:3, :3] @ (0, 1, 0), (0, -1, 0))        # +Y up is COLMAP's -Y
    assert abs(a["vfov"] - 2 * math.atan(3000 / (2 * 3300))) < 1e-12
    assert abs(a["cx"] - (2000 - 2100) / 4000) < 1e-12 and abs(a["cy"] - (1500 - 1400) / 3000) < 1e-12
    assert b["name"] == "dir/b c.jpg" and b["width"] == 800 and b["cx"] == 0.0
    shifted = pp.colmap_photos(cams, imgs, shift=(100.0, 200.0, 5.0))
    assert np.allclose(shifted[0]["matrix"][:3, 3], (99, 198, 2))


def test_lens_and_shift_follow_the_longer_side():
    p = {"vfov": math.radians(40.0), "width": 800, "height": 600, "cx": 0.1, "cy": -0.2}
    lens, sx, sy = pp.lens_and_shift(p)
    hfov = 2 * math.atan(math.tan(math.radians(20.0)) * 800 / 600)
    assert abs(lens - 18.0 / math.tan(hfov / 2)) < 1e-9
    assert abs(sx - 0.1) < 1e-12 and abs(sy - 0.2 * 600 / 800) < 1e-12
    tall = dict(p, width=600, height=800)
    lens, sx, sy = pp.lens_and_shift(tall)
    assert abs(lens - 18.0 / math.tan(math.radians(20.0))) < 1e-9 and abs(sx - 0.1 * 600 / 800) < 1e-12


def test_scene_address_and_pick():
    u = "https://app.iconem.com/#/project/public/27bafa7b-c0ed-481e-8b26-a1f99fb3c0ee/scene/4b899585-10a6-4b00-bf34-d43f4e829f25/map"
    server, kind, project, scene = pp.parse_scene_url(u)
    assert (server, kind) == ("https://app.iconem.com", "public")
    assert pp.scene_api(server, kind, project, scene).endswith(f"/api/project/public/{project}/scene/{scene}")
    assert pp.parse_scene_url("https://example.com/x") is None
    assert pp.pick(list(range(10)), 0) == list(range(10)) and pp.pick(list(range(10)), 5) == [0, 2, 4, 6, 8]


def test_height_offset_is_the_opposite_of_what_the_viewer_moves_google_by():
    scene = lambda **tiles: {"settings": {"tiles": tiles}}                      # noqa: E731
    assert pp.height_offset(scene(google3DTilesOffset=-158)) == 158.0
    assert pp.height_offset(scene(google3DTilesOffset=-158, google3DTilesUseCrsTransform=False)) == 0.0
    for record in ({}, {"settings": None}, scene(), scene(google3DTilesOffset=None), scene(google3DTilesOffset=0)):
        assert pp.height_offset(record) == 0.0


def test_height_offset_falls_back_on_the_one_typed_for_cesium():
    cesium = {"useCesium": True, "offsetCesiumTerrainToPointcloud": 44.5, "autoDetectedOffset": 12}
    assert pp.height_offset({"settings": {"cesium": cesium}}) == 44.5
    assert pp.height_offset({"settings": {"cesium": cesium, "tiles": {"google3DTilesOffset": -158}}}) == 158.0
    assert pp.height_offset({"settings": {"cesium": {**cesium, "useCesium": False}}}) == 0.0
    del cesium["offsetCesiumTerrainToPointcloud"]                               # an automatic one aligns nothing
    assert pp.height_offset({"settings": {"cesium": cesium}}) == 0.0
