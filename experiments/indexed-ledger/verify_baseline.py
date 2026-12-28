from pathlib import Path
import hashlib, json
root = Path(__file__).resolve().parents[2]
manifest = json.loads(Path(__file__).with_name("baseline-manifest.json").read_text(encoding="utf-8"))
for path, expected in manifest["git_blob_sha1"].items():
    data = (root / path).read_bytes()
    actual = hashlib.sha1(("blob %d" % len(data)).encode() + b"\0" + data).hexdigest()
    if actual != expected:
        raise SystemExit("Baseline mismatch: " + path)
print("Verified", len(manifest["git_blob_sha1"]), "pinned baseline blobs")
