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
baseline=rows("docs/evidence/matrix/qualification.csv")
current=rows("docs/evidence/matrix/current.csv")
assert len(current)==83
assert Counter(r["v2_result"] for r in baseline)=={"Local check met":15,"Partial":43,"Absent":25}
assert len({r["source_revision"] for r in current})==1
for old,new in zip(baseline,current):
    assert (old["id"],old["component"],old["v2_result"],old["acceptance_criterion"])==(
            new["id"],new["component"],new["baseline"],new["criterion"]),old["id"]
    for field in ("authorized_reuse","acceptance_source"):
        file=Path(new[field])
        assert ".." not in file.parts and not file.is_absolute() and file.is_file(),(file,new["id"])
    assert re.fullmatch(r"[a-f0-9]{40}",new["source_revision"])
    assert new["observation"] and new["remaining_behavior"] and new["dependency"]
    assert new["current"] in ("Historical only","Local check met","Absent","Partial")
    if new["evidence_type"]=="Simulation only":assert new["current"]==new["baseline"]
    if new["current"]=="Local check met":assert new["evidence_type"]=="Local criterion met"
    if new["current"]=="Historical only":assert old["v2_result"]=="Local check met"
print("Current findings",Counter(r["current"] for r in current))
print("43 chapters, 83 unique IDs across all matrices and 15 licensed upstream files checked")
