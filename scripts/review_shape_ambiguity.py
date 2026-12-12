"""Resolve only four known ambiguous historical shape candidates.

Compare all competitive candidates after endpoint clipping. Equivalent candidates
remain historical geometry candidates, not current road or service approvals.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from correct_route_endpoints import SCALE, cumulative, interpolate, clip, validate_projection

TARGETS = {"1000000347":"PUENTE TABLA","1000000368":"C10","1000000372":"E5","1000000393":"C12 - B"}

def compare(a,b):
    ca,cb=cumulative(a),cumulative(b)
    length_delta=abs(ca[-1]-cb[-1])
    fractions=np.linspace(0,1,max(2,int(np.ceil(max(ca[-1],cb[-1])/5))+1))
    aa=np.array([interpolate(a,ca,t*ca[-1]) for t in fractions])
    bb=np.array([interpolate(b,cb,t*cb[-1]) for t in fractions])
    distance=np.linalg.norm((aa-bb)*SCALE,axis=1)
    return float(length_delta),float(distance.max())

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
    for pid,name in TARGETS.items():
        m=matches[pid]
        if m["route"]!=name or m["mv_filter"] or m["status"]!="review_ambiguity":
            raise ValueError("Pinned baseline changed for "+pid)
        rows=sorted(stops[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
        candidates=m["competitive_candidates"]
        if len(candidates)<2 or candidates[0]["segments"]!=m["best"]["segments"]:
            raise ValueError("Incomplete ambiguity candidates "+pid)
        geometries=[]
        checks=[]
        for c in candidates:
            line=np.concatenate([lines[i] for i in c["segments"]])
            pos=c["stop_positions_m"]
            check={"segments":c["segments"],"max_stop_distance_m":c["max_m"]}
            try:
                validate_projection(line,rows,pos,c["stop_distances_m"])
                trimmed=clip(line,pos[0],pos[-1])
                projected=np.maximum(0,np.asarray(pos)-pos[0])
                projected[-1]=cumulative(trimmed)[-1]
                validate_projection(trimmed,rows,projected,c["stop_distances_m"])
            except ValueError as exc:
                check["error"]=str(exc)
                checks.append(check)
                geometries.append(None)
                continue
            geometries.append(trimmed)
            checks.append(check)
        reference=geometries[0]
        equivalent=reference is not None
        for g,check in zip(geometries,checks):
            if g is None or reference is None:
                equivalent=False
                continue
            length_delta,max_separation=compare(reference,g)
            check.update(length_delta_m=round(length_delta,2),max_sample_separation_m=round(max_separation,2))
            if length_delta>20 or max_separation>15:
                equivalent=False
        result={"pattern_id":pid,"route":name,"status":"equivalent_trimmed_candidates" if equivalent else "distinct_or_invalid_candidates_review",
                "candidate_count":len(candidates),"comparisons":checks}
        results.append(result)
        if equivalent:
            features.append({"type":"Feature","properties":{"pattern_id":pid,"status":result["status"]},
                             "geometry":{"type":"LineString","coordinates":reference.tolist()}})
        print("PASTO_AMBIGUITY",json.dumps(result,ensure_ascii=False),flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    a.temporary.mkdir(parents=True,exist_ok=True)
    (a.out/"ambiguity-review.json").write_text(json.dumps({"patterns":results,"thresholds":{"length_difference_m":20,"sample_separation_m":15,"sample_step_m":5},"limitations":"Comparisons only for four specified patterns and competitive historical candidates. Not current service or road verification."},indent=2,ensure_ascii=False))
    (a.temporary/"equivalent-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features}))

if __name__=="__main__":
    main()
