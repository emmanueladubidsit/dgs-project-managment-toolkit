"""Images for design documents (ADR 0017, slice 2c): upload safety, re-encoding, limits,
attachment to documents, orphan purge and the request-guard rules for the one multipart route."""

import io
import os
import re
import uuid
from datetime import UTC, datetime, timedelta

from PIL import Image
from sqlalchemy import select

from app.db import SessionLocal
from app.models import DesignImage
from app.services.design_document import images as imgs
from app.services.design_document.images import (
    ImageRecord,
    data_uri,
    get_image,
    purge_orphan_images,
)

URL = "/api/design-images"


def _encode(img: Image.Image, fmt="PNG", **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def _png(size=(40, 30), colour=(30, 120, 200)) -> bytes:
    return _encode(Image.new("RGB", size, colour))


def _upload(client, data: bytes, filename="pic.png", ctype="image/png", **form):
    return client.post(URL, files={"file": (filename, data, ctype)}, data=form)


def _spec(*ids, extra=None):
    kids = [
        {"id": f"i{n}", "type": "image", "props": {"alt": f"Picture {n}", "image_id": i}}
        for n, i in enumerate(ids)
    ]
    root = {"id": "root", "type": "stack", "props": {}, "children": kids + (extra or [])}
    return {
        "version": 1,
        "title": "Doc",
        "screens": [{"id": "home", "name": "Home", "root": root}],
    }


def _make_doc(client, *ids, name="Doc"):
    return client.post("/api/design-documents", json={"name": name, "spec": _spec(*ids)})


def _insert(size_bytes=10, document_id=None, created_at=None, name="row.png") -> str:
    """A stored image written straight to the (test) database."""
    with SessionLocal() as db:
        row = DesignImage(
            document_id=document_id, name=name, mime="image/png", data=b"x" * 10,
            sha256="0" * 64, width=1, height=1, size_bytes=size_bytes,
        )  # fmt: skip
        if created_at:
            row.created_at = created_at
        db.add(row)
        db.commit()
        return str(row.id)


def _stored(image_id):
    with SessionLocal() as db:
        return db.get(DesignImage, uuid.UUID(image_id))


# ---------------------------------------------------------------- upload and re-encode
def test_upload_returns_the_documented_shape_and_stores_our_own_png(client):
    r = _upload(client, _png((40, 30)), name="My Logo.png")
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) == {"id", "name", "mime", "width", "height", "bytes"}
    assert body["name"] == "My Logo.png" and body["mime"] == "image/png"
    assert (body["width"], body["height"]) == (40, 30)
    row = _stored(body["id"])
    assert row.size_bytes == body["bytes"] == len(row.data) and row.document_id is None
    assert row.data.startswith(b"\x89PNG") and len(row.sha256) == 64
    assert client.get(f"{URL}/{body['id']}").json() == body


def test_a_jpeg_stays_a_jpeg_and_other_formats_become_png(client):
    jpeg = _upload(
        client, _encode(Image.new("RGB", (30, 20), "red"), "JPEG"), "p.jpg", "image/jpeg"
    )
    assert jpeg.json()["mime"] == "image/jpeg"
    frames = [Image.new("RGB", (20, 20), c) for c in ("red", "blue")]
    gif = _encode(frames[0], "GIF", save_all=True, append_images=frames[1:], duration=50, loop=0)
    for name, data in (
        ("a.gif", gif),
        ("a.webp", _encode(Image.new("RGB", (16, 16), "green"), "WEBP")),
        ("a.bmp", _encode(Image.new("RGB", (16, 16), "green"), "BMP")),
    ):
        r = _upload(client, data, name, "application/octet-stream")
        assert r.status_code == 201, (name, r.text)
        assert r.json()["mime"] == "image/png"


def test_the_type_comes_from_the_file_signature_not_the_name_or_declared_type(client):
    for name, data, ctype in (
        ("evil.png", b"<html><script>alert(1)</script></html>", "image/png"),
        (
            "evil.png",
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>1</script></svg>',
            "image/png",
        ),
        ("evil.jpg", b"GIF", "image/jpeg"),
        ("notes.png", b"just some text", "image/png"),
        ("run.png", b"MZ\x90\x00" + b"\x00" * 100, "image/png"),
    ):
        r = _upload(client, data, name, ctype)
        assert r.status_code == 415, (name, r.text)
        assert r.json()["error"]["code"] == "unsupported_image_type"
    # a real PNG is accepted whatever it is called or declared as
    assert _upload(client, _png(), "photo.txt", "text/plain").status_code == 201


def test_empty_and_damaged_files_are_refused(client):
    assert _upload(client, b"").status_code == 400
    damaged = _png((200, 200))[:120]
    r = _upload(client, damaged)
    assert r.status_code == 400 and r.json()["error"]["code"] == "unreadable_image"


