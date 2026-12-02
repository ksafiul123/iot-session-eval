"""End-to-end test on synthetic data: init -> replay -> windows -> adapt -> export. No network, no NFStream."""
import json, sys, tempfile, shutil
from pathlib import Path
import numpy as np, pandas as pd, joblib
from sklearn.ensemble import RandomForestClassifier
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from site_kit.features import TIER1
import kit_cli

def make_world(tmp):
    rng = np.random.default_rng(0)
    # "original site": attack if feature 0 is high
    Xs = rng.lognormal(3, 1, (6000, 57)).astype(np.float32); ys = (Xs[:, 0] > np.quantile(Xs[:, 0], .8)).astype(int)
    feats = TIER1[:50]                                   # model trained on a subset, like the real keep-mask
    rf = RandomForestClassifier(30, max_depth=10, class_weight="balanced_subsample", random_state=0).fit(Xs[:4000][:, :50], ys[:4000])
    joblib.dump(rf, tmp / "forest.joblib"); json.dump({"features": feats, "sklearn": "test"}, open(tmp / "forest.json", "w"))
    np.savez(tmp / "ref.npz", X=Xs[4000:], y=ys[4000:])
    # "new site": a chatty benign device (e.g. camera) with very high feature 0 -> the base model raises FALSE ALARMS on it;
    # attacks look like the original site's attacks (high feature 0) but come from the attacker IP.
    # IoT traffic is highly repetitive (92% exact twins in GICAP), so flows are drawn from a few templates + tiny jitter.
    n = 3000; T = rng.lognormal(3.3, 1, (12, 57)).astype(np.float32)
    kind = rng.choice(12, n); Xn = T[kind] * rng.normal(1, 0.01, (n, 57)).astype(np.float32); yn = np.zeros(n, int)
    cam = kind < 4; Xn[cam, 0] *= 8                       # 4 templates of a benign camera: high feature 0 -> base model false alarms
    atk = (kind >= 4) & (kind < 6); Xn[atk, 0] *= 8; yn[atk] = 1      # 2 attack templates from the attacker IP
    df = pd.DataFrame(Xn, columns=TIER1); df["y"] = yn
    df["bidirectional_first_seen_ms"] = 1_000_000 + np.arange(n) * 100; df["bidirectional_last_seen_ms"] = df["bidirectional_first_seen_ms"] + 50
    df["src_ip"] = np.where(atk, "10.0.0.66", "10.0.0.5"); df["dst_ip"] = "10.0.0.1"; df["src_port"] = 40000; df["dst_port"] = 80; df["protocol"] = 6
    df.to_pickle(tmp / "flows.pkl"); return df

def test_end_to_end():
    tmp = Path(tempfile.mkdtemp()); df = make_world(tmp); D = str(tmp / "data")
    kit_cli.main(["--data", D, "init", "--forest", str(tmp / "forest.joblib"), "--forest-json", str(tmp / "forest.json"), "--reference", str(tmp / "ref.npz")])
    t = df["bidirectional_first_seen_ms"]
    # first half of the day = the capture used for adaptation: baseline window + pentest window
    kit_cli.main(["--data", D, "window", "start", "baseline", "--start-ms", str(t[0])]); kit_cli.main(["--data", D, "window", "stop", "--end-ms", str(t[700])])
    kit_cli.main(["--data", D, "window", "start", "pentest", "--attacker-ip", "10.0.0.66", "--start-ms", str(t[700])]); kit_cli.main(["--data", D, "window", "stop", "--end-ms", str(t[1500])])
    kit_cli.main(["--data", D, "run", "--replay", str(tmp / "flows.pkl"), "--max-flows", "1500"])
    kit_cli.main(["--data", D, "adapt", "--activate"])
    rep = json.load(open(Path(D) / "last_adaptation.json"))
    print(json.dumps({k: rep[k] for k in ("selected", "labelled_flows", "attack_flows")}, indent=1))
    print({n: (c["holdout"].get("balanced_acc"), c["reference"].get("balanced_acc")) for n, c in rep["candidates"].items()})
    assert rep["selected"] is not None, "expected an accepted edit"
    # second half = unseen traffic, scored live by the newly activated model
    from site_kit.store import Store
    from site_kit.models import Registry
    from site_kit.sources import ReplaySource
    reg = Registry(Path(D) / "models"); _, base = reg.load(reg.index["history"][0]); _, new = reg.load()
    rest = df.iloc[1500:]; X = rest[TIER1].to_numpy(np.float32); y = rest["y"].to_numpy()
    for name, m in [("base", base), ("edited", new)]:
        p = m.score(X) >= .5; print(name, "unseen recall", round(p[y == 1].mean(), 3), "fpr", round(p[y == 0].mean(), 3))
        if name == "base": fpr_base = p[y == 0].mean()
    assert p[y == 0].mean() < fpr_base, "edit should reduce false alarms on unseen new-site traffic"
    kit_cli.main(["--data", D, "export", "--out", str(tmp / "agg.json")])
    agg = json.load(open(tmp / "agg.json")); s = json.dumps(agg)
    assert "10.0.0." not in s and "src_ip" not in s, "export leaked an IP"
    kit_cli.main(["--data", D, "rollback"]); print("OK", tmp)

if __name__ == "__main__": test_end_to_end()
