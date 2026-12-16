"""photo_cameras.py — photos with a known pose as Blender cameras  (beta).

The photos of a photogrammetry project, each as a camera where it was taken: an Iconem platform scene
(app.iconem.com, public projects) or a COLMAP text model. ``photo_poses`` reads both; this file makes the
objects.

In the scene: one collection ``Photos · <name>`` with one Empty and the cameras under it. The Empty is the
east-north-up frame at the first photo, parented to the Globe, so the cameras keep small coordinates and follow
Globe Navigation and a re-anchor; ``sync`` puts it back on the Earth when the scene origin moves another way.
A model with no CRS has no place on the Earth: its Empty sits at the Blender origin, to be moved by hand.

A camera carries what is needed to fetch its picture later (ids, never a signed address): Look Through Photo
makes it the scene camera, sets the render size to the picture's and shows the picture in the camera view.
Off by default: Preferences, Beta features. The panel is in the sidebar's Labs tab, with Phases.
"""
from __future__ import annotations

import json
import os

import bpy
import numpy as np
from bpy.props import BoolProperty, IntProperty, StringProperty
from bpy.types import Operator, Panel

from . import photo_poses

SET = "ogc3d_photos"                  # on the Empty of a set: True
ANCHOR = "ogc3d_photos_anchor"        # ECEF of the set's frame (the first photo)
MARK = "ogc3d_photos_origin"          # the scene origin the Empty was placed for
SOURCE = "ogc3d_photos_source"        # the platform scene's API address, or the COLMAP folder
PHOTO = "ogc3d_photo_id"              # on a camera: the media id (platform) or the image's name (COLMAP)
SIZE = "ogc3d_photo_size"             # on a camera: (width, height) of the picture
PREFIX = "Photos · "
MAX_RENDER = 2048                     # Look Through Photo: the longer side of the render, in pixels, at most


def _mx(a):
    from mathutils import Matrix
    return Matrix(np.asarray(a, dtype=np.float64).tolist())


def _get_json(url: str):
    from .io import http_get
    return json.loads(http_get(url, {"Accept": "application/json"}).decode("utf-8"))


