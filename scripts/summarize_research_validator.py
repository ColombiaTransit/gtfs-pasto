import argparse,json
from collections import Counter
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--exit-code",type=int,required=True)
    a=p.parse_args()
    raw=json.loads(a.report.read_text())
    counts=Counter();codes=[]
    for n in raw["notices"]:
        count=int(n.get("totalNotices",len(n.get("sampleNotices",[])) or 1))
        severity=n["severity"]
        counts[severity]+=count
        row={"code":n["code"],"severity":severity,"count":count}
        if n["code"] in ("decreasing_or_equal_stop_time_distance","stops_match_shape_out_of_order","stop_too_far_from_shape"):
            # Retain diagnostic identifiers and sequence numbers, not raw
            # coordinates or arbitrary source text.
            samples=[]
            for sample in n.get("sampleNotices",[])[:20]:
                samples.append({k:v for k,v in sample.items() if isinstance(v,(str,int,float)) and
                    any(key in k.lower() for key in ("tripid","shapeid","stopid","sequence","row","distance"))})
            row["diagnostic_samples"]=samples
        codes.append(row)
    summary={"validator_version":"8.0.1","exit_code":a.exit_code,"counts":dict(counts),
             "notices":codes,"research_only":True}
    a.out.write_text(json.dumps(summary,indent=2))
    print("PASTO_VALIDATOR",json.dumps(summary),flush=True)
    if a.exit_code or counts["ERROR"]:raise SystemExit(1)

if __name__=="__main__":main()
