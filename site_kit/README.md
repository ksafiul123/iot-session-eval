# On-prem Site Adaptation Kit (v0.3, exploratory research prototype)

Captures traffic locally, scores every flow with the project's model, lets an operator label a short **baseline**
(normal traffic) and **pentest** window, and adapts the model **on this machine** with the weight editors from the
study (A3b forest patch split, A2b benign-only leaf edit, M-A3 MLP output-layer rewrite).
**Packets, IPs and per-flow features never leave the machine.** Only `export` writes aggregate numbers.

## What stays local vs. what can leave
| Data | Where |
|---|---|
| Packets / payload | never stored (NFStream keeps flow statistics only) |
| Per-flow features, IPs, ports, scores | `kit_data/flows.sqlite` (local only) |
| Models | `kit_data/models/` (versioned, rollback) |
| Aggregate metrics | `export` -> JSON (counts < 10 suppressed; no IPs/ports/features) |

## Setup (Linux)
1. In Colab, run the "export kit assets" cell (see project chat) -> copy the files to this machine.
2. `python3 -m venv .venv && source .venv/bin/activate`
3. `pip install scikit-learn==<version in the model .json> numpy pandas pyarrow joblib nfstream`
4. `python kit_cli.py init --forest forest_unseen_capture_seed42.joblib --forest-json forest_unseen_capture_seed42.json --mlp mlp_unseen_capture_seed42.joblib --mlp-json mlp_unseen_capture_seed42.json --reference reference_gicap_unseen_train_60k.npz`

## Getting traffic into the machine
Home routers such as TP-Link Archer usually have **no port mirroring**. Options:
- **Lab hotspot (easiest):** make the Linux laptop a Wi-Fi hotspot, connect the test devices to it, capture on that interface.
  `nmcli dev wifi hotspot ifname wlan0 ssid IoTLab password <pw>` (check AP support: `iw list` -> "Supported interface modes: AP").
- **Managed switch with port mirroring** between router and the wired devices.
- **Linux bridge** with two network ports placed inline.

## Typical session
```
sudo .venv/bin/python kit_cli.py run --iface wlan0          # live scoring; keep running in one terminal
python kit_cli.py window start baseline                      # 2-5 min of normal use ...
python kit_cli.py window stop
python kit_cli.py window start pentest --attacker-ip 192.168.12.50   # authorised manual pentest from that IP ...
python kit_cli.py window stop
python kit_cli.py adapt            # builds candidates, guards them, shows aggregate before/after (does NOT activate)
python kit_cli.py adapt --activate # activate the best candidate that passed the guard (the running engine hot-swaps it)
python kit_cli.py export --out aggregate_metrics.json
python kit_cli.py rollback         # back to the previous model at any time
```
Replay instead of live: `python kit_cli.py run --replay gotham_flows_labelled_t.parquet --speed 20 --rebase`

## Dashboard (v0.2)
`pip install streamlit` then `streamlit run dashboard.py` (opens in the local browser).
Pages: **Live** (start a replay demo or see the sudo command for live capture; flows/alerts chart; latest alerts),
**Capture & Label** (baseline / pentest windows), **Adapt** (run editors, see guard table, activate, rollback),
**Export & Advisor** (the exact aggregate JSON that may leave the machine; LLM advisor in manual copy-paste mode or API mode).
The LLM never edits weights: it recommends activate / collect more / rollback / K_PRIOR, and a human confirms.

## Lab (v0.3)
See `lab/README_LAB.md`: isolated VirtualBox lab, benign traffic generator (`lab/benign_traffic.py`), server setup, labelled dataset export (`kit_cli.py dataset`).

## Guard (why an edit can be rejected)
- The labelled capture is split in time per class: the last 30% is a holdout never used for editing.
- The bundled reference sample (original training data) is split 50/50: one half builds the edit, the other half guards it.
- A candidate is accepted only if holdout score >= base score AND reference balanced accuracy drops by <= 0.01.

## Known limitations
- Live mode uses short NFStream timeouts (10 s idle / 60 s active) so flows appear quickly. The training data's
  extraction timeouts are UNKNOWN, so feature values may shift: calibrate on a baseline capture before trusting scores.
- Labels come from the operator's windows: baseline = all benign; pentest = flows to/from the attacker IP are attacks,
  other flows in that window are excluded.
- An edit only learns what the capture shows (study, section 5e). It cannot add detection of attacks absent from the capture.
- Use only on networks you own or are authorised to monitor; pentest only with permission.
