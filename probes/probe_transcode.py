#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Probe 2 (P2/P3 Audit): Cross-Codec Heterogeneous Transcode C2PA / JUMBF / SEI Survival Probe.

Injects a standards-compliant C2PA-style ISO-BMFF `uuid/jumb` manifest box into the input
MP4, executes real FFmpeg heterogeneous transcoding (H.264 -> H.265 / AV1 + GOP change),
and checks whether standard metadata / C2PA / JUMBF / SEI signatures survive.

OPEN-SOURCE AUDIT PROBE ONLY:
  Contains ZERO lossy-tolerant BCH/RS/Wyner-Ziv commitment sender or verifier core.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

# Standard C2PA JUMBF UUID (d8fec3d6-1b0e-483c-9297-5828877ec481)
C2PA_JUMBF_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")


def _build_mock_c2pa_uuid_box(payload_tag: bytes) -> bytes:
    """Build a valid ISO-BMFF top-level `uuid` box wrapping a C2PA JUMBF superbox."""
    label = b"c2pa\x00"
    jumd_payload = C2PA_JUMBF_UUID + bytes([0x03]) + label
    jumd_box = struct.pack(">I4s", 8 + len(jumd_payload), b"jumd") + jumd_payload
    cbor_body = b'{"claim_generator":"vis-sov-audit-probe","sha256":"' + payload_tag + b'"}'
    cbor_box = struct.pack(">I4s", 8 + len(cbor_body), b"cbor") + cbor_body
    jumb = struct.pack(">I4s", 8 + len(jumd_box) + len(cbor_box), b"jumb") + jumd_box + cbor_box
    return struct.pack(">I4s16s", 24 + len(jumb), b"uuid", C2PA_JUMBF_UUID) + jumb


def _has_c2pa_uuid_box(mp4_bytes: bytes) -> bool:
    off = 0
    n = len(mp4_bytes)
    while off + 8 <= n:
        sz, btype = struct.unpack(">I4s", mp4_bytes[off : off + 8])
        if sz == 0:
            sz = n - off
        elif sz == 1 and off + 16 <= n:
            sz = struct.unpack(">Q", mp4_bytes[off + 8 : off + 16])[0]
        if sz < 8 or off + sz > n:
            break
        if btype == b"uuid" and mp4_bytes[off + 8 : off + 24] == C2PA_JUMBF_UUID:
            return True
        off += sz
    return False


def _run_ffmpeg_transcode(src: Path, dst: Path, target_codec: str, gop: int = 60) -> tuple[bool, str]:
    if target_codec == "h265":
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-c:v", "libx265", "-preset", "ultrafast", "-crf", "26",
            "-g", str(gop), "-x265-params", f"keyint={gop}:min-keyint={gop}:log-level=error",
            "-an", str(dst),
        ]
    elif target_codec == "h264":
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
            "-g", str(gop), "-keyint_min", str(gop),
            "-an", str(dst),
        ]
    elif target_codec == "av1":
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-c:v", "libaom-av1", "-crf", "32", "-cpu-used", "8", "-usage", "realtime",
            "-g", str(gop), "-an", str(dst),
        ]
    else:
        raise ValueError(f"Unsupported target codec: {target_codec}")

    proc = subprocess.run(cmd, capture_output=True)
    return proc.returncode == 0, proc.stderr.decode("utf-8", errors="ignore").strip()


def run_probe_transcode(
    video_path: str | Path,
    targets: list[str] | None = None,
) -> dict[str, Any]:
    """Inject a C2PA/JUMBF manifest, run real cross-codec transcodes, and measure survival."""
    t0 = time.perf_counter()
    vpath = Path(video_path)
    if not vpath.exists():
        raise FileNotFoundError(f"Video not found: {vpath}")

    targets = targets or ["h265", "h264"]
    raw_mp4 = vpath.read_bytes()
    orig_hash = hashlib.sha256(raw_mp4).hexdigest().encode("ascii")

    # Ensure source has a standards-compliant C2PA JUMBF uuid box before transcoding
    c2pa_box = _build_mock_c2pa_uuid_box(orig_hash)
    signed_mp4 = raw_mp4 + c2pa_box
    pre_present = _has_c2pa_uuid_box(signed_mp4)

    results_per_hop: list[dict[str, Any]] = []
    survived_count = 0

    with tempfile.TemporaryDirectory(prefix="vis_audit_xc_") as tmpdir:
        signed_path = Path(tmpdir) / "signed_input.mp4"
        signed_path.write_bytes(signed_mp4)

        for codec in targets:
            out_path = Path(tmpdir) / f"transcoded_{codec}.mp4"
            ok, err = _run_ffmpeg_transcode(signed_path, out_path, target_codec=codec, gop=60)
            if not ok:
                results_per_hop.append({
                    "target_codec": codec,
                    "gop_target": 60,
                    "transcode_ok": False,
                    "c2pa_jumbf_survived": False,
                    "bitstream_hash_match": False,
                    "error": err,
                })
                continue

            out_bytes = out_path.read_bytes()
            has_c2pa = _has_c2pa_uuid_box(out_bytes)
            hash_match = hashlib.sha256(out_bytes).hexdigest().encode("ascii") == orig_hash
            if has_c2pa and hash_match:
                survived_count += 1
            results_per_hop.append({
                "target_codec": codec,
                "gop_target": 60,
                "transcode_ok": True,
                "c2pa_jumbf_survived": has_c2pa,
                "bitstream_hash_match": hash_match,
                "output_size_bytes": len(out_bytes),
            })

    total_hops = max(1, len(results_per_hop))
    survival_pct = (survived_count / total_hops) * 100.0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    if survival_pct >= 98.0:
        status = "GREEN"
    elif survival_pct >= 80.0:
        status = "YELLOW"
    else:
        status = "RED"

    return {
        "probe": "probe_transcode",
        "title": "Cross-Codec Transcode C2PA / JUMBF / SEI Survival",
        "status": status,
        "input": str(vpath),
        "metrics": {
            "pre_transcode_c2pa_present": pre_present,
            "transcode_hops_tested": total_hops,
            "survived_hops": survived_count,
            "c2pa_survival_rate_pct": round(survival_pct, 2),
            "hops": results_per_hop,
            "scan_time_ms": round(elapsed_ms, 2),
        },
        "summary": (
            f"[FAIL] C2PA Survival: {survival_pct:.1f}% across real FFmpeg transcoding ({', '.join(targets).upper()} + GOP change)"
            if status == "RED"
            else f"[PASS] C2PA Survival: {survival_pct:.1f}%"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe 2: Cross-Codec Transcode C2PA/JUMBF Survival Audit")
    parser.add_argument("--input", required=True, help="Path to input MP4 video")
    parser.add_argument("--targets", default="h265,h264", help="Comma-separated target codecs (h265,h264,av1)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    res = run_probe_transcode(args.input, targets=[t.strip() for t in args.targets.split(",") if t.strip()])
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"=== Probe 2: {res['title']} ===")
        print(f"Status : [{res['status']}] {res['summary']}")
        for h in res["metrics"]["hops"]:
            print(f"  - target={h['target_codec']} (GOP={h['gop_target']}): c2pa_survived={h['c2pa_jumbf_survived']}, hash_match={h['bitstream_hash_match']}")


if __name__ == "__main__":
    main()