def test_oversize_uploads_are_refused(client):
    r = _upload(client, b"\x89PNG\r\n\x1a\n" + b"0" * (10 * 1024 * 1024 + 10))
    assert r.status_code == 413 and r.json()["error"]["code"] == "image_too_large"


def test_a_pixel_bomb_is_refused_from_the_header(client):
    bomb = _encode(Image.new("1", (7000, 7000), 1))  # ~49 megapixels, a few KB on the wire
    assert len(bomb) < 200_000
    r = _upload(client, bomb)
    assert r.status_code == 413 and "megapixels" in r.json()["error"]["message"]


def test_metadata_is_stripped(client):
    exif = Image.Exif()
    exif[0x010E] = "SECRET-DESCRIPTION-9f3"
    exif[0x013B] = "SECRET-ARTIST-9f3"
    photo = _encode(Image.new("RGB", (50, 50), "orange"), "JPEG", exif=exif)
    assert b"SECRET-ARTIST-9f3" in photo
    out = _stored(_upload(client, photo, "p.jpg", "image/jpeg").json()["id"]).data
    assert b"SECRET" not in out and b"Exif" not in out
    assert not Image.open(io.BytesIO(out)).getexif()

    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_text("Comment", "SECRET-COMMENT-9f3")
    png = _encode(Image.new("RGB", (30, 30), "white"), "PNG", pnginfo=info)
    assert b"SECRET-COMMENT-9f3" in png
    out = _stored(_upload(client, png).json()["id"]).data
    assert b"SECRET" not in out and Image.open(io.BytesIO(out)).info == {}


def test_a_large_picture_is_downscaled_to_1600_on_the_long_side(client):
    r = _upload(client, _png((3000, 2000)))
    assert r.status_code == 201
    assert (r.json()["width"], r.json()["height"]) == (1600, 1067)
    out = Image.open(io.BytesIO(_stored(r.json()["id"]).data))
    assert out.size == (1600, 1067)
    small = _upload(client, _png((300, 200))).json()
    assert (small["width"], small["height"]) == (300, 200)  # never enlarged


def test_a_picture_still_over_2_mb_after_processing_is_refused(client, monkeypatch):
    noise = Image.frombytes("RGB", (1500, 1500), os.urandom(1500 * 1500 * 3))
    raw = _encode(noise)
    assert len(raw) > 5 * 1024 * 1024  # as a PNG it is far over the limit
    monkeypatch.setattr(imgs, "MAX_IMAGE_BYTES", 100_000)  # the JPEG fall-back cannot fit either
    r = _upload(client, raw)
    assert r.status_code == 413, r.text
    assert r.json()["error"]["code"] == "image_too_large" and "MB" in r.json()["error"]["message"]
    with SessionLocal() as db:
        assert db.scalars(select(DesignImage)).all() == []  # nothing was stored


def test_a_busy_png_over_2_mb_is_stored_as_a_jpeg_when_that_fits(client):
    noise = Image.frombytes("RGB", (1500, 1500), os.urandom(1500 * 1500 * 3))
    r = _upload(client, _encode(noise))
    assert r.status_code == 201, r.text
    assert r.json()["mime"] == "image/jpeg" and r.json()["bytes"] <= imgs.MAX_IMAGE_BYTES


def test_names_are_made_safe(client):
    r = _upload(client, _png(), "..\\..\\etc/<script>alert(1)</script>.png")
    assert r.status_code == 201
    assert re.fullmatch(r"[\w .()\-]+", r.json()["name"]) and "/" not in r.json()["name"]
    given = _upload(client, _png(), "x.png", name="Given name.png")
    assert given.json()["name"] == "Given name.png"
    assert imgs.safe_name("") == "image" and len(imgs.safe_name("a" * 500)) == 80


# ---------------------------------------------------------------- raw, delete
def test_the_raw_route_serves_our_bytes_with_fixed_safe_headers(client):
    meta = _upload(client, _png()).json()
    r = client.get(f"{URL}/{meta['id']}/raw")
    assert r.status_code == 200 and r.content == _stored(meta["id"]).data
    assert r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-disposition"].startswith("inline;")
    assert "private" in r.headers["cache-control"] and "public" not in r.headers["cache-control"]
    assert "sandbox" in r.headers["content-security-policy"]
    jpeg = _upload(client, _encode(Image.new("RGB", (9, 9)), "JPEG"), "a.jpg", "image/jpeg").json()
    assert client.get(f"{URL}/{jpeg['id']}/raw").headers["content-type"] == "image/jpeg"


