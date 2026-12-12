"""Assemble one reviewable geometry per unmarked Pasto pattern.

Keep original stop IDs, order and coordinates. Use checked historical paths
and the specific GraphHopper windows from the preceding workflow. A failed
seam or ordered-stop check is explicit, never silently replaced by a straight
line. Source geometries remain temporary; upload aggregate diagnostics only.
"""
import argparse
import json
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
from correct_route_endpoints import SCALE, cumulative, interpolate, clip, validate_projection
from reconstruct_graphhopper import FULL, FULL_FALLBACK, LOCAL, distance, seam_angle, detours

MAX_JOIN=2.0
MAX_OFFSET=50.02
MAX_SEAM_SHIFT=60.0

def project_ordered(line, points, tolerance=MAX_OFFSET):
    """Minimum squared error among monotone projections within tolerance."""
    cum=cumulative(line)
    a=line[:-1]*SCALE
    v=np.diff(line,axis=0)*SCALE
    length=np.linalg.norm(v,axis=1)
    rel=points[:,None,:]*SCALE-a[None,:,:]
    t=np.clip(np.sum(rel*v[None,:,:],axis=2)/np.maximum(length**2,1e-12)[None,:],0,1)
    d2=np.sum((rel-t[:,:,None]*v[None,:,:])**2,axis=2)
    along=cum[:-1][None,:]+t*length[None,:]
    # Endpoints correspond to first/last stop, not a later visit to a loop.
    along[0,0]=0
    d2[0,:]=np.inf
    d2[0,0]=distance(points[0],line[0])**2
    along[-1,-1]=cum[-1]
    d2[-1,:]=np.inf
    d2[-1,-1]=distance(points[-1],line[-1])**2
    d2[d2>tolerance**2]=np.inf
    cost=d2[0].copy()
    parents=[]
    ix=np.arange(len(cost))
    for k in range(1,len(points)):
        prefix=np.minimum.accumulate(cost)
        best=np.maximum.accumulate(np.where(cost==prefix,ix,0))
        prior=np.r_[np.inf,prefix[:-1]]
        prev=np.r_[-1,best[:-1]]
        same=(along[k]>=along[k-1]-1e-7)&(cost<=prior)
        prior=np.where(same,cost,prior)
        prev=np.where(same,ix,prev)
        cost=d2[k]+prior
        parents.append(prev)
    j=int(np.argmin(cost))
    if not np.isfinite(cost[j]):
        raise ValueError("no_ordered_stop_projection_within_50m")
    indices=[j]
    for parent in reversed(parents):
        j=int(parent[j])
        indices.append(j)
    indices=np.array(indices[::-1])
    pos=along[np.arange(len(points)),indices]
    error=np.sqrt(d2[np.arange(len(points)),indices])
    if np.any(np.diff(pos)<-1e-6):
        raise ValueError("nonmonotone_stop_projection")
    return pos,error

def seam_position(line,point,target,lower,upper):
    cum=cumulative(line)
    lo=max(0.,lower,target-MAX_SEAM_SHIFT)
    hi=min(float(cum[-1]),upper,target+MAX_SEAM_SHIFT)
    if lo>hi:
        raise ValueError("seam_window")
    a=line[:-1]*SCALE
    v=np.diff(line,axis=0)*SCALE
    length=np.linalg.norm(v,axis=1)
    valid=(cum[1:]>=lo)&(cum[:-1]<=hi)&(length>1e-8)
    t=np.sum((point*SCALE-a)*v,axis=1)/np.maximum(length**2,1e-12)
    t=np.clip(t,np.clip((lo-cum[:-1])/np.maximum(length,1e-12),0,1),
                np.clip((hi-cum[:-1])/np.maximum(length,1e-12),0,1))
    pos=cum[:-1]+t*length
    delta=np.linalg.norm(point*SCALE-a-t[:,None]*v,axis=1)
    delta[~valid]=np.inf
    j=int(np.argmin(delta))
    if delta[j]>MAX_JOIN:
        raise ValueError("historical_road_seam_exceeds_2m")
    return float(pos[j]),float(delta[j])

def join(parts):
    line=None
    seams=[]
    previous=None
    for part in parts:
        if part is None:continue
        if line is None:
            line=part.copy()
        else:
            gap=distance(line[-1],part[0])
            angle=seam_angle(previous,part)
            seams.append({"gap_m":round(gap,2),"angle_deg":round(angle,1)})
            if gap>MAX_JOIN:
                raise ValueError("seam_gap")
            if angle>150:
                raise ValueError("seam_reversal")
            line=np.vstack([line,part[1:] if gap<0.001 else part])
        previous=part
    if line is None or len(line)<2:raise ValueError("empty_geometry")
    return line,seams

