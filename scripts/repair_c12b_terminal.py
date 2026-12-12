"""Targeted C12-B geometry repair: retain original unless evidence improves."""
import argparse,json,os
from collections import defaultdict
from pathlib import Path
import numpy as np
from audit_route_baseline import records
from assemble_geometry_candidates import project_ordered,splice,corridor_metrics
from correct_route_endpoints import cumulative
from reconstruct_graphhopper import endpoint,route,detours

TARGETS={"1000000393":86,"1000000395":52}

def duplicates(pos):
    return int(np.sum(np.diff(np.round(pos,3))<=0))

def evaluate(line,points,base_length,base_warnings):
    pos,err=project_ordered(line,points)
    length=float(cumulative(line)[-1])
    warnings=detours(points,pos)
    old={(w["from_ordinal"],w["to_ordinal"]) for w in base_warnings}
    new=[w for w in warnings if (w["from_ordinal"],w["to_ordinal"]) not in old]
    return {"duplicate_chainages":duplicates(pos),"length_m":round(length,2),
            "max_stop_offset_m":round(float(err.max()),2),"new_detours":new,
            "length_change_m":round(length-base_length,2),
            "acceptable":duplicates(pos)==0 and not new and abs(length-base_length)<=max(500,.05*base_length)}

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","assembled","out"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    import requests
    url=endpoint(os.getenv("GRAPHHOPPER_URL",""))
    cid=os.getenv("CF_ACCESS_CLIENT_ID","");secret=os.getenv("CF_ACCESS_CLIENT_SECRET","")
    if bool(cid)!=bool(secret):raise ValueError("incomplete_router_credentials")
    session=requests.Session()
    if cid:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    rows=defaultdict(list)
    for r in records(a.current,"rutas"):rows[str(r["JRNYPATTRN_ID"])].append(r)
    path=a.assembled/"assembled-candidates.geojson"
    collection=json.loads(path.read_text())
    reports=[]
    for f in collection["features"]:
        pid=f["properties"]["pattern_id"]
        if pid not in TARGETS:continue
        rr=sorted(rows[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
        k=TARGETS[pid]
        if len(rr)!=k+1 or str(rr[k-1]["DISP_STOPPOINT_ID"])!="1025" or str(rr[k]["DISP_STOPPOINT_ID"])!="1020":
            # Never guess an updated sequence.
            reports.append({"pattern_id":pid,"status":"unexpected_target_sequence"})
            continue
        points=np.array([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in rr])
        base=np.asarray(f["geometry"]["coordinates"],dtype=float)
        pos,err=project_ordered(base,points)
        length=float(cumulative(base)[-1]);old=detours(points,pos)
        report={"pattern_id":pid,"status":"original_retained","original_duplicates":duplicates(pos),"attempts":[]}
        if not duplicates(pos):
            report["status"]="already_strict"
            reports.append(report);continue
        for count in (4,6,8):
            lo=max(1,len(rr)-count+1);hi=len(rr)
            candidate,rrt=route(session,url,points[lo-1:hi])
            attempt={"stop_range":[lo,hi],"routing_status":rrt["status"],"routing_review":rrt.get("review_reasons",[])}
            report["attempts"].append(attempt)
            if candidate is None or rrt["status"]!="road_candidate_checked":
                continue
            try:
                line,patches,seams=splice(base,pos,[(lo,hi,candidate)])
                check=evaluate(line,points,length,old)
                attempt.update(check=check,patches=patches,seams=seams)
                if check["acceptable"]:
                    comparison=corridor_metrics(base,line)
                    attempt["corridor"]=comparison
                    if min(comparison["reference_to_candidate"]["share_within_50m"],comparison["candidate_to_reference"]["share_within_50m"])<.98:
                        continue
                    f["geometry"]["coordinates"]=line.tolist()
                    f["properties"]["status"]="assembled_review"
                    f["properties"]["source"]="targeted_c12b_road_patch"
                    report["status"]="candidate_repaired";break
            except ValueError as exc:
                attempt["reason"]=str(exc)
        reports.append(report)
    if len(reports)!=len(TARGETS):raise ValueError("Missing C12-B targets")
    # Keep the original file if all attempts fail.
    if any(r["status"]=="candidate_repaired" for r in reports):
        path.write_text(json.dumps(collection))
    result={"patterns":reports,"limitations":"Targeted local correction only. No stop edits, invented chainages, or forced joins. Canonical validator must independently verify resulting feed."}
    a.out.write_text(json.dumps(result,indent=2))
    print("PASTO_C12B_REPAIR",json.dumps(result),flush=True)

if __name__=="__main__":main()
