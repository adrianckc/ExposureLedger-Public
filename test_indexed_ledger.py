"""Synthetic full-report replay corpus, with reference expectations frozen from v1.0.0.

The report digest excludes only the release string, which is expected to change.
The inputs are deterministic and contain no actual mailbox or user data.
"""

from pathlib import Path
import json
import random
import copy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from unittest import TestCase
import subprocess
import sys

from fastapi.testclient import TestClient
import engine
from app import app
from test_runtime import HEAD

ROOT = Path(__file__).resolve().parent
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def stamp(seconds, zone=0):
    return (
        (START + timedelta(seconds=seconds))
        .astimezone(timezone(timedelta(hours=zone)))
        .isoformat()
    )


def case():
    return dict(
        case_id="SYNTHETIC",
        mailbox="lab@blue.example",
        internal_domains=["blue.example"],
        start=stamp(0),
        end=stamp(10000),
        as_of=stamp(11800),
        history_complete=True,
        delay_minutes=30,
        trace_coverage=[dict(start=stamp(0), end=stamp(11800))],
        messages=[],
        changes=[],
        traces=[],
    )


def msg(i, s, **kw):
    return dict(id=f"M{i:05}", time=stamp(s), mailbox="lab@blue.example", **kw)


def change(i, s, action="forward", rule=None, op="enable", **kw):
    a = dict(id=f"V{i:03}", rule=rule or f"R{i:03}", time=stamp(s), op=op, **kw)
    if op != "disable":
        a["action"] = action
        if action in ("forward", "redirect"):
            a["destination"] = "test@outside.invalid"
    return a


def trace(i, s, m, v, result="delivered", **kw):
    a = dict(
        id=f"T{i:05}",
        time=stamp(s),
        message=m["id"],
        rule=v["rule"],
        revision=v["id"],
        action=v["action"],
        destination=v["destination"],
        result=result,
    )
    a.update(kw)
    return a


def random_case(seed):
    r = random.Random(seed)
    c = case()
    c["case_id"] = f"RAND-{seed}"
    c["history_complete"] = r.choice([True, False])
    c["trace_coverage"] = [
        dict(start=stamp(a), end=stamp(b))
        for a, b in [
            (0, 2000),
            (2000 + r.choice([0, 0.000001, 10]), 7000),
            (8000, 11800),
        ]
    ]
    vs = []
    for i in range(r.randint(1, 15)):
        s = r.choice([0, -500, 100, 3000, 6500]) + r.choice([0, 0.000001])
        a = change(
            i * 3,
            s,
            action=r.choice(["forward", "redirect", "move", "delete"]),
            subject_terms=r.choice([[], ["invoice"], ["發票"]]),
            sender_domain=r.choice([None, "red.example"]),
        )
        vs.append(a)
        c["changes"].append(a)
        if r.random() < 0.8:
            s += r.randint(1, 1000)
            b = change(
                i * 3 + 1,
                s,
                action=r.choice(["forward", "redirect", "move"]),
                rule=a["rule"],
                op="modify",
            )
            c["changes"].append(b)
            vs.append(b)
            if r.random() < 0.5:
                c["changes"].append(
                    change(i * 3 + 2, s + 1, rule=a["rule"], op="disable")
                )
    ts = [-1, 0, 0.000001, 100, 100.000001, 3000, 6500, 9999.999999, 10000, 11800]
    for i in range(r.randint(4, 35)):
        s = r.choice(ts + [r.randrange(10000)])
        m = msg(
            i,
            s,
            subject=r.choice([None, "invoice", "發票", "other"]),
            sender=r.choice([None, "ok@red.example", "ok@green.example"]),
        )
        m["time"] = stamp(s, r.choice([0, 8, -5]))
        c["messages"].append(m)
        opts = [v for v in vs if v["action"] in ("forward", "redirect")]
        if opts:
            v = r.choice(opts)
            for j in range(r.randint(0, 5)):
                tr = trace(
                    i * 6 + j,
                    s
                    + r.choice(
                        [-0.000001, 0, 0.000001, 1799.999999, 1800, 1800.000001]
                    ),
                    m,
                    v,
                    r.choice(["blocked", "deferred", "delivered"]),
                )
                if r.random() < 0.15:
                    tr["revision"] = "wrong"
                c["traces"].append(tr)
    for field in ("messages", "changes", "traces"):
        if c[field] and r.random() < 0.6:
            c[field].append(copy.deepcopy(r.choice(c[field])))
        r.shuffle(c[field])
    return c


