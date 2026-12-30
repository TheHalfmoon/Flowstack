"""python evaluate.py labels.csv predictions.csv
Each CSV needs a unique case_id and a binary label or prediction respectively.
Use one preselected cohort and time horizon per pair. Missing IDs fail closed.
"""
import argparse, csv, json

def read(path, column):
    rows = {}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        table = csv.DictReader(stream, strict=True)
        fields = table.fieldnames or []
        if len(set(fields)) != len(fields) or not {"case_id", column} <= set(fields):
            raise ValueError(f"{path}: invalid columns")
        for row in table:
            key = (row["case_id"] or "").strip()
            if None in row or not key or key in rows or row[column] not in ("0", "1"):
                raise ValueError(f"{path} line {table.line_num}: invalid or duplicate case")
            rows[key] = int(row[column])
    if not rows:
        raise ValueError("Empty cohort")
    return rows

def evaluate(labels, predictions):
    truth, guess = read(labels, "label"), read(predictions, "prediction")
    if truth.keys() != guess.keys():
        raise ValueError("Different case sets. Check missing or extra predictions.")
    bins = {k: [] for k in ("tp","tn","fp","fn")}
    for key, actual in truth.items():
        predicted = guess[key]
        bins[("t" if actual == predicted else "f") + ("p" if predicted else "n")].append(key)
    tp, tn, fp, fn = map(len, bins.values())
    def ratio(a,b):
        return a / b if b else None
    return dict(n=len(truth), tp=tp, tn=tn, fp=fp, fn=fn,
                precision=ratio(tp,tp+fp), recall=ratio(tp,tp+fn),
                false_positive_rate=ratio(fp,tn+fp), f1=ratio(2*tp,2*tp+fp+fn),
                missed_ids=bins["fn"], false_alarm_ids=bins["fp"])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels")
    parser.add_argument("predictions")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.labels,args.predictions), ensure_ascii=False,indent=2))
