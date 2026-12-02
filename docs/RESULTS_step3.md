# Step 3 Results: Session-Aware Evaluation of Conventional ML for IoT Attack Detection

**Status:** EXPLORATORY. Protocol DRAFT-0.2: amendment A1 (reporting rules) adopted on 2026-11-19 as a post-hoc change. Mashiur waived the team-approval step.
**Dataset:** CyberFlowIoT-GICAP, `UBUGICAP_AI4SECIOT_v1.parquet`. 3,617,388 flows, 164 captures. SHA-256 `034ad242…8214ff`.
**Owner:** Mashiur. **Date:** 2026-11-19.

Evidence tags: **[V]** verified from output · **[P]** proposal or interpretation · **[U]** unknown.

---

## 1. Setup (fixed before any result)

| Item | Value |
|---|---|
| Features | Tier 1 only: 57 flow statistics (bidirectional, src2dst and dst2src × 19 stats). No IPs, ports, protocol or absolute time. |
| Constant columns | Detected on train rows only |
| Training subsample | `TRAIN_CAP` = 500,000. Stratified by attack_type × label, at least 2,000 rows per stratum, seed 20260101. The test set is always used in full. |
| Threshold | 0.5 fixed. Never tuned on test. |
| Splits (frozen, SHA-256 checked) | `random_row` (baseline only) · `unseen_capture` (no capture is shared between train and test) · `temporal_dec15` (train ends before the cutoff 2025-12-15 UTC, test starts after it) |
| Models | dummy_majority, dummy_stratified · logreg (StandardScaler + LR, balanced, max_iter 300) · tree (depth 15, leaf 10, balanced) · forest (60 trees, depth 20, leaf 5, max_samples 0.5, balanced_subsample) · **hgb (post-hoc)**: HistGradientBoosting, 200 iterations, 63 leaves, leaf 50, L2 1.0, balanced, no early stopping |
| Seeds | forest and tree: 42, 7, 13. All other models: 42. hgb is deterministic with this configuration, so other seeds give identical results [V, verified on synthetic data]. |

## 2. Reference ceilings

**Tier 1 oracle.** The oracle is a lookup on identical feature vectors over all data. It is optimistic. Its result is the upper bound for any model that uses these features.

| | Recall | FPR | Precision |
|---|---|---|---|
| Oracle (overall) | 0.952 | 0.0881 | 0.736 |

Per-category oracle recall: ARP 0.441 · DNS 0.061 · DoS 1.000 · Brute 0.987 · MQTT 0.977 · Nmap 1.000 · SQLi 1.000.
Adding Tier 2 (`application_*`) or Tier 3 (`protocol`, `dst_port`) columns leaves the overall oracle unchanged (Step 1d) [V].

## 3. Pooled binary results

Columns: PR-AUC is the primary metric (threshold-free). Recall, Precision, FPR and F1 are measured at the 0.5 threshold. The "no-DNS/MQTT" column is the sensitivity analysis with DNS and MQTT rows dropped from the test set. The dummy value for each split is shown in the split heading.

### random_row (BASELINE ONLY). Test prevalence 20.51%, dummy PR-AUC 0.2051, dummy no-DNS/MQTT PR-AUC 0.344

| Model | Seeds | PR-AUC (sd) | Recall | Precision | FPR | F1 | PR-AUC no-DNS/MQTT | Twin-free PR-AUC |
|---|---|---|---|---|---|---|---|---|
| **forest** | 3 | **0.8359** (0.0000) | 0.9469 | 0.7198 | 0.0951 | 0.8179 | 0.8420 | 0.9184 |
| hgb (post-hoc) | 1 | 0.8361 | 0.9470 | 0.7191 | 0.0954 | 0.8175 | 0.8422 | 0.9193 |
| tree | 3 | 0.8354 (0.0000) | 0.9470 | 0.7188 | 0.0956 | 0.8173 | 0.8417 | 0.9106 |
| logreg | 1 | 0.8180 | 0.9424 | 0.7177 | 0.0957 | 0.8148 | 0.8252 | 0.8946 |

### unseen_capture. Test prevalence 9.04%, dummy PR-AUC 0.0904, dummy no-DNS/MQTT PR-AUC 0.1765

| Model | Seeds | PR-AUC (sd) | Recall | Precision | FPR | F1 | PR-AUC no-DNS/MQTT | Twin-free PR-AUC |
|---|---|---|---|---|---|---|---|---|
| **forest** | 3 | **0.9187** (0.0001) | 0.8926 | 0.6252 | 0.0532 | 0.7353 | 0.9310 | 0.9364 |
| hgb (post-hoc) | 1 | 0.9192 | 0.8931 | 0.6243 | 0.0534 | 0.7348 | 0.9316 | 0.9358 |
| tree | 3 | 0.9182 (0.0001) | 0.8927 | 0.6245 | 0.0533 | 0.7349 | 0.9305 | 0.9275 |
| logreg | 1 | 0.9134 | 0.8919 | 0.6229 | 0.0536 | 0.7335 | 0.9266 | 0.9139 |

