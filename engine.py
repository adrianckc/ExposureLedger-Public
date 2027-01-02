"""Correlate explicit, scoped message traces against versioned mailbox rules."""

from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import timedelta
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt, StringConstraints, model_validator
from formats import Strict, replace_rows
from scope import Key, Scope, Time, distinct

NAME, PORT, RELEASE = "ExposureLedger", 8768, "1.0.2"
IMPORTS = {
    "messages": {
        "fields": {
            "id": "str",
            "time": "clock",
            "mailbox": "str",
            "sender": "str",
            "subject": "str",
            "recipient": "str",
        },
        "optional": ["subject", "recipient", "sender"],
        "limit": 5000,
    },
    "changes": {
        "fields": {
            "id": "str",
            "rule": "str",
            "time": "clock",
            "op": "str",
            "action": "str",
            "destination": "str",
            "sender_domain": "str",
            "subject_terms": "list",
            "recipient": "str",
        },
        "optional": ["action", "destination", "sender_domain", "subject_terms", "recipient"],
        "limit": 160,
    },
    "traces": {
        "fields": {
            "id": "str",
            "time": "clock",
            "message": "str",
            "rule": "str",
            "revision": "str",
            "action": "str",
            "destination": "str",
            "result": "str",
        },
        "limit": 20000,
    },
}
DOMAIN = (
    r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+"
)
Domain = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=253, pattern="^" + DOMAIN + "$")
]
Address = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s<>]+@" + DOMAIN + "$"
    ),
]
OUTCOMES = ("confirmed", "potential", "blocked", "unknown", "local", "outside")


class Message(Strict):
    id: Key
    time: Time
    mailbox: Address
    sender: Address | None = None
    subject: str | None = Field(default=None, max_length=500)
    recipient: Address | None = None


class Change(Strict):
    id: Key
    rule: Key
    time: Time
    op: Literal["enable", "modify", "disable"]
    action: Literal["forward", "redirect", "delete", "move"] | None = None
    destination: Address | None = None
    sender_domain: Domain | None = None
    subject_terms: list[Key] = Field(default=[], max_length=12)
    recipient: Address | None = None

    @model_validator(mode="after")
    def valid_revision(self):
        if self.op == "disable":
            if any((self.action, self.destination, self.sender_domain, self.subject_terms, self.recipient)):
                raise ValueError(
                    "A disable record ends the prior revision and carries no actions or conditions"
                )
        elif not self.action or (self.action in ("forward", "redirect")) != (self.destination is not None):
            raise ValueError(
                "Each active revision needs an action. Only forward and redirect take a destination."
            )
        distinct(v.casefold() for v in self.subject_terms)
        return self


class Trace(Strict):
    id: Key
    time: Time
    message: Key
    rule: Key
    revision: Key
    action: Literal["forward", "redirect"]
    destination: Address
    result: Literal["delivered", "blocked", "deferred"]


class Span(Strict):
    start: Time
    end: Time


class Case(Scope):
    mailbox: Address
    internal_domains: list[Domain] = Field(min_length=1, max_length=100)
    start: Time
    end: Time
    as_of: Time
    history_complete: StrictBool
    delay_minutes: StrictInt = Field(default=60, ge=1, le=2880)
    trace_coverage: list[Span] = Field(max_length=100)
    changes: list[Change] = Field(max_length=160)
    messages: list[Message] = Field(max_length=5000)
    traces: list[Trace] = Field(max_length=20000)

    @model_validator(mode="after")
    def valid_scope(self):
        distinct(self.internal_domains)
        if (
            self.mailbox.split("@")[1] not in self.internal_domains
            or self.start >= self.end
            or self.end > self.as_of
        ):
            raise ValueError("Check internal domain and observation period")
        if any(m.mailbox != self.mailbox for m in self.messages):
            raise ValueError("Use one mailbox per review")
        if any(w.start >= w.end or w.end > self.as_of for w in self.trace_coverage):
            raise ValueError("Coverage must end by the assessment time")
        if any(ch.time > self.as_of for ch in self.changes):
            raise ValueError("Do not include future rule changes")
        return self


def apply_import(case, upload):
    return replace_rows(case, upload, IMPORTS)


def dedup(rows):
    seen = {}
    for row in rows:
        if row.id in seen and seen[row.id] != row:
            raise ValueError("Conflicting copies of the same record ID")
        seen[row.id] = row
    return sorted(seen.values(), key=lambda x: (x.time, x.id))


def intervals(changes, c):
    result = []
    active = {}
    distinct(((x.rule, x.time) for x in changes), "time for one rule")

    def record(x, end):
        a, b = max(x.time, c.start), min(end, c.end)
        if a < b:
            external = bool(x.destination and x.destination.split("@")[1] not in c.internal_domains)
            result.append((a, b, x, external))

    for x in changes:
        if x.op == "enable":
            if x.rule in active:
                raise ValueError("Use modify on an active rule")
        else:
            if x.rule not in active:
                raise ValueError("Supply the initial enabled state for this rule")
            record(active.pop(x.rule), x.time)
        if x.op != "disable":
            active[x.rule] = x
    for x in active.values():
        record(x, c.end)
    return sorted(result, key=lambda t: (t[0], t[2].id))


def matches(x, m):
    """False defeats an unknown operand in an AND expression."""
    checks = []
    if x.sender_domain:
        checks.append(m.sender.split("@")[1] == x.sender_domain if m.sender else None)
    if x.recipient:
        checks.append(x.recipient == m.recipient if m.recipient else None)
    if x.subject_terms:
        checks.append(
            any(k.casefold() in m.subject.casefold() for k in x.subject_terms)
            if m.subject is not None
            else None
        )
    return False if False in checks else None if None in checks else True


