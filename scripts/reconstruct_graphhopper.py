"""Targeted private GraphHopper bus candidates for Pasto.

The original Ruti stop order and positions remain unchanged. Eight complete
patterns and five local windows on four other patterns are routed. No public
router fallback, no inferred boarding, and no raw source coordinates in reports.
"""
import argparse
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
import numpy as np
from correct_route_endpoints import SCALE,cumulative,interpolate

FULL={
    "1000000308":("E6 - CORPONARIÑO",60),
    "1000000312":("C16 - B",81),
    "1000000317":("C16 - A",80),
    "1000000331":("GUALMATÁN",84),
    "1000000332":("GUALMATÁN",81),
    "1000000335":("E7",69),
    "1000000336":("E7",69),
    "1000000369":("C9",70),
}
LOCAL={
    "1000000397":("C12 - A",61,[(58,61)]),
    "1000000385":("C2",62,[(1,3),(60,62)]),
    "1000000388":("C1",88,[(1,5)]),
    "1000000366":("C15",86,[(40,45)]),
}
# Run 48983934866: both historical splice attempts exceeded the 2m seam gate.
# Preserve local diagnostics, but calculate an independent whole-pattern option.
FULL_FALLBACK={
    "1000000385":("C2",62),
    "1000000397":("C12 - A",61),
}
EXPECTED_WINDOWS=sum(len(s[2]) for s in LOCAL.values())+len(FULL)+len(FULL_FALLBACK)
# Pinned observations from successful run 48980958924. Move only the
# identified seam by one stop; the affected next request has nine points.
SEAM_FIXES={
    "1000000308":(8,19908.92),
    "1000000332":(71,27228.82),
    "1000000335":(15,20914.94),
    "1000000369":(36,19139.38),
}
DETOUR_PROBES={
    "1000000312":(25,26,1043.8),
    "1000000317":(29,30,1043.8),
    "1000000397":(60,61,1456.0),
}
MAX_POINTS=8
MAX_SNAP=50.0
MAX_SEAM=2.0

class RoutingError(Exception):
    pass

def endpoint(raw):
    u=urlsplit(raw)
    if u.scheme not in ("http","https") or not u.netloc or u.username or u.password or u.fragment:
        raise RoutingError("missing_or_invalid_private_router")
    path=u.path.rstrip("/")
    if path.endswith(("/route","/info")):
        path=path.rsplit("/",1)[0]
    return urlunsplit((u.scheme,u.netloc,path+"/route",u.query,""))

def distance(a,b):
    return float(np.linalg.norm((np.asarray(a)-np.asarray(b))*SCALE))

def coords(value):
    a=np.asarray(value,dtype=float)
    if a.ndim!=2 or a.shape[1]!=2 or len(a)<2 or not np.isfinite(a).all():
        raise RoutingError("invalid_coordinates")
    if np.any((a[:,0]<-78)|(a[:,0]>-76)|(a[:,1]<0)|(a[:,1]>2)):
        raise RoutingError("coordinates_outside_region")
    return a

def chunk_ranges(n,limit=MAX_POINTS,seam_avoid=()):
    if n<2 or limit<2:
        raise ValueError("Invalid point count")
    boundaries=list(range(1,n,limit-1))+[n]
    for seam in seam_avoid:
        if seam not in boundaries[1:-1]:
            raise ValueError("Expected internal seam missing")
        boundaries[boundaries.index(seam)]-=1
    if any(not 2<=b-a+1<=limit+1 for a,b in zip(boundaries,boundaries[1:])):
        raise ValueError("Invalid shifted seam")
    return [(a-1,b) for a,b in zip(boundaries,boundaries[1:])]

def ordered_positions(line,points,tolerance=2.0):
    """Earliest feasible directed projection; first/last tied to route ends."""
    cum=cumulative(line)
    if cum[-1]<=0 or distance(line[0],points[0])>tolerance or distance(line[-1],points[-1])>tolerance:
        raise RoutingError("endpoint_projection")
    a=line[:-1]*SCALE
    v=np.diff(line,axis=0)*SCALE
    lengths=np.linalg.norm(v,axis=1)
    result=[0.]
    for p in points[1:-1]:
        rel=np.asarray(p)*SCALE-a
        d2=np.sum(v*v,axis=1)
        t=np.clip(np.sum(rel*v,axis=1)/np.maximum(d2,1e-12),0,1)
        projected=cum[:-1]+t*lengths
        # Enforce monotonic positions, including repeated stop visits on loops.
        t=np.maximum(t,np.clip((result[-1]-cum[:-1])/np.maximum(lengths,1e-12),0,1))
        projected=cum[:-1]+t*lengths
        lateral=np.linalg.norm(rel-t[:,None]*v,axis=1)
        feasible=(projected>=result[-1]-1e-7)&(lateral<=tolerance)
        if not feasible.any():
            raise RoutingError("via_order_or_projection")
        result.append(max(result[-1],float(projected[feasible].min())))
    result.append(float(cum[-1]))
    return np.asarray(result)