### temporal_dec15: cross-family under a temporal cutoff. Test prevalence 6.51%, dummy PR-AUC 0.0651, dummy no-DNS/MQTT PR-AUC 0.376

| Model | Seeds | PR-AUC (sd) | Recall | Precision | FPR | F1 | PR-AUC no-DNS/MQTT | Twin-free PR-AUC |
|---|---|---|---|---|---|---|---|---|
| **forest** | 3 | **0.5965** (0.0319) | 0.1038 | 0.3545 | 0.0132 | 0.1606 | **0.9121** | 0.6424 |
| logreg | 1 | 0.4605 | 0.5275 | 0.7292 | 0.0137 | 0.6122 | 0.7548 | 0.5597 |
| hgb (post-hoc) | 1 | 0.3188 | 0.1225 | 0.3926 | 0.0132 | 0.1868 | 0.6992 | 0.4929 |
| tree | 3 | 0.0964 (0.0001) | 0.1053 | 0.3514 | 0.0135 | 0.1621 | 0.4217 | 0.2516 |

Twin-free test rows are test rows whose exact Tier 1 vector does not occur in train. Counts (attack rows in brackets): random_row 65,737 (9,653), unseen_capture 78,181 (10,895), temporal_dec15 342,269 (89,441).

## 4. Per-category attack recall at threshold 0.5

Flag key (A1):
- **ok**: oracle ≥ 0.90 and support ≥ 100.
- **CEIL**: ceiling-limited (oracle < 0.90).
- **LOW**: fewer than 100 test attack flows.

| Split | Category | Support | Flag | forest | hgb | logreg | tree |
|---|---|---|---|---|---|---|---|
| random_row | ARP | 14,021 | CEIL | 0.357 | 0.357 | 0.356 | 0.358 |
| | DNS | 370 | CEIL | 0.978 | 1.000 | 0.997 | 0.973 |
| | DoS | 136,338 | ok | 1.000 | 1.000 | 1.000 | 1.000 |
| | Brute | 51 | LOW | 0.980 | 0.980 | 0.686 | 0.980 |
| | MQTT | 112 | ok | 0.991 | 0.964 | 0.893 | 0.938 |
| | Nmap | 11,750 | ok | 0.998 | 0.999 | 0.939 | 0.999 |
| | SQLi | 7,767 | ok | 1.000 | 1.000 | 1.000 | 1.000 |
| unseen_capture | ARP | 12,442 | CEIL | 0.357 | 0.357 | 0.357 | 0.357 |
| | DNS | 80 | CEIL, LOW | 0.992 | 1.000 | 1.000 | 0.975 |
| | DoS | 41,718 | ok | 1.000 | 1.000 | 0.999 | 1.000 |
| | Brute | 64 | LOW | 1.000 | 1.000 | 0.609 | 1.000 |
| | MQTT | 127 | ok | 0.984 | 0.984 | 0.874 | 0.987 |
| | Nmap | 12,019 | ok | 0.996 | 0.998 | 0.997 | 0.996 |
| | SQLi | 8,637 | ok | 1.000 | 1.000 | 0.999 | 1.000 |
| temporal_dec15 | ARP | 28,029 | CEIL | 0.358 | 0.358 | 0.358 | 0.358 |
| | DNS | 1,611 | CEIL | 0.998 | 0.997 | 0.999 | 0.998 |
| | DoS | absent | n/a | — | — | — | — |
| | Brute | 223 | ok | 0.184 | 0.336 | 0.368 | 0.175 |
| | MQTT | 486 | ok | 0.164 | 0.121 | 0.130 | 0.406 |
| | Nmap | 51,155 | ok | 0.003 | 0.003 | 0.938 | 0.003 |
| | SQLi | 33,814 | ok | 0.002 | 0.065 | 0.032 | 0.004 |

## 5. Findings

1. **[V] On random_row and unseen_capture, every model sits at the feature ceiling.** Recall is about 0.95 and 0.89, versus oracle recall 0.952. The best and worst non-dummy models differ by at most 0.018 PR-AUC. Model choice barely matters on these splits.
2. **[V] unseen_capture did not score lower than random_row** (PR-AUC 0.919 vs 0.836, at lower prevalence). [P] With one capture draw, we make no claim that capture separation is harder or easier.
3. **[V] Seed variance is negligible** (sd ≤ 0.0001), except forest on temporal (sd 0.032).
4. **[V] temporal_dec15 is the only split that separates the models.**
   - Forest ranks best (PR-AUC 0.597; 0.912 without DNS/MQTT), but recall at 0.5 is only 0.10.
   - [P] Forest's ranking is good, but the fixed threshold fails under the shift. Score distributions are not yet inspected [U].
5. **[V] Under temporal_dec15, no model reliably detects attack families absent from train.**
   - Train contains only ARP, DoS and BENIGN.
   - The tree ensembles miss Nmap and SQLi almost entirely (recall ≤ 0.065).
   - logreg catches Nmap (0.938) but not SQLi (0.032). [P] This is a single-split observation, not evidence that logreg is better.
