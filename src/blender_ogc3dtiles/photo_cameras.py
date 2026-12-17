"""photo_cameras.py — photos with a known pose as Blender cameras  (beta).

The photos of a photogrammetry project, each as a camera where it was taken: an Iconem platform scene
(app.iconem.com, public projects) or a COLMAP text model. ``photo_poses`` reads both; this file makes the
objects.

In the scene: one collection ``Photos · <name>`` with one Empty and the cameras under it. The Empty is the
east-north-up frame at the first photo, parented to the Globe, so the cameras keep small coordinates and follow
Globe Navigation and a re-anchor; ``sync`` puts it back on the Earth when the scene origin moves another way.
That frame is the Empty's parent inverse: its own location, rotation and scale are the user's, and its Location
is an offset to the east, to the north and along the vertical, as on the Empty of a dataset (dataset_empties). A platform scene with a
height base of its own says by how much Google 3D Tiles must move to meet it: the offset starts at the opposite,
where a tileset of tilesets puts the same scene's clouds.
A model with no CRS has no place on the Earth: its Empty sits at the Blender origin, to be moved by hand.

A camera carries what is needed to fetch its picture later (ids, never a signed address). With Show Pictures on,
the photo camera that becomes the scene camera, by whatever way, gets its picture: fetched in a thread into the
add-on's cache folder, shown as the camera's background image. The picture of the camera before is taken out of
the .blend again, unless its Keep Picture is ticked; the file stays in the cache folder.
Off by default: Preferences, Beta features. The panel is in the sidebar's Labs tab, with Phases.
"""
from __future__ import annotations

import json
import os
import threading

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
DARK = "OGC3D Dark"                   # the world of Show the Projection
KEEP = "keep_picture"                 # on a camera: its picture stays when another photo is looked through
PICTURE = "ogc3d_photo"               # on an image this file loaded: the photo's id
FRAME = "ogc3d_photos_frame"          # on the Empty: its place on the Earth is in its parent inverse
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
    m = _mx(base_matrix(frame, tuple(empty[ANCHOR])))
    if empty.parent is None:                         # (no Globe) nothing else can hold it
        empty.matrix_basis = m
    else:
        if not empty.get(FRAME):                     # made when the place was the Empty's own matrix
            empty.matrix_basis = _mx(np.eye(4))
            empty[FRAME] = True
        empty.matrix_parent_inverse = m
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


def build(context, photos: list, name: str, source: str, zone=None, lift: float = 0.0) -> tuple:
    """Make the collection, the Empty and one camera per photo. ``zone`` = (UTM zone, south): the photos are on
    the Earth; None: in a frame of their own. ``lift``: the set's Height Offset. Returns (Empty, cameras)."""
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
            set_origin(props, lat, lon, h + lift)
            props.origin_valid = True
        to_set = enu_from_ecef_matrix(lat, lon, h)   # ECEF to the set's frame
        mats = [to_set @ m for m in mats]
        empty[ANCHOR] = [float(v) for v in anchor]
        from . import globe_nav
        g = globe_nav.globe(create_in=scene)
        if g is not None:
            empty.parent = g
        _place(empty, _origin_frame(scene))
        if lift and empty.parent is not None:
            empty.location.z = lift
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
        o[KEEP] = False
        for key in ("date", "credits"):
            if p.get(key):
                o["photo_" + key] = p[key]
        coll.objects.link(o)
        cams.append(o)
    return empty, cams


def _source_of(cam) -> tuple:
    empty = cam.parent
    return str(empty.get(SOURCE) or "") if empty is not None else "", str(cam.get(PHOTO) or "")


def _picture_file(source: str, pid: str, cache_dir: str):
    """A photo's picture as a file on disk, fetched when it is not there yet. None when its set no longer says
    where it came from. No bpy: called from a thread too."""
    from .io import http_get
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


