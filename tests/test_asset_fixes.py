"""Tileset JSON fix: tiles without content refine to their children."""
import json
import threading
from types import SimpleNamespace

from blender_ogc3dtiles.tileset import asset_fixes


def _tile(ge, children=(), **extra):
    t = {"boundingVolume": {"box": [0] * 12}, "geometricError": ge, "children": list(children)}
    t.update(extra)
    if not t["children"]:
        del t["children"]
    return t


def _tileset(root):
    return json.dumps({"asset": {"version": "1.1"}, "geometricError": root["geometricError"],
                       "root": root}).encode()


def test_empty_levels_take_the_parent_error():
    leaf = _tile(1.0, content={"uri": "a.glb"})
    data = _tileset(_tile(8.0, [_tile(4.0, [_tile(2.0, [leaf])])]))
    out = json.loads(asset_fixes.refine_through_empty_tiles(data))
    l1 = out["root"]["children"][0]
    l2 = l1["children"][0]
    assert out["root"]["geometricError"] == 8.0          # the root keeps its own
    assert l1["geometricError"] == 8.0 and l2["geometricError"] == 8.0
    assert l2["children"][0]["geometricError"] == 1.0    # content tiles are untouched


def test_tiles_with_content_keep_their_error():
    data = _tileset(_tile(8.0, [
        _tile(4.0, [_tile(2.0, content={"uri": "a.glb"})], content={"uri": "b.glb"}),
        _tile(4.0, [_tile(2.0, content={"uri": "c.glb"})], contents=[{"uri": "d.glb"}]),
        _tile(4.0, content={"uri": "ext.json"}),
        _tile(4.0, [_tile(2.0)], implicitTiling={"subdivisionScheme": "QUADTREE"}),
    ]))
    out = asset_fixes.refine_through_empty_tiles(data)
    assert out is data


def test_empty_leaves_and_larger_errors_are_left_alone():
    data = _tileset(_tile(8.0, [_tile(4.0), _tile(9.0, [_tile(1.0, content={"uri": "a.glb"})])]))
    assert asset_fixes.refine_through_empty_tiles(data) is data


def test_non_tileset_json_passes_through():
    for raw in (b'{"tileAvailability": {"constant": 1}}', b"not json", b'{"root": 3}'):
        assert asset_fixes.refine_through_empty_tiles(raw) is raw


def test_network_file_urls():
    from blender_ogc3dtiles.tileset.asset_fixes import is_network_file_url
    assert is_network_file_url("file:////nas/share/tiles/tileset.json")
    assert is_network_file_url("file://nas/share/tiles/tileset.json")
    assert not is_network_file_url("file:///C:/tiles/tileset.json")   # a local drive
    assert not is_network_file_url("file://localhost/C:/tiles/tileset.json")
    assert not is_network_file_url("https://example.com/tileset.json")


def test_serve_file_etag_and_304(tmp_path):
    import os
    from blender_ogc3dtiles.tileset.asset_fixes import serve_file
    f = tmp_path / "tile.b3dm"
    f.write_bytes(b"b3dm" + bytes(24))
    status, ctype, headers, data = serve_file(str(f), None)
    assert status == 200 and data.startswith(b"b3dm") and ctype == "application/octet-stream"
    assert headers["Cache-Control"] == "max-age=0" and headers["ETag"].startswith('"')
    # unchanged: 304 without reading; changed: 200 with a new ETag
    assert serve_file(str(f), headers["ETag"])[0] == 304
    st = os.stat(f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    status2, _c, headers2, _d = serve_file(str(f), headers["ETag"])
    assert status2 == 200 and headers2["ETag"] != headers["ETag"]
    assert serve_file(str(tmp_path / "missing.json"), None)[0] == 404


class _Future:
    def __init__(self, answer):
        self.answer = answer

    def is_ready(self):
        return True

    def wait(self):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class _Promise:
    def __init__(self):
        self.done, self.value, self.error = threading.Event(), None, None
        self.future = _Future(None)

    def resolve(self, value):
        self.value = value
        self.done.set()

    def reject(self, error):
        self.error = error
        self.done.set()


def _asked(monkeypatch, *answers):
    """What a request comes to when the server gives these answers in turn: (its status or error, times asked)."""
    monkeypatch.setattr(asset_fixes, "RETRY_FIRST_S", 0.001)
    left = [a if isinstance(a, Exception)
            else SimpleNamespace(response=SimpleNamespace(status_code=a, headers={})) for a in answers]
    n = []

    class Inner:
        def get(self, system, url, headers):
            n.append(url)
            return _Future(left.pop(0))

    inner, promise = Inner(), _Promise()
    asset_fixes._Retrier(inner).add(inner.get(None, "http://x/a", {}), 1, None, "http://x/a", {}, promise)
    assert promise.done.wait(5)
    return (promise.error if promise.value is None else promise.value.response.status_code), len(n)


def test_a_request_that_may_pass_is_asked_again(monkeypatch):
    assert _asked(monkeypatch, 503, RuntimeError("no connection"), 200) == (200, 3)
    assert _asked(monkeypatch, 404, 200) == (404, 1)
    assert _asked(monkeypatch, 503, 503, 503, 503, 200) == (503, 4)
    assert _asked(monkeypatch, *[RuntimeError("down")] * 4) == ("down", 4)


def test_retry_delay_doubles_and_follows_the_server():
    assert [asset_fixes.retry_delay(n) for n in (1, 2, 3)] == [0.5, 1.0, 2.0]
    assert asset_fixes.retry_delay(1, {"Retry-After": "7"}) == 7.0
    assert asset_fixes.retry_delay(1, {"Retry-After": "900"}) == asset_fixes.RETRY_MAX_S
    assert asset_fixes.retry_delay(1, {"Retry-After": "Fri, 18 Dec 2026 10:00:00 GMT"}) == 0.5
