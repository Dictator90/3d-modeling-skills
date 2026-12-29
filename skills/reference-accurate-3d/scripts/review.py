"""Track per-stage evidence, tolerances and regressions. Python 3.10+ standard library."""
import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
import os
import runpy
registration = runpy.run_path(str(Path(__file__).with_name("registration.py")))["registration"]


def require(test, message):
    if not test:
        raise ValueError(message)


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), f"Duplicate key in {path}")
        return obj
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def freeze(paths, root):
    require(isinstance(paths, list) and paths, "Evidence files required")
    result = {}
    for name in paths:
        path = root / name
        require(path.is_file() and path.stat().st_size, f"Empty or missing file: {path}")
        result[name] = digest(path)
    return result


def load(plan):
    p = read(plan)
    stages = p["stages"]
    require(isinstance(stages, dict) and stages and p["asset"].strip(), "Empty review")
    for stage, rules in stages.items():
        require(stage.strip() and isinstance(rules, dict) and rules, "Empty stage")
        for key, rule in rules.items():
            require(key.strip() and isinstance(rule, dict) and
                    set(rule) <= {"min", "max", "drift", "critical"} and
                    ("max" in rule) != ("min" in rule), f"Bad criterion: {key}")
            limit = rule.get("max", rule.get("min"))
            drift = rule.get("drift", 0)
            require(number(limit) and number(drift) and drift >= 0 and
                    isinstance(rule.get("critical", True), bool), f"Bad limit: {key}")
    lock = {"plan": p, "order": list(stages), "fixed": freeze(p["fixed"], plan.parent)}
    for key in ("camera", "manifest"):
        if key in p:
            require(p[key] in lock["fixed"], f"Include {key} in fixed files")
    if "manifest" in p:
        manifest = plan.parent/p["manifest"]
        spec = read(manifest)
        if "silhouette" in spec:
            ref = manifest.parent/spec["silhouette"]["reference_mask"]
            require(any((plan.parent/n).resolve()==ref.resolve() for n in lock["fixed"]),
                    "Include the silhouette reference mask in fixed files")
    folder = plan.parent / (plan.stem + ".history")
    rows = []
    for path in sorted(folder.glob("*.json")):
        row = read(path)
        require(row["lock"] == lock, "Changed plan or registration. Re-baseline in a new series.")
        require(row["revision"] == len(rows) + 1 and
                row["previous"] == (rows[-1]["hash"] if rows else None), "Broken history")
        row["hash"] = digest(path)
        rows.append(row)
    return lock, folder, rows


def contours(metrics):
    result = {}
    for name, pair in metrics["features"].items():
        directions = [pair[d] for d in ("reference_to_model", "model_to_reference")]
        values = [d.get("rmse_px") for d in directions]
        require(all(v is None or (number(v) and v >= 0) for v in values), "Invalid RMSE")
        result[name] = max(values) if all(d.get("status") == "measured" for d in directions) and None not in values else None
    return result


def assess(rules, values, previous, accepted):
    require(not set(values).difference(rules), "Unknown measurement (check names)")
    issues, details, warnings = [], {}, []
    for name, rule in rules.items():
        val = values.get(name)
        prior = previous.get(name)
        ref = accepted.get(name)
        require(val is None or number(val), f"Bad measurement: {name}")
        sign = 1 if "max" in rule else -1
        limit = rule.get("max", rule.get("min"))
        flags = []
        if val is None:
            flags.append("missing")
        else:
            if sign * (val - limit) > 0:
                flags.append("outside_limit")
            for label, base in (("previous", prior), ("accepted", ref)):
                if base is not None and sign * (val - base) > rule.get("drift", 0) + 1e-12:
                    flags.append("worse_than_" + label)
        details[name] = dict(value=val, previous=prior, accepted=ref, flags=flags)
        if flags:
            (issues if rule.get("critical", True) else warnings).append(name)
    return details, issues, warnings


def evidence_status(plan, history):
    problems = []
    for row in history:
        if "evidence_root" not in row:
            problems.append(dict(revision=row["revision"], issue="legacy_root_unknown"))
            continue
        base = plan.parent / row["evidence_root"]
        for name,expected in row["evidence"].items():
            file = base / name
            try:
                issue = None if digest(file)==expected else "changed"
            except OSError:
                issue = "unavailable"
            if issue:
                problems.append(dict(revision=row["revision"],file=name,issue=issue))
    return problems