def detours(points,positions):
    warnings=[]
    for i,(a,b,leg) in enumerate(zip(points[:-1],points[1:],np.diff(positions)),1):
        direct=distance(a,b)
        if leg>max(800,4*direct+200):
            warnings.append({"from_ordinal":i,"to_ordinal":i+1,
                             "direct_m":round(direct,1),"routed_m":round(float(leg),1)})
    return warnings

def parse_path(path,points):
    line=coords(path["points"]["coordinates"])
    snapped=coords(path["snapped_waypoints"]["coordinates"])
    if len(snapped)!=len(points):
        raise RoutingError("snap_count")
    offsets=[distance(a,b) for a,b in zip(points,snapped)]
    if not np.isfinite(offsets).all():
        raise RoutingError("invalid_snap_distance")
    pos=ordered_positions(line,snapped)
    length=float(cumulative(line)[-1])
    reported=float(path["distance"])
    seconds=float(path["time"])/1000
    if not math.isfinite(reported) or not math.isfinite(seconds) or reported<=0 or seconds<=0:
        raise RoutingError("invalid_route_metrics")
    if abs(length-reported)>max(20,reported*.03) or not 1<=length/seconds*3.6<=100:
        raise RoutingError("implausible_route_metrics")
    return line,{"length_m":round(length,2),"drive_seconds":round(seconds,2),
                 "max_snap_m":round(max(offsets),2),
                 "stops_over_50m":[i+1 for i,d in enumerate(offsets) if d>MAX_SNAP],
                 "detours":detours(points,pos)}

def request_chunk(session,url,points):
    import requests
    body={"profile":"bus","points":points.tolist(),"points_encoded":False,
          "instructions":False,"calc_points":True,"ch.disable":True,"pass_through":True}
    mode="flexible_pass_through"
    try:
        r=session.post(url,json=body,timeout=(10,60),allow_redirects=False)
        if r.status_code==400:
            # Keep fallback explicit and do not classify it as a checked candidate.
            body.pop("ch.disable");body.pop("pass_through")
            mode="default_bus_review"
            r=session.post(url,json=body,timeout=(10,60),allow_redirects=False)
        if r.status_code!=200:
            raise RoutingError("HTTP_"+str(r.status_code))
        line,report=parse_path(r.json()["paths"][0],points)
    except requests.RequestException:
        raise RoutingError("router_connection_failure") from None
    except (ValueError,TypeError,KeyError,IndexError):
        raise RoutingError("invalid_router_response") from None
    report["routing_mode"]=mode
    return line,report

def seam_angle(a,b):
    ca,cb=cumulative(a),cumulative(b)
    v=(a[-1]-interpolate(a,ca,max(0,ca[-1]-15)))*SCALE
    w=(interpolate(b,cb,min(15,cb[-1]))-b[0])*SCALE
    n=float(np.linalg.norm(v)*np.linalg.norm(w))
    if n<1e-9:return 0.
    return math.degrees(math.acos(float(np.clip(np.dot(v,w)/n,-1,1))))