def fetch_platform(api: str, limit: int) -> tuple:
    """(scene record, photos, how many photos the scene holds) of a platform scene; at most about ``limit`` photos, spread over the scene's list
    (0: all). A scene can hold tens of thousands: past twenty pages only evenly spaced pages are asked for."""
    scene = _get_json(api)
    first = _get_json(photo_poses.media_page_url(api, 0, 1))
    count = int(first.get("count") or 0)
    page = photo_poses.MAX_PAGE
    medias = []
    if limit <= 0 or count <= 20 * page:
        for off in range(0, count, page):
            medias += _get_json(photo_poses.media_page_url(api, off, page)).get("medias") or []
    else:
        per = 50
        pages = max(1, -(-limit // per))
        for i in range(pages):
            off = int(i * (count - per) / max(pages - 1, 1))
            medias += _get_json(photo_poses.media_page_url(api, off, per)).get("medias") or []
    return scene, photo_poses.pick(photo_poses.platform_photos(medias), limit), count


def _origin_frame(scene):
    from .tileset.origin import origin_lla
    props = scene.ogc3dtiles
    return tuple(float(v) for v in origin_lla(props)) if props.origin_valid else None


def _place(empty, frame) -> None:
    from .dataset_empties import base_matrix
    empty.matrix_parent_inverse = _mx(np.eye(4))
    empty.matrix_basis = _mx(base_matrix(frame, tuple(empty[ANCHOR])))
    empty[MARK] = list(frame)


def sync(scene) -> None:
    """Photo sets back on the Earth after the scene origin moved (a search, the fields, a first tileset). Called
    on every stream tick: it writes only a change. A re-anchor moves the Globe and the origin together, and a
    set parented to the Globe is then already right: placed again, it gets the same matrix."""
    sets = [c for c in bpy.data.collections if c.name.startswith(PREFIX)]     # a few collections, not every tile
    frame = _origin_frame(scene) if sets else None
    if frame is None:
        return
    for c in sets:
        o = c.objects.get(c.name)                    # the set's Empty is named like its collection
        if o is None or not o.get(SET) or ANCHOR not in o:
            continue
        try:
            old = tuple(float(v) for v in o[MARK])
        except Exception:                            # noqa: BLE001
            old = None
        if old != frame:
            _place(o, frame)


def build(context, photos: list, name: str, source: str, zone=None) -> tuple:
    """Make the collection, the Empty and one camera per photo. ``zone`` = (UTM zone, south): the photos are on
    the Earth; None: in a frame of their own. Returns (Empty, cameras)."""
    scene = context.scene
    props = scene.ogc3dtiles
    coll = bpy.data.collections.new(PREFIX + name)
    scene.collection.children.link(coll)
    empty = bpy.data.objects.new(coll.name, None)    # found again by the collection's name (sync)
    empty.empty_display_type = "PLAIN_AXES"
    empty[SET] = True
    empty[SOURCE] = source
    coll.objects.link(empty)
    if zone is not None:
        mats = [photo_poses.to_ecef(p["matrix"], *zone) for p in photos]
        anchor = mats[0][:3, 3]
        from .tileset.traversal import ecef_to_geodetic
        from .tileset.native_backend import enu_from_ecef_matrix
        lat, lon, h = ecef_to_geodetic(*(float(v) for v in anchor))
        if not props.origin_valid:                   # nothing placed yet: the scene origin goes to the photos
            from .tileset.origin import set_origin
            set_origin(props, lat, lon, h)
            props.origin_valid = True
        to_set = enu_from_ecef_matrix(lat, lon, h)   # ECEF to the set's frame
        mats = [to_set @ m for m in mats]
        empty[ANCHOR] = [float(v) for v in anchor]
        from . import globe_nav
        g = globe_nav.globe(create_in=scene)
        if g is not None:
            empty.parent = g
        _place(empty, _origin_frame(scene))
    else:
        mats = [np.asarray(p["matrix"], np.float64) for p in photos]
    cams = []
    spread = np.ptp(np.array([m[:3, 3] for m in mats]), axis=0).max() if len(mats) > 1 else 10.0
    size = float(np.clip(spread / 60.0, 0.2, 5.0))
    for p, m in zip(photos, mats):
        data = bpy.data.cameras.new(p["name"])
        data.sensor_fit, data.sensor_width = "AUTO", 36.0
        data.lens, data.shift_x, data.shift_y = photo_poses.lens_and_shift(p)
        data.display_size = size
        data.clip_start, data.clip_end = 0.1, 100000.0
        o = bpy.data.objects.new(p["name"], data)
        o.parent = empty
        o.matrix_basis = _mx(m)
        o[PHOTO] = p["id"]
        o[SIZE] = [int(p["width"]), int(p["height"])]
        for key in ("date", "credits"):
            if p.get(key):
                o["photo_" + key] = p[key]
        coll.objects.link(o)
        cams.append(o)
    return empty, cams


def _image_of(cam, cache_dir: str):
    """The picture of a photo camera as a file on disk, fetched when it is not there yet. None when its set no
    longer says where it came from."""
    from .io import http_get
    empty = cam.parent
    source = str(empty.get(SOURCE) or "") if empty is not None else ""
    pid = str(cam.get(PHOTO) or "")
    if not source or not pid:
        return None
    if not source.startswith("http"):                # a COLMAP folder: images/ beside the model, or the folder
        for sub in ("images", "", os.pardir, os.path.join(os.pardir, "images")):
            path = os.path.normpath(os.path.join(source, sub, pid))
            if os.path.isfile(path):
                return path
        return None
    folder = os.path.join(cache_dir, "photos")
    os.makedirs(folder, exist_ok=True)
    for ext in (".jpg", ".png", ".webp", ".tif"):
        path = os.path.join(folder, pid + ext)
        if os.path.isfile(path):
            return path
    media = _get_json(f"{source}/media/{pid}")       # a fresh signed address: they last a day
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/tiff": ".tif"}.get(
        str(media.get("content_type") or ""), ".jpg")
    path = os.path.join(folder, pid + ext)
    data = http_get(media["url"])
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
    return path


def cameras() -> list:
    """Every imported photo camera, in all the sets of the file."""
    return [o for c in bpy.data.collections if c.name.startswith(PREFIX)
            for o in c.objects if o.type == "CAMERA" and PHOTO in o]


def apply_settings(scene, cams=None) -> None:
    """Show Pictures, Opacity and Depth of the panel on every photo camera. Fetches nothing."""
    props = scene.ogc3dtiles
    for o in cameras() if cams is None else cams:
        o.data.show_background_images = props.photo_show
        for bg in o.data.background_images:
            bg.alpha, bg.display_depth = props.photo_alpha, props.photo_depth


def load_picture(scene, cam) -> str:
    """The picture of ``cam`` as its background image, fetched when the cache folder does not have it; "" or what
    went wrong. The image stays a file of the cache folder, it is not packed in the .blend. Background images
    added by hand are left there."""
    try:
        from .io import default_cache_dir
        path = _image_of(cam, default_cache_dir())
        if path is None:
            return "the picture was not found"
        img = bpy.data.images.load(path, check_existing=True)
    except Exception as exc:                         # noqa: BLE001
        return f"the picture could not be fetched: {exc}"
    bgs = cam.data.background_images
    if not any(bg.image == img for bg in bgs):
        bg = bgs.new()
        bg.image, bg.frame_method = img, "STRETCH"
    apply_settings(scene, [cam])
    return ""


def look_through(context, cam) -> str:
    """``cam`` becomes the scene camera, at its picture's size, with its picture when Show Pictures is on; "" or
    what went wrong with the picture."""
    scene = context.scene
    scene.camera = cam
    try:
        w, h = (int(v) for v in cam[SIZE])
        scene.render.resolution_x, scene.render.resolution_y = w, h
        # a photo can be 8,000 pixels wide: the percentage brings its longer side to MAX_RENDER at most
        scene.render.resolution_percentage = max(1, min(100, round(100.0 * MAX_RENDER / max(w, h))))
        scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    except Exception:                                # noqa: BLE001
        pass
    return load_picture(scene, cam) if scene.ogc3dtiles.photo_show else ""


class OGC3D_OT_PhotosFromPlatform(Operator):
    """Add the photos of an Iconem platform scene as cameras, each where it was taken. Paste the address the
    browser shows on a scene of a public project"""
    bl_idname = "ogc3dtiles.photos_from_platform"
    bl_label = "Photo Cameras from an Iconem Scene"
    bl_options = {"REGISTER", "UNDO"}

    url: StringProperty(name="Scene address", description="https://app.iconem.com/#/project/public/…/scene/…")
    limit: IntProperty(name="Photos at most", default=200, min=0, soft_max=5000,
                       description="Spread evenly over the scene's photos. 0: all of them")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=520)

    def execute(self, context):
        parsed = photo_poses.parse_scene_url(self.url)
        if parsed is None:
            self.report({"ERROR"}, "Not a scene address: it holds project/public/<id>/scene/<id>")
            return {"CANCELLED"}
        if parsed[1] == "owned":
            self.report({"ERROR"}, "A scene of your own projects needs a login, which is not read: public and shared "
                                   "scenes only")
            return {"CANCELLED"}
        api = photo_poses.scene_api(*parsed)
        try:
            record, photos, count = fetch_platform(api, self.limit)
        except Exception as exc:                     # noqa: BLE001
            self.report({"ERROR"}, f"The scene could not be read: {exc}")
            return {"CANCELLED"}
        crs = record.get("crs") or {}
        zone = photo_poses.utm_zone(crs.get("code") or "")
        if zone is None:
            self.report({"ERROR"}, f"The scene's CRS is not a UTM zone of WGS 84: {crs.get('name') or 'none'}")
            return {"CANCELLED"}
        if not photos:
            self.report({"ERROR"}, f"None of the scene's {count} photos has a camera pose")
            return {"CANCELLED"}
        _empty, cams = build(context, photos, str(record.get("name") or "scene"), api, zone)
        self.report({"INFO"}, f"{len(cams)} photo cameras of {count} photos, {crs.get('name')}")
        return {"FINISHED"}


