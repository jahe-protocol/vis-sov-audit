# Visual Privacy & Compliance Red-Team Audit Rubric (v1.0)

This document defines the open **Green / Yellow / Red** compliance thresholds used by `vis-sov-audit` across all four audit probes.

---

## Summary Threshold Matrix

| Probe | Compliance Dimension | Key Metric | 🟢 GREEN (Pass) | 🟡 YELLOW (Warning) | 🔴 RED (Critical Fail) |
|---|---|---|---:|---:|---:|
| **Probe 1 (`dpb`)** | Codec DPB Cross-Frame Texture Contamination | Contaminated Inter/Skip/Merge blocks referencing unredacted/sensitive ROI across GOP | `0.0%` (`0` blocks) | `> 0.0%` and `<= 2.0%` | `> 2.0%` (e.g. `100%` frame leak) |
| **Probe 2 (`transcode`)** | Cross-Codec Metadata / Signature Survival | Survival rate of C2PA / JUMBF / SEI manifest after `H.264 ↔ H.265 / AV1` + GOP change | `>= 98.0%` | `80.0% – 97.9%` | `< 80.0%` (standard C2PA = `0.0%`) |
| **Probe 3 (`sidechannel`)** | Helper Data / Feature Tensor Identity Side-Channel | 5-Fold Stratified Linear / MLP Identity Probe `ROC-AUC` | `<= 0.55` (chance ≈ `0.50`) | `0.55 – 0.65` | `> 0.65` (unzeroed helpers > `0.95`) |
| **Probe 4 (`genswap`)** | Generative Anonymization Audit Compatibility & Swap Resistance | (a) Traditional blur audit false-rejection on honest swap; (b) Naive proof + original-image swap detection | False-Reject `<= 5.0%` AND Swap-Attack Blocked `100%` | False-Reject `5.1% – 20.0%` | False-Reject `> 20.0%` (blur audit = `100%`) OR Swap-Attack Unblocked |

---

## Overall Verdict Aggregation

- **🔴 CRITICAL NON-COMPLIANT (`RED`)**: Any single probe triggers `RED`. Immediate engineering remediation required before EU AI Act / GDPR / China Data Assetization (数据资产入表) delivery.
- **🟡 CONDITIONAL RISK (`YELLOW`)**: Zero `RED` probes, at least one `YELLOW` probe. Requires boundary hardening and continuous monitoring.
- **🟢 COMPLIANT (`GREEN`)**: All executed probes report `GREEN`.

---

## Probe-Specific Methodology

1. **Probe 1 (`probe_dpb_leak.py`)**:
   - Uses `libavcodec` (`PyAV` with `flags2=+export_mvs`, `skip_idct=all`, `skip_loop_filter=all`) to inspect real motion vectors (`src_x, src_y -> dst_x, dst_y`, `L0/L1` reference direction) on a `16×16` macroblock grid.
   - Seeds sensitive ROI at any fault/lag frame $t_0$ (or tracks all cross-frame MVs entering/leaving the redaction zone) and propagates directed contamination edges across the GOP.
   - Reports contaminated frame ratio, contaminated block count, and outside-ROI texture bleed.

2. **Probe 2 (`probe_transcode.py`)**:
   - Injects a standards-compliant C2PA-style ISO-BMFF `uuid/jumb` manifest box and Annex-B SEI marker into the input stream.
   - Runs real `FFmpeg` heterogeneous transcoding (`H.264 -> H.265`, `H.264 -> AV1` or `H.265 -> H.264`) with GOP structure modification (`-g 30 -> -g 60`).
   - Re-parses the transcoded container and bitstream to measure exact manifest survival rate.

3. **Probe 3 (`probe_sidechannel.py`)**:
   - Accepts exported `.npy` or `.npz` arrays containing helper data, syndrome bits, or intermediate split-inference feature vectors paired with identity labels.
   - Runs 5-fold stratified cross-validation using both `LogisticRegression` (linear probe) and `MLPClassifier` (non-linear probe) to compute macro-average One-vs-Rest `ROC-AUC`.
   - Any `AUC > 0.65` proves sensitive identity remains reconstructible or linkable from auxiliary data alone.

4. **Probe 4 (`probe_genswap_audit.py`)**:
   - Evaluates a standard Laplacian-variance / high-frequency energy attenuation auditor on clear generative face-swap frames (`honest_swap`) vs. blurred frames, measuring the **Honest Swap False Rejection Rate**.
   - Simulates a **Commitment-Payload Separation Swap Attack** (attaching a valid proof/metadata bundle from an honest swap to the unredacted original face) and measures whether the target pipeline enforces an embedding-drift bound (e.g. Cauchy-Schwarz `||u2_hat - u2||_2 <= 0.57`).