def splice(base,positions,windows):
    """Replace only the pinned stop windows, preserving all other vertices."""
    cum=cumulative(base)
    cursor=float(positions[0]); end=float(positions[-1])
    parts=[];details=[]
    for lo,hi,road in sorted(windows,key=lambda w:w[0]):
        i,j=lo-1,hi-1
        if i==0:
            start=float(positions[0]); start_gap=None
        else:
            start,start_gap=seam_position(base,road[0],positions[i],positions[i-1],positions[i+1])
        if j==len(positions)-1:
            stop=end;end_gap=None
        else:
            stop,end_gap=seam_position(base,road[-1],positions[j],positions[j-1],positions[j+1])
        if start<cursor-1e-6 or stop<=start or stop>end+1e-6:
            raise ValueError("overlapping_or_reversed_patch")
        if start>cursor+0.02:parts.append(clip(base,cursor,start))
        parts.append(road)
        details.append({"stop_range":[lo,hi],"removed_length_m":round(stop-start,2),
                        "inserted_length_m":round(float(cumulative(road)[-1]),2),
                        "entry_gap_m":start_gap,"exit_gap_m":end_gap})
        cursor=stop
    if end>cursor+0.02:parts.append(clip(base,cursor,end))
    line,seams=join(parts)
    return line,details,seams

def corridor_metrics(reference, candidate, step=25.0):
    """Sample each path against the other, without assuming matching chainage."""
    def offsets(source,target):
        cum=cumulative(source)
        samples=np.array([interpolate(source,cum,p) for p in np.linspace(0,cum[-1],max(2,int(np.ceil(cum[-1]/step))+1))])
        a=target[:-1]*SCALE
        v=np.diff(target,axis=0)*SCALE
        den=np.maximum(np.sum(v*v,axis=1),1e-12)
        values=[]
        for start in range(0,len(samples),128):
            rel=samples[start:start+128,None,:]*SCALE-a[None,:,:]
            t=np.clip(np.sum(rel*v[None,:,:],axis=2)/den[None,:],0,1)
            values.extend(np.sqrt(np.min(np.sum((rel-t[:,:,None]*v[None,:,:])**2,axis=2),axis=1)))
        d=np.asarray(values)
        return {"max_m":round(float(d.max()),2),"p95_m":round(float(np.percentile(d,95)),2),
                "share_within_50m":round(float(np.mean(d<=50)),4)}
    return {"reference_to_candidate":offsets(reference,candidate),
            "candidate_to_reference":offsets(candidate,reference),
            "reference_length_m":round(float(cumulative(reference)[-1]),2),
            "candidate_length_m":round(float(cumulative(candidate)[-1]),2),
            "sample_step_m":step}

def features(path):
    return json.loads(path.read_text())["features"]