class OGC3D_OT_PhotosFromColmap(Operator):
    """Add the photos of a COLMAP text model (cameras.txt, images.txt) as cameras"""
    bl_idname = "ogc3dtiles.photos_from_colmap"
    bl_label = "Photo Cameras from a COLMAP Model"
    bl_options = {"REGISTER", "UNDO"}

    directory: StringProperty(name="Model folder", subtype="DIR_PATH")
    epsg: StringProperty(name="EPSG code", default="",
                         description="The model's CRS, a UTM zone of WGS 84 (32631 is zone 31 north). Empty: the "
                                     "model is in a frame of its own and lands at the Blender origin")
    use_shift: BoolProperty(name="Read shift.txt", default=True,
                            description="An Iconem export keeps beside the model what it added to the "
                                        "coordinates: taken away again")
    limit: IntProperty(name="Photos at most", default=500, min=0, soft_max=5000,
                       description="Spread evenly over the model's images. 0: all of them")

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        folder = bpy.path.abspath(self.directory)
        try:
            with open(os.path.join(folder, "cameras.txt"), encoding="utf-8") as f:
                cams_txt = f.read()
            with open(os.path.join(folder, "images.txt"), encoding="utf-8") as f:
                imgs_txt = f.read()
        except OSError as exc:
            self.report({"ERROR"}, f"cameras.txt and images.txt are read from the folder: {exc}")
            return {"CANCELLED"}
        shift = None
        path = os.path.join(folder, "shift.txt")
        if self.use_shift and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    shift = [-float(v) for v in f.read().split()[:3]]
            except (OSError, ValueError):
                shift = None
        zone = photo_poses.utm_zone(self.epsg) if self.epsg.strip() else None
        if self.epsg.strip() and zone is None:
            self.report({"ERROR"}, "Only UTM zones of WGS 84 are read (EPSG 326xx and 327xx)")
            return {"CANCELLED"}
        photos = photo_poses.pick(photo_poses.colmap_photos(cams_txt, imgs_txt, shift), self.limit)
        if not photos:
            self.report({"ERROR"}, "No image with a known camera in the model")
            return {"CANCELLED"}
        name = os.path.basename(os.path.normpath(folder)) or "COLMAP"
        _empty, cams = build(context, photos, name, folder, zone)
        self.report({"INFO"}, f"{len(cams)} photo cameras" + ("" if zone else ", in the model's own frame"))
        return {"FINISHED"}


