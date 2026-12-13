"""One-time conversion: ward boundary parquet -> compact JSON the app reads at runtime.

    pip install pyarrow            # needed only for this script, not for the app
    python scripts/build_ward_boundaries.py data-source/wards_bengaluru_gba.bbox.parquet

The parquet file lives in data-source/ (kept out of git; only the JSON below is committed).
Writes nammavoice/data/ward_boundaries.json. Each ward is keyed by corporation + ward number
(numbers restart in every corporation). Coordinates are rounded to 5 decimals (about 1 m).
"""
import json
import struct
import sys
from pathlib import Path

import pyarrow.parquet as pq

OUT = Path(__file__).resolve().parent.parent / "nammavoice" / "data" / "ward_boundaries.json"
DECIMALS = 5


def _read_polygon(buf: bytes, pos: int, endian: str, has_z: bool) -> tuple[list[list[list[float]]], int]:
    (n_rings,) = struct.unpack_from(endian + "I", buf, pos)
    pos += 4
    rings = []
    step = 3 if has_z else 2
    for _ in range(n_rings):
        (n_pts,) = struct.unpack_from(endian + "I", buf, pos)
        pos += 4
        vals = struct.unpack_from(endian + "d" * (n_pts * step), buf, pos)
        pos += 8 * n_pts * step
        ring, last = [], None
        for i in range(0, len(vals), step):
            pt = [round(vals[i], DECIMALS), round(vals[i + 1], DECIMALS)]
            if pt != last:
                ring.append(pt)
            last = pt
        if len(ring) >= 4:
            rings.append(ring)
    return rings, pos


def parse_wkb(buf: bytes, pos: int = 0) -> tuple[list[list[list[list[float]]]], int]:
    """Polygons found in a WKB Polygon or MultiPolygon: [polygon[ring[[lon, lat], ...]]]."""
    endian = "<" if buf[pos] == 1 else ">"
    (gtype,) = struct.unpack_from(endian + "I", buf, pos + 1)
    pos += 5
    has_z = bool(gtype & 0x80000000) or 1000 < gtype < 2000 or 3000 < gtype < 4000
    base = (gtype & 0x0FFFFFFF) % 1000
    if base == 3:
        rings, pos = _read_polygon(buf, pos, endian, has_z)
        return ([rings] if rings else []), pos
    if base == 6:
        (count,) = struct.unpack_from(endian + "I", buf, pos)
        pos += 4
        polys: list = []
        for _ in range(count):
            sub, pos = parse_wkb(buf, pos)
            polys.extend(sub)
        return polys, pos
    raise ValueError(f"unsupported geometry type {gtype}")


def main(path: str) -> None:
    table = pq.read_table(path, columns=["Corporation", "ward_id", "ward_name", "geom"]).to_pylist()
    wards = []
    for row in table:
        polys, _ = parse_wkb(row["geom"])
        if not polys:
            raise SystemExit(f"no polygon for {row['Corporation']} ward {row['ward_id']}")
        xs = [p[0] for poly in polys for ring in poly for p in ring]
        ys = [p[1] for poly in polys for ring in poly for p in ring]
        wards.append(
            {
                "c": row["Corporation"].strip().lower(),
                "n": int(row["ward_id"]),
                "name": row["ward_name"],
                "bbox": [min(xs), min(ys), max(xs), max(ys)],
                "polys": polys,
            }
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"wards": wards}, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {len(wards)} wards, {OUT.stat().st_size / 1e6:.2f} MB -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