6. **[V] A more complex model did not help.** The post-hoc HistGradientBoosting matched forest on random_row and unseen_capture and was clearly worse on temporal (0.319 vs 0.597).
7. **[V] DNS recall is about 1.0 everywhere, but the DNS oracle ceiling is 0.061.**
   - The shared-vector-with-DoS hypothesis is **rejected**: only 0.06% of DNS attack vectors occur in DoS attack rows (D1).
   - In temporal, 99.88% of DNS test attack vectors are novel (D2). The forest scores them high (median 0.987), so the high recall is not a train-twin lookup.
   - 93.85% of DNS attack vectors also occur as label-0 rows, and the forest flags those twins too (D5):
     - 20,441 of 20,573 label-0 twins of DNS attack vectors are flagged at 0.5.
     - They make up 93.6% of all temporal false positives (21,837).
     - Derived DNS-capture precision ≈ 1,608 / (1,608 + 21,618) ≈ 0.07.
   - So DNS "detection" here is not usable. It is irreducible label ambiguity in identical vectors.
8. **[V] ARP recall is about 0.357 for all models and splits**, below the ARP oracle ceiling of 0.441.
9. **[V] Twin-free PR-AUC is higher than full-test PR-AUC** on random_row and unseen_capture. Twin rows are the ambiguous ones, so the twin-free subset is a subset with a different composition. It is not a stricter test.

## 5b. Diagnostics (temporal_dec15, forest seed 42)

**D1. Attack vectors shared with other rows (all data).**

| Category | n | In DoS-attack rows | In any label-0 row |
|---|---|---|---|
| DNS | 1,611 | 0.06% | 93.85% |
| ARP | 61,042 | 0.07% | 56.05% |
| MQTT | 486 | 1.03% | 2.26% |
| Nmap | 51,155 | 0.00% | 5.95% |
| SQLi | 33,814 | 0.00% | 0.01% |
| Brute | 223 | 0.45% | 7.17% |

**D2. Temporal test attack vectors: where they occur in train.** "Both" means the vector occurs in train as attack and as benign. "Novel" means it does not occur in train at all.

| Category | n | As attack | As benign | Both | Novel |
|---|---|---|---|---|---|
| DNS | 1,611 | 0.12% | 0.12% | 0.12% | 99.88% |
| ARP | 28,029 | 80.66% | 55.62% | 54.79% | 18.51% |
| MQTT | 486 | 1.44% | 2.06% | 1.44% | 97.94% |
| Nmap | 51,155 | 0.00% | 5.91% | 0.00% | 94.09% |
| SQLi | 33,814 | 0.00% | 0.00% | 0.00% | 100.00% |
| Brute | 223 | 0.45% | 0.45% | 0.45% | 99.55% |

**D3. Forest score distribution.** Share of rows with score ≥ t. This is descriptive only: **no threshold is selected from these numbers.**

| Group | n | Median | ≥0.5 | ≥0.3 | ≥0.1 | ≥0.05 |
|---|---|---|---|---|---|---|
| label-0 (FPR) | 1,655,073 | 0.051 | 0.013 | 0.013 | 0.027 | 0.532 |
| DNS | 1,611 | 0.987 | 0.998 | 0.999 | 1.000 | 1.000 |
| ARP | 28,029 | 0.067 | 0.358 | 0.358 | 0.372 | 0.930 |
| MQTT | 486 | 0.311 | 0.179 | 0.527 | 1.000 | 1.000 |
| Nmap | 51,155 | 0.194 | 0.003 | 0.005 | 0.939 | 1.000 |
| SQLi | 33,814 | 0.093 | 0.002 | 0.004 | 0.039 | 1.000 |
| Brute | 223 | 0.285 | 0.175 | 0.354 | 1.000 | 1.000 |

**D4. Top-10 forest feature importances** (impurity-based, temporal train): dst2src_mean_ps 0.089 · src2dst_ack_packets 0.088 · dst2src_bytes 0.076 · dst2src_max_ps 0.066 · bidirectional_ack_packets 0.063 · bidirectional_bytes 0.058 · src2dst_bytes 0.055 · dst2src_min_ps 0.047 · bidirectional_syn_packets 0.047 · bidirectional_max_ps 0.037.

**D5. False positives by capture category** (label-0 test rows; forest seed 42). The temporal test set contains no BENIGN capture: all label-0 rows come from attack captures [V].

| Capture category | Label-0 n | FP @0.5 | FP rate @0.5 | FP @0.1 | FP rate @0.1 |
|---|---|---|---|---|---|
| DNS | 1,070,736 | 21,618 | 0.0202 | 36,752 | 0.0343 |
| MQTT | 396,428 | 176 | 0.0004 | 4,031 | 0.0102 |
| Nmap | 79,074 | 8 | 0.0001 | 1,383 | 0.0175 |
| SQLi | 71,293 | 15 | 0.0002 | 1,373 | 0.0193 |
| Brute | 31,601 | 14 | 0.0004 | 580 | 0.0184 |
| ARP | 5,941 | 6 | 0.0010 | 103 | 0.0173 |

Label-0 test rows that are exact twins of DNS label-1 vectors: 20,573. Of these, 20,441 are flagged at 0.5.

