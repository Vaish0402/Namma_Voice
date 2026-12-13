# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import base64

import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.photos import MAX_PHOTO_BYTES, PhotoError, decode_photo
from nammavoice.storage import get_photo_dir

client = TestClient(app)

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200 + b"\xff\xd9"


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("NAMMAVOICE_SEED", "0")
    monkeypatch.delenv("NAMMAVOICE_PHOTO_DIR", raising=False)


def draft():
    body = {"transcript": "pothole on my road", "language": "en", "manual_landmark": "near the bus stop"}
    return client.post("/api/analyze", json=body).json()


def file(photo=None):
    payload = {"draft": draft()}
    if photo is not None:
        payload["photo"] = photo
    return client.post("/api/complaints/confirm", json=payload)


def test_photo_is_stored_as_a_file_and_served_back():
    res = file(b64(JPEG))
    assert res.status_code == 200
    ref = res.json()["reference_id"]
    assert res.json()["has_photo"] is True
    assert (get_photo_dir() / f"{ref}.jpg").read_bytes() == JPEG
    got = client.get(f"/api/complaints/{ref}/photo")
    assert got.status_code == 200 and got.content == JPEG
    assert got.headers["content-type"] == "image/jpeg"
    assert got.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/complaints/{ref}").json()["has_photo"] is True


def test_data_url_prefix_is_accepted():
    assert file("data:image/jpeg;base64," + b64(JPEG)).status_code == 200


def test_filing_without_a_photo_still_works():
    res = file()
    assert res.status_code == 200 and res.json()["has_photo"] is False
    assert client.get(f"/api/complaints/{res.json()['reference_id']}/photo").status_code == 404


@pytest.mark.parametrize(
    "bad, why",
    ids=["not-base64", "png", "truncated", "too-large"],
    argvalues=[
        ("not base64 !!!", "base64"),
        (b64(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50), "JPEG"),  # PNG, not JPEG
        (b64(b"\xff\xd8\xff\xe0" + b"\x00" * 50), "incomplete"),  # cut off, no end marker
        (b64(b"\xff\xd8\xff" + b"\x00" * (MAX_PHOTO_BYTES + 10) + b"\xff\xd9"), "large"),
    ],
)
def test_bad_photos_are_rejected_and_nothing_is_saved(bad, why):
    res = file(bad)
    assert res.status_code == 400 and why in res.json()["detail"]["message"]
    assert client.get("/api/complaints").json() == []
    assert not get_photo_dir().exists() or not list(get_photo_dir().iterdir())


def test_unknown_reference_and_traversal_get_404():
    assert client.get("/api/complaints/NV-NOPE/photo").status_code == 404
    assert client.get("/api/complaints/..%2F..%2Fapp.py/photo").status_code == 404


def test_decode_photo_unit():
    assert decode_photo(b64(JPEG)) == JPEG
    with pytest.raises(PhotoError):
        decode_photo("")
