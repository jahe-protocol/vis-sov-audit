# vis-sov-audit — 视觉流隐私合规红队体检工具包 / Visual Sovereignty Compliance Audit CLI

[![License](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-green.svg)](#quick-start)
[![Scope](https://img.shields.io/badge/Scope-Audit%20Probes%20Only-orange.svg)](#scope-boundary)

> **5 分钟在本地跑出你现有视觉脱敏 / 视频流 / AI 匿名化系统的四大致命合规暗漏报告。**
> **Uncover 4 silent, fatal compliance vulnerabilities in your video redaction, transcoding, feature-splitting, and generative anonymization pipelines in 5 minutes — 100% locally.**

---

## 为什么现有视觉脱敏与合规工具在生产中 100% 存在暗漏？ / The 4 Silent Compliance Leaks

| # | 合规暗漏 / Vulnerability | 行业盲区 / Blind Spot | 对应探针 / Audit Probe |
|---|---|---|---|
| **1** | **编码器 DPB 跨帧纹理污染** *(Codec DPB Cross-Frame Leak)* | 像素打了模糊/马赛克，但只要 1 帧漏检或滞后让原脸进入 H.264/H.265/AV1 解码参考帧缓存（DPB），后续数十帧 P/B 帧会通过 `Inter/Skip/Merge` 运动矢量（MV）把清晰原脸持续“搬运”出域。 | `probes/probe_dpb_leak.py` |
| **2** | **异构转码签名归零** *(Transcode Metadata/C2PA Strip)* | C2PA / JUMBF / 传统密码签名与 SEI 扩展在真实 `H.264 ↔ H.265 / AV1` 异构转码与 GOP 变更后存活率直降 **0.0%**，跨域交割瞬间丧失法律与合规自证能力。 | `probes/probe_transcode.py` |
| **3** | **辅助数据与中间特征身份侧信道** *(Helper-Data & Feature Side-Channel)* | 抗有损纠错码伴随式（Syndrome）、模糊提取器 Helper Data、LSH 纠偏位或端云分割中间特征张量若未在掩码区严格清零/解耦，仅靠 5 折线性/MLP 探针即可将身份追踪 **AUC 拉高至 > 0.98**。 | `probes/probe_sidechannel.py` |
| **4** | **生成式换脸误判与掉包盲区** *(Generative Swap False Rejection & Swap Attack)* | 面对清晰生成式 AI 换脸/换车牌，传统模糊度/高频能量衰减审计产生 **100% 误判**；而缺乏柯西-施瓦茨载荷联锁的证明包会被“真证明配未换脸原图”轻松掉包击穿。 | `probes/probe_genswap_audit.py` |

---

## 3 行命令跑完本地红队体检 / 3-Line Quick Start

```bash
# 1. 安装轻量依赖（需本机已安装 ffmpeg）
pip install -r requirements.txt

# 2. 一键生成 100% 合成零隐私风险测试向量（工厂监控模拟流 + 虚拟人脸换脸对照 + 特征侧信道张量）
python samples/generate_samples.py

# 3. 运行全套四大探针并自动生成一页红绿警报 HTML 体检报告（可直接转发给 CTO / 法务）
python cli.py run --input samples/synthetic_factory.mp4 --mode all --out report_audit.html
```

也可以指定企业自有脱敏视频或特征张量（`.npy` / `.npz`）进行定向体检：

```bash
# 仅扫描 H.264/H.265/AV1 编码器 DPB 跨帧污染
python cli.py run --input your_redacted_video.mp4 --mode dpb --roi 224,96,368,256

# 仅扫描真实跨编码器转码下的 C2PA/JUMBF/SEI 存活率
python cli.py run --input your_signed_video.mp4 --mode transcode

# 仅审计导出的辅助数据/中间特征张量 (.npy/.npz) 是否存在身份侧信道
python cli.py run --input samples/synthetic_sidechannel.npz --mode sidechannel

# 仅审计生成式换脸场景下的传统模糊检测误判率与掉包抗性
python cli.py run --input samples/synthetic_faceswap.mp4 --mode genswap
```

---

## 仓库结构 / Repository Layout

```text
vis-sov-audit/
├── README.md                    # 中英双语说明与 3 行快速体检命令
├── LICENSE                      # Apache-2.0（仅限体检工具与合成素材）
├── cli.py                       # 主入口：vis-audit run --input video.mp4 --mode all
├── probes/                      # 【只做检测/红队攻击，绝不含专利修复/证明核心】
│   ├── probe_dpb_leak.py        # 探针1：解析 H.264/H.265/AV1 的 MV 与 DPB 参考帧污染占比
│   ├── probe_transcode.py       # 探针2：FFmpeg 异构转码 + GOP 变更，检测 C2PA/JUMBF/SEI 存活率
│   ├── probe_sidechannel.py     # 探针3：对企业导出辅助数据/特征张量跑 5 折线性/MLP 身份 AUC
│   └── probe_genswap_audit.py   # 探针4：测试传统模糊审计对诚实换脸的误判率及原图掉包抗性
├── samples/                     # 【100% 程序化合成素材，零真实人脸/零隐私/零版权隐患】
│   ├── generate_samples.py      # 一键本地生成全套测试视频与张量
│   ├── synthetic_factory.mp4    # 合成工厂/移动目标视频（模拟脱敏后 DPB 跨帧泄露）
│   └── synthetic_faceswap.mp4   # 合成虚拟人脸 + 诚实换脸对照视频
├── spec/                        # 【公开线缆协议与合规评分标准】
│   ├── WIRE_FORMAT_v1.md        # Annex-B SEI / MP4 JUMBF uuid / P3VP / 928 B 密码包字段偏移规范
│   └── AUDIT_RUBRIC.md          # 四项红/黄/绿灯合规阈值定义
└── reporter/
    └── make_html_report.py      # 自动生成《视频流隐私合规红队体检报告.html》
```

---

## 开源边界声明 / Scope Boundary

本仓库遵循 **Apache-2.0** 协议，**仅包含合规检测探针、合成测试向量生成脚本、公开线缆格式文档与报告渲染器**。

本仓库**不包含**任何生产级修复引擎或专有算法核心（如压缩域受限帧内刷新/DPB 正向阻断重写器、斜向擦除草图构造与 Mamba/ConvNeXt 门控解耦模型、多跳策略格与 BCH/RS 发端引擎、Ed25519+Bulletproofs IPA 高效证明器）。如需企业级闭源黑盒验证二进制（`sov-verify` / `dpb-gate`）或 POC 评估，请参阅 [spec/WIRE_FORMAT_v1.md](spec/WIRE_FORMAT_v1.md) 与 [spec/AUDIT_RUBRIC.md](spec/AUDIT_RUBRIC.md)。