**Interpretation**
- **[V] 93.6% of temporal false positives at 0.5 (20,441 of 21,837) are label-0 rows identical to DNS attack rows.**
  - No model using these features can separate those rows from the DNS attack rows.
  - Without those twins, the temporal FPR at 0.5 would be about 0.08% (derived).
- **[V] Temporal forest failure is mainly a calibration/threshold failure, not a ranking failure.**
  - Unseen families get intermediate scores: Nmap median 0.19, SQLi 0.09, MQTT 0.31, Brute 0.29.
  - 97.3% of label-0 rows score below 0.1.
  - So the 0.5 threshold, which suits the training families, misses the unseen ones.
  - At ≥0.1 the share flagged would be: Nmap 0.939, MQTT 1.000, Brute 1.000, SQLi 0.039, label-0 0.027 (descriptive).
  - [P] Any operating threshold must come from train or validation data, never from these numbers.
- **[V] SQLi is the hardest unseen family.** Its scores lie between 0.05 and 0.1, inside the bulk of the benign distribution (53% of label-0 rows score ≥0.05).
- **[V] ARP is limited by label ambiguity, not by unseen data.**
  - 80.7% of ARP test vectors were seen in train as attack, but 54.8% were also seen as benign.
  - Recall stays at 0.358, consistent with the ARP oracle ceiling of 0.441.
- **[P] The forest relies on packet size, byte volume and ACK/SYN counts** (D4). These are volumetric/flag features, which suits DoS and ARP (the train families) but not the payload-level differences that separate SQLi from benign web traffic.

## 5c. Figures (`figs/`, PNG 300 dpi + PDF for Overleaf)

- **Fig. 1** `fig1_prauc_by_split`: test PR-AUC by split and model. The dashed line is dummy = prevalence.
- **Fig. 2** `fig2_per_category_recall`: per-category attack recall at 0.5 for forest and logreg.
  - Diamonds mark the Tier 1 oracle ceiling.
  - LOW = fewer than 100 test attack flows. "absent" = no DoS in the temporal test set.
- **Fig. 3** `fig3_temporal_score_shares`: temporal_dec15, forest seed 42. Share of rows flagged at each score threshold (descriptive; no threshold is selected from it).

## 5d. External check: Gotham Dataset 2025 (exploratory, post-hoc)

**Setup**
- Data: Gotham 2025, Zenodo record 14502760, Cardiff University.
- Coverage: 4 devices (air-quality-1, combined-cycle-10, city-power-1, domotic-monitor-1), PCAPs ≤ 100 MB only. The large mirai-dos captures were skipped.
- Features: flows extracted with NFStream 6.6.0 using default timeouts. Whether these match GICAP's extraction settings is [U].
- Labels: taken from Gotham's own packet labels and matched to flows on the unordered 5-tuple.
  - A flow is attack if any of its packets is an attack. It is benign if all its packets are Benign.
  - Unmatched flows and flows with only "Unknown" packets are excluded.
- Model: the saved forest (unseen_capture, seed 42), threshold 0.5. Nothing was tuned on Gotham.

**Pooled results**

| n flows | Attack | Prevalence | PR-AUC (dummy) | ROC-AUC | Recall | Precision | FPR | F1 | Accuracy (dummy-majority) | Balanced acc. (derived) |
|---|---|---|---|---|---|---|---|---|---|---|
| 56,444 | 51,349 | 0.910 | 0.987 (0.910) | 0.883 | 0.665 | 0.973 | 0.187 | 0.790 | 0.679 (0.910) | 0.739 |

**Per attack type** (recall @0.5 / median score): Merlin TCP flood (20,000 flows) 1.000 / 0.918 · Merlin UDP flood (9,999) 1.000 / 0.976 · Telnet Brute Force (1,589) 0.980 / 0.857 · **TCP Scan (19,727) 0.131 / 0.391** · Reporting (17) 0.000 · C&C (5) 0.400. Ingress Tool Transfer (6), File Download (2) and Merlin ICMP flood (4) are 1.000, but each has fewer than 10 flows (LOW).

**FPR @0.5 on benign flows, by capture folder:** benign 0.183 · merlin 0.146 · mirai-dos 0.226 · mirai-infection 0.181 · network-scanning 0.180.

**Interpretation**
- **[V] Accuracy (0.679) is below the dummy-majority accuracy (0.910).** Attacks are 91% of Gotham flows, so prevalence is inverted compared with GICAP. Accuracy and PR-AUC are therefore not meaningful headline numbers here. The prevalence-independent ROC-AUC (0.883) and the recall/FPR pair are the honest summary.
- **[V] Flooding attacks transfer across labs; scanning does not.**
  - Flood-type traffic (Merlin TCP/UDP floods) and Telnet brute force are detected at ≥ 0.98 recall.
  - TCP Scan reaches only 0.131 recall, even though Nmap scans were in GICAP training. [P] Gotham's scan flows probably differ in their per-flow statistics from GICAP's Nmap flows.
