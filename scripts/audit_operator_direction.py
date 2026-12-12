"""Directional comparison; no automatic timetable assignments."""
import argparse,json,re
from collections import defaultdict
from pathlib import Path
from audit_route_baseline import records,mv,norm,aliases
from audit_service_windows import read_csv,parse_window,published_intervals
from audit_partial_trips import lcs_length

def name(s):
    s=norm(s)
    s=re.sub(r"^\d+\s+","",s)
    s=re.sub(r"\bCRA\b","CARRERA",s)
    s=re.sub(r"\bAV\b","AVENIDA",s)
    return s.strip()

def evidence(anchors,labels):
    # Exact normalized names only; skipped or renamed stops are reported.
    a=[name(x) for x in anchors];b=[name(x) for x in labels]
    return {"ordered_anchor_matches":lcs_length(a,b),"anchor_count":len(a),
        "first_anchor_at_origin":a[0]==b[0],"last_anchor_at_destination":a[-1]==b[-1],
        "missing_anchors":[x for x in a if x not in b]}

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","official","operator_mv","anchors","out"):p.add_argument("--"+arg.replace("_","-"),type=Path,required=True)
    a=p.parse_args()
    lookup=aliases(read_csv(a.official));early={r["route_code"]:r for r in read_csv(a.operator_mv)}
    groups=defaultdict(list);schedule=defaultdict(list)
    for r in records(a.current,"rutas"):groups[str(r["JRNYPATTRN_ID"])].append(r)
    for r in records(a.current,"horarios_candidates"):
        if "Desde1" in r:schedule[str(r.get("ID",r.get("idBus")))].append(r)
    out=[]
    for src in read_csv(a.anchors):
        code=src["route_code"];anchors=src["anchors"].split(";");cand=[]
        for pid,rows in sorted(groups.items()):
            rows.sort(key=lambda r:int(r["VEH_VIA_SEQ"]))
            if not any(code in lookup.get(norm(r["ROUT_NM"]),set()) for r in rows):continue
            w=parse_window(schedule[pid][0] if schedule[pid] else None,1)
            times,_=published_intervals(early[code])
            e=evidence(anchors,[r["STOPPOINT_NM"] for r in rows])
            cand.append({"pattern_id":pid,"marked":all(mv(r)[0] for r in rows),
                 "first_stop_id":str(rows[0]["DISP_STOPPOINT_ID"]),
                 "last_stop_id":str(rows[-1]["DISP_STOPPOINT_ID"]),
                 "first_stop":rows[0]["STOPPOINT_NM"],"last_stop":rows[-1]["STOPPOINT_NM"],
                 "source_pattern_name":rows[0]["JRNYPATTRN_NM"],"weekday_window":w,
                 "operator_departures_inside_window":sum(w["status"]=="ordered" and w["start_s"]<=t<=w["end_s"] for t in times),**e})
        row={"route_code":code,"direction":src["direction"],"candidates":sorted(cand,key=lambda r:(r["first_anchor_at_origin"],r["ordered_anchor_matches"]),reverse=True)}
        out.append(row)
        print("PASTO_OPERATOR_DIRECTION",json.dumps(row,ensure_ascii=False),flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"operator-direction-evidence.json").write_text(json.dumps({"directions":out,"limitations":"Selected anchors from full operator directions are not dedicated MV stop lists. Compare origin and destination with timing separately. No inferred dispatch or new assignment."},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
