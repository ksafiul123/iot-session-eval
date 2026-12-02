import sys, json, time, tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from site_kit.store import Store, now_ms
from site_kit.models import Registry
from site_kit import dash_logic as L, export
def test():
    tmp = Path(tempfile.mkdtemp()); st = Store(tmp / "f.sqlite"); t = now_ms()
    rows = [{"ts_ms": t - i * 500, "last_ms": t - i * 500 + 10, "src_ip": "10.0.0.66" if i % 3 == 0 else "10.0.0.5", "dst_ip": "10.0.0.1",
             "src_port": 1, "dst_port": 80, "proto": 6, "x": np.random.rand(57).astype(np.float32), "gt": int(i % 3 == 0)} for i in range(300)]
    st.insert_flows(rows, np.random.rand(300), "v001")
    w = st.open_window("pentest", "10.0.0.66", start_ms=t - 60000); st.close_window(w, end_ms=t + 1)
    print(L.live_stats(st)); print(L.alert_timeseries(st).tail(3)); print(L.latest_alerts(st).head(3)); print(L.demo_truth(st)); print(L.window_table(st))
    rep = {"candidates": {"base": {"holdout": {"balanced_acc": .7}, "reference": {"balanced_acc": .9}},
                          "A3b": {"holdout": {"balanced_acc": .8}, "reference": {"balanced_acc": .9}, "passes_guard": True}}}
    print(L.report_table(rep))
    reg = Registry(tmp / "m"); agg = export.aggregate(st, reg); p = L.advisor_prompt(agg)
    assert "10.0.0" not in p
    print(L.parse_advice('Sure: {"decision": "activate", "candidate": "A3b", "suggested_k": 5, "capture_advice": "ok", "reason": "x"}'))
    print("OK")
if __name__ == "__main__": test()
