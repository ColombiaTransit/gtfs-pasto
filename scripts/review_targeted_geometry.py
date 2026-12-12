"""Targeted review of four known excess-loop ambiguities and four small offsets.

No new geometry is drawn, no stop coordinate is moved, and no pattern is
classified as authorized. The selected paths remain historical candidates.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from correct_route_endpoints import SCALE, cumulative, interpolate, clip, validate_projection

LOOPS = {
    "1000000347": ("PUENTE TABLA", [10,11]),
    "1000000368": ("C10", [22,23]),
    "1000000372": ("E5", [48,49]),
    "1000000393": ("C12 - B", [29]),
}
LOCAL = {
    "1000000397": ("C12 - A", [28]),
    "1000000385": ("C2", [2,3]),
    "1000000388": ("C1", [35,34,0,1]),
    "1000000366": ("C15", [34,35]),
}
LARGE = {
    "1000000308": "E6 - CORPONARIÑO",
    "1000000312": "C16 - B",
    "1000000317": "C16 - A",
    "1000000331": "GUALMATÁN",
    "1000000332": "GUALMATÁN",
    "1000000335": "E7",
    "1000000336": "E7",
    "1000000369": "C9",
}

def loop_evidence(base, alternative, base_segments, alt_segments):
    """Require one extra historical segment and a long stop-free interval."""
    bp,ap=np.asarray(base,dtype=float),np.asarray(alternative,dtype=float)
    if len(bp)<2 or bp.shape!=ap.shape or not np.isfinite(bp).all() or not np.isfinite(ap).all():
        return {"reject":False,"reason":"invalid_projection"}
    if np.any(np.diff(bp)<-0.02) or np.any(np.diff(ap)<-0.02):
        return {"reject":False,"reason":"unordered_projection"}
    insertion=[i for i in range(len(alt_segments))
               if alt_segments[:i]+alt_segments[i+1:]==base_segments]
    gap_delta=np.diff(ap)-np.diff(bp)
    index=int(np.argmax(gap_delta))
    extra=float(gap_delta.sum())
    rest=np.delete(gap_delta,index)
    rest_max=float(np.max(np.abs(rest))) if len(rest) else 0.
    reject=(len(insertion)==1 and alt_segments[insertion[0]] in (28,29)
            and extra>20000 and gap_delta[index]>20000
            and abs(extra-gap_delta[index])<=100 and rest_max<=100)
    return {"reject":bool(reject),"extra_length_m":round(extra,2),
            "largest_gap_increase_m":round(float(gap_delta[index]),2),
            "max_other_gap_change_m":round(rest_max,2),
            "between_stop_ordinals":[index+1,index+2],
            "inserted_segment":alt_segments[insertion[0]] if len(insertion)==1 else None}

def local_evidence(distances):
    values=np.asarray(distances,dtype=float)
    if len(values)<2 or not np.isfinite(values).all() or np.any(values<0):
        raise ValueError("Invalid stop distances")
    return {"stops_over_50m":int(np.sum(values>50)),
            "stops_over_100m":int(np.sum(values>100)),
            "max_distance_m":round(float(values.max()),2),
            "rms_m":round(float(np.sqrt(np.mean(values**2))),2),
            "outlier_ordinals":[int(i+1) for i in np.flatnonzero(values>50)]}

def main():
    parser=argparse.ArgumentParser()
    for arg in ("historical","current","out","temporary"):
        parser.add_argument("--"+arg,type=Path,required=True)
    a=parser.parse_args()
    matches={r["pattern_id"]:r for r in json.loads((a.historical/"shape-match-report.json").read_text())["patterns"]}
    groups=json.loads((a.historical/"geometry-groups-candidates.json").read_text())
    lines=[np.array([[float(x["record"]["Longitude"]),float(x["record"]["Latitude"])] for x in g]) for g in groups]
    stops=defaultdict(list)
    for entry in json.loads((a.current/"rutas.json").read_text()):
        r=entry["record"]
        stops[str(r["JRNYPATTRN_ID"])].append(r)
    results,features=[],[]
    def ordered(pid):
        return sorted(stops[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
    def line(c):
        return np.concatenate([lines[i] for i in c["segments"]])
    for pid,(name,segments) in LOOPS.items():
        m=matches[pid]
        best=m["best"]
        if m["route"]!=name or m["mv_filter"] or m["status"]!="review_ambiguity" or best["segments"]!=segments:
            raise ValueError("Pinned loop baseline changed "+pid)
        rows=ordered(pid)
        best_line=line(best)
        best_proj=best["stop_positions_m"]
        validate_projection(best_line,rows,best_proj,best["stop_distances_m"])
        checks=[]
        for c in m["competitive_candidates"][1:]:
            evidence=loop_evidence(best_proj,c["stop_positions_m"],segments,c["segments"])
            try:
                validate_projection(line(c),rows,c["stop_positions_m"],c["stop_distances_m"])
            except ValueError as exc:
                evidence.update(reject=False,reason=str(exc))
            checks.append({"segments":c["segments"],**evidence})
        selected=bool(checks and all(c["reject"] for c in checks))
        if selected:
            trimmed=clip(best_line,best_proj[0],best_proj[-1])
            pos=np.maximum(0,np.asarray(best_proj)-best_proj[0])
            pos[-1]=cumulative(trimmed)[-1]
            validate_projection(trimmed,rows,pos,best["stop_distances_m"])
            features.append({"type":"Feature","properties":{"pattern_id":pid,"status":"loop_rejected_candidate"},
                             "geometry":{"type":"LineString","coordinates":trimmed.tolist()}})
        results.append({"pattern_id":pid,"route":name,"status":"loop_rejected_candidate" if selected else "loop_still_review","selected_segments":segments if selected else None,"checks":checks})
    for pid,(name,segments) in LOCAL.items():
        m=matches[pid]
        best=m["best"]
        if m["route"]!=name or m["mv_filter"] or m["status"]!="review_distance" or best["segments"]!=segments:
            raise ValueError("Pinned local baseline changed "+pid)
        rows=ordered(pid)
        evidence=local_evidence(best["stop_distances_m"])
        if len(rows)!=len(best["stop_distances_m"]):
            raise ValueError("Stop count changed")
        # Show same stop ID across other patterns to identify shared issues.
        affected=[]
        for i in evidence["outlier_ordinals"]:
            r=rows[i-1]
            sid=str(r["DISP_STOPPOINT_ID"])
            other=[p for p,records in stops.items() if p!=pid and any(str(s["DISP_STOPPOINT_ID"])==sid for s in records)]
            affected.append({"ordinal":i,"stop_id":sid,"distance_m":best["stop_distances_m"][i-1],
                             "other_pattern_ids":sorted(other)})
        results.append({"pattern_id":pid,"route":name,"status":"local_offset_review","segments":segments,
                        **evidence,"affected_stops":affected})
    for pid,name in LARGE.items():
        m=matches[pid]
        if m["route"]!=name or m["mv_filter"] or m["status"] not in ("unmatched","review_distance"):
            raise ValueError("Pinned large deviation baseline changed "+pid)
        results.append({"pattern_id":pid,"route":name,"status":"road_reconstruction_required",
                        "historical_status":m["status"],"max_distance_m":(m["best"] or {}).get("max_m"),
                        "stop_visits":len(ordered(pid))})
    a.out.mkdir(parents=True,exist_ok=True)
    a.temporary.mkdir(parents=True,exist_ok=True)
    for r in results:
        print("PASTO_TARGET",json.dumps(r,ensure_ascii=False),flush=True)
    (a.out/"targeted-geometry-review.json").write_text(json.dumps({"patterns":results,"limitations":"Historical candidates, no stop coordinate changes or road/legal approval. Local offsets are diagnostic only. Large deviations require independent routing."},ensure_ascii=False,indent=2))
    (a.temporary/"loop-rejected-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features}))

if __name__=="__main__":
    main()
