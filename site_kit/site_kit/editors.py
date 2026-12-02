"""Weight editors (no retraining of the base model). Same algorithms as the project notebooks (sections 5e-5g):
  A2b  leaf edit from benign-only capture                  (forest)
  A3b  targeted patch split inside error leaves            (forest)  <- no forgetting in the Gotham study
  M-A3 output-layer rewrite with rehearsal on reference    (MLP)
"""
import copy
import numpy as np
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from .models import Scored

def _bal_w(y):
    y = np.asarray(y)
    if y.min() == y.max(): return np.ones(len(y)) / len(y)
    w = np.where(y == 1, 0.5 / y.mean(), 0.5 / (1 - y.mean())); return w / w.sum()

def leaf_edit(sc, Xe57, ye, k=5.0, balanced=True):
    rf = copy.deepcopy(sc.model); Xe = np.asarray(Xe57, np.float32)[:, sc.idx]
    w = _bal_w(ye) * len(ye) if balanced else np.ones(len(ye))
    for est in rf.estimators_:
        v = est.tree_.value; prior = v[:, 0, :] / np.clip(v[:, 0, :].sum(1, keepdims=True), 1e-12, None)
        cnt = np.zeros((est.tree_.node_count, 2)); np.add.at(cnt, (est.apply(Xe), ye), w)
        tot = cnt.sum(1); hit = tot > 0
        v[hit, 0, :] = (k * prior[hit] + cnt[hit]) / (k + tot[hit])[:, None]
    return Scored(rf, sc.features, sc.family)

class PatchedForest:
    """Original forest + per-leaf patch rules {leaf: (feature, threshold, edit_side_is_left, p_attack)}."""
    def __init__(self, rf, patches): self.rf, self.patches = rf, patches
    @property
    def estimators_(self): return self.rf.estimators_
    def predict_proba(self, X):
        out = np.zeros(len(X))
        for t, est in enumerate(self.rf.estimators_):
            v = est.tree_.value[:, 0, :]; v = v / v.sum(1, keepdims=True)
            leaf = est.apply(X); p = v[leaf, 1].copy()
            for L, (f, thr, edit_left, pe) in self.patches[t].items():
                ix = np.where(leaf == L)[0]
                if ix.size: p[ix[(X[ix, f] <= thr) == edit_left]] = pe
            out += p
        out /= len(self.rf.estimators_)
        return np.c_[1 - out, out]

def patch_split(sc, Xe57, ye, Xref57, k=5.0):
    base = sc.model.rf if isinstance(sc.model, PatchedForest) else sc.model     # always patch the ORIGINAL forest
    Xe = np.asarray(Xe57, np.float32)[:, sc.idx]; Xs = np.asarray(Xref57, np.float32)[:, sc.idx]
    w = _bal_w(ye) * len(ye); patches, n_err = [], 0
    for est in base.estimators_:
        prior = est.tree_.value[:, 0, :] / est.tree_.value[:, 0, :].sum(1, keepdims=True)
        le = est.apply(Xe); cnt = np.zeros((est.tree_.node_count, 2)); np.add.at(cnt, (le, ye), w)
        tot = cnt.sum(1); hit = tot > 0
        frac = np.divide(cnt[:, 1], tot, out=np.zeros_like(tot), where=hit)
        err = hit & ((frac >= 0.5) != (prior[:, 1] >= 0.5)); n_err += int(err.sum())
        pnew = (k * prior[:, 1] + cnt[:, 1]) / (k + tot)
        ls = est.apply(Xs); pt = {}
        for L in np.where(err)[0]:
            me, ms = le == L, ls == L
            if ms.sum() == 0: pt[int(L)] = (0, np.inf, True, float(pnew[L])); continue
            s = DecisionTreeClassifier(max_depth=1, class_weight="balanced", random_state=0).fit(
                np.vstack([Xe[me], Xs[ms]]), np.r_[np.ones(me.sum()), np.zeros(ms.sum())])
            if s.tree_.node_count < 3: pt[int(L)] = (0, np.inf, True, float(pnew[L])); continue
            f, thr = int(s.tree_.feature[0]), float(s.tree_.threshold[0])
            pt[int(L)] = (f, thr, bool((Xe[me][:, f] <= thr).mean() >= 0.5), float(pnew[L]))
        patches.append(pt)
    return Scored(PatchedForest(base, patches), sc.features, sc.family), {"error_leaves": n_err}

def _hidden(mlp, X):
    Z = mlp.pipe_[:-1].transform(X); net = mlp.pipe_[-1]
    for W, b in zip(net.coefs_[:-1], net.intercepts_[:-1]): Z = np.maximum(Z @ W + b, 0)
    return Z

def mlp_output_edit(sc, Xe57, ye, Xref57, yref, C=1.0):
    mlp = sc.model; Xe = np.asarray(Xe57, np.float32)[:, sc.idx]; Xs = np.asarray(Xref57, np.float32)[:, sc.idx]
    He, Hs = _hidden(mlp, Xe), _hidden(mlp, Xs)
    lr = LogisticRegression(C=C, max_iter=2000).fit(np.vstack([He, Hs]), np.r_[ye, yref], sample_weight=np.r_[_bal_w(ye), _bal_w(yref)])
    m2 = copy.deepcopy(mlp); m2.pipe_[-1].coefs_[-1] = lr.coef_.reshape(-1, 1); m2.pipe_[-1].intercepts_[-1] = lr.intercept_.copy()
    return Scored(m2, sc.features, sc.family)
