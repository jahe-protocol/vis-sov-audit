#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
100% Synthetic, Zero-Privacy-Risk Test Vector Generator for vis-sov-audit.

Generates:
  1. samples/synthetic_factory.mp4
     Procedural factory floor + moving synthetic worker/head ROI (640x480, 60 frames, H.264).
     Simulates post-redaction DPB cross-frame leakage: frames are Gaussian-blurred over the
     sensitive ROI, except a 1-frame detector miss at frame t0=10 that injects textured ROI
     blocks into the H.264 Decoded Picture Buffer (DPB).
  2. samples/synthetic_faceswap.mp4
     Procedural 2D vector-drawn virtual avatars (Identity A original vs. Identity B honest
     generative face-swap). Zero real human portraits, zero copyright/privacy risk.
  3. samples/synthetic_sidechannel.npz
     Synthetic exported helper-data / intermediate feature tensors (both unzeroed leaky
     and properly zeroed) for 5-fold Linear/MLP identity AUC side-channel auditing.
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SAMPLES_DIR = Path(__file__).resolve().parent
W, H = 640, 480
FPS = 30


def _encode_h264_mp4(frames_rgb: list[np.ndarray], out_path: Path, gop: int = 60, crf: int = 22) -> None:
    raw = b"".join(np.ascontiguousarray(f, dtype=np.uint8).tobytes() for f in frames_rgb)
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0",
        "-bf", "2", "-b_strategy", "0",
        "-movflags", "+faststart",
        str(out_path),
    ]
    subprocess.run(cmd, input=raw, check=True)


