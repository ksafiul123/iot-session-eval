import numpy as np
DIRS = ["bidirectional", "src2dst", "dst2src"]
STATS = ["ack_packets", "bytes", "cwr_packets", "duration_ms", "ece_packets", "fin_packets", "max_piat_ms", "max_ps",
         "mean_piat_ms", "mean_ps", "min_piat_ms", "min_ps", "packets", "psh_packets", "rst_packets", "stddev_piat_ms",
         "stddev_ps", "syn_packets", "urg_packets"]
TIER1 = [f"{d}_{s}" for d in DIRS for s in STATS]          # the 57 features every model in the project uses
META = ["bidirectional_first_seen_ms", "bidirectional_last_seen_ms", "src_ip", "dst_ip", "src_port", "dst_port", "protocol"]

def row_from_flow(f):
    """f: an NFStream NFlow object or a dict/Series with the same attribute names."""
    def get(k):                                    # NFStream NFlow -> attribute; dict / pandas row -> item
        try: return getattr(f, k)
        except AttributeError: return f[k]
    x = np.array([float(get(c)) for c in TIER1], dtype=np.float32)
    return {"ts_ms": int(get("bidirectional_first_seen_ms")), "last_ms": int(get("bidirectional_last_seen_ms")),
            "src_ip": str(get("src_ip")), "dst_ip": str(get("dst_ip")), "src_port": int(get("src_port")),
            "dst_port": int(get("dst_port")), "proto": int(get("protocol")), "x": x}
