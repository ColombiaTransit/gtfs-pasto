"""Build a temporary research GTFS; never distribute as a traveler feed."""
import argparse,csv,io,json,zipfile
from collections import Counter
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from audit_route_baseline import records
from audit_service_windows import read_csv
from correct_route_endpoints import cumulative
from allocate_service_scenario import integrated_groups,OPERATOR_SCENARIO,DEFAULT

DAYS={"weekday":(1,1,1,1,1,0,0),"saturday":(0,0,0,0,0,1,0),"sunday":(0,0,0,0,0,0,1)}

def gtfs_time(t):
    t=int(t)
    if t<0:raise ValueError("Negative GTFS time")
    return f"{t//3600:02d}:{(t//60)%60:02d}:{t%60:02d}"

def frequency_rows(block):
    """Stagger variants in one scenario origin-group departure budget."""
    ids=block["active_pattern_ids"];h=block["group_headway_s"]
    if h<=0 or not ids or len(ids)!=len(set(ids)):raise ValueError("Invalid scenario")
    for i,pid in enumerate(ids):
        start=block["start_s"]+i*h
        if start<block["end_s"]:
            yield pid,start,block["end_s"],h*len(ids)

def allocate_group(blocks):
    """Preserve the nominal departure budget and prioritize expiring variants.

    Keep the scenario's existing block start grid (no new departures). Carry
    service history across blocks; an expiring short-window pattern must not
    always lose to the same lexicographically first pattern. Frequency rows
    remain regular within each block.
    """
    last_served={}
    for i,block in enumerate(blocks):
        ids=block["active_pattern_ids"];h=block["group_headway_s"]
        if h<=0 or not ids or len(ids)!=len(set(ids)):
            raise ValueError("Invalid group frequency block")
        # Earliest final active boundary first for never-served variants,
        # followed by least recently served. Do not assign beyond a window.
        next_ids=set(blocks[i+1]["active_pattern_ids"]) if i+1<len(blocks) and blocks[i+1]["start_s"]==block["end_s"] else set()
        ordered=sorted(ids,key=lambda pid:(pid in next_ids,pid in last_served,last_served.get(pid,-1),pid))
        for pid,start,end,headway in frequency_rows({**block,"active_pattern_ids":ordered}):
            last_served[pid]=start+((end-1-start)//headway)*headway
            yield pid,start,end,headway

def timing_period(day,start):
    return "peak" if day=="weekday" and (21600<=start<32400 or 57600<=start<68400) else "offpeak"

def calendar_rows(first,last,used,holidays):
    cal=[{"service_id":d,**dict(zip(("monday","tuesday","wednesday","thursday","friday","saturday","sunday"),DAYS[d])),
          "start_date":first.strftime("%Y%m%d"),"end_date":last.strftime("%Y%m%d")} for d in sorted(used)]
    exceptions=[]
    for day in sorted(holidays):
        if not first<=day<=last or day.weekday()==6:continue
        normal="weekday" if day.weekday()<5 else "saturday"
        if normal in used:exceptions.append({"service_id":normal,"date":day.strftime("%Y%m%d"),"exception_type":2})
        if "sunday" in used:exceptions.append({"service_id":"sunday","date":day.strftime("%Y%m%d"),"exception_type":1})
    return cal,exceptions

def export_stop_distances(values):
    """Preserve measured chainage; omit unresolvable duplicate distances.

    A pair of source stops can project onto the same location on a shape.
    GTFS requires the populated distances to increase. Do not invent a
    distance or move a stop. Leave only the redundant value empty, and keep
    the terminal chainage if the repeated group reaches the final stop.
    """
    raw=np.asarray(values,dtype=float)
    if len(raw)<2 or not np.isfinite(raw).all() or np.any(raw<0) or np.any(np.diff(raw)<-1e-6):
        raise ValueError("Invalid stop chainage")
    rounded=[round(float(v),3) for v in raw]
    result=rounded.copy();omitted=[]
    i=0
    while i<len(rounded):
        j=i+1
        while j<len(rounded) and rounded[j]==rounded[i]:j+=1
        if j-i>1:
            keep=j-1 if j==len(rounded) else i
            for k in range(i,j):
                if k!=keep:
                    result[k]=""
                    omitted.append(k+1)
        i=j
    populated=[v for v in result if v!=""]
    if any(b<=a for a,b in zip(populated,populated[1:])):
        raise ValueError("Non-increasing populated chainage")
    return result,omitted

def add_csv(z,name,fields,rows):
    s=io.StringIO(newline="")
    writer=csv.DictWriter(s,fieldnames=fields,lineterminator="\n")
    writer.writeheader();writer.writerows(rows)
    z.writestr(name+".txt",s.getvalue().encode("utf-8"))

def main():
    p=argparse.ArgumentParser()
    for arg in ("current","official","assembled","partial","plan","partial_audit","out","temporary"):
        p.add_argument("--"+arg.replace("_","-"),type=Path,required=True)
    p.add_argument("--start",type=date.fromisoformat,default=date.today())
    p.add_argument("--tesa-sensitivity",action="store_true",help="Compare slower Tesa intervals without replacing the editor scenario")
    a=p.parse_args()
    import holidays
    plan=json.loads((a.plan/"staging-plan.json").read_text())
    patterns={r["pattern_id"]:r for r in plan["patterns"]}
    geometries={}
    for folder,name in ((a.assembled,"assembled-candidates.geojson"),(a.partial,"mv-candidates.geojson")):
        for f in json.loads((folder/name).read_text())["features"]:
            geometries[f["properties"]["pattern_id"]]=f["geometry"]["coordinates"]
    official={r["official_code"]:r for r in read_csv(a.official)}
    stop_rows={}
    route_names={}
    for r in records(a.current,"rutas"):
        pid=str(r["JRNYPATTRN_ID"]);sid=str(r["DISP_STOPPOINT_ID"])
        route_names[pid]=str(r.get("JRNYPATTRN_NM") or r["ROUT_NM"])
        point={"stop_id":sid,"stop_name":str(r.get("STOPPOINT_NM") or sid),
               "stop_lat":round(float(r["Y_COORD"]),6),"stop_lon":round(float(r["X_COORD"]),6)}
        if sid in stop_rows and any(stop_rows[sid][k]!=point[k] for k in ("stop_lat","stop_lon")):
            raise ValueError("Conflicting stop coordinates")
        stop_rows.setdefault(sid,point)
    trips=[];times=[];freq=[];used_patterns=set();used_services=set();used_routes=set();used_stops=set()
    counts=Counter();seen=set();distance_omissions={}
    def add_trip(pid,day,start,end=None,headway=None,kind="scenario_frequency"):
        row=patterns[pid];code=row["route_code"]
        key=(pid,day,start,end,headway)
        if key in seen:raise ValueError("Duplicate trip scenario")
        seen.add(key)
        tid=f"research_{pid}_{day}_{start}_{len(trips)+1}"
        trips.append({"route_id":code,"service_id":day,"trip_id":tid,"shape_id":pid,
                      "trip_headsign":route_names[pid]})
        period=timing_period(day,start)
        offsets=row["timings"][period]
        if len(offsets)!=len(row["stop_ids"]) or len(offsets)!=len(row["stop_chainage_m"]):
            raise ValueError("Invalid staged pattern")
        base=0 if end is not None else start
        exported,omitted=export_stop_distances(row["stop_chainage_m"])
        if omitted:distance_omissions[pid]=omitted
        for seq,(sid,dt,dist) in enumerate(zip(row["stop_ids"],offsets,exported),1):
            t=gtfs_time(base+dt)
            times.append({"trip_id":tid,"arrival_time":t,"departure_time":t,"stop_id":sid,
                          "stop_sequence":seq,"shape_dist_traveled":dist,"timepoint":0})
            used_stops.add(sid)
        if end is not None:
            freq.append({"trip_id":tid,"start_time":gtfs_time(start),"end_time":gtfs_time(end),
                         "headway_secs":headway,"exact_times":0})
        used_patterns.add(pid);used_services.add(day);used_routes.add(code);counts[kind]+=1
    partial=json.loads((a.partial_audit/"partial-trip-audit.json").read_text())
    # Explicitly listed operator departures supersede estimates for the
    # matched MV pattern/day only. Other day windows remain eligible.
    mapped={(r["candidate_pattern_ids"][0],"weekday") for r in partial["operator_departures"]
            if r["status"]=="unique_candidate" and r["candidate_pattern_ids"][0] in patterns}
    override={"Tesa":{"peak":22,"offpeak":25,"saturday":25,"sunday":20}} if a.tesa_sensitivity else {}
    groups,links=integrated_groups(patterns,stop_rows,official,mapped,override)
    expected_frequency_pairs={(pid,g["day_type"]) for g in groups for block in g["blocks"] for pid in block["active_pattern_ids"]}
    served_frequency_pairs=set()
    for g in groups:
        for pid,start,end,h in allocate_group(g["blocks"]):
            add_trip(pid,g["day_type"],start,end,h,kind="mv_frequency_scenario" if patterns[pid]["marked"] else "scenario_frequency")
            served_frequency_pairs.add((pid,g["day_type"]))
    skipped=[]
    for r in partial["operator_departures"]:
        if r["status"]!="unique_candidate":continue
        pid=r["candidate_pattern_ids"][0]
        if pid not in patterns:
            skipped.append(pid);continue
        add_trip(pid,"weekday",r["departure_seconds"],kind="operator_departure_candidate")
    for r in plan["summary"]["single_departure_candidates"]:
        pid=r["pattern_id"]
        if pid in patterns:
            add_trip(pid,r["day_type"],r["departure_s"],kind="unverified_single_departure_scenario")
    if not trips:raise ValueError("No test trips")
    shape_rows=[]
    for pid in sorted(used_patterns):
        line=np.asarray(geometries[pid],dtype=float)
        line=line[np.r_[True,np.any(np.diff(line,axis=0)!=0,axis=1)]]
        for seq,((x,y),dist) in enumerate(zip(line,cumulative(line)),1):
            shape_rows.append({"shape_id":pid,"shape_pt_lat":y,"shape_pt_lon":x,
                               "shape_pt_sequence":seq,"shape_dist_traveled":round(float(dist),3)})
    routes=[{"route_id":code,"agency_id":"SETP","route_short_name":code.upper(),
             "route_long_name":official[code]["official_name"],"route_type":3}
            for code in sorted(used_routes)]
    last=a.start+timedelta(days=364)
    cal,exceptions=calendar_rows(a.start,last,used_services,
                       holidays.country_holidays("CO",years=range(a.start.year,last.year+1)))
    a.temporary.mkdir(parents=True,exist_ok=True);a.out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.temporary/"gtfs-research.zip","w",zipfile.ZIP_DEFLATED) as z:
        add_csv(z,"agency",["agency_id","agency_name","agency_url","agency_timezone","agency_lang"],
                [{"agency_id":"SETP","agency_name":"SETP Pasto (research)","agency_url":"https://avante.gov.co/","agency_timezone":"America/Bogota","agency_lang":"es"}])
        add_csv(z,"routes",["route_id","agency_id","route_short_name","route_long_name","route_type"],routes)
        add_csv(z,"stops",["stop_id","stop_name","stop_lat","stop_lon"],[stop_rows[s] for s in sorted(used_stops)])
        add_csv(z,"trips",["route_id","service_id","trip_id","shape_id","trip_headsign"],trips)
        add_csv(z,"stop_times",["trip_id","arrival_time","departure_time","stop_id","stop_sequence","shape_dist_traveled","timepoint"],times)
        add_csv(z,"shapes",["shape_id","shape_pt_lat","shape_pt_lon","shape_pt_sequence","shape_dist_traveled"],shape_rows)
        add_csv(z,"frequencies",["trip_id","start_time","end_time","headway_secs","exact_times"],freq)
        add_csv(z,"calendar",["service_id","monday","tuesday","wednesday","thursday","friday","saturday","sunday","start_date","end_date"],cal)
        if exceptions:add_csv(z,"calendar_dates",["service_id","date","exception_type"],exceptions)
        add_csv(z,"feed_info",["feed_publisher_name","feed_publisher_url","feed_lang","feed_start_date","feed_end_date","feed_version","feed_contact_url"],
                [{"feed_publisher_name":"ColombiaTransit research","feed_publisher_url":"https://github.com/ColombiaTransit/gtfs-pasto","feed_lang":"es",
                  "feed_start_date":a.start.strftime("%Y%m%d"),"feed_end_date":last.strftime("%Y%m%d"),"feed_version":"research-scenario","feed_contact_url":"https://github.com/ColombiaTransit/gtfs-pasto"}])
    report={"status":"research_only","route_count":len(routes),"pattern_count":len(used_patterns),
            "stop_count":len(used_stops),"trip_count":len(trips),"stop_time_count":len(times),
            "frequency_rows":len(freq),"trip_types":dict(counts),"calendar_exception_count":len(exceptions),
            "stop_distance_omissions_by_pattern":distance_omissions,
            "frequency_pattern_day_pairs_unserved":[list(x) for x in sorted(expected_frequency_pairs-served_frequency_pairs)],
            "unused_pattern_ids":sorted(set(patterns)-used_patterns),
            "mv_patterns_in_feed":sum(patterns[pid]["marked"] for pid in used_patterns),
            "corridor_groups":len({g["group_id"] for g in groups}),
            "operator_frequency_scenario_minutes":{"default":DEFAULT,**OPERATOR_SCENARIO,**override},
            "scenario_name":"tesa_sensitivity" if a.tesa_sensitivity else "editor_baseline",
            "operator_mv_pattern_day_override":[list(x) for x in sorted(mapped)],
            "unmatched_operator_departures":sum(r["status"]!="unique_candidate" for r in partial["operator_departures"]),
            "mv_group_links":links,"skipped_departure_patterns":skipped,
            "limitations":"Estimated headways, including MV windows and hypothesized shared corridor dispatch budgets; historical operator sensitivity settings, estimated running times, provisional operator matches, holiday=Sunday policy. Source reuse confirmed by maintainer; passenger service remains unverified. Redundant projected stop distances omitted, not fabricated. Editor preview only after canonical validation."}
    (a.out/"gtfs-research-summary.json").write_text(json.dumps(report,indent=2))
    print("PASTO_GTFS_RESEARCH",json.dumps(report),flush=True)

if __name__=="__main__":main()
