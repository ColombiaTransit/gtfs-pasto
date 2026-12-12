"""Internal GTFS staging plan: stop offsets and explicit frequency scenarios.

No verified current all-day headways exist. The scenario is deliberately
separate from observed operator departures and original source windows.
Do not publish this plan as a passenger schedule.
"""
import argparse,json,math
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
from audit_route_baseline import records,mv,norm,aliases,clock
from audit_service_windows import parse_window,read_csv,DAYS
from assemble_geometry_candidates import project_ordered
from correct_route_endpoints import cumulative
from refine_terminal_projection import TARGETS,refine_terminal

# 2022–2023 municipal commercial-speed benchmark (includes stops);
# do not add dwell again. These are historical network-wide averages.
SPEED_KMH={"peak":16.5,"offpeak":16.4}
# Illustrative only: conservative values within the 2022 historical range.
# These are NOT operator-approved intervals.
SCENARIO={"weekday":[(0,6*3600,15),(6*3600,9*3600,10),(9*3600,16*3600,15),
                     (16*3600,19*3600,10),(19*3600,48*3600,15)],
          "saturday":[(0,48*3600,15)],"sunday":[(0,48*3600,20)]}

def timing_offsets(positions,speed_kmh):
    pos=np.asarray(positions,dtype=float)
    if len(pos)<2 or not np.isfinite(pos).all() or abs(pos[0])>0.02 or np.any(np.diff(pos)<-1e-6) or speed_kmh<=0:
        raise ValueError("Invalid stop chainage")
    seconds=[0]
    for v in pos[1:]:
        seconds.append(max(seconds[-1]+1,math.ceil(max(0.,v)/speed_kmh*3.6)))
    return seconds