- **[V] FPR is about 0.15–0.23 in every capture folder**, versus 0.053 on GICAP unseen_capture. [P] The benign traffic of a new environment shifts the score distribution.
- **[U] The flood counts are exactly 20,000 and 9,999.** These round numbers may come from the attack scripts or from capture limits; they were not investigated.

## 5e. Few-shot site adaptation by weight (leaf) editing (exploratory, post-hoc)

**Question.** Can a 2–5 minute labelled capture from a new site adapt the saved forest without retraining? The idea is inspired by the *Weight-Space Programming* concept (MIT CSAIL blog, Nov 2026).

**Design**
- **Edit data:** device domotic-monitor-1. The windows are the first 2 or 5 minutes after each attack type starts, plus the first 2 or 5 minutes of the device's benign capture. That gives 17,147 flows (2 min) or 19,761 flows (5 min), mostly attack. Because there is one window per attack type, total capture time is more than 2 or 5 minutes.
- **Test sets:**
  1. The other 3 Gotham devices: 29,867 flows, never used for editing. No edit/test overlap (asserted in code).
  2. The GICAP unseen_capture test set, to check forgetting.
- **Arms** (`K_PRIOR = 5` was fixed before any result):

| Arm | What changes | Retraining |
|---|---|---|
| A0 | Original forest (unseen_capture, seed 42) | — |
| A1 | Decision threshold only, chosen on the edit set by maximum balanced accuracy | No |
| A2 | Leaf-probability edit: every split is kept; each leaf reached by edit flows gets new probabilities (class-balanced counts blended with the original leaf probability) | No |
| A2b | Same as A2, but using only the benign edit flows (the "normal-traffic-only" capture) | No |
| A4 | New forest with the same hyperparameters, trained only on the edit window | Yes |

**Results.** All values are at a 0.5 threshold except A1. 2-min and 5-min windows gave near-identical results; the 5-min values are shown.

| Arm | Gotham ROC-AUC | Gotham bal. acc | Gotham FPR | Gotham TCP Scan recall | GICAP ROC-AUC | GICAP bal. acc | GICAP FPR |
|---|---|---|---|---|---|---|---|
| A0 original | 0.894 | 0.757 | 0.159 | 0.159 | 0.966 | 0.920 | 0.053 |
| A1 threshold (0.683) | 0.894 | 0.833 | 0.0003 | 0.143 | 0.966 | 0.923 | 0.045 |
| **A2 leaf edit** | **1.000** | **1.000** | **0.000** | **1.000** | 0.954 | 0.860 | **0.199** |
| A2b leaf edit, benign only | 0.998 | 0.836 | 0.000 | 0.157 | 0.966 | 0.920 | 0.053 |
| A4 retrain on edit window only | 0.939 | 0.839 | 0.322 | 1.000 | 0.727 | 0.781 | 0.318 |

Notes on the A4 row:
- With the 2-minute window, A4 collapses on GICAP (balanced accuracy 0.500, FPR 0.9998).
- On the twin-free Gotham test rows, A4's FPR rises to 0.72–0.80.

**Twin check**
- About 50% of Gotham test rows have an exact feature-vector twin in the edit set.
- On the twin-free test rows (about 14.6k), A2 still scores about 1.000: TCP Scan recall goes from 0.22 to 1.00, and FPR is 0.
- A0 on the same twin-free rows has balanced accuracy 0.784.
- So the gain is not exact-copy lookup.

**Interpretation**
- **[V] Leaf editing far outperforms retraining from scratch on the same short capture.** On Gotham, A2 reaches balanced accuracy 1.000 versus 0.839 for A4. On GICAP, A2 retains much more of the original performance: balanced accuracy 0.860 versus 0.781 (5 min) or 0.500 (2 min).
- **[V] A2 has a forgetting cost.** GICAP FPR rises from 0.053 to 0.199 and precision falls from 0.63 to 0.31, although ROC-AUC barely moves (0.966 to 0.954). [P] The class-balanced edit pushes leaves shared with GICAP benign traffic toward "attack". This is mainly a calibration shift.
- **[V] A1 and A2b remove nearly all Gotham false positives at no GICAP cost.** They cannot add detection the model lacked (TCP Scan stays at about 0.15). This matches the blog's stated limitation that editing could not add an ability the model lacked.
- **[P] Practical reading.**
  - A normal-traffic-only capture (A2b) or threshold recalibration (A1) safely fixes false alarms at a new site.
  - Adding detection of a missed attack type (A2) needs a short labelled attack capture, for example a pentest, and costs some calibration on the original site.
- **Limits.**
  - Gotham is an emulated testbed with the same attack scripts on every device, so this shows "same campaign, different device" adaptation, not new attacks or new time periods.
  - One edit device, one seed, one `K_PRIOR`; `K_PRIOR` was not tuned.
  - In-domain Gotham detection appears easy, so near-perfect scores there are expected.