def _fetch(source: str, pid: str) -> tuple:
    """(file, "") or (None, what went wrong)."""
    try:
        from .io import default_cache_dir
        path = _picture_file(source, pid, default_cache_dir())
        return (path, "") if path else (None, "the picture was not found")
    except Exception as exc:                         # noqa: BLE001
        return None, f"the picture could not be fetched: {exc}"


def _attach(scene, cam, path: str) -> str:
    """The file as a background image of ``cam``; "" or what went wrong. The image stays a file of the cache
    folder, it is not packed in the .blend. Background images added by hand are left there."""
    try:
        img = bpy.data.images.load(path, check_existing=True)
    except Exception as exc:                         # noqa: BLE001
        return f"the picture could not be read: {exc}"
    img[PICTURE] = str(cam.get(PHOTO) or "")
    bgs = cam.data.background_images
    if not any(bg.image == img for bg in bgs):
        bg = bgs.new()
        bg.image, bg.frame_method = img, "STRETCH"
    apply_settings(scene, [cam])
    return ""


def load_picture(scene, cam) -> str:
    """The picture of ``cam``, fetched now when the cache folder does not have it; "" or what went wrong."""
    path, problem = _fetch(*_source_of(cam))
    return problem or _attach(scene, cam, path)


def has_picture(cam) -> bool:
    return any(bg.image is not None and PICTURE in bg.image for bg in cam.data.background_images)


def let_go(current=None) -> int:
    """Take the pictures of every photo camera but ``current`` and the kept ones out of the .blend. The files
    stay in the cache folder, so looking through one again downloads nothing."""
    n = 0
    for o in cameras():
        if o == current or o.get(KEEP):
            continue
        bgs = o.data.background_images
        for bg in [b for b in bgs if b.image is not None and PICTURE in b.image]:
            img = bg.image
            bg.image = None                          # (removing the entry alone leaves the image its user)
            bgs.remove(bg)
            if img.users == 0:
                bpy.data.images.remove(img)
            n += 1
    return n


# ── the picture of the scene camera, by itself ───────────────────────────────────────────────────────────────
_follow = {"camera": "", "job": None, "problem": ""}     # job: the fetch that runs, {camera, source, pid, result}


def _photo_camera(scene):
    cam = scene.camera
    return cam if cam is not None and cam.type == "CAMERA" and PHOTO in cam else None


def follow(scene, wait: bool = False) -> str:
    """The scene camera's picture fetched and shown when it is a photo camera, and the others' let go. In a
    thread, the picture appearing when it is there; ``wait``: at once, and what went wrong is returned."""
    cam = _photo_camera(scene)
    _follow.update(camera=cam.name if cam is not None else "", problem="")
    if not scene.ogc3dtiles.photo_show:
        return ""
    let_go(cam)
    if cam is None or has_picture(cam):
        return ""
    if wait:
        return load_picture(scene, cam)
    source, pid = _source_of(cam)
    job = {"camera": cam.name, "pid": pid, "result": None}
    _follow["job"] = job                             # a fetch that still runs is forgotten; its file stays
    threading.Thread(target=lambda: job.update(result=_fetch(source, pid)), daemon=True).start()
    if not bpy.app.timers.is_registered(_poll):
        bpy.app.timers.register(_poll, first_interval=0.1)
    return ""


def _poll():
    job = _follow["job"]
    if job is None:
        return None
    if job["result"] is None:
        return 0.1
    _follow["job"] = None
    path, problem = job["result"]
    cam = bpy.data.objects.get(job["camera"])
    scene = bpy.context.scene
    if cam is not None and str(cam.get(PHOTO) or "") == job["pid"] and scene.camera == cam:
        _follow["problem"] = problem or _attach(scene, cam, path)
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()
    return None


def _follow_now():
    if not bpy.app.is_job_running("RENDER"):         # the camera of a marker, changed by a render
        follow(bpy.context.scene)
    return None


def _file_loaded(*_args):
    from . import projector_eevee
    projector_eevee.forget()


def _projector_now():
    from . import projector_eevee
    try:
        projector_eevee.sync(bpy.context.scene)
    except Exception as e:                           # noqa: BLE001
        print(f"[3DTiles] projector: {e}")


