from pathlib import Path
base = Path(__file__).resolve().parents[2]
source = (base/"engine.py").read_text(encoding="utf-8")
for variant, masks in [("python", "python_masks"), ("native", "native_masks")]:
    s = source.replace("from collections import Counter, defaultdict","from collections import Counter, defaultdict\nfrom selector import "+masks+", indices, merge_coverage, covered_index")
    s = s.replace("coverage = sorted(c.trace_coverage, key=lambda x: x.start)","coverage = merge_coverage(sorted(c.trace_coverage, key=lambda x: x.start))")
    s = s.replace("for m in msgs:\n        results",f"active_indices = {{}}\n    for m, mask in zip(msgs, {masks}(msgs, versions), strict=True):\n        results")
    s = s.replace("complete = covered(coverage, m.time, deadline)", "complete = covered_index(coverage, m.time, deadline)")
    s = s.replace("for a, b, x, ext in versions:\n                if not a <= m.time < b:\n                    continue", "if mask not in active_indices:\n                active_indices[mask] = tuple(indices(mask))\n            for i in active_indices[mask]:\n                a, b, x, ext = versions[i]")
    assert s != source
    (Path(__file__).resolve().parent / f"engine_{variant}.py").write_text(s,encoding="utf-8")