**A3: targeted edits (LLM-authored edit rule; post-hoc).** The rule: change the forest only where it is wrong on the site capture.
- *Error leaves* are leaves where the balanced edit-data majority disagrees with the original leaf's prediction. There were 598 (2 min) and 620 (5 min) across 60 trees.
- **A3a** blends new probabilities into the error leaves only.
- **A3b** adds one new split inside each error leaf. The split (a depth-1 stump) separates the new-site flows from GICAP *training* flows that reach the same leaf. Only the new-site side gets the new probability; the GICAP side keeps its original value. 592 of the 598 patches (2 min) and 614 of the 620 (5 min) were split patches. The remaining 6 in each window had no GICAP training rows in the leaf and became plain overwrites.
- GICAP test data is never used to build any edit.

| Window | Arm | GICAP bal. acc | GICAP FPR | Gotham bal. acc | Gotham FPR | Gotham twin-free bal. acc | Gotham TCP Scan recall |
|---|---|---|---|---|---|---|---|
| 2 | A0 original | 0.920 | 0.053 | 0.757 | 0.159 | 0.785 | 0.159 |
| 2 | A2 leaf edit | 0.860 | 0.199 | 1.000 | 0.000 | 1.000 | 1.000 |
| 2 | A3a targeted leaf edit | 0.860 | 0.199 | 1.000 | 0.000 | 1.000 | 1.000 |
| 2 | **A3b targeted patch split** | **0.920** | **0.053** | **1.000** | **0.000** | **1.000** | **1.000** |
| 5 | A3b targeted patch split | 0.920 | 0.053 | 1.000 | 0.000 | 1.000 | 1.000 |

- **[V] A3b removes the forgetting entirely.** GICAP balanced accuracy is 0.9197 versus 0.9198 for the original, and FPR is 0.0532 versus 0.0532. On the new site it keeps A2's full gain (TCP Scan recall from 0.16 to 1.00, FPR from 0.159 to 0).
- **[V] Targeting alone (A3a) does not help.** The forgetting came from exactly the error leaves; separating the two sites inside those leaves is what fixes it.
- **[P] Requirements and caveats.**
  - A3b needs access to a sample of the original training data at adaptation time.
  - Its patches act as small "is this the new site?" rules. They should be checked on a later capture of the same site, and on a third site, before any real-world claim.
  - The same Gotham limits apply: emulated testbed, one edit device, one seed.

**Robustness check: leave-one-device-out.** Each of the 4 devices in turn supplied the site capture, and testing used the other 3 devices plus GICAP. Values are balanced accuracy at 2 min; 5 min was near-identical except where noted.

| Edit device (capture size, attacks) | A0 Gotham | A2 Gotham / GICAP | A3b Gotham / GICAP | A3b Gotham TCP Scan recall (A0) | A3b Gotham FPR (A0) |
|---|---|---|---|---|---|
| air-quality-1 (187, 150) | 0.760 | 0.830 / 0.920 | 0.831 / 0.920 | 0.115 (0.114) | 0.000 (0.141) |
| city-power-1 (10,173, 10,154) | 0.650 | 0.650 / 0.920 | 0.650 / 0.920 | 0.115 (0.116) | 0.218 (0.217) |
| combined-cycle-10 (7,034, 7,023) | 0.793 | **0.996** / 0.920 | 0.896 / 0.920 | **0.999** (0.166) | 0.207 (0.206) |
| domotic-monitor-1 (17,147, 17,074) | 0.757 | **1.000** / *0.860* | **1.000** / 0.920 | **1.000** (0.159) | 0.000 (0.159) |
| **Mean** | 0.740 | 0.869 / 0.905 | 0.844 / 0.920 | | |

Interpretation:
- **[V] A3b never harms the original site.** GICAP balanced accuracy is 0.9197–0.9198 for all 4 edit devices and both windows; the original is 0.9198. A2 forgets in one of the 4 cases (domotic: 0.860).
- **[V] The gain depends on what the capture contains.**
  - TCP Scan recall rises to about 1.0 only when the capture includes scan traffic (combined-cycle-10, domotic).
  - The city-power capture is almost all flooding, which the model already detects, so there is no gain.
  - The air-quality capture only removes false positives.
  - Plainly: **the edit teaches only what the short capture shows.** This matches the blog's limitation that an edit cannot add an ability that is not demonstrated.
- **[V] A2 versus A3b on false positives.** With the combined-cycle-10 capture, A2 also removes Gotham false positives (FPR 0.008); A3b does not (0.207). [U] A plausible cause is that A3b patches only *error* leaves found from the 11 benign capture flows, while the false positives come from benign traffic in scenarios absent from that capture.
- **[V] Threshold recalibration (A1) is unstable** when the capture has very few benign flows. With city-power and combined-cycle-10 it raises Gotham FPR to 0.41–0.44.
- **[V] Window length (2 versus 5 min) barely matters.** One exception: A2b with the combined-cycle-10 capture, where 5 min also cut FPR to 0.006.
- **Practical recommendation [P]:**
  - Use A3b as the default editor, because it gives gains without forgetting.
  - Make the short capture cover both normal traffic and every attack type of concern.
  - Report results per device, not as a single number.

## 5f. Post-hoc MLP baseline

