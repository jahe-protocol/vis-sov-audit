#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automated smoke tests for all four open-source vis-sov-audit probes and HTML reporter."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from probes.probe_dpb_leak import run_probe_dpb_leak
from probes.probe_transcode import run_probe_transcode
from probes.probe_sidechannel import run_probe_sidechannel
from probes.probe_genswap_audit import run_probe_genswap_audit
from reporter.make_html_report import generate_html_report


class TestVisSovAuditProbes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.samples = ROOT / "samples"
        cls.factory_mp4 = cls.samples / "synthetic_factory.mp4"
        cls.faceswap_mp4 = cls.samples / "synthetic_faceswap.mp4"
        cls.side_npz = cls.samples / "synthetic_sidechannel.npz"
        if not (cls.factory_mp4.exists() and cls.faceswap_mp4.exists() and cls.side_npz.exists()):
            from samples.generate_samples import main as gen_samples
            gen_samples()

    def test_probe_dpb_leak_detects_contamination(self) -> None:
        res = run_probe_dpb_leak(self.factory_mp4)
        self.assertEqual(res["status"], "RED")
        self.assertGreater(res["metrics"]["contaminated_blocks"], 0)
        self.assertGreater(res["metrics"]["contaminated_frame_ratio_pct"], 50.0)

    def test_probe_transcode_detects_c2pa_strip(self) -> None:
        res = run_probe_transcode(self.factory_mp4, targets=["h265", "h264"])
        self.assertEqual(res["status"], "RED")
        self.assertEqual(res["metrics"]["c2pa_survival_rate_pct"], 0.0)

    def test_probe_sidechannel_leaky_vs_zeroed(self) -> None:
        res_leaky = run_probe_sidechannel(self.side_npz, array_key="X_leaky")
        self.assertEqual(res_leaky["status"], "RED")
        self.assertGreater(res_leaky["metrics"]["max_identity_auc"], 0.90)

        res_zeroed = run_probe_sidechannel(self.side_npz, array_key="X_zeroed")
        self.assertEqual(res_zeroed["status"], "GREEN")
        self.assertLessEqual(res_zeroed["metrics"]["max_identity_auc"], 0.55)

    def test_probe_genswap_audit_detects_false_rejection_and_drift(self) -> None:
        res = run_probe_genswap_audit(self.faceswap_mp4)
        self.assertEqual(res["status"], "RED")
        self.assertEqual(res["metrics"]["honest_swap_false_rejection_pct"], 100.0)
        self.assertGreater(res["metrics"]["swap_attack_l2_drift_mean"], 0.57)

    def test_html_report_generation(self) -> None:
        r1 = run_probe_dpb_leak(self.factory_mp4)
        r1["legal_clause"] = "PIPL Art. 51/73"
        r2 = run_probe_sidechannel(self.side_npz, array_key="X_zeroed")
        r2["legal_clause"] = "GDPR Recital 26"
        with tempfile.TemporaryDirectory() as td:
            out_html = Path(td) / "report.html"
            generate_html_report([r1, r2], out_html, target_label="smoke-test", jurisdiction_name="EU + CN")
            content = out_html.read_text(encoding="utf-8")
            self.assertIn("视频流隐私合规技术验证报告", content)
            self.assertIn("probe_dpb_leak", content)
            self.assertIn("PIPL Art. 51/73", content)

    def test_jurisdiction_profiles_defined(self) -> None:
        from cli import JURISDICTION_PROFILES
        for key in ("eu", "cn", "us", "all"):
            self.assertIn(key, JURISDICTION_PROFILES)
            self.assertGreaterEqual(len(JURISDICTION_PROFILES[key]["probes"]), 3)


if __name__ == "__main__":
    unittest.main()
