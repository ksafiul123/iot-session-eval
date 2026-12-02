"""Capture -> features -> score with the ACTIVE model -> local DB. Picks up a newly activated model on the fly."""
import time
import numpy as np

def run(source, store, registry, batch=256, threshold=0.5, max_flows=None, on_batch=None, verbose=True, flush_s=2.0):
    ver, model = registry.load(); buf, n, n_alert = [], 0, 0; last = [time.time()]
    def flush():
        nonlocal ver, model, n_alert
        if registry.index_path.exists():                      # hot-swap if the active model changed
            import json; act = json.loads(registry.index_path.read_text())["active"]
            if act != ver: registry.index["active"] = act; ver, model = registry.load(act)
        s = model.score(np.vstack([r["x"] for r in buf])); store.insert_flows(buf, s, ver)
        n_alert += int((s >= threshold).sum())
        if on_batch: on_batch(buf, s, ver)
        if verbose: print(f"[{time.strftime('%H:%M:%S')}] flows {n:,} | alerts {n_alert:,} | model {ver}")
        buf.clear(); last[0] = time.time()
    for row in source:
        buf.append(row); n += 1
        if len(buf) >= batch or time.time() - last[0] >= flush_s: flush()
        if max_flows and n >= max_flows: break
    if buf: flush()
    return {"flows": n, "alerts": n_alert, "model": ver}
