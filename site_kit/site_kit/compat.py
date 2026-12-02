"""Classes needed to load models pickled in the project's Colab notebooks (they were defined in __main__ there)."""
import sys, numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin

def signed_log1p(Z): return np.sign(Z) * np.log1p(np.abs(Z))

class BalancedMLP(BaseEstimator, ClassifierMixin):
    def __init__(self, seed=42): self.seed = seed
    def predict_proba(self, X): return self.pipe_.predict_proba(X)
    def predict(self, X): return (self.predict_proba(X)[:, 1] >= 0.5).astype(int)

def install_main_shims():
    main = sys.modules["__main__"]
    for name, obj in [("signed_log1p", signed_log1p), ("BalancedMLP", BalancedMLP)]:
        if not hasattr(main, name): setattr(main, name, obj)
