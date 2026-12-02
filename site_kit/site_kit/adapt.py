"""Run the editors on the labelled capture, check them, keep only safe improvements. Returns AGGREGATE numbers only."""
import numpy as np
from .editors import leaf_edit, patch_split, mlp_output_edit

def metrics(p, y, thr=0.5):
    y = np.asarray(y); pred = p >= thr; out = {"n": int(len(y))}
    if (y == 1).any(): out["recall"] = float(pred[y == 1].mean())
    if (y == 0).any(): out["fpr"] = float(pred[y == 0].mean())
    if "recall" in out and "fpr" in out: out["balanced_acc"] = (out["recall"] + 1 - out["fpr"]) / 2
    out["score"] = out.get("balanced_acc", out.get("recall", 1 - out.get("fpr", 0)))   # what the guard compares
    return out

def time_holdout(y, ts, frac=0.3):
    """Per class, the LAST `frac` of flows in time are held out (never used to build the edit)."""
    hold = np.zeros(len(y), bool)
    for c in (0, 1):
        ix = np.where(y == c)[0]
        if len(ix) >= 5: hold[ix[np.argsort(ts[ix])][int(len(ix) * (1 - frac)):]] = True
    return hold

def adapt(store, registry, reference, k=5.0, C=1.0, max_ref_drop=0.01, activate=False, min_flows=20, base_version=None):
    X, y, ts, _ = store.labelled_set()
    if len(y) < min_flows: return {"status": "not enough labelled flows", "labelled_flows": int(len(y))}
    Xr, yr = reference["X"].astype(np.float32), reference["y"].astype(int)
    rng = np.random.default_rng(0); perm = rng.permutation(len(yr)); half = len(yr) // 2
    rb, rg = perm[:half], perm[half:]                     # reference: one half builds edits, the other half guards
    hold = time_holdout(y, ts); Xe, ye, Xh, yh = X[~hold], y[~hold], X[hold], y[hold]
    ver, base = registry.load(base_version)
    rep = {"status": "ok", "base_version": ver, "family": base.family, "labelled_flows": int(len(y)),
           "attack_flows": int(y.sum()), "edit_flows": int(len(ye)), "holdout_flows": int(len(yh)), "candidates": {}}
    b_hold, b_ref = metrics(base.score(Xh), yh), metrics(base.score(Xr[rg]), yr[rg])
    rep["candidates"]["base"] = {"holdout": b_hold, "reference": b_ref}
    cands = {}
    if base.family == "forest":
        if (ye == 0).any(): cands["A2b_leaf_edit_benign_only"] = leaf_edit(base, Xe[ye == 0], ye[ye == 0], k=k, balanced=False)
        if (ye == 1).any() and (ye == 0).any(): cands["A3b_patch_split"] = patch_split(base, Xe, ye, Xr[rb], k=k)[0]
    elif base.family == "mlp":
        cands["M-A3_output_rehearsal"] = mlp_output_edit(base, Xe, ye, Xr[rb], yr[rb], C=C)
    best, best_score = None, b_hold["score"]
    for name, sc in cands.items():
        h, r = metrics(sc.score(Xh), yh), metrics(sc.score(Xr[rg]), yr[rg])
        ok = (b_ref["score"] - r["score"] <= max_ref_drop) and (h["score"] >= b_hold["score"])
        rep["candidates"][name] = {"holdout": h, "reference": r, "passes_guard": bool(ok)}
        if ok and h["score"] > best_score: best, best_score = name, h["score"]
    rep["selected"] = best
    if best:
        rep["new_version"] = registry.register(cands[best], parent=ver, meta={"editor": best, "k": k, "C": C,
                                               "holdout": rep["candidates"][best]["holdout"], "reference": rep["candidates"][best]["reference"]}, activate=activate)
        rep["activated"] = activate
    store.log("adapt", rep)
    return rep
