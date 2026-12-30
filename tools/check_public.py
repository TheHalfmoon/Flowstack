"""Require complete public inventories and preserve the pinned donor."""
from pathlib import Path
import hashlib, csv, re, json
from collections import Counter

def rows(path):
    with open(path, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))
root=Path("docs/flowstack/deep-rea")
assert sorted(p.name[4:6] for p in root.glob("REA-*.md")) == [f"{i:02}" for i in range(43)]
for f in [root/"product-components.csv",Path("docs/flowstack/v2/coverage.csv"),Path("docs/evidence/matrix/qualification.csv")]:
    assert [r["id"] for r in rows(f)]==[f"P{i:03}" for i in range(1,84)],f
for r in rows(root/"opencreative-files.csv"):
    src=Path("third_party/opencreative")/r["path"]
    assert hashlib.sha256(src.read_bytes()).hexdigest()==r["sha256"],src
assert len(rows(root/"opencreative-files.csv"))==15
for p in Path(".").rglob("*"):
    if ".git" in p.parts or not p.is_file():continue
    assert p.suffix.lower() not in {".sqlite",".sqlite3",".db",".zip",".exe",".dylib",".dll",".so",".safetensors",".onnx",".mp4",".wav"},p
    if p.suffix in {".json",".jsonl"}:json.loads(p.read_text("utf8"))
print("43 chapters, 83 unique IDs across all matrices and 15 licensed upstream files checked")