def review(plan, candidate=None):
    lock, folder, history = load(plan)
    stages = lock["order"]
    done = history[-1]["completed"] if history else []
    problems=evidence_status(plan, history)
    if candidate is None:
        return dict(evidence_issues=problems, evidence_intact=not problems,
                    ready=len(done)==len(stages) and not problems, asset=lock["plan"]["asset"], revisions=len(history), completed=done,
                    next=stages[len(done)] if len(done) < len(stages) else None,
                    last_issues=history[-1]["issues"] if history else [])
    if problems:
        raise ValueError(f"Archived evidence needs restoration or a new review series: {problems[0]}")
    c = read(candidate)
    stage = c["stage"]
    index = stages.index(stage)
    require(index <= len(done), f"Review {stages[len(done)] if len(done)<len(stages) else stage} first")
    require(c["note"].strip() and c["visual"] in ("pass", "fail", "pending"), "Record visual review and note")
    evidence = freeze(c["evidence"], candidate.parent)
    submitted = set(evidence.values())
    p = lock["plan"]
    if "camera" in p:
        expected = read(plan.parent / p["camera"])
        actual = read(candidate.parent / c["camera"])
        require(expected and all(actual[k] == v for k, v in expected.items()),
                "Camera or framing changed. Re-render at the frozen view.")
        evidence[c["camera"]] = digest(candidate.parent / c["camera"])
    require("values" in c or "contours" in c, "Provide measurements")
    values = dict(c.get("values", {}))
    if "manifest" in p:
        registered = read(plan.parent / p["manifest"])
        names = {f["name"] for f in registered.get("features",[])}
        if names.intersection(p["stages"][stage]):
            require("contours" in c and not names.intersection(values),
                    "Use measured contours for registered features")
    if "contours" in c:
        path = candidate.parent / c["contours"]
        metrics = read(path)
        if "manifest" in p:
            require(all(metrics[k] == registered[k] for k in ("image_size", "visible_width_px")),
                    "Image scale changed")
            expected = registration(registered, (plan.parent / p["manifest"]).parent)
            require(metrics.get("registration_sha256")==expected,
                    "Reference registration differs or is missing. Re-run compare.")
            require(set(metrics.get("features",{}))==names, "Feature set changed")
            masks = metrics.get("candidate_masks_sha256")
            require(isinstance(masks, dict) and set(masks) == names and
                    all(isinstance(v, str) and v in submitted for v in masks.values()),
                    "Include each measured candidate mask in evidence and re-run compare.")
            if "silhouette" in registered:
                require(metrics.get("candidate_silhouette_sha256") in submitted,
                        "Include the measured candidate silhouette in evidence.")
            for f in registered.get("features",[]):
                roi = f.get("roi", [0, 0, *registered["image_size"]])
                item = metrics["features"].get(f["name"])
                require(item is None or item["roi"] == roi, "Feature region changed")
        measured = contours(metrics)
        require(not set(values).intersection(measured), "Duplicate metrics")
        values.update(measured)
        evidence[c["contours"]] = digest(path)
    earlier = [r for r in history if r["stage"] == stage]
    previous = earlier[-1]["values"] if earlier else {}
    accepted = next((r["values"] for r in reversed(earlier) if r["passed"]), {})
    details, issues, warnings = assess(lock["plan"]["stages"][stage], values, previous, accepted)
    if c["visual"] != "pass":
        issues.append("visual_" + c["visual"])
    passed = not issues
    done = stages[:index + int(passed)]
    try:
        base=os.path.relpath(candidate.parent.resolve(), plan.parent.resolve())
    except ValueError:  # different Windows drives
        base=str(candidate.parent.resolve())
    record = dict(evidence_root=base, revision=len(history)+1, utc=datetime.now(timezone.utc).isoformat(),
                  previous=history[-1]["hash"] if history else None, lock=lock, stage=stage,
                  values=values, details=details, visual=c["visual"], note=c["note"],
                  evidence=evidence, warnings=warnings, issues=issues, passed=passed, completed=done,
                  next=stages[len(done)] if len(done)<len(stages) else None)
    folder.mkdir(exist_ok=True)
    data = json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False)
    with (folder / f"{record['revision']:06d}.json").open("x", encoding="utf-8") as file:
        file.write(data + "\n")
    return {k: record[k] for k in ("revision","stage","passed","issues","warnings","next","details")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("candidate", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        result = review(args.plan, args.candidate)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result.get("passed", result.get("evidence_intact", True)) else 2)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        sys.exit(f"Review input error: {error}")
