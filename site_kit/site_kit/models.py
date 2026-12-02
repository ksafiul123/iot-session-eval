"""Versioned local model registry. Every model is stored with the list of Tier 1 features it expects."""
import json, time, shutil
from pathlib import Path
import numpy as np, joblib
from .features import TIER1
from .compat import install_main_shims

class Scored:
    """Wraps any model with predict_proba + the subset/order of TIER1 columns it was trained on."""
    def __init__(self, model, features, family):
        self.model, self.features, self.family = model, list(features), family
        self.idx = [TIER1.index(c) for c in self.features]
    def score(self, X57):
        X57 = np.asarray(X57, dtype=np.float32)
        return self.model.predict_proba(X57[:, self.idx])[:, 1] if len(X57) else np.zeros(0)

class Registry:
    def __init__(self, root):
        self.root = Path(root); (self.root / "versions").mkdir(parents=True, exist_ok=True)
        self.index_path = self.root / "registry.json"
        self.index = json.loads(self.index_path.read_text()) if self.index_path.exists() else {"versions": {}, "active": None, "history": []}
    def _save(self): self.index_path.write_text(json.dumps(self.index, indent=2))
    def register(self, scored, parent=None, meta=None, activate=False):
        ver = f"v{len(self.index['versions']) + 1:03d}_{scored.family}_{time.strftime('%Y%m%d-%H%M%S')}"
        joblib.dump(scored, self.root / "versions" / f"{ver}.joblib", compress=3)
        self.index["versions"][ver] = {"family": scored.family, "parent": parent, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "meta": meta or {}}
        self._save()
        if activate: self.activate(ver)
        return ver
    def activate(self, ver):
        assert ver in self.index["versions"], ver
        if self.index["active"]: self.index["history"].append(self.index["active"])
        self.index["active"] = ver; self._save()
    def rollback(self):
        if not self.index["history"]: raise ValueError("nothing to roll back to")
        self.index["active"] = self.index["history"].pop(); self._save(); return self.index["active"]
    def load(self, ver=None):
        install_main_shims()
        ver = ver or self.index["active"]
        if ver is None: raise ValueError("no active model: run `init` first")
        return ver, joblib.load(self.root / "versions" / f"{ver}.joblib")
    def import_base(self, model_path, json_path, family, activate=False):
        """Import a model saved by the Colab notebooks (forest_*.joblib / mlp_*.joblib + its .json with 'features')."""
        install_main_shims()
        m = joblib.load(model_path); meta = json.loads(Path(json_path).read_text())
        return self.register(Scored(m, meta["features"], family), parent=None, meta={"imported_from": str(model_path), **{k: meta[k] for k in meta if k != "features"}}, activate=activate)
