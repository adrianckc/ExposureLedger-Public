"""Isolated experiment: version selection only. All evidence classification stays in Python."""
from bisect import bisect_right
from ctypes import CDLL, POINTER, c_int, c_int64, c_size_t, c_uint64
from datetime import datetime, timezone
from pathlib import Path

def indices(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit

def python_masks(msgs, versions):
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
    starts, ends = [], []
    for span in spans:
        if ends and span.start <= ends[-1]:
            ends[-1] = max(ends[-1], span.end)
        else:
            starts.append(span.start)
            ends.append(span.end)
    return starts, ends

def covered_index(coverage, at, end):
    starts, ends = coverage
    i = bisect_right(starts, at) - 1
    return i >= 0 and ends[i] >= end

def micros(dt):
    d = dt - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (d.days * 86400 + d.seconds) * 1000000 + d.microseconds

def native_masks(msgs, versions):
    # Explicit opt-in experimental library; no search of PATH or untrusted directories.
    import sys
    name = "exposure_selector.dll" if sys.platform == "win32" else "libexposure_selector.so"
    lib = CDLL(str(Path(__file__).resolve().parent / "native" / "target" / "release" / name))
    f = lib.exposure_masks
    f.argtypes = (POINTER(c_int64), c_size_t, POINTER(c_int64), POINTER(c_int64),
                  c_size_t, POINTER(c_uint64), c_size_t)
    f.restype = c_int
    n, k = len(msgs), len(versions)
    if n > 5000 or k > 160:
        raise ValueError("Selector inputs exceed upstream bounds")
    times = (c_int64 * n)(*(micros(m.time) for m in msgs))
    starts = (c_int64 * k)(*(micros(v[0]) for v in versions))
    ends = (c_int64 * k)(*(micros(v[1]) for v in versions))
    out = (c_uint64 * (n * 3))()
    if f(times, n, starts, ends, k, out, len(out)) != 0:
        raise RuntimeError("Native selector rejected inputs")
    for i in range(n):
        j = i * 3
        yield int(out[j]) | (int(out[j+1]) << 64) | (int(out[j+2]) << 128)

