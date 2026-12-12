"""Targeted half-trip and unresolved schedule audit.

Compare source stop IDs in order, not merely route names. An operator departure
is a candidate only if its origin, source window and partial path all agree.
Never propagate a main route's headway to every variant or copy an absent
schedule to another pattern. Public aggregate report; detailed times stay local.
"""
import argparse,json
from collections import defaultdict,Counter
from pathlib import Path
from audit_route_baseline import aliases,clock,mv,norm,records
from audit_service_windows import read_csv,parse_window,published_intervals,TERMINALS,DAYS

TARGETS={"1000000310","1000000342","1000000359","1000000382"}

def stop_ids(rows):
    return [str(r["DISP_STOPPOINT_ID"]) for r in rows]

def contiguous_matches(part,main):
    """Return all exact ordered occurrences, including a proven closed loop."""
    if len(part)<2 or len(part)>len(main):return []
    closed=len(main)>2 and main[0]==main[-1]
    core=main[:-1] if closed else main
    path=core+core if closed else core
    starts=range(len(core)) if closed else range(len(core)-len(part)+1)
    return [i+1 for i in starts if path[i:i+len(part)]==part]

def lcs_length(a,b):
    """Ordered similarity for review, never a proof of an identical route."""
    prev=[0]*(len(b)+1)
    for x in a:
        cur=[0]
        for j,y in enumerate(b,1):
            cur.append(prev[j-1]+1 if x==y else max(prev[j],cur[-1]))
        prev=cur
    return prev[-1]

def compare(part,main):
    hits=contiguous_matches(part,main)
    n=lcs_length(part,main)
    return {"exact_contiguous_starts":hits,"ordered_shared_count":n,
            "ordered_partial_share":round(n/len(part),4),
            "same_start":part[0]==main[0],"same_end":part[-1]==main[-1],
            "identical_sequence":part==main}

def origin_match(route,rows):
    first=norm(rows[0].get("STOPPOINT_NM",""))
    # Street direction text can mention a different terminal; do not use it.
    return any(x in first for x in TERMINALS[route])

def select_departure(candidates,departure):
    eligible=[r["pattern_id"] for r in candidates if r["origin_match"] and r["exact_partial_path"]
              and r["window"]["status"]=="ordered"
              and r["window"]["start_s"]<=departure<=r["window"]["end_s"]]
    return {"candidate_pattern_ids":sorted(eligible),
            "status":"unique_candidate" if len(eligible)==1 else "ambiguous" if eligible else "unmatched"}

