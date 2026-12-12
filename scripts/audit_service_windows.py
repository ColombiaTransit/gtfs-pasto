"""Reconcile Ruti time windows with independently published operator departures.

No headway is inferred from Horario flags. Missing, disabled and inverted
windows remain distinct. MV is a candidate half-trip, not a deadhead or an
automatically approved passenger trip. Source-specific schedules remain separate.
"""
import argparse,csv,json
from collections import defaultdict,Counter
from pathlib import Path
from audit_route_baseline import aliases,clock,mv,norm,records,window_status

DAYS=("weekday","saturday","sunday")
# Terminal words from the operator's published early trips, not guessed from MV.
TERMINALS={"E01":("UDENAR","VETERINARIA","TOROBAJO"),
           "E05":("UDENAR","BRICENO"),
           "C01":("OBONUCO","MOSQUERA"),
           "C07":("ANGANOY",),
           "C13":("SANTA RITA","CARRERA 32","CRA 32"),
           "C15":("OBONUCO",)}

def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))

def parse_window(row,n):
    if row is None:return {"status":"missing"}
    status=window_status(row,n)
    start,end=(clock(row.get(k+str(n))) for k in ("Desde","Hasta"))
    result={"status":status}
    if status=="ordered":
        result.update(start_s=start,end_s=end,duration_min=round((end-start)/60,2))
    elif status in ("overnight_or_invalid","unparsed"):
        result.update(start_s=start,end_s=end)
    return result

def published_intervals(row):
    times=[clock(x) for x in row["departures"].split(";")]
    if len(times)<2 or any(t is None for t in times) or any(b<=a for a,b in zip(times,times[1:])):
        raise ValueError("Invalid operator departures")
    return times,[int((b-a)/60) for a,b in zip(times,times[1:])]

def compare_operator(window,source):
    if source is None:return {"status":"not_published"}
    if window["status"]!="ordered":return {"status":"source_only"}
    a,b=clock(source["first_departure"]),clock(source["last_departure"])
    if a is None or b is None or a>=b:raise ValueError("Invalid published window")
    delta=[round((window["start_s"]-a)/60,2),round((window["end_s"]-b)/60,2)]
    return {"status":"exact_time_match" if delta==[0,0] else "different_window",
            "start_delta_min":delta[0],"end_delta_min":delta[1]}

def mv_candidate(row,route,departures,stops):
    window=parse_window(row,1)
    first=" ".join(norm(stops[0].get(k,"")) for k in ("STOPPOINT_NM","ADDR"))
    terminal=any(x in first for x in TERMINALS[route])
    within=window["status"]=="ordered" and all(window["start_s"]<=t<=window["end_s"] for t in departures)
    exact=window["status"]=="ordered" and window["start_s"]==departures[0] and window["end_s"]==departures[-1]
    return {"start_terminal_keyword_match":terminal,"all_departures_within_window":within,
            "exact_first_last_match":exact,"status":"strong_candidate" if terminal and within else "requires_review"}

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","official","operator_windows","operator_mv","out","temporary"):
        p.add_argument("--"+arg.replace("_","-"),type=Path,required=True)
    a=p.parse_args()
    official=read_csv(a.official);lookup=aliases(official)
    op={(r["route_code"],r["day_type"]):r for r in read_csv(a.operator_windows)}
    early={r["route_code"]:r for r in read_csv(a.operator_mv)}
    groups=defaultdict(list);schedule=defaultdict(list)
    for r in records(a.current,"rutas"):groups[str(r["JRNYPATTRN_ID"])].append(r)
    for r in records(a.current,"horarios_candidates"):
        if "Desde1" in r:schedule[str(r.get("ID",r.get("idBus")))].append(r)
    results=[];private=[];comparisons=[];candidates=[]
    for pid,rows in sorted(groups.items()):
        rows=sorted(rows,key=lambda r:int(r["VEH_VIA_SEQ"]))
        codes=set().union(*(lookup.get(norm(r["ROUT_NM"]),set()) for r in rows))
        if len(codes)!=1:raise ValueError("Ambiguous route "+pid)
        code=next(iter(codes))
        flags=[mv(r)[0] for r in rows]
        state="all_marked" if all(flags) else "mixed" if any(flags) else "unmarked"
        matches=schedule.get(pid,[])
        if len(matches)>1:raise ValueError("Duplicate schedule "+pid)
        row=matches[0] if matches else None
        windows={day:parse_window(row,n) for n,day in enumerate(DAYS,1)}
        report={"pattern_id":pid,"route_code":code,"mv_state":state,"stop_visits":len(rows),
                "window_status":{k:v["status"] for k,v in windows.items()},
                "window_duration_min":{k:v["duration_min"] for k,v in windows.items() if v["status"]=="ordered"}}
        if code in early:
            if state=="unmarked":
                compare={day:compare_operator(windows[day],op.get((code,day))) for day in DAYS}
                report["operator_comparison"]=compare
                comparisons.extend(c["status"] for c in compare.values())
            elif state=="all_marked":
                dep,intervals=published_intervals(early[code])
                report["operator_media_vuelta"]=mv_candidate(row,code,dep,rows)
                candidates.append({"pattern_id":pid,"route_code":code,**report["operator_media_vuelta"]})
        private.append({**report,"windows":windows})
        results.append(report)
        print("PASTO_WINDOWS",json.dumps(report,ensure_ascii=False),flush=True)
    if len(results)!=87:raise ValueError("Unexpected pattern inventory")
    counts={state:{day:dict(Counter(r["window_status"][day] for r in results if r["mv_state"]==state))
                   for day in DAYS} for state in ("unmarked","all_marked","mixed")}
    summary={"patterns":len(results),"numbered_schedule_ids":len(schedule),
             "counts_by_marking_and_day":counts,"operator_window_count":len(op),
             "operator_comparison_counts":dict(Counter(comparisons)),
             "operator_early_departures":{code:{"count":len(published_intervals(r)[0]),
                    "intervals_minutes":published_intervals(r)[1]} for code,r in early.items()},
             "operator_mv_candidates":candidates,
             "missing_or_invalid":[{"pattern_id":r["pattern_id"],"route_code":r["route_code"],"mv_state":r["mv_state"],"day_type":d,"status":s}
                   for r in results for d,s in r["window_status"].items() if s in ("missing","unparsed","overnight_or_invalid")],
             "limitations":"Operator windows are source-terminal departures; Ruti windows may refer to a different pattern or terminal. No automatic override. Absence of Sunday publication is not proof of no service. Horario is a display flag, not a headway. Early MV intervals apply only to listed departures, not all-day service. Holiday treatment remains a proposed policy."}
    a.out.mkdir(parents=True,exist_ok=True);a.temporary.mkdir(parents=True,exist_ok=True)
    (a.out/"service-window-audit.json").write_text(json.dumps({"summary":summary,"patterns":results},ensure_ascii=False,indent=2))
    (a.temporary/"pattern-windows.json").write_text(json.dumps(private,ensure_ascii=False,indent=2))
    print("PASTO_WINDOW_SUMMARY",json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
