"""Explicit provisional route budgets, incorporating source MV windows.

Group full variants only when they share an origin, or both are near-closed
circuits with substantial common directed stop edges. Attach partial paths
to a single matching parent group. Keep uncertain origins separate. These
are hypotheses, not current operator dispatch instructions.
"""
from collections import defaultdict
from audit_partial_trips import contiguous_matches
from stage_runtime_frequency import SCENARIO
from audit_route_baseline import route_family
import math

# Historical 2022 availability is a sensitivity benchmark, not a current
# fleet cap. Tesa was particularly over-budget in the first scenario.
# Keep Sunday at the existing network scenario; test a modest increase
# on weekdays/Saturdays and merge overlapping circular variants first.
OPERATOR_SCENARIO={
    "Tesa":{"peak":15,"offpeak":20,"saturday":20,"sunday":20},
    "Americana":{"peak":12,"offpeak":15,"saturday":15,"sunday":20},
}
DEFAULT={"peak":10,"offpeak":15,"saturday":15,"sunday":20}

def edges(ids):
    return set(zip(ids,ids[1:]))

def edge_share(a,b):
    aa,bb=edges(a),edges(b)
    return len(aa&bb)/max(1,min(len(aa),len(bb)))

def closed_loop(p,stops):
    a,b=(stops[p["stop_ids"][i]] for i in (0,-1))
    lat=float(a["stop_lat"])
    d=math.hypot((float(a["stop_lon"])-float(b["stop_lon"]))*111195*math.cos(math.radians(lat)),
                 (lat-float(b["stop_lat"]))*111195)
    return d<=500

def full_compatible(a,b,stops):
    return (a["stop_ids"][0]==b["stop_ids"][0] or
            (closed_loop(a,stops) and closed_loop(b,stops) and
             edge_share(a["stop_ids"],b["stop_ids"])>=.65))

def group_patterns(patterns,stops):
    by_code=defaultdict(list)
    for p in patterns.values():by_code[p["route_code"]].append(p)
    groups=[];links=[]
    for code,pp in sorted(by_code.items()):
        full=sorted((p for p in pp if not p["marked"]),key=lambda p:p["pattern_id"])
        local=[]
        # Complete-link grouping, avoiding transitive mergers of unlike routes.
        for p in full:
            match=next((g for g in local if all(full_compatible(p,q,stops) for q in g)),None)
            if match is None:local.append([p])
            else:match.append(p)
        parents=[list(g) for g in local]
        for p in sorted((p for p in pp if p["marked"]),key=lambda p:p["pattern_id"]):
            hits=[i for i,g in enumerate(parents) if any(contiguous_matches(p["stop_ids"],q["stop_ids"]) for q in g)]
            # For nonexact partials, pool at a shared origin only when all
            # matching parents point to the same group.
            if not hits:
                hits=[i for i,g in enumerate(parents) if any(p["stop_ids"][0]==q["stop_ids"][0] for q in g)]
            if len(hits)==1:
                local[hits[0]].append(p)
                reason="unique_parent_group"
            else:
                # Avoid creating independent full-day budgets for marked
                # variants when their parent is unclear: share only with
                # other marked patterns at this exact origin.
                g=next((g for g in local if all(q["marked"] and q["stop_ids"][0]==p["stop_ids"][0] for q in g)),None)
                if g is None:local.append([p])
                else:g.append(p)
                reason="uncertain_parent_separate_partial_origin"
            links.append({"pattern_id":p["pattern_id"],"route_code":code,"allocation_reason":reason,
                          "candidate_parent_groups":len(hits)})
        for g in local:
            groups.append({"route_code":code,"patterns":g})
    return groups,links

def blocks_for_day(patterns,day,operator,excluded,settings_override=None):
    intervals=[]
    for p in patterns:
        if (p["pattern_id"],day) in excluded:continue
        w=p["windows"][day]
        if w["status"]=="ordered":
            intervals.append((p,w["start_s"],w["end_s"]))
    cuts={x for _,lo,hi in intervals for x in (lo,hi)}
    for lo,hi,_ in SCENARIO[day]:cuts.update((lo,hi))
    result=[]
    settings=(settings_override or {}).get(operator,OPERATOR_SCENARIO.get(operator,DEFAULT))
    for lo,hi in zip(sorted(cuts),sorted(cuts)[1:]):
        if hi<=lo:continue
        active=sorted(p["pattern_id"] for p,a,b in intervals if a<=lo and b>=hi)
        if not active:continue
        period=("peak" if 21600<=lo<32400 or 57600<=lo<68400 else "offpeak") if day=="weekday" else day
        minutes=settings[period]
        result.append({"start_s":lo,"end_s":hi,"group_headway_s":60*minutes,
                       "active_pattern_ids":active})
    return result

def integrated_groups(patterns,stops,official,excluded,settings_override=None):
    groups,links=group_patterns(patterns,stops)
    result=[]
    for i,g in enumerate(groups,1):
        code=g["route_code"]
        op=official[code]["operator_as_printed"]
        for day in ("weekday","saturday","sunday"):
            blocks=blocks_for_day(g["patterns"],day,op,excluded,settings_override)
            if blocks:
                result.append({"route_code":code,"group_id":i,"day_type":day,
                               "historical_operator":op,"blocks":blocks})
    return result,links
