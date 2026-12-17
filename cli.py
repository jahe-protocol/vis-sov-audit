#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vis-sov-audit CLI — Visual Sovereignty & Privacy Compliance Red-Team Audit Tool.

Usage:
  python cli.py run --input samples/synthetic_factory.mp4 --mode all
  python cli.py run --input video.mp4 --mode dpb --roi 224,96,368,256
  python cli.py run --input video.mp4 --mode transcode --targets h265,h264
  python cli.py run --input samples/synthetic_sidechannel.npz --mode sidechannel
  python cli.py run --input samples/synthetic_faceswap.mp4 --mode genswap
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from probes.probe_dpb_leak import run_probe_dpb_leak
from probes.probe_transcode import run_probe_transcode
from probes.probe_sidechannel import run_probe_sidechannel
from probes.probe_genswap_audit import run_probe_genswap_audit
from reporter.make_html_report import generate_html_report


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
    results = []

    roi_tuple = tuple(int(v) for v in args.roi.split(",")) if args.roi else None
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]

    if mode == "all":
        samples_dir = _ensure_samples_exist()
        video_in = input_path if input_path.exists() and input_path.suffix.lower() in {".mp4", ".h264", ".h265", ".mkv", ".mov"} else samples_dir / "synthetic_factory.mp4"
        side_in = Path(args.tensor) if args.tensor else samples_dir / "synthetic_sidechannel.npz"
        swap_in = Path(args.faceswap) if args.faceswap else samples_dir / "synthetic_faceswap.mp4"

        print(f"[1/4] Running Probe 1 (DPB Cross-Frame Leak) on {video_in.name} ...")
        results.append(run_probe_dpb_leak(video_in, roi=roi_tuple, fault_frame=args.fault_frame))

        print(f"[2/4] Running Probe 2 (Cross-Codec Transcode Survival) on {video_in.name} ...")
        results.append(run_probe_transcode(video_in, targets=targets))

        print(f"[3/4] Running Probe 3 (Helper/Feature Side-Channel AUC) on {side_in.name} ...")
        results.append(run_probe_sidechannel(side_in, labels_path=args.labels, array_key=args.key))

        print(f"[4/4] Running Probe 4 (Generative Swap Audit & Swap Attack) on {swap_in.name} ...")
        results.append(run_probe_genswap_audit(swap_in))

    elif mode == "dpb":
        results.append(run_probe_dpb_leak(input_path, roi=roi_tuple, fault_frame=args.fault_frame))
    elif mode == "transcode":
        results.append(run_probe_transcode(input_path, targets=targets))
    elif mode == "sidechannel":
        results.append(run_probe_sidechannel(input_path, labels_path=args.labels, array_key=args.key))
    elif mode == "genswap":
        results.append(run_probe_genswap_audit(input_path))
    else:
        raise ValueError(f"Unknown mode: {mode}")

    print("\n" + "=" * 78)
    print("  VIS-SOV-AUDIT :: RED-TEAM COMPLIANCE SUMMARY")
    print("=" * 78)
    any_red = False
    for r in results:
        st = r["status"]
        if st == "RED":
            any_red = True
        print(f"  [{st:<6}] {r['probe']:<20} -> {r['summary']}")
    print("=" * 78)

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[+] JSON report saved: {args.json_out}")

    if args.out:
        out_html = generate_html_report(results, args.out, target_label=str(input_path))
        print(f"[+] HTML report saved: {out_html.resolve()}")

    return 2 if any_red else 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="vis-audit",
        description="vis-sov-audit: Open-Source Visual Privacy & Compliance Red-Team Audit CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run one or all compliance red-team audit probes")
    p_run.add_argument("--input", required=True, help="Input video (.mp4/.h264) or tensor (.npy/.npz)")
    p_run.add_argument(
        "--mode",
        default="all",
        choices=["all", "dpb", "transcode", "sidechannel", "genswap"],
        help="Audit mode (default: all)",
    )
    p_run.add_argument("--roi", default=None, help="Optional sensitive ROI x1,y1,x2,y2 for DPB probe")
    p_run.add_argument("--fault-frame", type=int, default=None, help="Optional fault seed frame index t0 for DPB probe")
    p_run.add_argument("--targets", default="h265,h264", help="Target codecs for transcode probe (e.g. h265,h264,av1)")
    p_run.add_argument("--tensor", default=None, help="Optional .npz/.npy path for sidechannel probe when --mode all")
    p_run.add_argument("--labels", default=None, help="Optional .npy labels path for sidechannel probe")
    p_run.add_argument("--key", default="X", help="Array key in .npz for sidechannel probe (default: X)")
    p_run.add_argument("--faceswap", default=None, help="Optional faceswap video path when --mode all")
    p_run.add_argument("--out", default="视频流隐私合规红队体检报告.html", help="Output HTML report path")
    p_run.add_argument("--json-out", default=None, help="Optional JSON report output path")

    args = parser.parse_args()
    if args.command == "run":
        rc = cmd_run(args)
        sys.exit(rc)


if __name__ == "__main__":
    main()
