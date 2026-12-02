"""Data/logic for the dashboard (kept separate from the Streamlit UI so it can be tested without Streamlit)."""
import json, re, os, time
from datetime import datetime
LOCAL_TZ = datetime.now().astimezone().tzinfo
import numpy as np, pandas as pd
from .store import now_ms

def live_stats(store, thr=0.5, window_s=60):
    t = now_ms(); n, _, _ = store.counts()
    r = store.db.execute("SELECT COUNT(*), SUM(score>=?) FROM flows WHERE ts_ms>=?", (thr, t - window_s * 1000)).fetchone()
    return {"flows_total": int(n or 0), f"flows_last_{window_s}s": int(r[0] or 0), f"alerts_last_{window_s}s": int(r[1] or 0)}

def alert_timeseries(store, thr=0.5, minutes=10, bin_s=10):
    t = now_ms(); rows = store.db.execute("SELECT ts_ms, score FROM flows WHERE ts_ms>=?", (t - minutes * 60000,)).fetchall()
    if not rows: return pd.DataFrame(columns=["flows", "alerts"])
    d = pd.DataFrame(rows, columns=["ts", "score"]); d["bin"] = pd.to_datetime((d.ts // (bin_s * 1000)) * bin_s * 1000, unit="ms", utc=True).dt.tz_convert(LOCAL_TZ).dt.tz_localize(None)
    return d.groupby("bin").agg(flows=("score", "size"), alerts=("score", lambda s: int((s >= thr).sum())))

def latest_alerts(store, thr=0.5, n=50):
    rows = store.db.execute("SELECT ts_ms, src_ip, dst_ip, dst_port, proto, score, model_version FROM flows WHERE score>=? ORDER BY id DESC LIMIT ?", (thr, n)).fetchall()
    d = pd.DataFrame(rows, columns=["time", "src_ip", "dst_ip", "dst_port", "proto", "score", "model"])
    if len(d): d["time"] = pd.to_datetime(d["time"], unit="ms", utc=True).dt.tz_convert(LOCAL_TZ).dt.strftime("%H:%M:%S"); d["score"] = d["score"].round(3)
    return d

def demo_truth(store, thr=0.5, minutes=10):
    """Only for REPLAY demos where ground truth exists (gt column). Live traffic has no ground truth."""
    rows = store.db.execute("SELECT gt, score FROM flows WHERE gt IS NOT NULL AND ts_ms>=?", (now_ms() - minutes * 60000,)).fetchall()
    if not rows: return None
    g = np.array([r[0] for r in rows]); p = np.array([r[1] for r in rows]) >= thr
    out = {"flows": len(g)}
    if (g == 1).any(): out["recall"] = round(float(p[g == 1].mean()), 3)
    if (g == 0).any(): out["fpr"] = round(float(p[g == 0].mean()), 3)
    return out

def window_table(store):
    rows = []
    for w in store.windows():
        q = "SELECT COUNT(*) FROM flows WHERE ts_ms>=? AND ts_ms<?"; end = w["end_ms"] or now_ms()
        n = store.db.execute(q, (w["start_ms"], end)).fetchone()[0]
        n_atk = store.db.execute(q + " AND (src_ip=? OR dst_ip=?)", (w["start_ms"], end, w["attacker_ip"], w["attacker_ip"])).fetchone()[0] if w["kind"] == "pentest" else 0
        rows.append({"id": w["id"], "kind": w["kind"], "start": time.strftime("%H:%M:%S", time.localtime(w["start_ms"] / 1000)),
                     "end": time.strftime("%H:%M:%S", time.localtime(w["end_ms"] / 1000)) if w["end_ms"] else "OPEN",
                     "attacker_ip": w["attacker_ip"] or "", "flows": n, "labelled_attack": n_atk})
    return pd.DataFrame(rows)

def report_table(rep):
    rows = []
    for name, c in rep.get("candidates", {}).items():
        rows.append({"candidate": name, "holdout_bal_acc": c["holdout"].get("balanced_acc"), "holdout_recall": c["holdout"].get("recall"),
                     "holdout_fpr": c["holdout"].get("fpr"), "reference_bal_acc": c["reference"].get("balanced_acc"),
                     "passes_guard": c.get("passes_guard", "base")})
    return pd.DataFrame(rows).round(4)

ADVISOR_INSTRUCTIONS = """You are advising an on-prem IoT intrusion-detection kit. The kit adapted its model locally using a short labelled
capture (baseline = normal traffic, pentest = flows from the authorised attacker IP). Below are AGGREGATE metrics only.
'holdout' = last 30% of the capture (not used for editing). 'reference' = held-out sample of the original training data
(forgetting check). A candidate passes the guard only if holdout does not get worse and reference balanced accuracy drops <= 0.01.
Reply with ONLY a JSON object:
{"decision": "activate" | "collect_more" | "no_change" | "rollback",
 "candidate": "<candidate name or null>", "suggested_k": <number 2-20 or null>,
 "capture_advice": "<one sentence>", "reason": "<two sentences max>"}"""

def advisor_prompt(aggregate_json):
    return ADVISOR_INSTRUCTIONS + "\n\nAGGREGATE METRICS:\n" + json.dumps(aggregate_json, indent=2, default=str)

def parse_advice(text):
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m: raise ValueError("no JSON object found in the reply")
    adv = json.loads(m.group(0))
    if adv.get("decision") not in ("activate", "collect_more", "no_change", "rollback"): raise ValueError("unknown decision")
    return adv

def call_claude_api(prompt, model="claude-sonnet-5-5", max_tokens=400):
    """Optional API mode (needs ANTHROPIC_API_KEY and `pip install anthropic`). Sends ONLY the prompt shown in the UI."""
    import anthropic
    msg = anthropic.Anthropic().messages.create(model=model, max_tokens=max_tokens, messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def scoreboard(store, registry):
    """Re-score every labelled flow with EVERY model version (from stored features), so before/after is on identical data.
    Returns a DataFrame: one row per model, benign-correct / attack-caught / overall / balanced accuracy."""
    from .compat import install_main_shims
    install_main_shims()
    X, y, ts, _ = store.labelled_set(include_open=True)
    if len(y) == 0: return None, 0, 0
    yb, ya = y == 0, y == 1
    rows = []
    for ver in registry.index["versions"]:
        try: _, m = registry.load(ver)
        except Exception: continue
        pred = m.score(X) >= 0.5                       # True = predicted attack
        rows.append({"model": ver, "active": ver == registry.index["active"],
                     "benign_correct": float((~pred[yb]).mean()) if yb.any() else float("nan"),
                     "attack_caught": float(pred[ya].mean()) if ya.any() else float("nan"),
                     "overall_acc": float((pred.astype(int) == y).mean()),
                     "balanced_acc": float(np.nanmean([(~pred[yb]).mean() if yb.any() else np.nan,
                                                        pred[ya].mean() if ya.any() else np.nan]))})
    return pd.DataFrame(rows), int(yb.sum()), int(ya.sum())
