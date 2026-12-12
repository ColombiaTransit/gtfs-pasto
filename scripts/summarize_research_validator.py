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
        codes.append({"code":n["code"],"severity":severity,"count":count})
    summary={"validator_version":"8.0.1","exit_code":a.exit_code,"counts":dict(counts),
             "notices":codes,"research_only":True}
    a.out.write_text(json.dumps(summary,indent=2))
    print("PASTO_VALIDATOR",json.dumps(summary),flush=True)
    if a.exit_code or counts["ERROR"]:raise SystemExit(1)

if __name__=="__main__":main()
