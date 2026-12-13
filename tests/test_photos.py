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


# ---- the demo photo on the sample pothole report ----

SAMPLE_REF_SUFFIX = "-SMP1"


def _samples(monkeypatch):
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    items = client.get("/api/complaints?limit=20").json()
    return {i["reference_id"].rsplit("-", 1)[-1]: i for i in items if i["is_sample"]}


def test_sample_pothole_report_has_its_photo_and_the_others_do_not(monkeypatch):
    samples = _samples(monkeypatch)
    pothole = samples["SMP1"]
    assert pothole["category"] == "pothole" and pothole["status"] == "RESOLVED"
    assert pothole["has_photo"] is True
    assert samples["SMP2"]["has_photo"] is False and samples["SMP3"]["has_photo"] is False
    got = client.get(f"/api/complaints/{pothole['reference_id']}/photo")
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    from nammavoice.storage import SAMPLE_PHOTO_DIR

    assert got.content == (SAMPLE_PHOTO_DIR / "pothole.jpg").read_bytes()
    assert got.content.startswith(b"\xff\xd8\xff") and got.content.endswith(b"\xff\xd9")


def test_an_older_database_without_the_photo_gets_it_added(monkeypatch):
    import sqlite3

    from nammavoice.storage import get_db_path, init_db

    ref = _samples(monkeypatch)["SMP1"]["reference_id"]
    # Simulate a database made before photos existed: no photo recorded, no file on disk.
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("UPDATE complaints SET photo_file = NULL WHERE reference_id = ?", (ref,))
    (get_photo_dir() / f"{ref}.jpg").unlink()
    init_db()  # every start-up (and every storage call) runs this
    assert client.get(f"/api/complaints/{ref}").json()["has_photo"] is True
    assert client.get(f"/api/complaints/{ref}/photo").status_code == 200


def test_no_sample_photo_when_samples_are_switched_off():
    # The autouse fixture sets NAMMAVOICE_SEED=0: no samples at all, so no photos either.
    assert client.get("/api/complaints").json() == []
    assert not get_photo_dir().exists() or not list(get_photo_dir().iterdir())
