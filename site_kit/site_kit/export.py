"""Aggregate-only export. Reads scores/counts; never reads IPs, ports or features. Small counts are suppressed."""
import json, time
import numpy as np

def _sup(n, min_count): return n if n >= min_count else f"<{min_count}"

def aggregate(store, registry, last_report=None, threshold=0.5, min_count=10):
    n, t0, t1 = store.counts()
    scores = np.array([r[0] for r in store.db.execute("SELECT score FROM flows")]) if n else np.zeros(0)
    hist, _ = np.histogram(scores, bins=10, range=(0, 1))
    wins = store.windows()
    out = {"kit": "site_kit 0.4.0", "generated": time.strftime("%Y-%m-%d %H:%M:%S"), "active_model": registry.index["active"],
           "flows_total": int(n or 0), "period_minutes": round(((t1 or 0) - (t0 or 0)) / 60000, 1),
           "alert_threshold": threshold, "alerts": _sup(int((scores >= threshold).sum()), min_count),
           "alert_rate": round(float((scores >= threshold).mean()), 4) if n else None,
           "score_histogram_10bins": [_sup(int(c), min_count) for c in hist],
           "windows": {"baseline": sum(w["kind"] == "baseline" for w in wins), "pentest": sum(w["kind"] == "pentest" for w in wins)},
           "contains": "aggregate numbers only; no IPs, ports, payloads or per-flow features"}
    if last_report:
        out["last_adaptation"] = {k: last_report[k] for k in ("status", "family", "labelled_flows", "edit_flows", "holdout_flows", "selected", "activated") if k in last_report}
        out["last_adaptation"]["candidates"] = last_report.get("candidates", {})
    return out

def save(obj, path): open(path, "w").write(json.dumps(obj, indent=2, default=str))
