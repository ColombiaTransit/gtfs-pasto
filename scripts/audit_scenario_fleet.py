"""Vehicle-concurrency diagnostic, not a blocking or actual dispatch plan."""
import argparse,csv,io,json,zipfile
from collections import defaultdict,Counter
from pathlib import Path
from audit_service_windows import read_csv

AVAILABLE_2022={"Americana":106,"Autobuses":78,"Cootranur":123,"Tesa":36}
OBSERVED_2022={"Americana":125,"Autobuses":73,"Cootranur":137,"Tesa":42}
CAPACITY_2022={"Americana":175,"Autobuses":96,"Cootranur":150,"Tesa":80}

def seconds(text):
    h,m,s=map(int,text.split(":"))
    return h*3600+m*60+s

def load(z,name):
    return list(csv.DictReader(io.StringIO(z.read(name+".txt").decode("utf-8-sig"))))

def peak(intervals):
    events=Counter()
    for start,end in intervals:
        if end<=start:raise ValueError("Invalid vehicle occupation")
        events[start]+=1;events[end]-=1
    count=maximum=0;when=None
    for t,delta in sorted(events.items()):
        count+=delta
        if count>maximum:maximum=count;when=t
    return {"peak_simultaneous":maximum,"peak_time_seconds":when,
            "departures":len(intervals),"vehicle_hours":round(sum(b-a for a,b in intervals)/3600,2)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--feed",type=Path,required=True)
    p.add_argument("--official",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    operators={r["official_code"]:r["operator_as_printed"] for r in read_csv(a.official)}
    with zipfile.ZipFile(a.feed) as z:
        trips=load(z,"trips");st=load(z,"stop_times");freq=load(z,"frequencies")
    windows=defaultdict(list);times=defaultdict(list);intervals=defaultdict(list);route_intervals=defaultdict(list)
    for r in freq:windows[r["trip_id"]].append(r)
    for r in st:times[r["trip_id"]].append(r)
    for r in trips:
        tid=r["trip_id"];day=r["service_id"];op=operators[r["route_id"]]
        tt=sorted(times[tid],key=lambda t:int(t["stop_sequence"]))
        origin=seconds(tt[0]["departure_time"])
        duration=seconds(tt[-1]["arrival_time"])-origin
        if duration<=0:raise ValueError("Invalid trip duration")
        starts=[]
        for w in windows[tid]:
            h=int(w["headway_secs"])
            if h<=0:raise ValueError("Invalid headway")
            starts.extend(range(seconds(w["start_time"]),seconds(w["end_time"]),h))
        if not windows[tid]:starts=[origin]
        for t in starts:
            intervals[(day,"all")].append((t,t+duration))
            intervals[(day,op)].append((t,t+duration))
            route_intervals[(day,op,r["route_id"])].append((t,t+duration))
    rows=[]
    for (day,op),spans in sorted(intervals.items()):
        stats=peak(spans)
        available=sum(AVAILABLE_2022.values()) if op=="all" else AVAILABLE_2022[op]
        observed=sum(OBSERVED_2022.values()) if op=="all" else OBSERVED_2022[op]
        capacity=sum(CAPACITY_2022.values()) if op=="all" else CAPACITY_2022[op]
        rows.append({"day":day,"historical_operator":op,**stats,"available_2022_scenario":available,
            "observed_2022":observed,"authorized_capacity_2022":capacity,
            "exceeds_2022_scenario_available":stats["peak_simultaneous"]>available})
    route_rows=[{"day":day,"historical_operator":op,"route_code":code,**peak(spans)} for (day,op,code),spans in sorted(route_intervals.items())]
    result={"rows":rows,"route_breakdown":route_rows,"source":"Avante Informe de Gestion 2022, PDF pages 39-40",
      "source_url":"https://avante.gov.co/wp-content/uploads/2023/02/7.1-Informe-de-Gestion.pdf#page=39",
      "limitations":"Simulated departures at nominal headways; exact_times=0 does not promise these times. Concurrent in-service vehicles for this scenario only, no layover, deadhead, reserve, blocking, or interday carryover. Historical operator attribution and 2022 fleets are not current allocation or availability. This is diagnostic, not automatic frequency calibration."}
    a.out.write_text(json.dumps(result,indent=2))
    print("PASTO_FLEET_SCENARIO",json.dumps(result),flush=True)

if __name__=="__main__":main()