**Model.** signed log1p, then StandardScaler (fit on train), then MLP with hidden layers 64-32 (ReLU), Adam, batch size 1024, early stopping (stopped after 8 epochs on unseen_capture). The minority class is randomly oversampled inside fit, on training rows only. Seed 42; same splits, subsample and metrics as all other models.

| Split | MLP PR-AUC | Forest PR-AUC | Dummy | MLP no-DNS/MQTT PR-AUC |
|---|---|---|---|---|
| random_row | 0.8349 | 0.8359 | 0.2051 | 0.8417 |
| unseen_capture | 0.9179 | 0.9187 | 0.0904 | 0.9311 |
| temporal_dec15 | **0.1779** | 0.5965 | 0.0651 | 0.4723 |

- **[V] The neural network does not beat the conventional models.**
  - On random_row and unseen_capture it sits at the same ceiling as every other model (within 0.001 of the forest).
  - On temporal_dec15 (cross-family) it is clearly worse than forest, logreg (0.461) and HGB (0.319); only the single tree is lower (0.096).
  - Per-category temporal recall: Nmap 0.006, SQLi 0.032, Brute 0.314.
  - This supports the earlier conclusion that the limit is the features and labels, not model capacity.
- The saved model is `cache/models/mlp_unseen_capture_seed42.joblib`. The refit reproduced PR-AUC 0.9179 exactly.

## 5g. MLP weight editing (output layer), leave-one-device-out

**Method.** Same protocol as the forest LODO (4 edit devices × 2- and 5-minute windows). Only the MLP's **output-layer weights (32 weights + bias)** are rewritten; all hidden layers are unchanged. Before editing, the code checks that the manual hidden-layer forward pass reproduces the MLP's own predictions. The new weights come from an L2 logistic fit (C = 1.0, fixed in advance) on the last-hidden-layer activations.

| Arm | Weights fitted on |
|---|---|
| M-A0 | — (original MLP) |
| M-A1 | — (threshold changed only) |
| M-A2 | Capture only |
| M-A3 | Capture + GICAP training sample, 50/50 weight, each class-balanced |

**MLP on Gotham before any edit (pooled over all 4 devices).**
- Balanced accuracy 0.644, FPR 0.565.
- Different error profile from the forest:
  - TCP Scan recall is 0.70 (forest 0.13).
  - Telnet Brute Force recall is 0.01 (forest 0.98).

**Results** (balanced accuracy, mean over the 4 edit devices):

| Arm | Window | GICAP | Gotham | Gotham twin-free |
|---|---|---|---|---|
| M-A0 original | — | 0.920 | 0.647 | 0.661 |
| M-A1 threshold | 2 | 0.922 | 0.746 | 0.702 |
| M-A2 output layer, capture only | 2 | **0.645** | 0.830 | 0.831 |
| **M-A3 output layer, capture + rehearsal** | 2 | 0.914 | **0.910** | **0.869** |
| M-A3 | 5 | 0.913 | 0.911 | 0.869 |
| *Forest A3b patch split (for comparison)* | 2 | *0.920* | *0.844* | *0.810* |

Interpretation:
- **[V] Rewriting the output layer from the capture alone (M-A2) causes severe forgetting.** GICAP balanced accuracy falls to about 0.645. This is the neural analogue of A4 and A2.
- **[V] Rehearsal (M-A3) keeps most of the original performance.** GICAP is 0.913–0.914 versus 0.920. Small forgetting remains: with the air-quality capture, GICAP FPR rises to 0.12–0.13.
- **[V] On the new site, M-A3 gives the largest and most uniform gain.** Gotham balanced accuracy rises from 0.647 to 0.910, and every edit device improves (0.81–0.96), including city-power, where the forest edits gained nothing. Most of the gain comes from false positives dropping (Gotham FPR from 0.49–0.62 to 0.01–0.02).
  - [P] The output layer is a global linear readout, so one rewrite shifts every input. The forest patches are local to error leaves and only change what the capture shows.
- **[V] Trade-off between the two editors.**
  - Forest A3b: zero forgetting (GICAP 0.9197), smaller and capture-dependent gain (Gotham 0.844).
  - MLP M-A3: larger gain (0.910), small forgetting (GICAP −0.006 on average, worse for one device).
- **[V] Neither editor reliably adds TCP Scan detection that is absent from the capture.**
  - MLP M-A3 TCP Scan recall ends at 0.39–0.86, depending on the capture.
  - With the city-power capture it falls from 0.71 to 0.39. Rewriting the readout to fix false positives can cost recall on attack types missing from the capture.

## 5h. Curiosity PoC: weight-programming a small open-source LLM (exploratory, post-hoc)

**Setup**
- Model: Qwen2.5-0.5B-Instruct on a Colab T4 GPU, with the LLM body frozen.
- Prompt: each flow becomes a chat prompt listing 14 Tier 1 statistics, followed by "Is this network flow an attack or benign?".
- **Weight program:** only the two output-head rows for the tokens "attack" and "benign" are rewritten, in closed form. The rows are set so that logit(attack) − logit(benign) = w·h, where w comes from an L2 logistic probe (C = 1.0, no intercept) on the last-token hidden state h.
  - The program is 2 × 896 = 1,792 numbers. The output head was untied from the input embeddings before editing.
  - An in-model check confirmed the edited LLM reproduces w·h (correlation 1.00000, max abs diff 0.015).