def test_unknown_or_malformed_ids(client):
    missing = str(uuid.uuid4())
    for path in (f"{URL}/{missing}", f"{URL}/{missing}/raw"):
        assert client.get(path).status_code == 404
    assert client.delete(f"{URL}/{missing}").status_code == 404
    assert client.get(f"{URL}/not-a-uuid/raw").status_code == 422


def test_delete_removes_an_unused_image_and_refuses_one_a_document_uses(client):
    free = _upload(client, _png()).json()["id"]
    assert client.delete(f"{URL}/{free}").status_code == 204
    assert client.get(f"{URL}/{free}/raw").status_code == 404
    used = _upload(client, _png()).json()["id"]
    assert _make_doc(client, used).status_code == 201
    r = client.delete(f"{URL}/{used}")
    assert r.status_code == 409 and r.json()["error"]["code"] == "image_in_use"
    assert client.get(f"{URL}/{used}/raw").status_code == 200


# ---------------------------------------------------------------- the interface for other code
def test_get_image_and_data_uri_interface(client):
    meta = _upload(client, _png((12, 8)), "a.png").json()
    with SessionLocal() as db:
        rec = get_image(db, meta["id"])
        assert isinstance(rec, ImageRecord)
        assert (rec.id, rec.mime, rec.width, rec.height, rec.name) == (
            meta["id"], "image/png", 12, 8, "a.png",
        )  # fmt: skip
        assert isinstance(rec.data, bytes) and rec.data.startswith(b"\x89PNG")
        uri = data_uri(rec)
        assert uri.startswith("data:image/png;base64,") and len(uri) > 40
        assert get_image(db, str(uuid.uuid4())) is None
        assert get_image(db, "nope") is None and get_image(db, None) is None  # type: ignore[arg-type]


# ---------------------------------------------------------------- attaching to documents
def test_saving_a_document_attaches_its_images(client):
    a, b = (_upload(client, _png()).json()["id"] for _ in range(2))
    doc = _make_doc(client, a)
    assert doc.status_code == 201, doc.text
    assert str(_stored(a).document_id) == doc.json()["id"] and _stored(b).document_id is None
    patched = client.patch(f"/api/design-documents/{doc.json()['id']}", json={"spec": _spec(a, b)})
    assert patched.status_code == 200, patched.text
    assert str(_stored(b).document_id) == doc.json()["id"]


def test_an_unknown_image_id_is_refused_at_save_with_its_path(client):
    ghost = str(uuid.uuid4())
    r = _make_doc(client, ghost)
    assert r.status_code == 422 and r.json()["error"]["code"] == "unknown_image"
    assert r.json()["error"]["details"][0]["path"] == "screens[0].root.children[0].props.image_id"
    good = _make_doc(client, _upload(client, _png()).json()["id"]).json()
    r = client.patch(f"/api/design-documents/{good['id']}", json={"spec": _spec(ghost)})
    assert r.status_code == 422 and r.json()["error"]["code"] == "unknown_image"


def test_an_image_belonging_to_another_document_cannot_be_reused(client):
    img = _upload(client, _png()).json()["id"]
    assert _make_doc(client, img).status_code == 201
    r = _make_doc(client, img, name="Second")
    assert r.status_code == 422 and r.json()["error"]["code"] == "image_in_other_document"


def test_duplicating_a_document_copies_its_pictures(client):
    img = _upload(client, _png()).json()["id"]
    src = _make_doc(client, img).json()
    copy = client.post(f"/api/design-documents/{src['id']}/duplicate")
    assert copy.status_code == 201, copy.text
    new_id = copy.json()["spec"]["screens"][0]["root"]["children"][0]["props"]["image_id"]
    assert new_id != img and str(_stored(new_id).document_id) == copy.json()["id"]
    assert _stored(new_id).data == _stored(img).data
    # deleting the original must not break the copy
    assert client.delete(f"/api/design-documents/{src['id']}").status_code == 204
    assert _stored(img) is None and _stored(new_id) is not None


def test_deleting_a_document_removes_its_images(client):
    img = _upload(client, _png()).json()["id"]
    doc = _make_doc(client, img).json()
    client.delete(f"/api/design-documents/{doc['id']}")
    assert _stored(img) is None


# ---------------------------------------------------------------- limits
def test_a_document_can_use_at_most_20_images(client):
    ids = [_insert() for _ in range(21)]
    r = _make_doc(client, *ids)
    assert r.status_code == 422 and r.json()["error"]["code"] == "too_many_images"
    assert "20" in r.json()["error"]["message"]
    assert _make_doc(client, *ids[:20]).status_code == 201
    # the same picture used twice counts once
    other = _insert()
    assert _make_doc(client, other, other, name="Reuse").status_code == 201


