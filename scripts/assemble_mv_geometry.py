"""Build the 41 MV shape candidates without assuming passenger authorization."""
import argparse,json,os
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
from audit_route_baseline import records,mv,norm,aliases
from audit_partial_trips import contiguous_matches,stop_ids
from audit_service_windows import read_csv
from assemble_geometry_candidates import project_ordered,join
from correct_route_endpoints import clip,cumulative
from reconstruct_graphhopper import endpoint,route,detours,distance
from review_shape_ambiguity import compare

INDEPENDENT={"1000000305","1000000316","1000000346","1000000350","1000000361"}

def slice_parent(line,pos,start,count):
    i=start-1;j=i+count-1
    if j<len(pos):
        return clip(line,pos[i],pos[j])
    # Only callers with an exact circular stop match may enter here.
    if distance(line[0],line[-1])>2:
        raise ValueError("unclosed_parent_geometry")
    k=j-(len(pos)-1)
    if k>=len(pos):raise ValueError("invalid_wrap")
    parts=[]
    if pos[i]<pos[-1]:parts.append(clip(line,pos[i],pos[-1]))
    if pos[k]>pos[0]:parts.append(clip(line,pos[0],pos[k]))
    return join(parts)[0]

def coordinates(rows):
    return np.array([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in rows])

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","official","assembled","out","temporary"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    import requests
    url=endpoint(os.getenv("GRAPHHOPPER_URL",""))
    cid=os.getenv("CF_ACCESS_CLIENT_ID","");secret=os.getenv("CF_ACCESS_CLIENT_SECRET","")
    if bool(cid)!=bool(secret):raise ValueError("incomplete_router_credentials")
    session=requests.Session()
    session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Pasto partial routing research"})
    if cid:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    lookup=aliases(read_csv(a.official))
    rows=defaultdict(list)
    for r in records(a.current,"rutas"):rows[str(r["JRNYPATTRN_ID"])].append(r)
    codes={};marked=[]
    for pid,rr in rows.items():
        rr.sort(key=lambda r:int(r["VEH_VIA_SEQ"]))
        c=set().union(*(lookup.get(norm(r["ROUT_NM"]),set()) for r in rr))
        if len(c)!=1:raise ValueError("ambiguous_route")
        codes[pid]=next(iter(c))
        if all(mv(r)[0] for r in rr):marked.append(pid)
    raw=json.loads((a.assembled/"assembled-candidates.geojson").read_text())["features"]
    parents={f["properties"]["pattern_id"]:f for f in raw}
    parent_pos={}
    for pid,f in parents.items():
        line=np.asarray(f["geometry"]["coordinates"],dtype=float)
        parent_pos[pid]=project_ordered(line,coordinates(rows[pid]))[0]
    output=[];reports=[]
    for pid in sorted(marked):
        points=coordinates(rows[pid]);ids=stop_ids(rows[pid])
        candidates=[];errors=[]
        for mid,f in parents.items():
            if codes[pid]!=codes[mid]:continue
            base=np.asarray(f["geometry"]["coordinates"],dtype=float)
            for start in contiguous_matches(ids,stop_ids(rows[mid])):
                try:
                    line=slice_parent(base,parent_pos[mid],start,len(ids))
                    positions,offset=project_ordered(line,points)
                    candidates.append((mid,start,line,positions,offset,f["properties"]["status"]))
                except ValueError as exc:
                    errors.append({"parent":mid,"start":start,"reason":str(exc)})
        report={"pattern_id":pid,"route_code":codes[pid],"stop_visits":len(ids),
                "parent_candidate_count":len(candidates),"failed_parent_candidates":errors,
                "status":"blocked"}
        review=[]
        try:
            if candidates:
                # Prefer exact source name, then checked parent, then lower stop offset.
                candidates.sort(key=lambda c:(rows[c[0]][0]["ROUT_NM"]!=rows[pid][0]["ROUT_NM"],
                   c[5]!="assembled_checked",float(np.mean(c[4]**2)),c[0],c[1]))
                mid,start,line,positions,offset,state=candidates[0]
                report.update(source="parent_subpath",parent_pattern_id=mid,parent_start_ordinal=start)
                comparisons=[]
                for other in candidates[1:]:
                    dl,ds=compare(line,other[2])
                    comparisons.append({"parent":other[0],"start":other[1],"length_delta_m":round(dl,2),
                        "max_sample_separation_m":round(ds,2)})
                    if dl>20 or ds>15:review.append("distinct_parent_candidates")
                report["alternative_parents"]=comparisons
                if state!="assembled_checked":review.append("parent_review")
            elif pid in INDEPENDENT:
                line,r=route(session,url,points)
                report.update(source="independent_bus",routing=r)
                if line is None:raise ValueError(r.get("reason","routing_failed"))
                reversing=tuple(c["stop_range"][0] for c in r["chunks"] if c.get("seam_angle_deg",0)>150)
                if reversing:
                    alt,check=route(session,url,points,seam_avoid=reversing)
                    if alt is not None and len(check.get("review_reasons",[]))<len(r.get("review_reasons",[])) and abs(check["length_m"]-r["length_m"])<=max(500,r["length_m"]*.1):
                        line,r=alt,check
                    report["shifted_seam_probe"]={"ordinals":list(reversing),"result":check}
                    report["routing"]=r
                review.extend(r.get("review_reasons",[]))
                review.append("independent_partial_corridor")
                positions,offset=project_ordered(line,points)
            else:
                raise ValueError("no_valid_exact_parent_slice")
            warnings=detours(points,positions)
            if warnings:
                review.append("long_interstop_detour")
                report["detours"]=warnings
            report.update(status="partial_review" if review else "partial_checked",
                review_reasons=sorted(set(review)),length_m=round(float(cumulative(line)[-1]),2),
                max_stop_distance_m=round(float(offset.max()),2))
            output.append({"type":"Feature","properties":{"pattern_id":pid,"source":report["source"],
                "status":report["status"],"approved":False},"geometry":{"type":"LineString","coordinates":line.tolist()}})
        except ValueError as exc:
            report["reason"]=str(exc)
        reports.append(report)
        print("PASTO_MV_GEOMETRY",json.dumps(report,ensure_ascii=False),flush=True)
    if len(reports)!=41:raise ValueError("Expected 41 MV patterns")
    a.out.mkdir(parents=True,exist_ok=True);a.temporary.mkdir(parents=True,exist_ok=True)
    summary={"counts":dict(Counter(r["status"] for r in reports)),"patterns":reports,
       "limitations":"Geometry candidates only; source stop coordinates unchanged; no passenger approval or departure assignment. Distinct parents and independent corridors require review."}
    (a.out/"mv-geometry-report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    (a.temporary/"mv-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":output}))
    print("PASTO_MV_GEOMETRY_SUMMARY",json.dumps(summary["counts"]),flush=True)

if __name__=="__main__":main()