def reconcile_operator_departure(code,source,departure,candidates):
    """Pinned E01 source conflict: the same directional MV serves all three starts.

    The operator explicitly lists 06:05 from Udenar, five minutes before
    the older RUTI window. Keep this as an operator-based candidate only
    when the exact terminal IDs, partial path and expected time conflict
    are still present. No general tolerance is applied to other lines.
    """
    result=select_departure(candidates,departure)
    if result["status"]!="unmatched" or code!="E01" or departure!=21900:
        return result
    if norm(source["terminal_label"])!="UDENAR":return result
    eligible=[r for r in candidates if r["pattern_id"]=="1000000380"
              and r["origin_match"] and r["exact_partial_path"]
              and r.get("first_stop_id")=="1265" and r.get("last_stop_id")=="4370"
              and r["window"]["status"]=="ordered"
              and r["window"]["start_s"]==22200 and r["window"]["end_s"]==23400]
    if len(eligible)!=1 or len([r for r in candidates if r["origin_match"] and r["exact_partial_path"]])!=1:
        return result
    return {"candidate_pattern_ids":["1000000380"],"status":"unique_candidate",
            "evidence":"operator_direction_override","source_window_delta_seconds":-300,
            "source_window_status":"before_ruti_window"}

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","official","operator_mv","out","temporary"):
        p.add_argument("--"+arg.replace("_","-"),type=Path,required=True)
    a=p.parse_args()
    official=aliases(read_csv(a.official))
    early={r["route_code"]:r for r in read_csv(a.operator_mv)}
    groups=defaultdict(list);schedule=defaultdict(list)
    for r in records(a.current,"rutas"):groups[str(r["JRNYPATTRN_ID"])].append(r)
    for r in records(a.current,"horarios_candidates"):
        if "Desde1" in r:schedule[str(r.get("ID",r.get("idBus")))].append(r)
    patterns={};by_code=defaultdict(list)
    for pid,rows in sorted(groups.items()):
        rows.sort(key=lambda r:int(r["VEH_VIA_SEQ"]))
        codes=set().union(*(official.get(norm(r["ROUT_NM"]),set()) for r in rows))
        if len(codes)!=1 or len(schedule[pid])>1:raise ValueError("Ambiguous input "+pid)
        flags=[mv(r)[0] for r in rows]
        state="all_marked" if all(flags) else "mixed" if any(flags) else "unmarked"
        r={"pattern_id":pid,"route_code":next(iter(codes)),"rows":rows,"ids":stop_ids(rows),
           "mv_state":state,"schedule":schedule[pid][0] if schedule[pid] else None}
        patterns[pid]=r;by_code[r["route_code"]].append(r)
    results=[];by_early=defaultdict(list)
    for pid,r in patterns.items():
        if r["mv_state"]!="all_marked":continue
        code=r["route_code"]
        alternatives=[]
        for other in by_code[code]:
            if other["mv_state"]!="unmarked":continue
            alternatives.append({"main_pattern_id":other["pattern_id"],**compare(r["ids"],other["ids"])})
        alternatives.sort(key=lambda x:(bool(x["exact_contiguous_starts"]),x["ordered_partial_share"]),reverse=True)
        exact=any(x["exact_contiguous_starts"] and not x["identical_sequence"] for x in alternatives)
        row={"pattern_id":pid,"route_code":code,"stop_visits":len(r["ids"]),
             "exact_partial_path":exact,"main_candidates":alternatives,
             "window_status":{day:parse_window(r["schedule"],i)["status"] for i,day in enumerate(DAYS,1)}}
        if code in early:
            row["origin_match"]=origin_match(code,r["rows"])
            by_early[code].append({**row,"window":parse_window(r["schedule"],1),
                                   "first_stop_id":r["ids"][0],"last_stop_id":r["ids"][-1]})
        results.append(row)
        print("PASTO_MV_PATH",json.dumps(row,ensure_ascii=False),flush=True)
    departure_rows=[]
    for code,source in early.items():
        departures,_=published_intervals(source)
        for t in departures:
            row={"route_code":code,"departure_seconds":t,**reconcile_operator_departure(code,source,t,by_early[code])}
            departure_rows.append(row)
            print("PASTO_MV_DEPARTURE",json.dumps(row,ensure_ascii=False),flush=True)
    exceptions=[]
    for pid in sorted(TARGETS):
        r=patterns[pid]
        peers=[]
        for other in by_code[r["route_code"]]:
            if other["pattern_id"]==pid:continue
            peers.append({"pattern_id":other["pattern_id"],"mv_state":other["mv_state"],
                          **compare(r["ids"],other["ids"]),
                          "window_status":{d:parse_window(other["schedule"],i)["status"] for i,d in enumerate(DAYS,1)}})
        invalid={d:parse_window(r["schedule"],i) for i,d in enumerate(DAYS,1)
                 if parse_window(r["schedule"],i)["status"] in ("missing","unparsed","overnight_or_invalid")}
        # Show raw exception times only for the two inverted windows; no
        # inferred overnight rollover, correction or copied service.
        row={"pattern_id":pid,"route_code":r["route_code"],"mv_state":r["mv_state"],
             "exceptions":invalid,"peer_patterns":peers}
        exceptions.append(row)
        print("PASTO_TIME_EXCEPTION",json.dumps(row,ensure_ascii=False),flush=True)
    if len(patterns)!=87 or len(results)!=41 or len(departure_rows)!=20:
        raise ValueError("Pinned inventory changed")
    summary={"marked_patterns":len(results),"exact_partial_path_count":sum(r["exact_partial_path"] for r in results),
             "departure_candidate_counts":dict(Counter(r["status"] for r in departure_rows)),
             "unresolved_pattern_count":len(exceptions),
             "limitations":"Exact stop subsequences support a partial-trip interpretation. One pinned E01 operator direction override is five minutes outside the RUTI window. Passenger boarding and service date are not confirmed. Candidate departures are not assigned to a traveler timetable. No frequency inferred."}
    a.out.mkdir(parents=True,exist_ok=True);a.temporary.mkdir(parents=True,exist_ok=True)
    report={"summary":summary,"partial_patterns":results,"operator_departures":departure_rows,"schedule_exceptions":exceptions}
    (a.out/"partial-trip-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("PASTO_PARTIAL_SUMMARY",json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
