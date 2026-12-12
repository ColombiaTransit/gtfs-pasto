"""Targeted endpoint corrections for nine reviewed Ruti pattern IDs.

Clip the original directed geometry at the ordered stop projections, preserving
interior vertices. Never draw artificial connectors or approve passenger service.
Raw candidate coordinates remain in the temporary runner directory.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
import numpy as np

TARGETS = {
    "1000000333": ("E7", [52, 53]),
    "1000000339": ("C6 - CATAMBUCO", [12, 13]),
    "1000000340": ("C6 - CATAMBUCO", [12, 13]),
    "1000000343": ("C6 - COBA NEGRA", [12, 13]),
    "1000000348": ("C5 VARIANTE", [10, 11]),
    "1000000351": ("C5 VARIANTE", [10, 11]),
    "1000000382": ("E1", [40, 41]),
    "1000000394": ("C12 - B", [29]),
    "1000000395": ("C12 - B", [23, 22, 29]),
}
SCALE = np.array([111195 * math.cos(math.radians(1.2)), 111195])

def cumulative(line):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0)*SCALE, axis=1))]

def interpolate(line, cum, pos):
    pos = min(max(float(pos), 0.), float(cum[-1]))
    if pos == cum[-1]:
        return line[-1].copy()
    i = max(0, int(np.searchsorted(cum, pos, side="right"))-1)
    return line[i] + (line[i+1]-line[i])*((pos-cum[i])/(cum[i+1]-cum[i]))

def clip(line, start, end):
    line = np.asarray(line, dtype=float)
    if line.ndim != 2 or line.shape[1] != 2 or len(line) < 2 or not np.isfinite(line).all():
        raise ValueError("Invalid line")
    cum = cumulative(line)
    if not (math.isfinite(start) and math.isfinite(end) and -0.02 <= start < end <= cum[-1]+0.02):
        raise ValueError("Invalid clip bounds")
    start, end = max(0., start), min(float(cum[-1]), end)
    keep = (cum > start) & (cum < end)
    result = np.vstack([interpolate(line,cum,start), line[keep], interpolate(line,cum,end)])
    result = result[np.r_[True, np.any(np.diff(result,axis=0)!=0,axis=1)]]
    if len(result) < 2 or abs(cumulative(result)[-1]-(end-start)) > 0.05:
        raise ValueError("Clip length mismatch")
    return result

def validate_projection(line, rows, positions, reported_distances):
    """Check all ordered stop projections using exactly the historical metric."""
    cum = cumulative(line)
    pos = np.asarray(positions, dtype=float)
    reported = np.asarray(reported_distances, dtype=float)
    if len(rows) < 2 or len(pos) != len(rows) or len(reported) != len(rows):
        raise ValueError("Projection count mismatch")
    if not (np.isfinite(pos).all() and np.isfinite(reported).all()):
        raise ValueError("Nonfinite projection")
    if np.any(np.diff(pos) < -0.011) or pos[0] < -0.02 or pos[-1] > cum[-1]+0.02:
        raise ValueError("Invalid ordered projections")
    stops = np.array([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in rows])
    projected = np.array([interpolate(line,cum,p) for p in pos])
    distances = np.linalg.norm((stops-projected)*SCALE,axis=1)
    if not np.isfinite(distances).all() or distances.max() > 50.02 or np.max(np.abs(distances-reported)) > 0.05:
        raise ValueError("Stop distance validation failed")
    return distances

def main():
    parser = argparse.ArgumentParser()
    for arg in ("historical","current","out","temporary"):
        parser.add_argument("--"+arg, type=Path, required=True)
    a = parser.parse_args()
    matches = {r["pattern_id"]:r for r in json.loads((a.historical/"shape-match-report.json").read_text())["patterns"]}
    features = {str(f["properties"]["pattern_id"]):f for f in json.loads((a.historical/"shape-candidates.geojson").read_text())["features"]}
    rows = defaultdict(list)
    for entry in json.loads((a.current/"rutas.json").read_text()):
        r = entry["record"]
        rows[str(r["JRNYPATTRN_ID"])].append(r)
    output, clipped = [], []
    for pid,(name,segments) in TARGETS.items():
        match = matches[pid]
        best = match["best"]
        if match["status"]!="review_endpoints" or match["mv_filter"] or match["route"]!=name or best["segments"]!=segments:
            raise ValueError("Pinned baseline changed for "+pid)
        stops = sorted(rows[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
        line = np.asarray(features[pid]["geometry"]["coordinates"],dtype=float)
        positions = best["stop_positions_m"]
        distances = validate_projection(line,stops,positions,best["stop_distances_m"])
        new_line = clip(line,positions[0],positions[-1])
        new_positions = np.maximum(0,np.asarray(positions)-positions[0])
        new_positions[-1] = cumulative(new_line)[-1]
        new_distances = validate_projection(new_line,stops,new_positions,best["stop_distances_m"])
        result = {"pattern_id":pid,"route":name,"status":"trimmed_candidate_review",
                  "segments":segments,"stop_visits":len(stops),
                  "original_length_m":round(float(cumulative(line)[-1]),2),
                  "trimmed_length_m":round(float(cumulative(new_line)[-1]),2),
                  "removed_start_m":round(float(positions[0]),2),
                  "removed_end_m":round(float(cumulative(line)[-1]-positions[-1]),2),
                  "max_stop_distance_before_m":round(float(distances.max()),2),
                  "max_stop_distance_after_m":round(float(new_distances.max()),2),
                  "requires_review":["official endpoint and road direction","passenger service status","source rights"]}
        output.append(result)
        clipped.append({"type":"Feature","properties":{"pattern_id":pid,"status":result["status"]},
                        "geometry":{"type":"LineString","coordinates":new_line.tolist()}})
        print("PASTO_TRIM",json.dumps(result,ensure_ascii=False),flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    a.temporary.mkdir(parents=True,exist_ok=True)
    (a.out/"endpoint-corrections.json").write_text(json.dumps({"patterns":output,"limitations":"Historical source only; clipping verifies stop alignment, not terminal authorization or passenger operations. No original coordinates in artifact."},ensure_ascii=False,indent=2))
    (a.temporary/"endpoint-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":clipped}))

if __name__=="__main__":
    main()
