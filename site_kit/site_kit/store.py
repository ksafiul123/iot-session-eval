"""Local SQLite store. IPs/ports stay here; export.py never reads them."""
import sqlite3, json, time
import numpy as np
from .features import TIER1

SCHEMA = """
CREATE TABLE IF NOT EXISTS flows(id INTEGER PRIMARY KEY, ts_ms INTEGER, last_ms INTEGER, src_ip TEXT, dst_ip TEXT,
  src_port INTEGER, dst_port INTEGER, proto INTEGER, feat BLOB, score REAL, model_version TEXT, gt INTEGER);
CREATE INDEX IF NOT EXISTS i_ts ON flows(ts_ms);
CREATE TABLE IF NOT EXISTS windows(id INTEGER PRIMARY KEY, kind TEXT CHECK(kind IN ('baseline','pentest')),
  start_ms INTEGER, end_ms INTEGER, attacker_ip TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS events(ts_ms INTEGER, type TEXT, payload TEXT);
"""
now_ms = lambda: int(time.time() * 1000)

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), check_same_thread=False, timeout=30); self.db.execute("PRAGMA journal_mode=WAL"); self.db.executescript(SCHEMA); self.db.commit()
    def log(self, type_, payload):
        self.db.execute("INSERT INTO events VALUES (?,?,?)", (now_ms(), type_, json.dumps(payload, default=str))); self.db.commit()
    def insert_flows(self, rows, scores, version):
        self.db.executemany("INSERT INTO flows(ts_ms,last_ms,src_ip,dst_ip,src_port,dst_port,proto,feat,score,model_version,gt) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [(r["ts_ms"], r["last_ms"], r["src_ip"], r["dst_ip"], r["src_port"], r["dst_port"], r["proto"],
              r["x"].astype(np.float32).tobytes(), float(s), version, r.get("gt")) for r, s in zip(rows, scores)])
        self.db.commit()
    # ---- labelling windows (operator marks them in the dashboard/CLI) ----
    def open_window(self, kind, attacker_ip=None, start_ms=None, note=""):
        attacker_ip = (attacker_ip or "").strip() or None
        cur = self.db.execute("INSERT INTO windows(kind,start_ms,end_ms,attacker_ip,note) VALUES (?,?,?,?,?)",
                              (kind, start_ms or now_ms(), None, attacker_ip, note)); self.db.commit()
        self.log("window_open", {"id": cur.lastrowid, "kind": kind}); return cur.lastrowid
    def close_window(self, wid=None, end_ms=None):
        if wid is None:
            r = self.db.execute("SELECT id FROM windows WHERE end_ms IS NULL ORDER BY id DESC LIMIT 1").fetchone()
            if not r: raise ValueError("no open window")
            wid = r[0]
        self.db.execute("UPDATE windows SET end_ms=? WHERE id=?", (end_ms or now_ms(), wid)); self.db.commit()
        self.log("window_close", {"id": wid}); return wid
    def windows(self):
        return [dict(zip(["id", "kind", "start_ms", "end_ms", "attacker_ip", "note"], r)) for r in self.db.execute("SELECT * FROM windows ORDER BY id")]
    def labelled_set(self, include_open=False):
        """baseline window -> every flow = benign (0). pentest window -> flows to/from the attacker IP = attack (1),
        or ALL flows = attack when attacker_ip is blank; other flows inside a pentest window are EXCLUDED.
        include_open=True also counts flows in a still-open window (treats its end as 'now') so live accuracy updates."""
        X, y, ts, wid_ = [], [], [], []
        for w in self.windows():
            end = w["end_ms"] if w["end_ms"] is not None else (now_ms() if include_open else None)
            if end is None: continue
            q = "SELECT feat, ts_ms, src_ip, dst_ip FROM flows WHERE ts_ms>=? AND ts_ms<?"
            for feat, t, s, d in self.db.execute(q, (w["start_ms"], end)):
                if w["kind"] == "baseline": lab = 0
                elif (not w["attacker_ip"]) or (w["attacker_ip"] in (s, d)): lab = 1
                else: continue
                X.append(np.frombuffer(feat, dtype=np.float32)); y.append(lab); ts.append(t); wid_.append(w["id"])
        if not X: return np.zeros((0, len(TIER1)), np.float32), np.zeros(0, int), np.zeros(0, int), np.zeros(0, int)
        return np.vstack(X), np.array(y), np.array(ts), np.array(wid_)

    def clear_all(self):
        """Delete every captured flow AND every window/event. Use between video takes."""
        self.db.executescript("DELETE FROM flows; DELETE FROM windows; DELETE FROM events;"); self.db.commit()

    def clear_labels(self):
        """Delete the labelling windows but keep the captured flows."""
        self.db.execute("DELETE FROM windows"); self.db.commit()
    def labelled_dataset(self, include_ips=True):
        """LOCAL lab dataset: one row per flow inside a closed window. label 0 = baseline, 1 = pentest flow to/from the
        attacker IP; other flows inside pentest windows are kept with label -1 (unknown) so nothing is silently dropped."""
        import pandas as pd
        from .features import TIER1
        out = []
        for w in self.windows():
            if w["end_ms"] is None: continue
            q = "SELECT feat, ts_ms, last_ms, src_ip, dst_ip, src_port, dst_port, proto FROM flows WHERE ts_ms>=? AND ts_ms<?"
            for feat, t, tl, s_, d_, sp, dp, pr in self.db.execute(q, (w["start_ms"], w["end_ms"])):
                lab = 0 if w["kind"] == "baseline" else (1 if w["attacker_ip"] in (s_, d_) else -1)
                row = dict(zip(TIER1, np.frombuffer(feat, dtype=np.float32).tolist()))
                import datetime as _dt
                iso = lambda ms: _dt.datetime.fromtimestamp(ms / 1000).astimezone().isoformat(timespec="seconds")
                row.update({"label": lab, "window_id": w["id"], "window_kind": w["kind"], "attack_note": w["note"] or "",
                            "first_seen_ms": t, "last_seen_ms": tl, "first_seen_iso": iso(t), "last_seen_iso": iso(tl), "protocol": pr})
                if include_ips: row.update({"src_ip": s_, "dst_ip": d_, "src_port": sp, "dst_port": dp})
                out.append(row)
        return pd.DataFrame(out)
    def recent(self, n=500):
        return self.db.execute("SELECT id, ts_ms, src_ip, dst_ip, dst_port, proto, score, model_version, gt FROM flows ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    def scores_between(self, t0, t1):
        return np.array([r[0] for r in self.db.execute("SELECT score FROM flows WHERE ts_ms>=? AND ts_ms<?", (t0, t1))])
    def counts(self):
        return self.db.execute("SELECT COUNT(*), MIN(ts_ms), MAX(ts_ms) FROM flows").fetchone()