def main():
    parser=argparse.ArgumentParser()
    for arg in ("historical","current","roads","road_report","baseline_report","out","temporary"):
        parser.add_argument("--"+arg.replace("_","-"),type=Path,required=True)
    a=parser.parse_args()
    matches={r["pattern_id"]:r for r in json.loads((a.historical/"shape-match-report.json").read_text())["patterns"]}
    historical={f["properties"]["pattern_id"]:np.asarray(f["geometry"]["coordinates"],dtype=float)
                for f in features(a.historical/"shape-candidates.geojson")}
    road={(f["properties"]["pattern_id"],tuple(f["properties"]["stop_range"])):np.asarray(f["geometry"]["coordinates"],dtype=float)
          for f in features(a.roads/"graphhopper-candidates.geojson")}
    road_report=json.loads((a.road_report/"graphhopper-report.json").read_text())
    reports={(r["pattern_id"],tuple(r["stop_range"])):r for r in road_report["results"]}
    approved_loops={r["pattern_id"] for r in json.loads((a.baseline_report/"targeted-geometry-review.json").read_text())["patterns"]
                    if r["status"]=="loop_rejected_candidate"}
    trimmed_ids={r["pattern_id"] for r in json.loads((a.baseline_report/"endpoint-corrections.json").read_text())["patterns"]
                 if r["status"]=="trimmed_candidate_review"}
    rows=defaultdict(list)
    for entry in json.loads((a.current/"rutas.json").read_text()):
        r=entry["record"];rows[str(r["JRNYPATTRN_ID"])].append(r)
    results=[];output=[]
    for pid,m in sorted(matches.items()):
        if m["mv_filter"]:continue
        records=sorted(rows[pid],key=lambda r:int(r["VEH_VIA_SEQ"]))
        points=np.array([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in records])
        r={"pattern_id":pid,"route":m["route"],"stop_visits":len(records),"status":"blocked"}
        review=[]
        try:
            if pid in FULL:
                key=(pid,(1,len(records)))
                r["source"]="graphhopper_bus"
                if key not in road:raise ValueError("missing_full_road_candidate")
                line=road[key]
                review.extend(reports[key].get("review_reasons",[]))
                r["drive_seconds"]=reports[key].get("drive_seconds")
                # A reproducible asymmetric route is still a review flag.
                r["detour_probes"]=[p for p in road_report.get("detour_probes",[]) if p["pattern_id"]==pid]
            elif pid in LOCAL:
                r["source"]="historical_with_local_road_windows"
                windows=[]
                for lo,hi in LOCAL[pid][2]:
                    key=(pid,(lo,hi))
                    if key not in road:raise ValueError("missing_local_road_candidate")
                    windows.append((lo,hi,road[key]))
                    review.extend(reports[key].get("review_reasons",[]))
                best=m["best"]
                try:
                    line,r["patches"],r["seams"]=splice(historical[pid],best["stop_positions_m"],windows)
                except ValueError as exc:
                    if pid not in FULL_FALLBACK:raise
                    key=(pid,(1,len(records)))
                    if key not in road:raise ValueError("missing_whole_pattern_fallback")
                    r["source"]="graphhopper_bus_after_failed_local_seam"
                    r["local_splice_failure"]=str(exc)
                    line=road[key]
                    review=list(reports[key].get("review_reasons",[]))
                    review.append("independent_corridor_requires_review")
                    ref=clip(historical[pid],best["stop_positions_m"][0],best["stop_positions_m"][-1])
                    r["historical_corridor_comparison"]=corridor_metrics(ref,line)
                    r["drive_seconds"]=reports[key].get("drive_seconds")
                    r["detour_probes"]=[p for p in road_report.get("detour_probes",[]) if p["pattern_id"]==pid]
            else:
                r["source"]="historical"
                if not (m["status"]=="candidate_pass" or pid in approved_loops or pid in trimmed_ids):
                    raise ValueError("unapproved_historical_candidate")
                best=m["best"];base=historical[pid];pos=np.asarray(best["stop_positions_m"])
                validate_projection(base,records,pos,best["stop_distances_m"])
                line=clip(base,pos[0],pos[-1])
            pos,error=project_ordered(line,points)
            if pid in LOCAL or pid in FULL:
                warnings=detours(points,pos)
                if warnings:
                    review.append("long_interstop_detour")
                    r["detours"]=warnings
            r.update(status="assembled_review" if review else "assembled_checked",
                     review_reasons=sorted(set(review)),length_m=round(float(cumulative(line)[-1]),2),
                     max_stop_distance_m=round(float(error.max()),2),rms_stop_distance_m=round(float(np.sqrt(np.mean(error**2))),2))
            output.append({"type":"Feature","properties":{"pattern_id":pid,"source":r["source"],
                           "status":r["status"],"approved":False},
                           "geometry":{"type":"LineString","coordinates":line.tolist()}})
        except (ValueError,KeyError) as exc:
            r["reason"]=str(exc)
        results.append(r)
        print("PASTO_ASSEMBLY",json.dumps(r,ensure_ascii=False),flush=True)
    if len(results)!=46:
        raise ValueError("Expected 46 unmarked patterns")
    a.out.mkdir(parents=True,exist_ok=True)
    a.temporary.mkdir(parents=True,exist_ok=True)
    (a.temporary/"assembled-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","features":output}))
    summary={"counts":dict(Counter(r["status"] for r in results)),"patterns":results,
             "limitations":"Research candidates only. Stops unchanged. Short seam bridges <=2m are geometric approximations, not road authorization. No passenger timetable, legal or data reuse approval. Coordinates kept temporary."}
    (a.out/"assembled-geometry-report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print("PASTO_ASSEMBLY_SUMMARY",json.dumps(summary["counts"]),flush=True)

if __name__=="__main__":
    main()