def scenario_blocks(patterns,day):
    """Split at service-window boundaries; share one origin-group interval.

    Different origins are separate scenario groups, not a proven dispatch
    assignment. Every block uses one departure budget, not one per variant.
    """
    boundaries=set()
    for lo,hi,minutes in SCENARIO[day]:
        boundaries.update((lo,hi))
    for p in patterns:boundaries.update((p["start_s"],p["end_s"]))
    result=[]
    cuts=sorted(boundaries)
    for lo,hi in zip(cuts,cuts[1:]):
        if hi<=lo:continue
        active=sorted(p["pattern_id"] for p in patterns if p["start_s"]<=lo and p["end_s"]>=hi)
        if not active:continue
        minutes=next(m for a,b,m in SCENARIO[day] if a<=lo<b)
        result.append({"start_s":lo,"end_s":hi,"group_headway_s":minutes*60,
                       "active_pattern_ids":active,"allocation":"round_robin_scenario",
                       "per_pattern_nominal_headway_s":minutes*60*len(active)})
    return result

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","official","assembled","partial","out","temporary"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    lookup=aliases(read_csv(a.official))
    shapes={}
    for folder,name in ((a.assembled,"assembled-candidates.geojson"),(a.partial,"mv-candidates.geojson")):
        for f in json.loads((folder/name).read_text())["features"]:
            pid=f["properties"]["pattern_id"]
            if pid in shapes:raise ValueError("Duplicate shape candidate")
            shapes[pid]=f
    rows=defaultdict(list);schedule=defaultdict(list)
    for r in records(a.current,"rutas"):rows[str(r["JRNYPATTRN_ID"])].append(r)
    for r in records(a.current,"horarios_candidates"):
        if "Desde1" in r:schedule[str(r.get("ID",r.get("idBus")))].append(r)
    plans=[];groups=defaultdict(list);summary_rows=[];single=[]
    for pid,rr in sorted(rows.items()):
        rr.sort(key=lambda r:int(r["VEH_VIA_SEQ"]))
        codes=set().union(*(lookup.get(norm(r["ROUT_NM"]),set()) for r in rr))
        if len(codes)!=1 or len(schedule[pid])>1:raise ValueError("Ambiguous input "+pid)
        code=next(iter(codes));marked=all(mv(r)[0] for r in rr)
        w=schedule[pid][0] if schedule[pid] else None
        windows={day:parse_window(w,i) for i,day in enumerate(DAYS,1)}
        report={"pattern_id":pid,"route_code":code,"marked":marked,"stop_visits":len(rr),
                "window_status":{k:v["status"] for k,v in windows.items()},
                "timing_status":"no_geometry"}
        for day,win in windows.items():
            if win["status"]=="overnight_or_invalid" and win.get("start_s") is not None and win["start_s"]==win.get("end_s"):
                single.append({"pattern_id":pid,"route_code":code,"day_type":day,
                    "departure_s":win["start_s"],"status":"possible_single_departure_unverified"})
        if pid in shapes:
            f=shapes[pid];line=np.asarray(f["geometry"]["coordinates"],dtype=float)
            points=np.array([[float(r["X_COORD"]),float(r["Y_COORD"])] for r in rr])
            try:
                positions,offset=project_ordered(line,points)
                if pid in TARGETS:
                    positions,offset,report['terminal_projection']=refine_terminal(line,points,positions,offset)
                timings={period:timing_offsets(positions,speed) for period,speed in SPEED_KMH.items()}
                report.update(timing_status="historical_speed_estimate",
                    shape_status=f["properties"]["status"],length_m=round(float(cumulative(line)[-1]),2),
                    runtime_seconds={k:v[-1] for k,v in timings.items()},
                    max_stop_distance_m=round(float(offset.max()),2))
                plans.append({"pattern_id":pid,"route_code":code,"marked":marked,
                    "shape_status":report["shape_status"],"windows":windows,
                    "stop_ids":[str(r["DISP_STOPPOINT_ID"]) for r in rr],
                    "stop_chainage_m":positions.tolist(),"timings":timings})
                if not marked:
                    for day,win in windows.items():
                        if win["status"]=="ordered":
                            groups[(code,str(rr[0]["DISP_STOPPOINT_ID"]),day)].append(
                                {"pattern_id":pid,"start_s":win["start_s"],"end_s":win["end_s"]})
            except ValueError as exc:
                report.update(timing_status="projection_blocked",reason=str(exc))
        summary_rows.append(report)
        print("PASTO_RUNTIME",json.dumps(report,ensure_ascii=False),flush=True)
    if len(summary_rows)!=87:raise ValueError("Expected 87 source patterns")
    blocks=[{"route_code":code,"origin_stop_id":origin,"day_type":day,"blocks":scenario_blocks(pp,day)}
            for (code,origin,day),pp in sorted(groups.items())]
    summary={"patterns":len(summary_rows),"timing_counts":dict(Counter(r["timing_status"] for r in summary_rows)),
             "origin_day_groups":len(blocks),"scenario_blocks":sum(len(r["blocks"]) for r in blocks),
             "single_departure_candidates":single,
             "scenario_headways_minutes":{"peak_weekday":10,"offpeak_weekday":15,"saturday":15,"sunday":20},
             "assumptions":["weekday peaks 06:00–09:00 and 16:00–19:00 are illustrative",
                "same route code and first stop share departure budget; distinct origins have no verified dispatch allocation",
                "source end treated as exclusive for scenario only","MV patterns excluded from frequency scenario pending service evidence",
                "historical speed is a commercial network benchmark, not measured route-specific runtime",
                "equal start/end retained as unverified single departure; missing windows not copied",
                "not for traveler publication"]}
    a.out.mkdir(parents=True,exist_ok=True);a.temporary.mkdir(parents=True,exist_ok=True)
    (a.out/"runtime-frequency-report.json").write_text(json.dumps({"summary":summary,"patterns":summary_rows},ensure_ascii=False,indent=2))
    (a.temporary/"staging-plan.json").write_text(json.dumps({"summary":summary,"patterns":plans,
        "frequency_scenario":blocks},ensure_ascii=False,indent=2))
    print("PASTO_RUNTIME_SUMMARY",json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
