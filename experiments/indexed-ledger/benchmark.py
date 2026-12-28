"""Alternating end-to-end benchmark including validation and full report assembly."""
from parity import workloads, ENGINES
from time import perf_counter_ns
from statistics import median
import json, platform, sys
import pydantic

results={"python":sys.version.split()[0],"platform":platform.platform(),"pydantic":pydantic.__version__,"repeats":7,"workloads":{}}
for name,c in workloads().items():
    ref=ENGINES["baseline"](c)
    for f in ENGINES.values():assert f(c)==ref
    values={k:[] for k in ENGINES}
    keys=list(ENGINES)
    for i in range(7):
        order=keys[i%3:]+keys[:i%3]
        if i%2:order.reverse()
        for k in order:
            start=perf_counter_ns(); result=ENGINES[k](c); elapsed=(perf_counter_ns()-start)/1e6
            assert result==ref
            values[k].append(round(elapsed,4))
    med={k:median(v) for k,v in values.items()}
    results["workloads"][name]={"rows":{k:len(c[k]) for k in ("messages","changes","traces")},"candidate_routes":sum(len(m["routes"]) for m in ref["ledger"]),"ms":values,"median_ms":med,"baseline_speedup":{k:med["baseline"]/v for k,v in med.items()}}
    print(name,med,flush=True)
with open("benchmark.json","w",encoding="utf-8") as f:json.dump(results,f,indent=2)

