"""Panoramic cameras: the cube faces that cover them and their resolution."""
import math
from types import SimpleNamespace

from blender_ogc3dtiles.camera import panorama_faces


def _cam(ptype, **kw):
    base = dict(panorama_type=ptype, longitude_min=-math.pi, longitude_max=math.pi,
                fisheye_fov=math.pi)
    base.update(kw)
    return SimpleNamespace(**base)


def test_equirectangular_quarter_width_per_face():
    px, faces = panorama_faces(_cam("EQUIRECTANGULAR", latitude_min=-math.pi / 2,
                                    latitude_max=math.pi / 2), 4096, 2048)
    assert px == 1024 and len(faces) == 6


def test_square_equirectangular_uses_its_finer_height():
    px, _faces = panorama_faces(_cam("EQUIRECTANGULAR", latitude_min=-math.pi / 2,
                                     latitude_max=math.pi / 2), 1920, 1920)
    assert px == 960


def test_partial_longitude_range_raises_the_resolution():
    px, _faces = panorama_faces(_cam("EQUIRECTANGULAR", longitude_min=-math.pi / 2,
                                     longitude_max=math.pi / 2, latitude_min=-math.pi / 2,
                                     latitude_max=math.pi / 2), 4096, 2048)
    assert px == 2048


def test_fisheye_drops_faces_outside_its_field():
    px, faces = panorama_faces(_cam("FISHEYE_EQUIDISTANT"), 2048, 2048)
    assert px == 1024
    assert len(faces) == 5 and ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)) not in faces   # no back face
    _px, wide = panorama_faces(_cam("FISHEYE_EQUISOLID", fisheye_fov=2 * math.pi), 2048, 2048)
    assert len(wide) == 6


def _cyl(u, v=1.0, radius=1.0, **kw):
    return _cam("CENTRAL_CYLINDRICAL", central_cylindrical_range_u_min=-u / 2, central_cylindrical_range_u_max=u / 2,
                central_cylindrical_range_v_min=-v, central_cylindrical_range_v_max=v,
                central_cylindrical_radius=radius, **kw)


def test_cylindrical_reads_its_own_range():
    # 130 degrees over 4096 px, not the equirectangular 360 the camera does not use
    px, faces = panorama_faces(_cyl(math.radians(130), v=0.3), 4096, 512)
    assert px == round(4096 / math.radians(130) * math.pi / 2)
    assert faces == [((0.0, 0.0, -1.0), (0.0, 1.0, 0.0)), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
                     ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0))]                    # front, right, left


def test_cylindrical_faces_and_radius():
    assert len(panorama_faces(_cyl(math.radians(60), v=0.3), 2048, 512)[1]) == 1       # front only
    assert len(panorama_faces(_cyl(2 * math.pi, v=0.3), 2048, 512)[1]) == 4            # all around, no top or bottom
    assert len(panorama_faces(_cyl(2 * math.pi, v=3.0), 2048, 512)[1]) == 6
    assert len(panorama_faces(_cyl(2 * math.pi, v=3.0, radius=10.0), 2048, 512)[1]) == 4   # heights over the radius
    # a tall narrow image: the height gives more pixels per radian than the width
    px, _f = panorama_faces(_cyl(math.pi, v=0.5), 1000, 4000)
    assert px == round(4000 / 1.0 * math.pi / 2)