def route(session,url,points,seam_avoid=(),ranges=None):
    reports=[];joined=None;previous=None;review=[]
    for start,end in (ranges if ranges is not None else chunk_ranges(len(points),seam_avoid=seam_avoid)):
        try:
            line,report=request_chunk(session,url,points[start:end])
        except RoutingError as exc:
            return None,{"status":"blocked","reason":str(exc),"chunks":reports,
                         "failed_stop_range":[start+1,end]}
        report["stop_range"]=[start+1,end]
        report["stops_over_50m"]=[start+i for i in report["stops_over_50m"]]
        for d in report["detours"]:
            d["from_ordinal"]+=start;d["to_ordinal"]+=start
        reports.append(report)
        if report["routing_mode"]!="flexible_pass_through":review.append("default_bus_routing")
        if report["stops_over_50m"]:review.append("stop_snap")
        if report["detours"]:review.append("long_interstop_detour")
        if joined is None:
            joined=line
        else:
            seam=distance(joined[-1],line[0])
            angle=seam_angle(previous,line)
            report.update(seam_m=round(seam,2),seam_angle_deg=round(angle,1))
            if seam>MAX_SEAM:
                return None,{"status":"blocked","reason":"chunk_seam","chunks":reports}
            if angle>150:review.append("possible_seam_reversal")
            joined=np.vstack([joined,line[1:] if seam<0.001 else line])
        previous=line
    return joined,{"status":"road_candidate_review" if review else "road_candidate_checked",
                   "review_reasons":sorted(set(review)),"chunks":reports,
                   "length_m":round(float(cumulative(joined)[-1]),2),
                   "drive_seconds":round(sum(r["drive_seconds"] for r in reports),2),
                   "max_snap_m":max(r["max_snap_m"] for r in reports)}

def probe_detour(session,url,points,previous_m):
    result={"direct_m":round(distance(*points),2),"previous_context_m":previous_m}
    for direction,ordered in (("forward",points),("reverse",points[::-1])):
        try:
            _,report=request_chunk(session,url,ordered)
            result[direction]={k:v for k,v in report.items() if k!="detours"}
        except RoutingError as exc:
            result[direction]={"reason":str(exc)}
    forward=result["forward"].get("length_m")
    reverse=result["reverse"].get("length_m")
    if forward is None:
        result["status"]="probe_blocked"
    elif abs(forward-previous_m)<=max(50,previous_m*.1):
        result["status"]="standalone_route_reproduces_detour"
    elif forward<previous_m*.6:
        result["status"]="context_or_routing_constraint_review"
    else:
        result["status"]="detour_unresolved"
    if forward is not None and reverse is not None:
        result["directional_length_ratio"]=round(forward/max(reverse,1),2)
    return result

