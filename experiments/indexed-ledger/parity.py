"""Full-report differential controls with synthetic inputs only."""
from pathlib import Path
import sys, json, random, copy
from datetime import datetime, timedelta, timezone

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]))
import engine
import engine_python
import engine_native
ENGINES={"baseline":engine.analyze,"python":engine_python.analyze,"native":engine_native.analyze}
START=datetime(2026,1,1,tzinfo=timezone.utc)
def stamp(seconds, zone=0):
    return (START+timedelta(seconds=seconds)).astimezone(timezone(timedelta(hours=zone))).isoformat()
def case():
    return dict(case_id="SYNTHETIC", mailbox="lab@blue.example", internal_domains=["blue.example"],
                start=stamp(0), end=stamp(10000), as_of=stamp(11800), history_complete=True,
                delay_minutes=30, trace_coverage=[dict(start=stamp(0),end=stamp(11800))],
                messages=[], changes=[], traces=[])
def msg(i,s,**kw):
    return dict(id=f"M{i:05}",time=stamp(s),mailbox="lab@blue.example",**kw)
def change(i,s,action="forward",rule=None,op="enable",**kw):
    a=dict(id=f"V{i:03}",rule=rule or f"R{i:03}",time=stamp(s),op=op,**kw)
    if op!="disable":
        a["action"]=action
        if action in ("forward","redirect"):a["destination"]="test@outside.invalid"
    return a
def trace(i,s,m,v,result="delivered",**kw):
    a=dict(id=f"T{i:05}",time=stamp(s),message=m["id"],rule=v["rule"],revision=v["id"],
           action=v["action"],destination=v["destination"],result=result)
    a.update(kw)
    return a
def check(c,expected_error=None):
    def result(fn):
        try:return ("ok",fn(c))
        except Exception as e:return ("error",type(e).__name__,str(e))
    a=result(ENGINES["baseline"])
    assert (a[0]=="error")==bool(expected_error), (a if a[0]=="error" else "unexpected success")
    if expected_error:assert expected_error in a[-1],a
    for key in ("python","native"):
        b=result(ENGINES[key])
        assert a==b,(key,c["case_id"],a[0],b[0])
    return a[1] if a[0]=="ok" else None

def random_case(seed):
    r=random.Random(seed); c=case(); c["case_id"]=f"RAND-{seed}"; c["history_complete"]=r.choice([True,False])
    c["trace_coverage"]=[dict(start=stamp(a),end=stamp(b)) for a,b in
                         [(0,2000),(2000+ r.choice([0,.000001,10]), 7000),(8000,11800)]]
    vs=[]
    for i in range(r.randint(1,15)):
        s=r.choice([0,-500,100,3000,6500])+r.choice([0,.000001])
        a=change(i*3,s,action=r.choice(["forward","redirect","move","delete"]),subject_terms=r.choice([[],["invoice"],["發票"]]),sender_domain=r.choice([None,"red.example"]))
        vs.append(a); c["changes"].append(a)
        if r.random()<.8:
            s+=r.randint(1,1000)
            b=change(i*3+1,s,action=r.choice(["forward","redirect","move"]),rule=a["rule"],op="modify")
            c["changes"].append(b); vs.append(b)
            if r.random()<.5:c["changes"].append(change(i*3+2,s+1,rule=a["rule"],op="disable"))
    ts=[-1,0,.000001,100,100.000001,3000,6500,9999.999999,10000,11800]
    for i in range(r.randint(4,35)):
        s=r.choice(ts+[r.randrange(10000)])
        m=msg(i,s,subject=r.choice([None,"invoice","發票","other"]),sender=r.choice([None,"ok@red.example","ok@green.example"]))
        m["time"]=stamp(s,r.choice([0,8,-5])); c["messages"].append(m)
        opts=[v for v in vs if v["action"] in ("forward","redirect")]
        if opts:
            v=r.choice(opts)
            for j in range(r.randint(0,5)):
                tr=trace(i*6+j,s+r.choice([-.000001,0,.000001,1799.999999,1800,1800.000001]),m,v,r.choice(["blocked","deferred","delivered"]))
                if r.random()<.15:tr["revision"]="wrong"
                c["traces"].append(tr)
    for field in ("messages","changes","traces"):
        if c[field] and r.random()<.6:c[field].append(copy.deepcopy(r.choice(c[field])))
        r.shuffle(c[field])
    return c