def workloads():
    small = json.loads(
        (ROOT / "examples/01 Finance mailbox.json").read_text(encoding="utf-8")
    )
    sparse = case()
    for i in range(80):
        sparse["changes"].extend(
            [
                change(2 * i, 100 * i),
                change(2 * i + 1, 100 * i + 1, rule=f"R{2 * i:03}", op="disable"),
            ]
        )
    sparse["messages"] = [msg(i, 2 * i) for i in range(5000)]
    dense = case()
    dense["messages"] = [
        msg(i, 2 * i, sender="wrong@green.example") for i in range(5000)
    ]
    dense["changes"] = [change(i, 0, sender_domain="red.example") for i in range(160)]
    near = case()
    near["messages"] = [msg(i, 2 * i) for i in range(5000)]
    near["changes"] = [change(i, 0) for i in range(6)]
    near["traces"] = [
        trace(i, 2 * (i // 4), near["messages"][i // 4], near["changes"][i % 4])
        for i in range(20000)
    ]
    heavy = case()
    heavy["messages"] = [msg(0, 0)]
    heavy["changes"] = [change(0, 0)]
    heavy["traces"] = [
        trace(i, -1 if i < 10000 else 1, heavy["messages"][0], heavy["changes"][0])
        for i in range(20000)
    ]
    return {
        "small": small,
        "sparse": sparse,
        "dense-false": dense,
        "near-cap": near,
        "large-trace-group": heavy,
    }


def scenarios():
    for f in sorted((ROOT / "examples").glob("*.json")):
        yield "example:" + f.name, json.loads(f.read_text(encoding="utf-8")), None
    for i in range(250):
        yield f"random:{i}", random_case(i), None
    for name, c in workloads().items():
        yield name, c, None
    c = workloads()["near-cap"]
    c["changes"].append(change(6, 9998))
    yield "route-cap", c, "30,000"
    c = case()
    c["messages"] = [msg(1, 0), msg(1, 1)]
    yield "conflicting-id", c, "Conflicting copies"
    c = case()
    c["changes"] = [change(1, 0), change(2, 0, rule="R001", op="modify")]
    yield "duplicate-time", c, "Duplicate time"
    c = case()
    c["changes"] = [change(1, 0, op="disable")]
    yield "missing-initial", c, "initial enabled"
    c = case()
    c["changes"] = [change(1, 0), change(2, 1, rule="R001")]
    yield "duplicate-enable", c, "modify on an active"
    c = case()
    c["changes"] = [change(1, 0)]
    c["messages"] = [msg(1, -0.000001), msg(2, 0), msg(3, 9999.999999), msg(4, 10000)]
    c["traces"] = [
        trace(1, -0.000001, c["messages"][1], c["changes"][0]),
        trace(2, 1799.999999, c["messages"][1], c["changes"][0]),
        trace(3, 1800, c["messages"][1], c["changes"][0]),
    ]
    yield "half-open", c, None
    c = copy.deepcopy(c)
    c["as_of"] = stamp(10000)
    c["trace_coverage"] = [dict(start=stamp(0), end=stamp(10000))]
    c["traces"] = [
        trace(0, 10000, c["messages"][2], c["changes"][0]),
        trace(1, 10000.000001, c["messages"][2], c["changes"][0]),
    ]
    yield "as-of", c, None


def digest_report(report):
    report = dict(report)
    del report["release"]
    return sha256(
        json.dumps(
            report, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


class IndexedLedgerRegression(TestCase):
    def test_frozen_full_report_parity(self):
        expected = json.loads(
            (ROOT / "test_ledger_v1_reference.json").read_text(encoding="utf-8")
        )
        seen = set()
        for name, payload, error in scenarios():
            seen.add(name)
            with self.subTest(case=name):
                if error:
                    with self.assertRaises(ValueError) as caught:
                        engine.analyze(payload)
                    self.assertIn(error, str(caught.exception))
                    self.assertEqual(
                        expected["cases"][name], {"error": str(caught.exception)}
                    )
                    continue
                actual = engine.analyze(payload)
                self.assertEqual(actual["release"], engine.RELEASE)
                self.assertEqual(
                    expected["cases"][name], {"sha256": digest_report(actual)}
                )
                if name == "near-cap":
                    self.assertEqual(
                        sum(len(m["routes"]) for m in actual["ledger"]), 30000
                    )
                if name == "half-open":
                    self.assertEqual(
                        [m["active"] for m in actual["ledger"]],
                        [False, True, True, False],
                    )
                    self.assertEqual(
                        actual["ledger"][1]["routes"][0]["traces"], ["T00002"]
                    )
                if name == "as-of":
                    self.assertEqual(
                        actual["ledger"][2]["routes"][0]["traces"], ["T00000"]
                    )
        self.assertEqual(len(seen), 266)
        self.assertEqual(seen, set(expected["cases"]))

    def test_api_cli_matches_full_engine_report(self):
        with TestClient(app) as client:
            for f in sorted((ROOT / "examples").glob("*.json")):
                with self.subTest(case=f.name):
                    payload = json.loads(f.read_text(encoding="utf-8"))
                    expected = engine.analyze(payload)
                    api = (
                        client.post("/analyze", headers=HEAD, json=payload)
                        .raise_for_status()
                        .json()
                    )
                    cli = json.loads(
                        subprocess.run(
                            [sys.executable, "app.py", str(f)],
                            cwd=ROOT,
                            check=True,
                            capture_output=True,
                        ).stdout
                    )
                    self.assertEqual(api, cli)
                    self.assertEqual({k: api[k] for k in expected}, expected)

    def test_index_matches_direct_interval_and_coverage_oracles(self):
        # Direct scan of each version and gap check, independent of active-set/cache/index.
        for i in range(250):
            payload = random_case(i)
            c = engine.Case.model_validate(payload)
            msgs, changes = map(engine.dedup, [c.messages, c.changes])
            versions = engine.intervals(changes, c)
            spans = sorted(c.trace_coverage, key=lambda s: s.start)
            coverage = engine.merge_coverage(spans)
            with self.subTest(seed=i):
                for m, mask in zip(
                    msgs, engine.python_masks(msgs, versions), strict=True
                ):
                    self.assertEqual(
                        list(engine.indices(mask)),
                        [
                            j
                            for j, (a, b, _, _) in enumerate(versions)
                            if a <= m.time < b
                        ],
                    )
                    deadline = m.time + timedelta(minutes=c.delay_minutes)
                    # Independently check that every subinterval of the required period has some covering span.
                    points = sorted(
                        {m.time, deadline}
                        | {
                            p
                            for s in spans
                            for p in (s.start, s.end)
                            if m.time < p < deadline
                        }
                    )
                    direct = all(
                        any(s.start <= a and b <= s.end for s in spans)
                        for a, b in zip(points, points[1:])
                    )
                    self.assertEqual(
                        engine.covered_index(coverage, m.time, deadline), direct
                    )

    def test_high_bit_masks_and_nested_coverage(self):
        from types import SimpleNamespace

        t = START
        versions = [
            (t + timedelta(seconds=i % 4), t + timedelta(seconds=10 + i % 3), i, True)
            for i in range(160)
        ]
        versions.sort(key=lambda x: (x[0], x[2]))
        msgs = [SimpleNamespace(time=t + timedelta(seconds=i)) for i in range(-1, 14)]
        for m, mask in zip(msgs, engine.python_masks(msgs, versions), strict=True):
            self.assertEqual(
                list(engine.indices(mask)),
                [j for j, (a, b, _, _) in enumerate(versions) if a <= m.time < b],
            )
        spans = [
            SimpleNamespace(
                start=t + timedelta(seconds=a), end=t + timedelta(seconds=b)
            )
            for a, b in [(0, 10), (1, 2), (4, 8), (10, 12), (12.000001, 20)]
        ]
        indexed = engine.merge_coverage(spans)
        self.assertTrue(engine.covered_index(indexed, t, t + timedelta(seconds=12)))
        self.assertFalse(engine.covered_index(indexed, t, t + timedelta(seconds=20)))
        self.assertFalse(
            engine.covered_index(engine.merge_coverage([]), t, t + timedelta(seconds=1))
        )

    def test_list_caps_fail_closed(self):
        payload = workloads()["near-cap"]
        cases = [
            ("messages", 5000),
            ("changes", 160),
            ("traces", 20000),
            ("trace_coverage", 100),
        ]
        for key, limit in cases:
            with self.subTest(key=key):
                oversized = dict(payload)
                oversized[key] = [payload[key][0]] * (limit + 1)
                with self.assertRaises(ValueError) as caught:
                    engine.analyze(oversized)
                self.assertIn(key, str(caught.exception))