def main():
    parser=argparse.ArgumentParser()
    for arg in ("current","out","temporary"):
        parser.add_argument("--"+arg,type=Path,required=True)
    a=parser.parse_args()
    try:
        url=endpoint(os.getenv("GRAPHHOPPER_URL",""))
        cid=os.getenv("CF_ACCESS_CLIENT_ID","");secret=os.getenv("CF_ACCESS_CLIENT_SECRET","")
        if bool(cid)!=bool(secret):raise RoutingError("incomplete_private_router_credentials")
    except RoutingError as exc:
        a.out.mkdir(parents=True,exist_ok=True)
        (a.out/"graphhopper-report.json").write_text(json.dumps({"status":"blocked","reason":str(exc)},indent=2))
        raise SystemExit(str(exc)) from None
    import requests
    session=requests.Session()
    session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Pasto routing research"})
    if cid:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    rows=defaultdict(list)
    for entry in json.loads((a.current/"rutas.json").read_text()):
        r=entry["record"];rows[str(r["JRNYPATTRN_ID"])].append(r)
    results,features,probes=[],[],[]
    for pid,spec in [*FULL.items(),*LOCAL.items(),*FULL_FALLBACK.items()]:
        name,n,*window=spec
        records=sorted(rows[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
        if len(records)!=n or any(r["ROUT_NM"]!=name or "MV" in (str(r["JRNYPATTRN_NM"])+" "+str(r["ADDR"])).upper() for r in records):
            raise ValueError("Pinned route inventory changed: "+pid)
        points=coords([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in records])
        for lo,hi in window[0] if window else [(1,n)]:
            fix=SEAM_FIXES.get(pid) if not window else None
            line,r=route(session,url,points[lo-1:hi],seam_avoid=(fix[0],) if fix else ())
            if fix:
                r["shifted_seam"]={"previous_ordinal":fix[0],"new_ordinal":fix[0]-1,"previous_length_m":fix[1]}
                if line is not None:
                    delta=r["length_m"]-fix[1]
                    r["shifted_seam"]["length_change_m"]=round(delta,2)
                    if abs(delta)>max(500,fix[1]*.1):
                        r["status"]="road_candidate_review"
                        r["review_reasons"]=sorted(set(r["review_reasons"]+["large_length_change_after_seam_shift"]))
            if pid=="1000000397" and (lo,hi)==(58,61) and line is not None and r["status"]=="road_candidate_review":
                # The isolated 1025 -> 1020 probe was only 10m. Try a split
                # at 1025, retaining the original unless all existing QA
                # checks (including turn angle) pass and length improves.
                alt,check=route(session,url,points[lo-1:hi],ranges=[(0,3),(2,4)])
                selected=bool(alt is not None and check["status"]=="road_candidate_checked"
                              and check["length_m"]<r["length_m"]-500)
                original={"length_m":r["length_m"],"review_reasons":r["review_reasons"]}
                alternative={"status":check["status"],"length_m":check.get("length_m"),
                             "review_reasons":check.get("review_reasons",[]),"reason":check.get("reason"),
                             "chunks":check.get("chunks",[])}
                if selected:
                    line,r=alt,check
                r["c12_context_probe"]={"selected_split":selected,"original":original,"alternative":alternative}
            if pid in FULL_FALLBACK and not window and line is not None:
                # A fallback is not the historical route. Try moving only
                # observed reversing chunk boundaries, retaining the best
                # QA candidate without hiding any remaining warning.
                reversing=tuple(c["stop_range"][0] for c in r["chunks"] if c.get("seam_angle_deg",0)>150)
                if reversing:
                    alt,check=route(session,url,points,seam_avoid=reversing)
                    selected=bool(alt is not None and
                                  len(check.get("review_reasons",[]))<len(r.get("review_reasons",[]))
                                  and abs(check["length_m"]-r["length_m"])<=max(500,r["length_m"]*.1))
                    original={"length_m":r["length_m"],"review_reasons":r["review_reasons"]}
                    if selected:
                        line,r=alt,check
                    r["fallback_seam_probe"]={"shifted_ordinals":list(reversing),"selected":selected,
                        "original":original,"alternative_status":check["status"],
                        "alternative_length_m":check.get("length_m"),"alternative_reasons":check.get("review_reasons",[])}
                r["status"]="road_candidate_review"
                r["review_reasons"]=sorted(set(r.get("review_reasons",[])+["full_reconstruction_after_failed_historical_seam"]))
            result={"pattern_id":pid,"route":name,"scope":"local" if window else "full",
                    "stop_range":[lo,hi],**r}
            results.append(result)
            if line is not None:
                features.append({"type":"Feature","properties":{"pattern_id":pid,"scope":result["scope"],
                    "stop_range":[lo,hi],"status":r["status"],"source":"OpenStreetMap contributors / private GraphHopper",
                    "approved":False},"geometry":{"type":"LineString","coordinates":line.tolist()}})
            print("PASTO_ROAD",json.dumps(result,ensure_ascii=False),flush=True)
            if r.get("reason") in ("HTTP_401","HTTP_403","HTTP_429","router_connection_failure"):
                break
        if results[-1].get("reason") in ("HTTP_401","HTTP_403","HTTP_429","router_connection_failure"):
            break
    if len(results)==EXPECTED_WINDOWS:
        for pid,(lo,hi,previous_m) in DETOUR_PROBES.items():
            ordered=sorted(rows[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
            pair=ordered[lo-1:hi]
            points=coords([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in pair])
            p={"pattern_id":pid,"route":pair[0]["ROUT_NM"],"stop_ordinals":[lo,hi],
               "stop_ids":[str(r["DISP_STOPPOINT_ID"]) for r in pair],
               **probe_detour(session,url,points,previous_m)}
            probes.append(p)
            print("PASTO_DETOUR",json.dumps(p,ensure_ascii=False),flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    a.temporary.mkdir(parents=True,exist_ok=True)
    (a.out/"graphhopper-report.json").write_text(json.dumps({"profile":"bus","expected_windows":EXPECTED_WINDOWS,
        "attempted_windows":len(results),"results":results,"detour_probes":probes,
        "limitations":"Road routing through source stops only. No official corridor, current service, boarding or timetable approval. Driving times exclude dwell and traffic. No raw stop or path coordinates in artifact."},ensure_ascii=False,indent=2))
    (a.temporary/"graphhopper-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features}))
    if len(results)!=EXPECTED_WINDOWS or all(r["status"]=="blocked" for r in results):
        raise SystemExit("Road reconstruction incomplete or all windows blocked")

if __name__=="__main__":
    main()
