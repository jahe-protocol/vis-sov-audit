#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vis-sov-audit CLI — Multi-Jurisdiction Visual Privacy & Compliance Verification Package.

Supports legal verification profiles across jurisdictions:
  --jurisdiction eu   : EU AI Act (Art. 50) + GDPR (Art. 25, Recital 26)
  --jurisdiction cn   : China PIPL (Art. 51/73) + Data Security Law + Data Assetization (数据资产入表)
  --jurisdiction us   : US BIPA + CCPA/CPRA + NIST AI RMF
  --jurisdiction all  : Global 4-probe compliance baseline (default)

Usage:
  python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction eu --out report_eu.html
  python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction cn --out report_cn.html
  python cli.py run --input samples/synthetic_factory.mp4 --jurisdiction us --out report_us.html
  python cli.py run --input samples/synthetic_factory.mp4 --mode all --out report_all.html
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from probes.probe_dpb_leak import run_probe_dpb_leak
from probes.probe_transcode import run_probe_transcode
from probes.probe_sidechannel import run_probe_sidechannel
from probes.probe_genswap_audit import run_probe_genswap_audit
from reporter.make_html_report import generate_html_report


JURISDICTION_PROFILES: dict[str, dict[str, Any]] = {
    "eu": {
        "name": "EU — GDPR (Art. 25, Recital 26) & EU AI Act (Art. 50)",
        "probes": ["transcode", "genswap", "sidechannel"],
        "clauses": {
            "probe_transcode": "EU AI Act Art. 50 (Machine-Readable Provenance & Transcode Resilience)",
            "probe_genswap_audit": "EU AI Act Art. 50 + GDPR Art. 25 (Verifiable Clear Generative Anonymization)",
            "probe_sidechannel": "GDPR Recital 26 (Singling-Out / Linkability Side-Channel Test)",
            "probe_dpb_leak": "GDPR Art. 25 (Data Protection by Design & Irreversible Anonymization)",
        },
    },
    "cn": {
        "name": "China — PIPL (Art. 51/73) · 数据安全法 · 财政部数据资源入表合规确权",
        "probes": ["dpb", "sidechannel", "transcode"],
        "clauses": {
            "probe_dpb_leak": "PIPL 第51条(防泄露措施) / 第73条(匿名化不可复原) / 数据资产入表底稿核验",
            "probe_sidechannel": "PIPL 第73条(无法识别特定自然人且不能复原) / 数据出境安全评估",
            "probe_transcode": "《生成式人工智能服务管理暂行办法》内容标识跨转码留存核验",
            "probe_genswap_audit": "人脸识别安全管理规定清晰匿名化防掉包核验",
        },
    },
    "us": {
        "name": "US — Illinois BIPA · California CCPA/CPRA · NIST AI RMF",
        "probes": ["dpb", "sidechannel", "genswap"],
        "clauses": {
            "probe_dpb_leak": "Illinois BIPA §15(e) (Reasonable Standard of Care for Biometrics)",
            "probe_sidechannel": "CPRA §1798.140(m) (De-identification Non-Reidentifiability Standard)",
            "probe_genswap_audit": "NIST AI RMF + BIPA Biometric De-identification Swap Resistance",
            "probe_transcode": "NIST AI RMF Content Provenance & Authenticity",
        },
    },
    "all": {
        "name": "Global Multi-Jurisdiction Baseline (EU GDPR/AI Act · China PIPL · US BIPA/CPRA)",
        "probes": ["dpb", "transcode", "sidechannel", "genswap"],
        "clauses": {
            "probe_dpb_leak": "GDPR Art. 25 | China PIPL Art. 51/73 & 数据入表 | US BIPA §15(e)",
            "probe_transcode": "EU AI Act Art. 50 | China AIGC 标识留存 | NIST AI RMF",
            "probe_sidechannel": "GDPR Recital 26 | China PIPL Art. 73(4) | US CPRA §1798.140(m)",
            "probe_genswap_audit": "EU AI Act Art. 50 | China 人脸匿名化核验 | US BIPA / NIST AI RMF",
        },
    },
}


def _ensure_samples_exist() -> Path:
    samples_dir = ROOT_DIR / "samples"
    factory_mp4 = samples_dir / "synthetic_factory.mp4"
    faceswap_mp4 = samples_dir / "synthetic_faceswap.mp4"
    side_npz = samples_dir / "synthetic_sidechannel.npz"
    if not (factory_mp4.exists() and faceswap_mp4.exists() and side_npz.exists()):
        from samples.generate_samples import main as gen_samples
        gen_samples()
    return samples_dir


