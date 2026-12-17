# Multi-Jurisdiction Legal Compliance Verification Profiles (`vis-sov-audit`)

`vis-sov-audit` is a pure **technical compliance verification package** (验证包). It maps concrete codec, metadata, side-channel, and generative-anonymization measurements directly to statutory obligations across major jurisdictions.

---

## Profile Matrix (`--jurisdiction eu | cn | us | all`)

| Profile | Target Legal / Regulatory Framework | Executed Probes | Key Statutory Verification Objective |
|---|---|---|---|
| **`eu`** | **EU GDPR** (Art. 5, Art. 25, Recital 26) · **EU AI Act** (Art. 50 Provenance & Labeling) | `transcode`, `genswap`, `sidechannel` | Verify provenance survival across real video transcoding (`C2PA/JUMBF`), prevent false rejection or payload-swap bypass in clear generative anonymization, and prove non-linkable helper/feature data (`AUC <= 0.55`). |
| **`cn`** | **《个人信息保护法》PIPL** (Art. 51, Art. 73 不可复原匿名化) · **《数据安全法》** · **财政部《企业数据资源相关会计处理暂行规定》**（数据资产入表） | `dpb`, `sidechannel`, `transcode` | Verify zero codec-level DPB cross-frame texture leakage (`0.0%`), zero identity side-channel in auxiliary/feature tensors (`AUC <= 0.55`), and export auditable JSON/HTML verification evidence for CPA / legal / data-exchange workpapers. |
| **`us`** | **Illinois BIPA** (Biometric Identifier Protection) · **California CCPA/CPRA** · **NIST AI RMF** | `dpb`, `sidechannel`, `genswap` | Verify biometric identifiers cannot be reconstructed from video reference buffers (DPB) or split-inference feature tensors (`AUC <= 0.55`), and verify generative de-identification swap resistance. |
| **`all`** | **Global Multi-Jurisdiction Baseline** (`EU + CN + US`) | `dpb`, `transcode`, `sidechannel`, `genswap` | Complete 4-probe technical compliance verification across all legal domains. |

---

## Clause-to-Probe Verification Mapping

| Technical Probe | Measured Failure Condition | EU Mapping | China (CN) Mapping | US Mapping |
|---|---|---|---|---|
| **`probe_dpb_leak`** | `contaminated_frame_ratio_pct > 2.0%` | GDPR Art. 25 (Data Protection by Design), Recital 26 (Irreversible Anonymization) | PIPL Art. 51 (防泄露技术措施), Art. 73(4) (匿名化不可复原), 数据资产入表合规确权 | BIPA §15(e) (Reasonable Standard of Care for Biometrics), CCPA §1798.100 |
| **`probe_transcode`** | `c2pa_survival_rate_pct < 80.0%` | EU AI Act Art. 50 (Machine-Readable Provenance & Tamper Resilience) | 《生成式人工智能服务管理暂行办法》内容标识留存要求 | NIST AI RMF (Provenance & Content Authenticity) |
| **`probe_sidechannel`** | `max_identity_auc > 0.65` | GDPR Recital 26 (Singling Out / Linkability Test) | PIPL Art. 73(4) (无法识别特定自然人且不能复原), 数据出境安全评估 | CPRA De-identification Standard (§1798.140(m)), BIPA |
| **`probe_genswap_audit`** | `honest_swap_false_rejection_pct > 20.0%` OR `swap_attack_l2_drift > 0.57` unblocked | EU AI Act Art. 50 + GDPR Art. 25 (Verifiable Generative Anonymization) | 《人脸识别技术应用安全管理规定》清晰匿名化核验 | NIST AI RMF + BIPA Biometric De-identification |
