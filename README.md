# vis-sov-audit — 跨法域视觉隐私合规技术验证包 / Multi-Jurisdiction Visual Compliance Verification Package

[![License](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-green.svg)](#quick-start)
[![Scope](https://img.shields.io/badge/Scope-Verification%20Package%20Only-orange.svg)](#scope-boundary)

- **Official Website (Global)**: https://jahe-protocol.github.io/
- **官方中文直达 (Chinese)**: https://jahe-protocol.github.io/?lang=zh
- **Architecture Status**: Companion open-source verifier for the **JAHE** patent-pending zero-original-image visual compliance stack (7 CNIPA invention applications filed `2026-12-17`: `CN2026120653554`, `CN202612065354X`, `CN2026120653535`, `CN2026120653465`, `CN2026120653501`, `CN2026120653499`, `CN2026120653484`).

> **针对欧盟（EU AI Act / GDPR）、中国（PIPL / 数据安全法 / 数据资产入表）与美国（BIPA / CCPA-CPRA / NIST AI RMF）不同法律要求，5 分钟在本地跑出视觉脱敏、转码、特征切分与生成式匿名化管线的技术合规验证报告。**
> **A pure local technical verification package mapping codec, transcoding, side-channel, and generative-anonymization measurements directly to EU, China, and US statutory requirements.**

---

## 按法域法律需求一键验证 / Jurisdiction Verification Profiles

详见 [spec/JURISDICTION_PROFILES.md](spec/JURISDICTION_PROFILES.md)：

| 法域参数 / Profile | 对应法律与监管框架 / Legal Framework | 自动执行探针 / Probes | 核心合规验证目标 / Verification Focus |
|---|---|---|---|
| `--jurisdiction eu` | **EU GDPR** (Art. 25, Recital 26) · **EU AI Act** (Art. 50) | `transcode`, `genswap`, `sidechannel` | 跨编码器转码后的 C2PA/JUMBF 标识存活率、清晰生成式换脸的误判与防掉包抗性、辅助数据非关联性（`AUC <= 0.55`） |
| `--jurisdiction cn` | **《个人信息保护法》PIPL** (第51/73条) · **《数据安全法》** · **财政部数据资源入表暂行规定** | `dpb`, `sidechannel`, `transcode` | 编码器 DPB 跨帧纹理零泄露（`0.0%`）、特征/辅助数据不可复原验证、输出可交付会计师/律所/数交所的 JSON+HTML 验证底稿 |
| `--jurisdiction us` | **Illinois BIPA** (§15) · **CCPA/CPRA** (§1798.140) · **NIST AI RMF** | `dpb`, `sidechannel`, `genswap` | 生物特征防参考帧/特征张量还原验证、生成式去标识防掉包抗性 |
| `--jurisdiction all` | **全球多法域全量基线** (`EU + CN + US`) | `dpb`, `transcode`, `sidechannel`, `genswap` | 一次性跑完四项技术合规验证并输出跨法域条款映射报告 |

---

## 3 行命令跑完本地验证 / 3-Line Quick Start

```bash
# 1. 安装轻量依赖（需本机已安装 ffmpeg）
pip install -r requirements.txt

# 2. 生成 100% 合成零隐私风险测试向量（工厂模拟流 + 虚拟人脸对照 + 侧信道张量）
python samples/generate_samples.py

# 3. 按目标法域运行验证包并生成带法律条款映射的 HTML/JSON 验证报告
python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction eu  --out report_eu.html
python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction cn  --out report_cn.html
python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction us  --out report_us.html
python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction all --out report_all.html --json-out evidence.json
```

---

## 仓库结构 / Repository Layout

```text
vis-sov-audit/
├── README.md                    # 中英双语说明与跨法域验证命令
├── LICENSE                      # Apache-2.0（仅限验证工具与合成素材）
├── SECURITY.md                  # 100% 本地执行与零真实人脸声明
├── cli.py                       # 主入口：vis-audit run --input video.mp4 --jurisdiction eu|cn|us|all
├── probes/                      # 【纯检测/验证探针，绝不含专有修复/证明核心】
│   ├── probe_dpb_leak.py        # 探针1：解析 H.264/H.265/AV1 的 MV 与 DPB 跨帧参考污染
│   ├── probe_transcode.py       # 探针2：FFmpeg 异构转码 + GOP 变更，检测 C2PA/JUMBF/SEI 存活率
│   ├── probe_sidechannel.py     # 探针3：对导出的辅助数据/特征张量跑 5 折线性/MLP 身份 AUC
│   └── probe_genswap_audit.py   # 探针4：测试传统模糊审计对诚实换脸的误判率及原图掉包漂移
├── samples/                     # 【100% 程序化合成素材，零真实人脸/零隐私/零版权风险】
│   ├── generate_samples.py      # 一键本地生成测试向量
│   ├── synthetic_factory.mp4    # 合成工厂监控流（模拟脱敏后 DPB 跨帧泄露）
│   └── synthetic_faceswap.mp4   # 合成虚拟人脸 + 诚实换脸对照流
├── spec/                        # 【公开协议线缆规范、法域映射与评分标准】
│   ├── JURISDICTION_PROFILES.md # EU / CN / US 法律条款与技术探针映射规范
│   ├── WIRE_FORMAT_v1.md        # Annex-B SEI / MP4 JUMBF uuid / P3VP / 928 B 密码包字段偏移规范
│   └── AUDIT_RUBRIC.md          # 四项红/黄/绿灯合规阈值定义
├── reporter/
│   └── make_html_report.py      # 生成带法域条款映射的《视频流隐私合规技术验证报告.html》
└── tests/
    └── test_smoke.py            # 自动化冒烟测试
```

---

## 开源边界声明 / Scope Boundary

本仓库遵循 **Apache-2.0** 协议，**仅为跨法域视觉隐私合规技术验证包（检测探针、合成向量、公开线缆格式、法域条款映射与验证报告器）**。不包含任何专有修复引擎、DPB 重写器、斜向擦除/Mamba/ConvNeXt 解耦模型、BCH/RS 发端引擎或 Bulletproofs IPA 证明器。