def workloads():
    small=json.loads((ROOT.parents[1]/"examples/01 Finance mailbox.json").read_text(encoding="utf-8"))
    sparse=case()
    for i in range(80):
        sparse["changes"].extend([change(2*i,100*i),change(2*i+1,100*i+1,rule=f"R{2*i:03}",op="disable")])
    sparse["messages"]=[msg(i,2*i) for i in range(5000)]
    dense=case(); dense["messages"]=[msg(i,2*i,sender="wrong@green.example") for i in range(5000)]
    dense["changes"]=[change(i,0,sender_domain="red.example") for i in range(160)]
    near=case(); near["messages"]=[msg(i,2*i) for i in range(5000)]
    near["changes"]=[change(i,0) for i in range(6)]
    near["traces"]=[trace(i,2*(i//4),near["messages"][i//4],near["changes"][i%4]) for i in range(20000)]
    heavy=case(); heavy["messages"]=[msg(0,0)]; heavy["changes"]=[change(0,0)]
    heavy["traces"]=[trace(i,-1 if i<10000 else 1,heavy["messages"][0],heavy["changes"][0]) for i in range(20000)]
    return {"small":small,"sparse":sparse,"dense-false":dense,"near-cap":near,"large-trace-group":heavy}

def run():
    for f in sorted((ROOT.parents[1]/"examples").glob("*.json")): check(json.loads(f.read_text(encoding="utf-8")))
    for i in range(250):check(random_case(i))
    for name,c in workloads().items():
        r=check(c)
        if name=="near-cap": assert sum(len(m["routes"]) for m in r["ledger"])==30000
    c=workloads()["near-cap"]; c["changes"].append(change(6,9998));check(c,"30,000")
    c=case(); c["messages"]=[msg(1,0),msg(1,1)];check(c,"Conflicting copies")
    c=case(); c["changes"]=[change(1,0),change(2,0,rule="R001",op="modify")];check(c,"Duplicate time")
    c=case(); c["changes"]=[change(1,0,op="disable")];check(c,"initial enabled")
    c=case(); c["changes"]=[change(1,0),change(2,1,rule="R001")]; check(c,"modify on an active")
    c=case(); c["changes"]=[change(1,0)]; c["messages"]=[msg(1,-.000001),msg(2,0),msg(3,9999.999999),msg(4,10000)]
    c["traces"]=[trace(1,-.000001,c["messages"][1],c["changes"][0]),trace(2,1799.999999,c["messages"][1],c["changes"][0]),trace(3,1800,c["messages"][1],c["changes"][0])]
    out=check(c); assert [m["active"] for m in out["ledger"]]==[False,True,True,False]
    assert out["ledger"][1]["routes"][0]["traces"]==["T00002"]
    # Trace exactly as_of is admitted so long as it is strictly before deadline.
    c["as_of"]=stamp(10000); c["trace_coverage"]=[dict(start=stamp(0),end=stamp(10000))]
    c["traces"]=[trace(0,10000,c["messages"][2],c["changes"][0]),trace(1,10000.000001,c["messages"][2],c["changes"][0])]
    out=check(c); assert out["ledger"][2]["routes"][0]["traces"]==["T00000"]
    print("266 full-report / exception comparisons: 4 fixtures, 250 randomized, 5 bounded workloads, 5 invalid/overflow and 2 hand boundaries (266 total).")
if __name__=="__main__":run()