def covered(spans, at, end):
    for s in spans:
        if s.start > at:
            break
        at = max(at, s.end)
        if at >= end:
            return True
    return False


def indices(mask):
    """Yield active version indices in original report order."""
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def python_masks(msgs, versions):
    """Sweep sorted messages and clipped version starts/ends; intervals are half-open."""
    ends = sorted((b, i) for i, (_, b, _, _) in enumerate(versions))
    start, end, mask = 0, 0, 0
    for m in msgs:
        while start < len(versions) and versions[start][0] <= m.time:
            mask |= 1 << start
            start += 1
        while end < len(ends) and ends[end][0] <= m.time:
            mask &= ~(1 << ends[end][1])
            end += 1
        yield mask


def merge_coverage(spans):
    """Coalesce overlaps and adjacent spans without filling gaps."""
    starts, ends = [], []
    for span in spans:
        if ends and span.start <= ends[-1]:
            ends[-1] = max(ends[-1], span.end)
        else:
            starts.append(span.start)
            ends.append(span.end)
    return starts, ends


def covered_index(coverage, at, end):
    """A single merged span must contain the whole positive-duration interval."""
    starts, ends = coverage
    i = bisect_right(starts, at) - 1
    return i >= 0 and ends[i] >= end


def classify(match, external, records, complete):
    if match is None:
        return "unknown", "condition_missing"
    if not external:
        return "local", "mailbox_action"
    events = {t.result for t in records}
    if {"delivered", "blocked"} <= events:
        return "unknown", "conflicting_trace"
    if "delivered" in events:
        return "confirmed", "delivery_trace"
    if "blocked" in events:
        return "blocked", "block_trace"
    if not complete:
        return "unknown", "trace_gap"
    return "potential", "deferred" if events else "rule_only"


def combine(routes, unmatched, history):
    flags = {x["outcome"] for x in routes if x["external"]}
    if "confirmed" in flags:
        return "confirmed"
    if "unknown" in flags or unmatched or not history:
        return "unknown"
    for code in ("potential", "blocked"):
        if code in flags:
            return code
    if any(x["outcome"] == "local" for x in routes):
        return "local"
    if routes:
        return "unknown"
    return "outside"


def analyze(payload):
    c = Case.model_validate(payload)
    msgs, changes, traces = map(dedup, [c.messages, c.changes, c.traces])
    versions = intervals(changes, c)
    coverage = merge_coverage(sorted(c.trace_coverage, key=lambda x: x.start))
    mapping = defaultdict(list)
    by_message = defaultdict(set)
    for t in traces:
        mapping[t.message, t.rule, t.revision, t.action, t.destination].append(t)
        by_message[t.message].add(t.id)
    used = set()
    ledger = []
    counts = Counter()
    totals = Counter()
    in_window = active = route_count = external_matches = 0
    active_indices = {}
    for m, mask in zip(msgs, python_masks(msgs, versions), strict=True):
        results = []
        inside = c.start <= m.time < c.end
        in_window += int(inside)
        any_active = False
        found = set()
        if inside:
            deadline = m.time + timedelta(minutes=c.delay_minutes)
            complete = covered_index(coverage, m.time, deadline)
            if mask not in active_indices:
                active_indices[mask] = tuple(indices(mask))
            for i in active_indices[mask]:
                _, _, x, ext = versions[i]
                any_active = True
                match = matches(x, m)
                if match is False:
                    continue
                route_count += 1
                if route_count > 30000:
                    raise ValueError("Narrow the ledger to at most 30,000 candidate routes")
                linked = [
                    t
                    for t in mapping.get((m.id, x.rule, x.id, x.action, x.destination), [])
                    if m.time <= t.time < deadline and t.time <= c.as_of
                ]
                code, reason = classify(match, ext, linked, complete)
                found.update(t.id for t in linked)
                results.append(
                    dict(
                        rule=x.rule,
                        revision=x.id,
                        action=x.action,
                        external=ext,
                        matched=match,
                        outcome=code,
                        reason=reason,
                        traces=[t.id for t in linked],
                    )
                )
                totals[x.id] += 1
        active += int(any_active)
        external_matches += int(any(o["external"] and o["matched"] is True for o in results))
        unused = sorted(by_message[m.id] - found)
        used.update(found)
        code = combine(results, unused, c.history_complete) if inside else "outside"
        counts[code] += 1
        ledger.append(
            dict(
                id=m.id,
                time=m.time.isoformat(),
                outcome=code,
                routes=results,
                unmatched=unused,
                in_window=inside,
                active=any_active,
                history_complete=c.history_complete,
            )
        )
    windows = [
        dict(
            rule=x.rule,
            revision=x.id,
            start=a.isoformat(),
            end=b.isoformat(),
            action=x.action,
            external=ext,
            candidates=totals[x.id],
        )
        for a, b, x, ext in versions
    ]
    return dict(
        tool=NAME,
        release=RELEASE,
        version=1,
        case_id=c.case_id,
        metrics={
            "Confirmed": counts["confirmed"],
            "Potential": counts["potential"],
            "Blocked": counts["blocked"],
            "Unknown": counts["unknown"],
        },
        counts={k: counts[k] for k in OUTCOMES},
        windows=windows,
        ledger=ledger,
        received=in_window,
        active=active,
        matched=external_matches,
        unmatched=sorted(t.id for t in traces if t.id not in used),
        duplicates=sum(len(x) for x in (c.messages, c.changes, c.traces))
        - len(msgs)
        - len(changes)
        - len(traces),
        history_complete=c.history_complete,
    )