class OGC3D_OT_PhotoLookThrough(Operator):
    """Make the active photo camera the scene camera, set the render size to its picture's and, with Show Pictures
    on, download its picture and show it in the camera view"""
    bl_idname = "ogc3dtiles.photo_look_through"
    bl_label = "Look Through Photo"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "CAMERA" and PHOTO in o

    def execute(self, context):
        cam = context.active_object
        problem = look_through(context, cam)
        for area in context.screen.areas if context.screen else ():
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.tag_redraw()
        if problem:
            self.report({"WARNING"}, problem)
        return {"FINISHED"}


class OGC3D_OT_PhotoLoadPictures(Operator):
    """Download the pictures of the selected photo cameras, at full size (often several MB each), into the add-on's
    cache folder. Not needed for Look Through Photo, which fetches the one it shows"""
    bl_idname = "ogc3dtiles.photo_load_pictures"
    bl_label = "Load Pictures of Selected"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(o.type == "CAMERA" and PHOTO in o for o in context.selected_objects)

    def execute(self, context):
        cams = [o for o in context.selected_objects if o.type == "CAMERA" and PHOTO in o]
        wm = context.window_manager
        wm.progress_begin(0, len(cams))
        problems = []
        for i, o in enumerate(cams):
            problem = load_picture(context.scene, o)
            if problem:
                problems.append(f"{o.name}: {problem}")
            wm.progress_update(i + 1)
        wm.progress_end()
        if problems:
            self.report({"WARNING"}, f"{len(problems)} of {len(cams)} pictures missing. {problems[0]}")
        else:
            self.report({"INFO"}, f"{len(cams)} pictures loaded")
        return {"FINISHED"}


class OGC3D_PT_PhotoCameras(Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Labs"
    bl_label = "Photo Cameras (beta)"
    bl_idname = "OGC3D_PT_photo_cameras"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        from .io import addon_pref
        return hasattr(context.scene, "ogc3dtiles") and addon_pref("beta_photo_cameras", False)

    def draw_header(self, context):
        self.layout.label(text="", icon="CAMERA_DATA")

    def draw(self, context):
        props = context.scene.ogc3dtiles
        col = self.layout.column(align=True)
        col.operator("ogc3dtiles.photos_from_platform", text="From an Iconem Scene", icon="URL")
        col.operator("ogc3dtiles.photos_from_colmap", text="From a COLMAP Model", icon="FILE_FOLDER")
        self.layout.operator("ogc3dtiles.photo_look_through", icon="OUTLINER_OB_CAMERA")
        col = self.layout.column()
        col.prop(props, "photo_show")                # these three: every photo camera at once
        sub = col.column()
        sub.active = props.photo_show
        sub.prop(props, "photo_alpha", slider=True)
        sub.row().prop(props, "photo_depth", expand=True)
        col.operator("ogc3dtiles.photo_load_pictures", icon="IMPORT")
        o = context.active_object
        if o is not None and o.type == "CAMERA" and PHOTO in o:
            box = self.layout.column(align=True)
            for key, label in (("photo_date", "Date"), ("photo_credits", "Credits")):
                if o.get(key):
                    box.label(text=f"{label}: {o[key]}")


_CLASSES = (OGC3D_OT_PhotosFromPlatform, OGC3D_OT_PhotosFromColmap, OGC3D_OT_PhotoLookThrough,
            OGC3D_OT_PhotoLoadPictures, OGC3D_PT_PhotoCameras)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