- Samples were fixed in advance:
  - GICAP train: 4,000 flows, class-balanced.
  - GICAP test: 5,000 flows from unseen_capture test.
  - Gotham capture: the domotic 2-min window (all benign flows + 2,000 attack flows).
  - Gotham test: 5,000 flows from the other 3 devices.
- Threshold 0.5.

| Model | GICAP ROC-AUC | GICAP bal. acc | GICAP FPR | Gotham ROC-AUC | Gotham bal. acc | Gotham FPR | Gotham TCP Scan rec. |
|---|---|---|---|---|---|---|---|
| L0 LLM zero-shot | 0.441 | 0.500 | 0.000 | 0.993 | 0.500 | 0.000 | 0.000 |
| L1 LLM "expert" head (GICAP flows) | 0.831 | 0.836 | 0.062 | 0.416 | 0.294 | 0.818 | 0.053 |
| L2 LLM site-adapted head (GICAP + capture) | 0.729 | 0.743 | 0.283 | 1.000 | 0.854 | 0.000 | 0.856 |
| Forest A0 (same samples) | 0.959 | 0.918 | 0.050 | 0.887 | 0.760 | 0.157 | 0.154 |

Interpretation:
- **[V] Zero-shot, the LLM labels every flow "benign"** (recall 0). On GICAP its ranking is worse than chance (ROC-AUC 0.441).
  - On Gotham, its zero-shot ranking is high (ROC-AUC 0.993). [P] Gotham's flood and scan flows (many SYN packets, no reply) may resemble textbook attack descriptions. This is not tested further, and the Gotham sample is 89% attack.
- **[V] With the expert head (L1), the LLM learns GICAP only partly**: balanced accuracy 0.836 versus 0.918 for the forest. It does not transfer to Gotham at all (ROC-AUC 0.416).
- **[V] Site adaptation (L2) makes the new site work but forgets the old one.** Gotham balanced accuracy is 0.854, but GICAP falls from 0.836 to 0.743 (FPR 0.28). Compare forest A3b (0.844 / 0.920) and MLP M-A3 (0.910 / 0.913).
- **Conclusion [P]:** for numeric flow features, a weight-programmed LLM is worse than the conventional models on the original data, needs a GPU, and is heavier to run on-prem. Its only distinctive signal is the zero-shot ranking on Gotham, a curiosity for future work, not a detector.
- **Limits:** 1 seed, small samples, 14 of 57 features in the prompt, one prompt wording, one 0.5B model.

## 6. Model selection

**Selected model: Random Forest.** It was the pre-declared primary model, and it is also overall best:
- It is tied for top on random_row and unseen_capture (within 0.0005 of hgb).
- It has the best temporal PR-AUC (0.597) and the best temporal no-DNS/MQTT PR-AUC (0.912).

Caveat for the report: the comparison uses test results, so the ranking is descriptive. It is not a tuned selection.

## 7. Deviations from protocol DRAFT-0.1 (all reported)

| # | Deviation | Type |
|---|---|---|
| D1 | Forest and tree use 3 seeds (42, 7, 13). The protocol planned 5. logreg and hgb use 1 seed. | resource |
| D2 | Training subsample of 500k rows (`TRAIN_CAP`) | resource |
| D3 | Forest reduced to 60 trees, max_samples 0.5, for Colab memory | resource |
| D4 | HistGradientBoosting added after Step 3 results | **post-hoc** |
| D5 | Tier 1+2 sensitivity model run skipped (Step 1d oracle gain ≈ 0) | **post-hoc** |
| D6 | Amendment A1 reporting rules adopted (Mashiur waived team approval) | **post-hoc** |
| D7 | No IP-only probe (IPs are not in the cache). No group bootstrap. Run records are CSV rows, not schema-validated JSON. | scope |
| D8 | One split draw per split. No repeated capture-split draws. | scope |

## 8. Limitations

- **Terminology.** Captures are hourly chunks, not experimental sessions. We use "unseen-capture", not "session-separated", until the dataset authors confirm a session definition (E10).
- **Temporal split.** Pure time generalization is **not supported** by this dataset: the cutoff also separates attack families. temporal_dec15 is reported as cross-family evaluation under a temporal cutoff.
- **Duplicates.** 92.3% of rows have an identical Tier 1 twin, and 911 duplicate groups hold both labels. This caps achievable recall and precision.
- **Label definition [U].** Label 1 is narrower than "attacker IP + attack window", especially for DNS, MQTT and Nmap. The rule is unknown.
- **Prevalence.** PR-AUC and precision depend on prevalence, so always compare against the dummy value.
- **Statistics.** No confidence intervals or significance tests were computed.
- **External validation is limited.**
  - The UBU NFStream dataset (DOI 10.71486/vcgm-fe66) was unreachable.
  - A partial external check was done on Gotham Dataset 2025 instead (section 5d). It is not a 2026 or Q1 dataset.
