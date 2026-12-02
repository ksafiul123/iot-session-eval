"""Flow sources. Live capture and pcap files go through NFStream; ReplaySource replays already-extracted flows (demo/testing)."""
import time
import numpy as np, pandas as pd
from .features import row_from_flow, TIER1, META

class NFStreamSource:
    """source = network interface name (e.g. 'eth1', 'wlan0', needs root) or a .pcap path.
    Short timeouts make flows appear quickly for a live demo, but they can change feature values compared with
    the training data (whose extraction timeouts are UNKNOWN). Calibrate before trusting scores."""
    def __init__(self, source, idle_timeout=10, active_timeout=60):
        self.source, self.idle, self.active = source, idle_timeout, active_timeout
    def __iter__(self):
        from nfstream import NFStreamer
        for f in NFStreamer(source=self.source, statistical_analysis=True, idle_timeout=self.idle, active_timeout=self.active):
            yield row_from_flow(f)

class ReplaySource:
    """Replays a flows table (parquet/csv/pickle with TIER1 + META columns) in time order.
    speed=0: as fast as possible. speed=k: k times real time. rebase=True shifts timestamps so the first flow is 'now'.
    Optional columns y/atk_type are kept as ground truth ONLY for demo scoring; they are never used by the model."""
    def __init__(self, path, speed=0.0, rebase=False, limit=None, max_gap_s=1.0, skip=0):
        self.path, self.speed, self.rebase, self.limit, self.max_gap, self.skip = str(path), speed, rebase, limit, max_gap_s, int(skip)
    def _load(self):
        p = self.path
        df = pd.read_parquet(p) if p.endswith(".parquet") else pd.read_csv(p) if p.endswith(".csv") else pd.read_pickle(p)
        if "bidirectional_last_seen_ms" not in df.columns:          # some extracted tables keep only first_seen
            df["bidirectional_last_seen_ms"] = df["bidirectional_first_seen_ms"] + df["bidirectional_duration_ms"]
        df = df.sort_values("bidirectional_first_seen_ms").reset_index(drop=True)
        df = df.iloc[self.skip:].reset_index(drop=True)
        return df.head(self.limit) if self.limit else df
    def __iter__(self):
        df = self._load()
        prev = df["bidirectional_first_seen_ms"].iloc[0]
        for r in df.itertuples(index=False):
            r = r._asdict()
            if self.speed > 0:                                   # long idle gaps (e.g. between captures) are capped at max_gap_s
                gap = min((r["bidirectional_first_seen_ms"] - prev) / 1000 / self.speed, self.max_gap)
                if gap > 0: time.sleep(gap)
            prev = r["bidirectional_first_seen_ms"]
            if self.rebase:                                   # stamp with the wall-clock time of emission
                dur = r["bidirectional_last_seen_ms"] - r["bidirectional_first_seen_ms"]
                r["bidirectional_first_seen_ms"] = int(time.time() * 1000); r["bidirectional_last_seen_ms"] = r["bidirectional_first_seen_ms"] + dur
            row = row_from_flow(r)
            if "y" in r: row["gt"] = int(r["y"])
            yield row
