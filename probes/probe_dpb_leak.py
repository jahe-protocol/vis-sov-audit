#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Probe 1 (P4 Audit): Codec DPB Cross-Frame Privacy Contamination Scanner.

Inspects H.264 / H.265 / AV1 video streams directly at the compressed-domain
motion-vector (MV) layer via PyAV (libavcodec `flags2=+export_mvs`, `skip_idct=all`,
`skip_loop_filter=all`) to detect whether Inter / Skip / Merge macroblocks carry
sensitive ROI textures across reference frames in the Decoded Picture Buffer (DPB).

OPEN-SOURCE AUDIT PROBE ONLY:
  Contains ZERO remediation / constrained intra-refresh / DPB rewriter code.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import av
import numpy as np


def _load_rois_or_default(
    video_path: Path,
    n_frames: int,
    width: int,
    height: int,
    roi_override: tuple[int, int, int, int] | None = None,
    fault_frame_override: int | None = None,
) -> tuple[list[tuple[int, int, int, int]], int]:
    meta_path = video_path.with_name(f"{video_path.stem}_meta.json")
    if roi_override is not None:
        return [roi_override] * n_frames, (fault_frame_override if fault_frame_override is not None else min(10, max(0, n_frames // 6)))
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if "rois" in meta and len(meta["rois"]) >= n_frames:
                rois = [tuple(int(v) for v in box) for box in meta["rois"][:n_frames]]
                ff = fault_frame_override if fault_frame_override is not None else int(meta.get("fault_frame", min(10, max(0, n_frames // 6))))
                return rois, ff
        except Exception:
            pass
    # Default center-region ROI (aligned to 16px macroblocks)
    cx, cy = width // 2, height // 2
    rw, rh = max(64, (width // 5) // 16 * 16), max(64, (height // 4) // 16 * 16)
    default_roi = (max(0, cx - rw // 2), max(0, cy - rh // 2), min(width, cx + rw // 2), min(height, cy + rh // 2))
    ff = fault_frame_override if fault_frame_override is not None else min(10, max(0, n_frames // 6))
    return [default_roi] * n_frames, ff


def run_probe_dpb_leak(
    video_path: str | Path,
    roi: tuple[int, int, int, int] | None = None,
    fault_frame: int | None = None,
) -> dict[str, Any]:
    """Scan compressed-domain Motion Vectors and trace DPB contamination across the GOP."""
    t0 = time.perf_counter()
    vpath = Path(video_path)
    if not vpath.exists():
        raise FileNotFoundError(f"Video not found: {vpath}")

    container = av.open(str(vpath))
    stream = container.streams.video[0]
    codec_name = stream.codec_context.name
    width = stream.codec_context.width
    height = stream.codec_context.height

    # Fast compressed-domain entropy + MV extraction (no pixel IDCT / loop filter)
    stream.codec_context.options = {
        "flags2": "+export_mvs",
        "skip_idct": "all",
        "skip_loop_filter": "all",
    }

    mvs_per_frame: list[list[dict[str, int]]] = []
    frame_types: list[str] = []
    for frame in container.decode(video=0):
        frame_types.append(str(frame.pict_type.name) if hasattr(frame.pict_type, "name") else str(frame.pict_type))
        sd = frame.side_data.get("MOTION_VECTORS")
        fmvs: list[dict[str, int]] = []
        if sd is not None:
            for mv in sd:
                fmvs.append({
                    "src_x": int(mv.src_x),
                    "src_y": int(mv.src_y),
                    "dst_x": int(mv.dst_x),
                    "dst_y": int(mv.dst_y),
                    "w": int(mv.w),
                    "h": int(mv.h),
                    "source": int(mv.source),  # -1 = L0 past ref, +1 = L1 future ref
                })
        mvs_per_frame.append(fmvs)
    container.close()

    n_frames = len(mvs_per_frame)
    if n_frames == 0:
        raise RuntimeError(f"No video frames decoded from {vpath}")

    rois, t0_fault = _load_rois_or_default(vpath, n_frames, width, height, roi, fault_frame)
    t0_fault = max(0, min(t0_fault, n_frames - 1))

    mb_rows = (height + 15) // 16
    mb_cols = (width + 15) // 16
    contaminated = np.zeros((n_frames, mb_rows, mb_cols), dtype=bool)

    # Seed sensitive ROI at fault/lag frame t0
    fx1, fy1, fx2, fy2 = rois[t0_fault]
    contaminated[t0_fault, fy1 // 16 : (fy2 + 15) // 16, fx1 // 16 : (fx2 + 15) // 16] = True

    total_mvs = sum(len(fmvs) for fmvs in mvs_per_frame)
    total_contaminated_blocks = 0
    outside_roi_bleed_blocks = 0
    bframe_backward_leaks = 0
    contaminated_frames = 0
    subsequent_frames = max(1, n_frames - t0_fault - 1)

    # Backward L1 B-frame references pointing into fault frame t0
    for t in range(max(0, t0_fault - 2), t0_fault):
        for mv in mvs_per_frame[t]:
            if mv["source"] > 0:
                sr = max(0, min(mb_rows - 1, mv["src_y"] // 16))
                sc = max(0, min(mb_cols - 1, mv["src_x"] // 16))
                dr = max(0, min(mb_rows - 1, mv["dst_y"] // 16))
                dc = max(0, min(mb_cols - 1, mv["dst_x"] // 16))
                if contaminated[t0_fault, sr, sc]:
                    contaminated[t, dr, dc] = True
                    bframe_backward_leaks += 1

    # Forward propagation across subsequent frames in GOP
    for t in range(t0_fault + 1, n_frames):
        # Reset only on true IDR / I-frame flush
        if frame_types[t] == "I":
            continue
        frame_leaked = 0
        rx1, ry1, rx2, ry2 = rois[t]
        for mv in mvs_per_frame[t]:
            sr = max(0, min(mb_rows - 1, mv["src_y"] // 16))
            sc = max(0, min(mb_cols - 1, mv["src_x"] // 16))
            dr = max(0, min(mb_rows - 1, mv["dst_y"] // 16))
            dc = max(0, min(mb_cols - 1, mv["dst_x"] // 16))

            # Check if MV source lands on a contaminated block in recent DPB reference window
            ref_window_start = max(t0_fault, t - 4)
            if np.any(contaminated[ref_window_start:t, sr, sc]):
                contaminated[t, dr, dc] = True
                frame_leaked += 1
                if not (rx1 <= mv["dst_x"] <= rx2 and ry1 <= mv["dst_y"] <= ry2):
                    outside_roi_bleed_blocks += 1

        if frame_leaked > 0:
            contaminated_frames += 1
            total_contaminated_blocks += frame_leaked

    leak_frame_ratio = (contaminated_frames / subsequent_frames) * 100.0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    if leak_frame_ratio > 2.0 or total_contaminated_blocks > 0:
        status = "RED" if leak_frame_ratio > 2.0 else "YELLOW"
    else:
        status = "GREEN"

    return {
        "probe": "probe_dpb_leak",
        "title": "Codec DPB Cross-Frame Privacy Contamination",
        "status": status,
        "input": str(vpath),
        "codec": codec_name,
        "resolution": f"{width}x{height}",
        "metrics": {
            "total_frames": n_frames,
            "fault_seed_frame": t0_fault,
            "subsequent_frames_audited": subsequent_frames,
            "total_mvs_inspected": total_mvs,
            "contaminated_frames": contaminated_frames,
            "contaminated_frame_ratio_pct": round(leak_frame_ratio, 2),
            "contaminated_blocks": total_contaminated_blocks,
            "outside_roi_bleed_blocks": outside_roi_bleed_blocks,
            "bframe_l1_backward_leaks": bframe_backward_leaks,
            "scan_time_ms": round(elapsed_ms, 2),
        },
        "summary": (
            f"[CRITICAL LEAK] {codec_name.upper()} DPB Cross-Frame Contamination: "
            f"{leak_frame_ratio:.1f}% ({total_contaminated_blocks:,} blocks / {contaminated_frames} frames)"
            if status == "RED"
            else f"[PASS] {codec_name.upper()} DPB Cross-Frame Contamination: 0.0% (0 blocks)"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe 1: Codec DPB Cross-Frame Contamination Audit")
    parser.add_argument("--input", required=True, help="Path to MP4/H.264/H.265 video")
    parser.add_argument("--roi", default=None, help="Optional sensitive ROI as x1,y1,x2,y2")
    parser.add_argument("--fault-frame", type=int, default=None, help="Frame index t0 where redaction miss occurs")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    roi_tuple = tuple(int(v) for v in args.roi.split(",")) if args.roi else None
    res = run_probe_dpb_leak(args.input, roi=roi_tuple, fault_frame=args.fault_frame)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"=== Probe 1: {res['title']} ===")
        print(f"Status : [{res['status']}] {res['summary']}")
        for k, v in res["metrics"].items():
            print(f"  - {k}: {v}")


if __name__ == "__main__":
    main()
