# Notebooks

Exploratory, Colab-oriented. Numbers quoted in `../docs/RESULTS_step3.md`.
The dataset and the saved models are **not** in this repo (see `.gitignore`);
point each notebook at your own Google Drive copy.

| Notebook | What it does |
|---|---|
| `04_external_ubu_check.ipynb` | Attempt to use the UBU NFStream dataset for an external check (repository was unreachable). |
| `05_gotham_external.ipynb` | External check on Gotham 2025: stream the Zenodo zip, extract flows with NFStream, label from the packet CSVs, score with the saved forest, run the site-adaptation arms (A0/A1/A2/A2b/A3b/A4) and the leave-one-device-out study. |
| `06_mlp.ipynb` | Post-hoc MLP baseline on the GICAP splits (same protocol as the forest). |
| `07_llm_poc.ipynb` | Curiosity PoC: weight-program a small open-source LLM (Qwen2.5-0.5B) as a flow detector by editing two output-head rows. |

**Not included here** (run on Drive during the project, re-create if needed):
Step 0 cache load, Step 1 quality/leakage audit, Step 2 frozen splits,
Step 3 probes + baseline models. Their outputs are summarised in
`../docs/RESULTS_step3.md`.
