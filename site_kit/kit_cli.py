#!/usr/bin/env python3
"""On-prem Site Adaptation Kit: command line.
  python kit_cli.py init --forest F.joblib --forest-json F.json [--mlp M.joblib --mlp-json M.json] --reference ref.npz
  sudo python kit_cli.py run --iface wlan0            # live capture (needs root)
  python kit_cli.py run --pcap file.pcap | --replay flows.parquet [--speed 20 --rebase]
  python kit_cli.py window start baseline | window start pentest --attacker-ip 10.0.0.66 | window stop
  python kit_cli.py adapt [--activate]   |   python kit_cli.py export --out agg.json   |   status | rollback | use --family mlp
"""
import argparse, json, shutil, sys
from pathlib import Path
import numpy as np
from site_kit.store import Store
from site_kit.models import Registry
from site_kit import engine, adapt as adapt_mod, export as export_mod
from site_kit.sources import NFStreamSource, ReplaySource

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--data", default="kit_data")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--forest", required=True); p.add_argument("--forest-json", required=True)
    p.add_argument("--mlp"); p.add_argument("--mlp-json"); p.add_argument("--reference", required=True)
    p = sub.add_parser("run"); g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--iface"); g.add_argument("--pcap"); g.add_argument("--replay")
    p.add_argument("--speed", type=float, default=0.0); p.add_argument("--rebase", action="store_true"); p.add_argument("--skip", type=int, default=0)
    p.add_argument("--idle-timeout", type=int, default=10); p.add_argument("--active-timeout", type=int, default=60)
    p.add_argument("--max-flows", type=int); p.add_argument("--threshold", type=float, default=0.5)
    p = sub.add_parser("window"); p.add_argument("action", choices=["start", "stop"]); p.add_argument("kind", nargs="?", choices=["baseline", "pentest"])
    p.add_argument("--attacker-ip"); p.add_argument("--start-ms", type=int); p.add_argument("--end-ms", type=int); p.add_argument("--note", default="")
    p = sub.add_parser("adapt"); p.add_argument("--activate", action="store_true"); p.add_argument("--k", type=float, default=5.0)
    p = sub.add_parser("export"); p.add_argument("--out", default="aggregate_metrics.json")
    p = sub.add_parser("dataset"); p.add_argument("--out", default="lab_dataset.csv"); p.add_argument("--no-ips", action="store_true")
    sub.add_parser("status"); sub.add_parser("rollback")
    p = sub.add_parser("use"); p.add_argument("--family", choices=["forest", "mlp"]); p.add_argument("--version")
    a = ap.parse_args(argv)
    D = Path(a.data); D.mkdir(exist_ok=True); store, reg = Store(D / "flows.sqlite"), Registry(D / "models")
    if a.cmd == "init":
        shutil.copy(a.reference, D / "reference.npz")
        v = reg.import_base(a.forest, a.forest_json, "forest", activate=True); print("forest ->", v)
        if a.mlp: print("mlp    ->", reg.import_base(a.mlp, a.mlp_json, "mlp"))
    elif a.cmd == "run":
        src = NFStreamSource(a.iface or a.pcap, a.idle_timeout, a.active_timeout) if (a.iface or a.pcap) else ReplaySource(a.replay, a.speed, a.rebase, skip=a.skip)
        print(engine.run(src, store, reg, threshold=a.threshold, max_flows=a.max_flows))
    elif a.cmd == "window":
        if a.action == "start": print("window", store.open_window(a.kind, a.attacker_ip, a.start_ms, note=a.note), "opened")
        else: print("window", store.close_window(end_ms=a.end_ms), "closed")
    elif a.cmd == "adapt":
        rep = adapt_mod.adapt(store, reg, dict(np.load(D / "reference.npz")), k=a.k, activate=a.activate)
        (D / "last_adaptation.json").write_text(json.dumps(rep, indent=2, default=str)); print(json.dumps(rep, indent=2, default=str))
    elif a.cmd == "export":
        last = json.loads((D / "last_adaptation.json").read_text()) if (D / "last_adaptation.json").exists() else None
        agg = export_mod.aggregate(store, reg, last); export_mod.save(agg, a.out); print(json.dumps(agg, indent=2)); print("saved", a.out)
    elif a.cmd == "dataset":
        df = store.labelled_dataset(include_ips=not a.no_ips)
        (df.to_parquet if a.out.endswith(".parquet") else lambda p, **k: df.to_csv(p, index=False))(a.out)
        print(f"saved {a.out}: {len(df)} flows"); print(df.groupby(["window_kind", "attack_note", "label"]).size().to_string() if len(df) else "no closed windows")
    elif a.cmd == "status":
        print(json.dumps({"active": reg.index["active"], "versions": list(reg.index["versions"]), "flows": store.counts()[0], "windows": store.windows()}, indent=2))
    elif a.cmd == "rollback": print("active ->", reg.rollback())
    elif a.cmd == "use":
        ver = a.version or [v for v, m in reg.index["versions"].items() if m["family"] == a.family][-1]
        reg.activate(ver); print("active ->", ver)

if __name__ == "__main__": main()