def _watch_camera(scene, _depsgraph=None):
    """Another scene camera (Ctrl Numpad 0, the scene's camera field, a script): its picture, from a timer, since
    a depsgraph handler must not change data."""
    if not bpy.app.background and not bpy.app.timers.is_registered(_projector_now):
        bpy.app.timers.register(_projector_now, first_interval=0.0)      # the engine, the lens, the look
    cam = scene.camera
    name = cam.name if cam is not None and PHOTO in cam else ""
    if name == _follow["camera"] or bpy.app.background:
        return
    _follow["camera"] = name
    from .io import addon_pref
    if addon_pref("beta_photo_cameras", False) and not bpy.app.timers.is_registered(_follow_now):
        bpy.app.timers.register(_follow_now, first_interval=0.0)


def settings_changed(scene) -> None:
    """Show Pictures, Opacity or Front / Back was changed in the panel."""
    apply_settings(scene)
    cam = _photo_camera(scene)
    if scene.ogc3dtiles.photo_show and cam is not None and not has_picture(cam):
        follow(scene, wait=bpy.app.background)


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
    return follow(scene, wait=bpy.app.background)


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
        lift = photo_poses.height_offset(record)
        _empty, cams = build(context, photos, str(record.get("name") or "scene"), api, zone, lift)
        self.report({"INFO"}, f"{len(cams)} photo cameras of {count} photos, {crs.get('name')}"
                    + (f", raised by {lift:g} m (the scene's own offset)" if lift else ""))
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
    """Make the active photo camera the scene camera and set the render size to its picture's. With Show Pictures
    on, its picture is fetched and shown in the camera view, as for any photo camera made the scene camera"""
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
    cache folder, and keep them on their cameras (Keep Picture)"""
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
            o[KEEP] = True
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


class OGC3D_OT_PhotoProjector(Operator):
    """Throw the picture of each selected photo camera on the tiles, with a light at the camera, in Cycles and EEVEE
    (EEVEE: one projector at a time). Its picture is fetched when it is not there yet"""
    bl_idname = "ogc3dtiles.photo_projector"
    bl_label = "Add Projector"
    bl_options = {"REGISTER", "UNDO"}

    remove: BoolProperty(name="Remove", default=False, options={"HIDDEN", "SKIP_SAVE"})

    @staticmethod
    def _cams(context):
        cams = [o for o in context.selected_objects if o.type == "CAMERA" and PHOTO in o]
        o = context.active_object
        if o is not None and o.type == "CAMERA" and PHOTO in o and o not in cams:
            cams.append(o)
        return cams

    @classmethod
    def poll(cls, context):
        return bool(cls._cams(context))

    @classmethod
    def description(cls, _context, properties):
        return "Delete the projector of each selected photo camera" if properties.remove else cls.__doc__

    def execute(self, context):
        from . import photo_projector
        problems, n = [], 0
        for cam in self._cams(context):
            if self.remove:
                n += photo_projector.remove(cam)
                continue
            path, problem = _fetch(*_source_of(cam))
            img = None
            if path:
                try:
                    img = bpy.data.images.load(path, check_existing=True)
                except Exception as exc:             # noqa: BLE001
                    problem = f"the picture could not be read: {exc}"
            if img is None:
                problems.append(f"{cam.name}: {problem}")
                continue
            img[PICTURE] = str(cam.get(PHOTO) or "")
            photo_projector.add(cam, img, *(int(v) for v in cam[SIZE]))
            n += 1
        from . import projector_eevee
        projector_eevee.forget()
        projector_eevee.sync(context.scene)
        if problems:
            self.report({"WARNING"}, f"{len(problems)} without a projector. {problems[0]}")
        else:
            self.report({"INFO"}, f"{n} projectors {'removed' if self.remove else 'added'}")
        return {"FINISHED"}


class OGC3D_OT_PhotoProjectionView(Operator):
    """Set the scene so that the projected picture is all there is to see: pale clay tiles, a dark world (the scene's
    own is kept in the file), the pictures of the camera view off, and this view on Rendered. In the scene's render
    engine, EEVEE or Cycles"""
    bl_idname = "ogc3dtiles.photo_projection_view"
    bl_label = "Show the Projection"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene, props = context.scene, context.scene.ogc3dtiles
        from . import projector_eevee
        if scene.render.engine != "CYCLES" and not projector_eevee.is_eevee(scene):
            scene.render.engine = "CYCLES"           # Workbench has no lights
        props.photo_show = False
        props.clay_color = (0.9, 0.9, 0.9)
        bpy.ops.ogc3dtiles.material_look(look="CLAY")
        if scene.world is None or scene.world.name != DARK:
            if scene.world is not None:
                scene.world.use_fake_user = True
            world = bpy.data.worlds.get(DARK) or bpy.data.worlds.new(DARK)
            world.use_nodes = True
            node = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
            if node is not None:
                node.inputs[0].default_value = (0.03, 0.03, 0.04, 1.0)
            scene.world = world
        for area in context.screen.areas if context.screen else ():
            if area.type == "VIEW_3D":
                shading = area.spaces.active.shading
                shading.type = "RENDERED"
                shading.use_scene_lights_render = shading.use_scene_world_render = True
        projector_eevee.forget()
        projector_eevee.sync(scene)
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
        if _follow["job"] is not None:
            col.label(text="Fetching the picture…", icon="SORTTIME")
        elif _follow["problem"]:
            col.label(text=_follow["problem"][:80], icon="ERROR")
        photo = o is not None and o.type == "CAMERA" and PHOTO in o
        if photo and KEEP in o:
            col.prop(o, f'["{KEEP}"]', text="Keep Picture")
        empty = o.parent if photo else o if o is not None and o.get(SET) else None
        if photo:
            from . import photo_projector
            light = photo_projector.of(o)
            if light is None:
                col.operator("ogc3dtiles.photo_projector", icon="LIGHT_SPOT")
            else:
                row = col.row(align=True)
                if "strength" in light:
                    row.prop(light, '["strength"]', text="Projector")
                else:                                # a file from 0.6.13, before its first update
                    row.prop(light.data, "energy", text="Projector")
                row.prop(light, "hide_viewport", text="", emboss=False)
                row.operator("ogc3dtiles.photo_projector", text="", icon="X").remove = True
                col.operator("ogc3dtiles.photo_projection_view", icon="SHADING_RENDERED")
                from . import projector_eevee
                if projector_eevee.is_eevee(context.scene):
                    if not projector_eevee.lit(context.scene):
                        col.label(text="Lit or Clay tiles show it", icon="INFO")
                    elif projector_eevee.current(context.scene) != light:
                        col.label(text="EEVEE shows one projector", icon="INFO")
                elif context.scene.render.engine != "CYCLES":
                    col.label(text="EEVEE or Cycles show it", icon="INFO")
        if empty is not None and empty.get(SET):     # its own location, as on a dataset's Empty
            self.layout.prop(empty, "location", index=2, text="Height Offset")
        if photo:
            box = self.layout.column(align=True)
            for key, label in (("photo_date", "Date"), ("photo_credits", "Credits")):
                if o.get(key):
                    box.label(text=f"{label}: {o[key]}")


_CLASSES = (OGC3D_OT_PhotosFromPlatform, OGC3D_OT_PhotosFromColmap, OGC3D_OT_PhotoLookThrough,
            OGC3D_OT_PhotoLoadPictures, OGC3D_OT_PhotoProjector, OGC3D_OT_PhotoProjectionView,
            OGC3D_PT_PhotoCameras)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)
    if _watch_camera not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(bpy.app.handlers.persistent(_watch_camera))
    if _file_loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(bpy.app.handlers.persistent(_file_loaded))


def unregister():
    if _watch_camera in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch_camera)
    if _file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_file_loaded)
    for t in (_poll, _follow_now, _projector_now):
        if bpy.app.timers.is_registered(t):
            bpy.app.timers.unregister(t)
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
