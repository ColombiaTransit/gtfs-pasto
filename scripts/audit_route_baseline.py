"""Aggregate audit; no raw source stops, schedules or app code in output.
Compare published 2021 names, extracted 2.0.0 records and historical geometry.
No assumption that MV means non-passenger service or that Horario is a headway.
"""
import argparse,csv,json,math,re,unicodedata
from collections import defaultdict,Counter
from pathlib import Path

def norm(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().upper()
    s=re.sub(r"[^A-Z0-9]+"," ",s).strip()
    return re.sub(r"^([CE])0+(\d+)",r"\1\2",s)

def aliases(rows):
    result=defaultdict(set)
    for r in rows:
        for x in r["apk_names_candidates"].split(";"):
            if x.strip():result[norm(x)].add(r["official_code"])
    return result

def route_family(code):
    # Only official register codes, never free-text APK route names.
    m=re.fullmatch(r"([CE])0*(\d+)[AB]?",str(code).upper())
    return m.group(1)+str(int(m.group(2))) if m else None

def family_audit(official, patterns):
    families=defaultdict(list)
    for r in official:
        family=route_family(r["official_code"])
        if family is None:
            raise ValueError("Invalid official code: "+r["official_code"])
        families[family].append(r["official_code"])
    result={}
    for family,codes in sorted(families.items()):
        matched=[p for p in patterns if set(codes).intersection(p["official_2021_candidates"])]
        result[family]={"official_register_codes":sorted(codes),
                        "candidate_pattern_ids":[p["pattern_id"] for p in matched],
                        "unmarked_candidate_ids":[p["pattern_id"] for p in matched if p["mv_state"]=="unmarked"],
                        "missing_register_codes":[c for c in sorted(codes) if not any(c in p["official_2021_candidates"] for p in matched)]}
    return result

def review_queue(patterns):
    result=[]
    for p in patterns:
        reasons=[]
        if len(p["official_2021_candidates"])!=1: reasons.append("route_identity")
        if p["mv_state"]!="unmarked": reasons.append("mv_status")
        stops=p["all_stops"]
        if any(stops[k] for k in ("invalid_coordinates","invalid_sequences","duplicate_sequences","missing_stop_ids")): reasons.append("stop_integrity")
        if p["historical_shape_status"]!="candidate_pass": reasons.append("geometry")
        if p["numbered_schedule_records"]!=1: reasons.append("schedule_join")
        if any("unparsed" in counts or "overnight_or_invalid" in counts for counts in p["window_status"].values()): reasons.append("window_parse")
        if reasons: result.append({"pattern_id":p["pattern_id"],"route_names":p["route_names"],"reasons":reasons})
    return result

def mv(r):
    # Reproduce previous filter and distinguish literal-token evidence.
    text=" ".join(str(r.get(k,"")).upper() for k in ("JRNYPATTRN_NM","ADDR"))
    return "MV" in text, bool(re.search(r"\bMV\b",text))

def number(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError):return None

def clock(v):
    if v is None:return None
    m=re.fullmatch(r"\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*",str(v))
    if not m:return None
    h,mi,s=(int(x or 0) for x in m.groups())
    return h*3600+mi*60+s if h<=47 and mi<60 and s<60 else None

def window_status(r,n):
    code=r.get("Horario"+str(n))
    if code in (None,False,0,"","null"):return "not_displayed"
    a,b=(clock(r.get(k+str(n))) for k in ("Desde","Hasta"))
    if a is None or b is None:return "unparsed"
    return "ordered" if a<b else "overnight_or_invalid"

def stop_audit(rows):
    seq=[number(r.get("VEH_VIA_SEQ")) for r in rows]
    invalid=sum(not (number(r.get("X_COORD")) is not None and number(r.get("Y_COORD")) is not None and -78<float(r["X_COORD"])<-76 and 0<float(r["Y_COORD"])<2) for r in rows)
    ids=[str(r.get("DISP_STOPPOINT_ID","")) for r in rows]
    return {"visits":len(rows),"invalid_coordinates":invalid,"invalid_sequences":sum(x is None or x<0 or x!=int(x) for x in seq),"duplicate_sequences":len(seq)-len(set(seq)),"missing_stop_ids":sum(x in ("","None","null") for x in ids),"repeated_stop_visits":len(ids)-len(set(ids))}

def records(root,name):
    return [r["record"] for r in json.loads((root/(name+".json")).read_text())]

def main():
    p=argparse.ArgumentParser()
    for name in ("current","historical","official","out"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    with a.official.open(encoding="utf-8-sig",newline="") as f:official=list(csv.DictReader(f))
    lookup=aliases(official);patterns=defaultdict(list);schedule=defaultdict(list)
    for r in records(a.current,"rutas"):patterns[str(r["JRNYPATTRN_ID"])].append(r)
    for r in records(a.current,"horarios_candidates"):
        if "Desde1" in r:schedule[str(r.get("ID",r.get("idBus")))].append(r)
    shapes=json.loads((a.historical/"shape-match-report.json").read_text())
    matches={r["pattern_id"]:r for r in shapes["patterns"]}
    if set(matches)!=set(patterns):raise ValueError("Geometry audit and current patterns differ")
    output=[];coverage=defaultdict(list)
    for pid,rows in sorted(patterns.items()):
        names=sorted({str(r["ROUT_NM"]) for r in rows})
        candidates=sorted(set().union(*(lookup.get(norm(n),set()) for n in names)))
        flags=[mv(r) for r in rows]
        filtered=[r for r,f in zip(rows,flags) if not f[0]]
        state="all_marked" if not filtered else "mixed" if len(filtered)<len(rows) else "unmarked"
        windows=schedule.get(pid,[])
        schedules_status={day:dict(Counter(window_status(r,i) for r in windows)) for i,day in enumerate(("weekday","saturday","sunday"),1)}
        # Historical matcher evaluates the *whole* original pattern. Do
        # not transfer its verdict to a mixed/filtered sequence silently.
        match=matches[pid]
        best=match.get("best") or {}
        row={"pattern_id":pid,"route_names":names,"official_2021_candidates":candidates,"mv_state":state,"literal_mv_token_rows":sum(f[1] for f in flags),"all_stops":stop_audit(rows),"unmarked_stops":stop_audit(filtered),"numbered_schedule_records":len(windows),"window_status":schedules_status,"historical_shape_status":match["status"],"shape_rms_m":best.get("rms_m"),"shape_max_m":best.get("max_m"),"shape_start_unused_m":best.get("start_unused_m"),"shape_end_unused_m":best.get("end_unused_m"),"shape_segments":best.get("segments"),"review_only":True}
        output.append(row)
        for c in candidates:coverage[c].append(pid)
        print("PASTO_PATTERN",json.dumps(row,ensure_ascii=False),flush=True)
    coords=defaultdict(set)
    for rows in patterns.values():
        for r in rows:
            x,y=number(r.get("X_COORD")),number(r.get("Y_COORD"))
            if x is not None and y is not None:coords[str(r.get("DISP_STOPPOINT_ID"))].add((round(x,6),round(y,6)))
    summary={"official_2021_rows":len(official),"patterns":len(output),"mv_states":dict(Counter(r["mv_state"] for r in output)),"official_codes_with_name_candidate":len(coverage),"official_codes_without_name_candidate":[r["official_code"] for r in official if r["official_code"] not in coverage],"unmatched_patterns":sum(not r["official_2021_candidates"] for r in output),"ambiguous_alias_patterns":sum(len(r["official_2021_candidates"])>1 for r in output),"numbered_schedule_ids":len(schedule),"patterns_without_numbered_schedule":[r["pattern_id"] for r in output if not r["numbered_schedule_records"]],"patterns_with_multiple_numbered_records":sum(r["numbered_schedule_records"]>1 for r in output),"shape_status_all":dict(Counter(r["historical_shape_status"] for r in output)),"shape_status_unmarked":dict(Counter(r["historical_shape_status"] for r in output if r["mv_state"]=="unmarked")),"stop_ids_with_multiple_coordinate_pairs":sum(len(v)>1 for v in coords.values()),"historical_comparison":shapes["summary"]}
    families=family_audit(official,output)
    queue=review_queue(output)
    summary["official_route_families"]=len(families)
    summary["families_without_name_candidate"]=[k for k,v in families.items() if not v["candidate_pattern_ids"]]
    summary["families_without_unmarked_candidate"]=[k for k,v in families.items() if not v["unmarked_candidate_ids"]]
    summary["review_reasons"]=dict(Counter(reason for r in queue for reason in r["reasons"]))
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"route-family-review.json").write_text(json.dumps({"families":families,"review_queue":queue,"limitations":"Historical name candidates, not current authorizations. Variants remain distinct; even a clean candidate needs approval. Numbered schedule slots need semantic verification."},ensure_ascii=False,indent=2))
    (a.out/"baseline-report.json").write_text(json.dumps({"summary":summary,"patterns":output,"official_coverage":coverage,"limitations":"Historical source and name matches only. No current legal, route direction, MV meaning, boarding, frequency or schedule approval."},ensure_ascii=False,indent=2))
    print("PASTO_BASELINE",json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