def test_referenced_images_may_total_at_most_8_mb(client):
    big = [_insert(size_bytes=3 * 1024 * 1024) for _ in range(3)]  # 9 MB
    r = _make_doc(client, *big)
    assert r.status_code == 413 and r.json()["error"]["code"] == "document_images_too_large"
    assert "8 MB" in r.json()["error"]["message"]
    assert _make_doc(client, *big[:2]).status_code == 201  # 6 MB
    exact = [_insert(size_bytes=4 * 1024 * 1024) for _ in range(2)]  # exactly 8 MB is allowed
    assert _make_doc(client, *exact, name="Exact").status_code == 201


# ---------------------------------------------------------------- orphans
def test_purge_removes_old_unreferenced_images_only(client):
    old = datetime.now(UTC) - timedelta(hours=30)
    stale = _insert(created_at=old, size_bytes=111)
    fresh = _insert(size_bytes=5)
    used = _insert(created_at=old)
    assert _make_doc(client, used).status_code == 201
    r = client.post(f"{URL}/purge")
    assert r.status_code == 200 and r.json() == {"purged": 1, "freed_bytes": 111}
    assert _stored(stale) is None and _stored(fresh) is not None and _stored(used) is not None
    assert client.post(f"{URL}/purge").json() == {"purged": 0, "freed_bytes": 0}


def test_purge_function_respects_the_24_hour_boundary(client):
    img = _insert()
    with SessionLocal() as db:
        now = datetime.now(UTC)
        assert purge_orphan_images(db, now=now + timedelta(hours=23))["purged"] == 0
        assert purge_orphan_images(db, now=now + timedelta(hours=25))["purged"] == 1
    assert _stored(img) is None


def test_an_image_removed_from_its_document_is_purged_after_a_day(client):
    img = _upload(client, _png()).json()["id"]
    doc = _make_doc(client, img).json()
    client.patch(f"/api/design-documents/{doc['id']}", json={"spec": _spec()})
    with SessionLocal() as db:
        assert purge_orphan_images(db, now=datetime.now(UTC) + timedelta(hours=30))["purged"] == 1


def test_startup_purge_is_wired_into_the_lifespan():
    import inspect

    from app import main

    assert "_purge_orphan_images()" in inspect.getsource(main.lifespan)


# ---------------------------------------------------------------- rendering with images
def test_preview_and_download_embed_the_picture_and_warn_when_it_is_missing(client):
    img = _upload(client, _png((20, 10)), "a.png").json()["id"]
    spec = _spec(img)
    html = client.post("/api/design-documents/preview", json={"spec": spec}).json()["html"]
    assert 'src="data:image/png;base64,' in html and 'alt="Picture 0"' in html
    ghost = _spec(str(uuid.uuid4()))
    r = client.post("/api/design-documents/preview", json={"spec": ghost})
    assert r.status_code == 200
    body = r.json()
    assert "<img" not in body["html"] and "dgs-img" in body["html"]
    assert any("was not found" in w for w in body["warnings"])
    doc = _make_doc(client, img).json()
    dl = client.get(f"/api/design-documents/{doc['id']}/render?format=html")
    assert dl.status_code == 200 and "data:image/png;base64," in dl.text


# ---------------------------------------------------------------- request guard
def test_multipart_is_accepted_on_the_upload_route_only(client):
    assert _upload(client, _png()).status_code == 201
    pic = _upload(client, _png()).json()["id"]
    files = {"file": ("a.png", _png(), "image/png")}
    for method, path in (
        ("POST", f"{URL}/purge"),
        ("DELETE", f"{URL}/{pic}"),
        ("POST", "/api/design-documents"),
        ("POST", "/api/design-documents/preview"),
        ("POST", "/api/design-systems"),
    ):
        r = client.request(method, path, files=files)
        assert r.status_code == 415, (method, path, r.status_code)
        assert r.json()["error"]["code"] == "unsupported_media_type"


def test_the_upload_route_still_enforces_origin_and_content_type(client):
    files = {"file": ("a.png", _png(), "image/png")}
    r = client.post(URL, files=files, headers={"origin": "http://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "origin_not_allowed"
    r = client.post(URL, files=files, headers={"origin": "http://localhost:3010"})
    assert r.status_code == 201
    for ctype in ("text/plain", "application/x-www-form-urlencoded"):
        r = client.post(URL, content=_png(), headers={"content-type": ctype})
        assert r.status_code == 415
    r = client.post(URL, files=files, headers={"host": "evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "host_not_allowed"


def test_the_upload_route_caps_the_request_body(client):
    headers = {
        "content-type": "multipart/form-data; boundary=b",
        "content-length": str(12 * 1024 * 1024),
    }
    r = client.post(URL, content=b"x", headers=headers)
    assert r.status_code == 413 and r.json()["error"]["code"] == "image_too_large"
