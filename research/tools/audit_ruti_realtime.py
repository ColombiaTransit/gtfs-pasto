"""Read-only inventory of RUTI Hermes strings and static GTFS pattern mappings.

Only exact allowlisted strings are emitted; no embedded tokens, unrelated URLs,
proprietary bytecode, user records or vehicle positions are exported.
"""
import argparse
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile

BASE = "http://181.49.177.91:8086/if/rs/pasto"
CMS = "https://cms-ruti-set.onrender.com"
PATHS = {"/line/", "/stop/", "/loc/"}
TERMS = {
    BASE, BASE + "/line", *(BASE + p for p in PATHS), *PATHS,
    CMS, "/api/app-rutis", "getLineInfo", "getDataParaderos", "getInfoVehicle",
    "getAlert", "notification", "getInitialNotification", "getDeliveredNotifications",
    "busApiUrl", "busApiToken", "urlSocket", "services", "CURRENT_STOP_ID",
    "VEH_ID", "JRNYPATTRN_ID", "DISP_STOPPOINT_ID", "STOPPOINT_ID",
    "X_COORD", "Y_COORD",
}
SAMPLES = ("1000000386", "1000000387", "1000000388", "1000000385",
           "1000000375", "1000000377", "1000000379", "1000000381", "1000000362")


def hbc_strings(blob):
    if blob[:8] != bytes.fromhex("c61fbc03c103191f"):
        raise ValueError("Not a Hermes bundle")
    version = struct.unpack_from("<I", blob, 8)[0]
    if version not in (90, 96):
        raise ValueError("Unsupported Hermes bytecode version")
    size, _, fc, kc, ic, sc, oc, sz = struct.unpack_from("<8I", blob, 32)
    if size != len(blob):
        raise ValueError("Unexpected bundle length")
    table = 128 + 16 * fc + 4 * kc + 4 * ic
    overflow = table + 4 * sc
    storage = overflow + 8 * oc
    if storage + sz > len(blob):
        raise ValueError("String table exceeds bundle")
    for i in range(sc):
        val = struct.unpack_from("<I", blob, table + i * 4)[0]
        utf16, offset, length = val & 1, (val >> 1) & 0x7fffff, val >> 24
        if length == 255:
            if offset >= oc:
                raise ValueError("Missing overflow string")
            offset, length = struct.unpack_from("<2I", blob, overflow + offset * 8)
        end = offset + length * (2 if utf16 else 1)
        if end > sz:
            raise ValueError("String exceeds storage")
        yield blob[storage + offset:storage + end].decode(
            "utf-16le" if utf16 else "utf-8", errors="replace")


def inspect_apk(path):
    raw = path.read_bytes()
    metadata = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if path.suffix == ".xapk":
            manifest = json.loads(archive.read("manifest.json"))
            metadata = {k: manifest[k] for k in ("package_name", "version_code", "version_name")}
            base = archive.read("com.ruti.apk")
            with zipfile.ZipFile(io.BytesIO(base)) as apk:
                blob = apk.read("assets/index.android.bundle")
        else:
            blob = archive.read("assets/index.android.bundle")
    strings = list(hbc_strings(blob))
    return {"filename": path.name, "source_sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "manifest": metadata,
            "hermes_version": struct.unpack_from("<I", blob, 8)[0],
            "bundle_sha256": hashlib.sha256(blob).hexdigest(),
            "string_count": len(strings), "allowlisted_strings": sorted(set(strings) & TERMS)}


def crosswalk(patterns, routes, stops):
    pmap = collections.defaultdict(set)
    stop_ids = {row["stop_id"] for row in stops}
    route_ids = {row["route_id"] for row in routes}
    pattern_stops = collections.defaultdict(set)
    for row in patterns:
        pmap[row["pattern_id"]].add(row["route_id"])
        pattern_stops[row["pattern_id"]].add(row["stop_id"])
    valid = {p: next(iter(rs)) for p, rs in pmap.items()
             if len(rs) == 1 and rs <= route_ids}
    return {
        "static_route_count": len(route_ids), "static_stop_count": len(stop_ids),
        "static_pattern_count": len(pmap), "unambiguous_pattern_count": len(valid),
        "invalid_or_ambiguous_patterns": sorted(set(pmap) - set(valid)),
        "missing_stop_ids": sorted(set().union(*pattern_stops.values()) - stop_ids),
        "sample_pattern_route_ids": {p: valid.get(p) for p in SAMPLES},
        "pattern_to_route": dict(sorted(valid.items())),
    }


def audit(apks, data):
    def read(name):
        with (data / name).open(newline="", encoding="utf-8-sig") as file:
            return list(csv.DictReader(file))
    return {"apk_inventory": [inspect_apk(p) for p in sorted(apks.glob("*.apk")) +
                              sorted(apks.glob("*.xapk"))],
            "static_crosswalk": crosswalk(read("patterns.csv"), read("routes.csv"), read("stops.csv"))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apks", type=Path)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.apks, args.data), indent=2, sort_keys=True))