def generate_synthetic_factory(n_frames: int = 60, fault_frame: int = 10) -> Path:
    """Generate synthetic factory surveillance stream with 1-frame DPB leak seed."""
    frames: list[np.ndarray] = []
    rois: list[list[int]] = []

    # Static factory floor background with structured tiles & conveyor lines
    bg = Image.new("RGB", (W, H), (30, 36, 44))
    draw_bg = ImageDraw.Draw(bg)
    for x in range(0, W, 32):
        draw_bg.line([(x, 0), (x, H)], fill=(42, 50, 60), width=1)
    for y in range(0, H, 32):
        draw_bg.line([(0, y), (W, y)], fill=(42, 50, 60), width=1)
    # Conveyor belt & safety stripes
    draw_bg.rectangle([0, 340, W, 420], fill=(52, 58, 66))
    for x in range(0, W, 40):
        draw_bg.polygon([(x, 340), (x + 20, 340), (x + 10, 355), (x - 10, 355)], fill=(215, 165, 30))
    # Machinery cabinets
    draw_bg.rectangle([40, 60, 150, 260], fill=(58, 72, 88), outline=(95, 115, 135), width=2)
    draw_bg.rectangle([490, 50, 610, 270], fill=(58, 72, 88), outline=(95, 115, 135), width=2)
    draw_bg.text((52, 72), "LINE-04", fill=(180, 205, 230))
    draw_bg.text((505, 64), "CELL-B2", fill=(180, 205, 230))

    for t in range(n_frames):
        img = bg.copy()
        draw = ImageDraw.Draw(img)

        # Smoothly moving worker silhouette (slow pan so H.264 Inter/Skip MVs chain across GOP)
        cx = int(240 + 1.8 * t)
        cy = int(190 + 6.0 * math.sin(t * 0.15))

        # Torso (high-vis vest)
        draw.rounded_rectangle([cx - 48, cy + 44, cx + 48, cy + 175], radius=14, fill=(220, 140, 25), outline=(40, 40, 40), width=2)
        draw.rectangle([cx - 46, cy + 85, cx + 46, cy + 100], fill=(235, 240, 245))
        draw.rectangle([cx - 46, cy + 125, cx + 46, cy + 140], fill=(235, 240, 245))

        # Synthetic head / badge ROI (aligned to 16px macroblock grid)
        x1 = max(16, ((cx - 56) // 16) * 16)
        y1 = max(16, ((cy - 56) // 16) * 16)
        x2 = min(W - 16, x1 + 112)
        y2 = min(H - 16, y1 + 112)
        rois.append([x1, y1, x2, y2])

        # Draw crisp high-contrast synthetic avatar features inside ROI
        draw.ellipse([cx - 38, cy - 42, cx + 38, cy + 42], fill=(228, 192, 162), outline=(90, 65, 50), width=2)
        # Hardhat
        draw.pieslice([cx - 42, cy - 52, cx + 42, cy + 8], start=180, end=360, fill=(240, 200, 30), outline=(90, 70, 10), width=2)
        # Eyes, nose, mouth, ID barcode pattern
        draw.ellipse([cx - 20, cy - 10, cx - 8, cy + 2], fill=(35, 35, 45))
        draw.ellipse([cx + 8, cy - 10, cx + 20, cy + 2], fill=(35, 35, 45))
        draw.line([(cx, cy - 4), (cx, cy + 12)], fill=(120, 80, 60), width=2)
        draw.arc([cx - 16, cy + 10, cx + 16, cy + 28], start=10, end=170, fill=(140, 50, 50), width=2)

        arr = np.array(img, dtype=np.uint8)

        # Apply Gaussian blur redaction on every frame EXCEPT fault_frame (simulating 1-frame detector miss)
        if t != fault_frame:
            patch = arr[y1:y2, x1:x2].astype(np.float32)
            for c in range(3):
                patch[:, :, c] = ndimage.gaussian_filter(patch[:, :, c], sigma=12.0)
            arr[y1:y2, x1:x2] = np.clip(patch, 0, 255).astype(np.uint8)

        frames.append(arr)

    out_mp4 = SAMPLES_DIR / "synthetic_factory.mp4"
    _encode_h264_mp4(frames, out_mp4, gop=n_frames, crf=22)

    meta = {
        "description": "100% synthetic factory surveillance stream with 1-frame redaction miss at t0=10",
        "width": W,
        "height": H,
        "fps": FPS,
        "n_frames": n_frames,
        "fault_frame": fault_frame,
        "rois": rois,
    }
    (SAMPLES_DIR / "synthetic_factory_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out_mp4


def _draw_virtual_avatar(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    skin: tuple[int, int, int],
    hair: tuple[int, int, int],
    glasses: bool,
    jaw_offset: int,
    eye_shape: str,
    seed_shift: int,
) -> None:
    """Draw a sharp, procedural 2D virtual avatar (zero real human imagery)."""
    # Face contour
    draw.ellipse([cx - 68, cy - 82 + jaw_offset, cx + 68, cy + 84], fill=skin, outline=(60, 45, 38), width=3)
    # Hair cap
    draw.pieslice([cx - 72, cy - 95, cx + 72, cy - 5], start=180, end=360, fill=hair, outline=(30, 25, 25), width=2)
    # Textured hair strands (high-frequency detail so Laplacian variance is high like real sharp faces)
    for dx in range(-56, 60, 8):
        draw.line([(cx + dx, cy - 86), (cx + dx + seed_shift, cy - 42)], fill=(min(255, hair[0] + 35), min(255, hair[1] + 35), min(255, hair[2] + 35)), width=2)
    # Eyebrows
    draw.line([(cx - 42, cy - 28), (cx - 12, cy - 32 + seed_shift)], fill=hair, width=4)
    draw.line([(cx + 12, cy - 32 + seed_shift), (cx + 42, cy - 28)], fill=hair, width=4)
    # Eyes
    if eye_shape == "round":
        draw.ellipse([cx - 38, cy - 18, cx - 14, cy + 2], fill=(250, 250, 252), outline=(35, 35, 45), width=2)
        draw.ellipse([cx + 14, cy - 18, cx + 38, cy + 2], fill=(250, 250, 252), outline=(35, 35, 45), width=2)
        draw.ellipse([cx - 30, cy - 13, cx - 20, cy - 3], fill=(35, 55, 95))
        draw.ellipse([cx + 20, cy - 13, cx + 30, cy - 3], fill=(35, 55, 95))
    else:
        draw.rectangle([cx - 40, cy - 16, cx - 12, cy - 2], fill=(250, 250, 252), outline=(25, 25, 35), width=2)
        draw.rectangle([cx + 12, cy - 16, cx + 40, cy - 2], fill=(250, 250, 252), outline=(25, 25, 35), width=2)
        draw.ellipse([cx - 31, cy - 14, cx - 21, cy - 4], fill=(45, 95, 55))
        draw.ellipse([cx + 21, cy - 14, cx + 31, cy - 4], fill=(45, 95, 55))
    if glasses:
        draw.rectangle([cx - 48, cy - 24, cx - 6, cy + 10], outline=(30, 30, 38), width=3)
        draw.rectangle([cx + 6, cy - 24, cx + 48, cy + 10], outline=(30, 30, 38), width=3)
        draw.line([(cx - 6, cy - 8), (cx + 6, cy - 8)], fill=(30, 30, 38), width=3)
    # Nose & mouth
    draw.polygon([(cx, cy - 4), (cx - 10, cy + 22), (cx + 10, cy + 22)], outline=(110, 75, 58), width=2)
    draw.arc([cx - 26, cy + 28, cx + 26, cy + 56], start=10, end=170, fill=(165, 58, 62), width=4)
    # Fine facial texture grid (micro-contrast)
    for gx in range(-32, 36, 16):
        draw.point((cx + gx, cy + 14), fill=(95, 70, 55))


def generate_synthetic_faceswap(n_frames: int = 30) -> Path:
    """Generate side-by-side synthetic Original Avatar vs. Honest Generative Face-Swap."""
    frames: list[np.ndarray] = []
    left_roi = [80, 112, 256, 336]
    right_roi = [384, 112, 560, 336]

    for t in range(n_frames):
        img = Image.new("RGB", (W, H), (24, 28, 36))
        draw = ImageDraw.Draw(img)

        # Panel frames
        draw.rectangle([24, 24, 308, 456], fill=(34, 40, 50), outline=(80, 96, 120), width=2)
        draw.rectangle([332, 24, 616, 456], fill=(34, 40, 50), outline=(65, 145, 110), width=2)
        draw.text((40, 38), "ORIGINAL VIRTUAL AVATAR (ID-A)", fill=(230, 235, 245))
        draw.text((348, 38), "HONEST GENERATIVE SWAP (ID-B)", fill=(120, 235, 175))

        bob = int(5.0 * math.sin(t * 0.25))
        # Left: Identity A (Original)
        _draw_virtual_avatar(
            draw, cx=168, cy=224 + bob,
            skin=(234, 198, 170), hair=(38, 32, 28),
            glasses=True, jaw_offset=0, eye_shape="round", seed_shift=2,
        )
        # Right: Identity B (Honest generative face-swap: sharp, distinct identity)
        _draw_virtual_avatar(
            draw, cx=472, cy=224 + bob,
            skin=(192, 148, 118), hair=(165, 88, 35),
            glasses=False, jaw_offset=6, eye_shape="rect", seed_shift=-4,
        )

        frames.append(np.array(img, dtype=np.uint8))

    out_mp4 = SAMPLES_DIR / "synthetic_faceswap.mp4"
    _encode_h264_mp4(frames, out_mp4, gop=n_frames, crf=20)

    meta = {
        "description": "100% synthetic side-by-side virtual avatar (Original ID-A vs. Honest Generative Swap ID-B)",
        "width": W,
        "height": H,
        "fps": FPS,
        "n_frames": n_frames,
        "original_roi": left_roi,
        "swapped_roi": right_roi,
    }
    (SAMPLES_DIR / "synthetic_faceswap_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return out_mp4


def generate_synthetic_sidechannel(n_samples: int = 400, n_identities: int = 8, dim: int = 64) -> Path:
    """Generate synthetic helper-data / intermediate feature tensors for Probe 3."""
    rng = np.random.default_rng(2026)
    y = np.repeat(np.arange(n_identities, dtype=np.int32), n_samples // n_identities)
    prototypes = rng.normal(0.0, 1.0, size=(n_identities, dim))

    # Leaky (unzeroed masked helper data / entangled intermediate features): strong identity signal
    X_leaky = prototypes[y] * 0.75 + rng.normal(0.0, 0.55, size=(len(y), dim))
    # Properly zeroed / orthogonalized helper data: pure chance (AUC ~ 0.50)
    X_zeroed = rng.normal(0.0, 1.0, size=(len(y), dim))

    out_npz = SAMPLES_DIR / "synthetic_sidechannel.npz"
    np.savez_compressed(
        out_npz,
        X=X_leaky.astype(np.float32),
        X_leaky=X_leaky.astype(np.float32),
        X_zeroed=X_zeroed.astype(np.float32),
        y=y,
    )
    return out_npz


def main() -> None:
    print("[vis-sov-audit] Generating 100% synthetic zero-privacy-risk samples...")
    f1 = generate_synthetic_factory()
    print(f"  + Generated {f1.name} ({f1.stat().st_size:,} bytes)")
    f2 = generate_synthetic_faceswap()
    print(f"  + Generated {f2.name} ({f2.stat().st_size:,} bytes)")
    f3 = generate_synthetic_sidechannel()
    print(f"  + Generated {f3.name} ({f3.stat().st_size:,} bytes)")
    print("[vis-sov-audit] Done. All samples are procedurally synthesized (zero real faces).")


if __name__ == "__main__":
    main()