def cmd_run(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    mode = args.mode.lower()
    jurisdiction = args.jurisdiction.lower()
    profile = JURISDICTION_PROFILES[jurisdiction]

    roi_tuple = tuple(int(v) for v in args.roi.split(",")) if args.roi else None
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]

    # Determine probe list: explicit single probe mode overrides jurisdiction bundle
    if mode == "all":
        probe_list = list(profile["probes"])
    else:
        probe_list = [mode]

    samples_dir = _ensure_samples_exist()
    video_in = (
        input_path
        if input_path.exists() and input_path.suffix.lower() in {".mp4", ".h264", ".h265", ".mkv", ".mov"}
        else samples_dir / "synthetic_factory.mp4"
    )
    side_in = (
        Path(args.tensor)
        if args.tensor
        else (input_path if input_path.exists() and input_path.suffix.lower() in {".npy", ".npz"} else samples_dir / "synthetic_sidechannel.npz")
    )
    swap_in = (
        Path(args.faceswap)
        if args.faceswap
        else (input_path if mode == "genswap" and input_path.exists() else samples_dir / "synthetic_faceswap.mp4")
    )

    results: list[dict[str, Any]] = []
    total = len(probe_list)
    for idx, pname in enumerate(probe_list, 1):
        if pname == "dpb":
            print(f"[{idx}/{total}] Running Probe (DPB Cross-Frame Leak) on {video_in.name} ...")
            res = run_probe_dpb_leak(video_in, roi=roi_tuple, fault_frame=args.fault_frame)
        elif pname == "transcode":
            print(f"[{idx}/{total}] Running Probe (Cross-Codec Transcode Survival) on {video_in.name} ...")
            res = run_probe_transcode(video_in, targets=targets)
        elif pname == "sidechannel":
            print(f"[{idx}/{total}] Running Probe (Helper/Feature Side-Channel AUC) on {side_in.name} ...")
            res = run_probe_sidechannel(side_in, labels_path=args.labels, array_key=args.key)
        elif pname == "genswap":
            print(f"[{idx}/{total}] Running Probe (Generative Swap Audit & Swap Attack) on {swap_in.name} ...")
            res = run_probe_genswap_audit(swap_in)
        else:
            raise ValueError(f"Unknown probe: {pname}")

        res["jurisdiction"] = jurisdiction.upper()
        res["legal_clause"] = profile["clauses"].get(res["probe"], "")
        results.append(res)

    print("\n" + "=" * 84)
    print(f"  VIS-SOV-AUDIT :: COMPLIANCE VERIFICATION SUMMARY [{jurisdiction.upper()}]")
    print(f"  Profile: {profile['name']}")
    print("=" * 84)
    any_red = False
    for r in results:
        st = r["status"]
        if st == "RED":
            any_red = True
        print(f"  [{st:<6}] {r['probe']:<20} -> {r['summary']}")
        if r.get("legal_clause"):
            print(f"           Legal Mapping       : {r['legal_clause']}")
    print("=" * 84)

    if args.json_out:
        payload = {
            "jurisdiction": jurisdiction.upper(),
            "profile_name": profile["name"],
            "results": results,
        }
        Path(args.json_out).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[+] JSON verification evidence saved: {args.json_out}")

    if args.out:
        out_html = generate_html_report(
            results,
            args.out,
            target_label=str(input_path),
            jurisdiction_name=profile["name"],
        )
        print(f"[+] HTML verification report saved: {out_html.resolve()}")

    return 2 if any_red else 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="vis-audit",
        description="vis-sov-audit: Open-Source Multi-Jurisdiction Visual Compliance Verification CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run jurisdiction-specific or individual compliance verification probes")
    p_run.add_argument("--input", required=True, help="Input video (.mp4/.h264) or tensor (.npy/.npz)")
    p_run.add_argument(
        "--jurisdiction",
        default="all",
        choices=["all", "eu", "cn", "us"],
        help="Legal compliance profile: eu (GDPR/AI Act), cn (PIPL/Data Assetization), us (BIPA/CPRA), all (default)",
    )
    p_run.add_argument(
        "--mode",
        default="all",
        choices=["all", "dpb", "transcode", "sidechannel", "genswap"],
        help="Run all probes in the selected jurisdiction profile (default: all) or a single probe",
    )
    p_run.add_argument("--roi", default=None, help="Optional sensitive ROI x1,y1,x2,y2 for DPB probe")
    p_run.add_argument("--fault-frame", type=int, default=None, help="Optional fault seed frame index t0 for DPB probe")
    p_run.add_argument("--targets", default="h265,h264", help="Target codecs for transcode probe (e.g. h265,h264,av1)")
    p_run.add_argument("--tensor", default=None, help="Optional .npz/.npy path for sidechannel probe")
    p_run.add_argument("--labels", default=None, help="Optional .npy labels path for sidechannel probe")
    p_run.add_argument("--key", default="X", help="Array key in .npz for sidechannel probe (default: X)")
    p_run.add_argument("--faceswap", default=None, help="Optional faceswap video path for genswap probe")
    p_run.add_argument("--out", default="视频流隐私合规红队体检报告.html", help="Output HTML report path")
    p_run.add_argument("--json-out", default=None, help="Optional JSON evidence output path")

    args = parser.parse_args()
    if args.command == "run":
        rc = cmd_run(args)
        sys.exit(rc)


if __name__ == "__main__":
    main()
