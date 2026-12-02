# Session-Aware Evaluation + Few-Shot On-Premise Adaptation of Conventional ML for IoT Attack Detection

PROG 301 research project. Two connected parts:

1. **A leakage-audited evaluation** of conventional ML on a large IoT flow
   corpus (CyberFlowIoT-GICAP), with capture-separated and cross-family splits.
2. **Few-shot on-premise site adaptation**: adapt a trained detector to a new
   network from a 2–5 minute labelled capture by **editing its weights, without
   retraining**, so raw packets never leave the site. Validated on the Gotham
   2025 dataset and in a live isolated VirtualBox lab.

All results are **exploratory** and reported with their limitations in
[`docs/RESULTS_step3.md`](docs/RESULTS_step3.md).

## Headline result (live lab, before vs after editing, same labelled flows)

| Model | Benign correct | Attack caught | Overall | Balanced |
|---|---|---|---|---|
| Forest (original, GICAP-trained) | 32.5% | 97.8% | 96.4% | 65.2% |
| **Forest + A3b weight edit** | **100%** | **99.3%** | **99.3%** | **99.7%** |

The original model fired on most benign traffic at the new site; a targeted
weight edit from a short site capture fixed the false alarms while keeping
attack recall, and left the original-site accuracy unchanged.

## Repository layout

```
notebooks/     Colab notebooks (external checks, MLP, LLM PoC)
docs/          RESULTS_step3.md (full exploratory results) + figures
site_kit/      On-premise Site Adaptation Kit (live capture, dashboard, editors, lab)
paper/         IEEE 2-page report (LaTeX, IEEEtran)
```

## Methods in one paragraph

Flows are described by **57 Tier-1 statistics** (packet/byte counts, sizes,
inter-arrival times, TCP-flag counts in both directions). Timestamps,
addresses and identifiers are excluded to avoid capture leakage. A duplicate
audit (92.3% of flows share an identical feature vector) sets an **oracle
ceiling** that caps any model using these features. The reference detector is
a **random forest**. Adaptation edits only the parts of the model that are
wrong on the site capture: **A2b** rewrites forest leaf probabilities from a
benign-only capture; **A3b** adds one split inside each error leaf separating
new-site flows from original-site flows (no forgetting); **M-A3** rewrites an
MLP output layer with rehearsal. A **guard** rejects any edit that would harm
the original-site reference set.

## The on-premise kit

See [`site_kit/README.md`](site_kit/README.md). It captures live traffic,
scores every flow, lets an operator label benign/attack windows, runs the
guarded weight editors locally, and exports **aggregate metrics only** — no
packets, IPs or per-flow features leave the machine. Lab setup guides for an
isolated VirtualBox network are under `site_kit/lab/`.

```bash
cd site_kit
python -m venv .venv && source .venv/bin/activate
pip install -r ../requirements.txt
python tests/test_kit.py                 # end-to-end self-test on synthetic data
python kit_cli.py init --forest <model.joblib> --forest-json <model.json> --reference <ref.npz>
python -m streamlit run dashboard.py
```

## Data and models

Not included (large / private / site-specific — see `.gitignore`):
- **CyberFlowIoT-GICAP** (training corpus), **Gotham 2025** (external check).
- Trained models (`*.joblib`) and the reference sample (`*.npz`).

Place your own copies where each notebook / the kit expects them.

## Status and limitations

Exploratory throughout. Lab traffic is emulated and in-distribution, so
near-perfect post-edit scores are expected and do not imply field
performance; benign samples are small; one seed; labels come from an
attacker-address rule. See `docs/RESULTS_step3.md` for the full list.

## License

MIT — see [`LICENSE`](LICENSE).
