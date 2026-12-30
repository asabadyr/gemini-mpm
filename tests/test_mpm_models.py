"""Comprehensive unit tests for scripts/mpm-models.py."""

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "mpm-models.py"
FORBIDDEN_NAMES_RE = re.compile(
    r"\b(helium|neon|carbon|argon|hydrogen|krypton|xenon|radon|"
    r"gemini|claude|openai|anthropic|llama|mistral|deepseek)\b|gpt-?\d",
    re.IGNORECASE,
)


def make_entry(
    model_id: str,
    slot: str,
    rank: int = 10,
    released_at: str = "2026-01-10",
    *,
    available: bool = True,
    deprecated: bool = False,
    replaces=None,
    efforts=None,
    label=None,
    source: str = "catalog-fixture",
    verified_at: str = "2026-12-20",
):
    return {
        "id": model_id,
        "label": label if label is not None else f"Label {model_id}",
        "slot": slot,
        "strength_rank": rank,
        "released_at": released_at,
        "replaces": replaces,
        "efforts": efforts if efforts is not None else ["Low", "Medium", "High"],
        "available": available,
        "source": source,
        "verified_at": verified_at,
        "deprecated": deprecated,
    }


class TestMpmModels(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self._tmp.name)
        self.registry = self.tmpdir / "mpm-models.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_cli(
        self, *args: str, stdin_data=None, env_override=None, use_registry: bool = True, timeout: float = 10.0
    ):
        cmd = [sys.executable, str(SCRIPT)] + list(args)
        if use_registry and "--registry" not in args:
            cmd.extend(["--registry", str(self.registry)])
        env = os.environ.copy()
        env.pop("AGY_MPM_MODELS_FILE", None)
        if env_override:
            env.update(env_override)
        return subprocess.run(
            cmd, input=stdin_data, text=True, capture_output=True, env=env, check=False, timeout=timeout
        )

    def ingest_entries(self, entries, today: str = "2026-12-20", via_stdin: bool = False):
        payload = json.dumps(entries)
        if via_stdin:
            return self.run_cli("ingest", "--stdin", "--today", today, stdin_data=payload)
        cat_path = self.tmpdir / "catalog.json"
        cat_path.write_text(payload, encoding="utf-8")
        return self.run_cli("ingest", "--file", str(cat_path), "--today", today)

    def assert_mode_0600(self, path: Path) -> None:
        mode = stat.S_IMODE(os.lstat(path).st_mode)
        self.assertEqual(mode, 0o600, f"Expected 0o600 on {path}, got {oct(mode)}")

    def assert_no_temp_files(self, directory: Path) -> None:
        leftovers = [p.name for p in directory.iterdir() if p.name.startswith(".mpm-models-")]
        self.assertEqual(leftovers, [])

    def test_no_hardcoded_vendor_or_element_names(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        # Allow the required default config path literal (~/.gemini/config/mpm-models.json) at most once.
        cleaned, count = re.subn(r"~/\.gemini/config/mpm-models\.json", "", source)
        self.assertLessEqual(count, 1)
        matches = FORBIDDEN_NAMES_RE.findall(cleaned)
        self.assertEqual(matches, [], f"Forbidden hardcoded model names found: {matches}")
        self.assertNotIn("os.chmod(", source)
        self.assertIn("os.fchmod(", source)

    def test_missing_registry_graceful_fallback_and_env_override(self) -> None:
        res = self.run_cli("resolve", "--flow", "coding", "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["model"], "flash")
        self.assertEqual(data["effort"], "High")
        self.assertEqual(data["source"], "fallback")
        self.assertTrue(data["stale"])
        self.assertIsNone(data["age_days"])
        self.assertFalse(data["locked"])

        res_rev = self.run_cli(
            "resolve", "--flow", "reviewer", "--json", use_registry=False,
            env_override={"AGY_MPM_MODELS_FILE": str(self.tmpdir / "absent.json")},
        )
        self.assertEqual(res_rev.returncode, 0, res_rev.stderr)
        rev = json.loads(res_rev.stdout)
        self.assertEqual(rev["model"], "pro")
        self.assertTrue(rev["locked"])
        self.assertTrue(rev["stale"])

        st = self.run_cli("status", "--json")
        self.assertEqual(st.returncode, 0, st.stderr)
        self.assertFalse(json.loads(st.stdout)["exists"])
        df = self.run_cli("diff", "--json")
        self.assertEqual(df.returncode, 0, df.stderr)
        self.assertFalse(json.loads(df.stdout)["exists"])

    def test_init_preserves_overrides_unless_force(self) -> None:
        res = self.run_cli("init", "--ttl-days", "14")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_mode_0600(self.registry)
        self.assert_no_temp_files(self.tmpdir)

        ov = self.run_cli("override", "--slot", "workhorse", "--model", "pinned-w", "--effort", "medium")
        self.assertEqual(ov.returncode, 0, ov.stderr)
        self.assertEqual(json.loads(ov.stdout)["override"]["effort"], "Medium")

        res2 = self.run_cli("init", "--ttl-days", "5")
        self.assertEqual(res2.returncode, 0, res2.stderr)
        reg = json.loads(self.registry.read_text(encoding="utf-8"))
        self.assertEqual(reg["ttl_days"], 5)
        self.assertEqual(reg["user_overrides"]["workhorse"], {"model": "pinned-w", "effort": "Medium"})

        res3 = self.run_cli("init", "--force")
        self.assertEqual(res3.returncode, 0, res3.stderr)
        reg_forced = json.loads(self.registry.read_text(encoding="utf-8"))
        self.assertEqual(reg_forced["user_overrides"], {})
        self.assertEqual(reg_forced["ttl_days"], 7)

        for bad_ttl in ("0", "-3", "366"):
            bad = self.run_cli("init", "--ttl-days", bad_ttl)
            self.assertNotEqual(bad.returncode, 0)

    def test_ingest_auto_promotes_fast_and_workhorse_with_replaces_chain(self) -> None:
        v1 = [
            make_entry("f-1", "fast", rank=10, released_at="2026-01-01"),
            make_entry("w-1", "workhorse", rank=10, released_at="2026-01-01"),
            make_entry("w-unavail", "workhorse", rank=99, available=False),
            make_entry("w-dep", "workhorse", rank=98, deprecated=True),
        ]
        r1 = self.ingest_entries(v1, today="2026-12-01")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assert_mode_0600(self.registry)
        d1 = json.loads(r1.stdout)
        self.assertEqual(d1["active"]["fast"], "f-1")
        self.assertEqual(d1["active"]["workhorse"], "w-1")

        v2 = [
            make_entry("f-1", "fast", rank=10, released_at="2026-01-01"),
            make_entry("f-2", "fast", rank=10, released_at="2026-02-01"),
            make_entry("f-3", "fast", rank=10, released_at="2026-02-01"),
            make_entry("w-1", "workhorse", rank=20, released_at="2026-01-01"),
            make_entry("w-2", "workhorse", rank=15, released_at="2026-02-01", replaces="w-1"),
            make_entry("w-3", "workhorse", rank=12, released_at="2026-03-01", replaces="w-2"),
            make_entry("w-4-off", "workhorse", rank=50, available=False, replaces="w-3"),
            make_entry("w-dep", "workhorse", rank=98, deprecated=True),
        ]
        r2 = self.ingest_entries(v2, today="2026-12-02", via_stdin=True)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        d2 = json.loads(r2.stdout)
        self.assertEqual(d2["active"]["fast"], "f-3")
        self.assertEqual(d2["active"]["workhorse"], "w-3")
        self.assertIn("w-2", d2["last_diff"]["added"])
        self.assertIn("w-unavail", d2["last_diff"]["removed"])
        self.assertTrue(any(p["slot"] == "workhorse" and p["to"] == "w-3" for p in d2["last_diff"]["promoted"]))

        # Replaces cycle fallback + clearing when all unavailable
        v3 = [
            make_entry("f-a", "fast", rank=5, replaces="f-b"),
            make_entry("f-b", "fast", rank=8, replaces="f-a"),
            make_entry("w-3", "workhorse", rank=12, deprecated=True),
        ]
        r3 = self.ingest_entries(v3, today="2026-12-03")
        self.assertEqual(r3.returncode, 0, r3.stderr)
        d3 = json.loads(r3.stdout)
        self.assertEqual(d3["active"]["fast"], "f-b")
        self.assertIsNone(d3["active"]["workhorse"])
        self.assertIn("w-3", d3["last_diff"]["deprecated"])

        fallback = json.loads(self.run_cli("resolve", "--flow", "coding", "--json").stdout)
        self.assertEqual(fallback["model"], "flash")
        self.assertEqual(fallback["source"], "fallback")

    def test_frontier_queues_pending_and_approve_promotes(self) -> None:
        # F-02: empty active frontier queues pending instead of silently auto-activating.
        r1 = self.ingest_entries([make_entry("fr-1", "frontier", rank=10, released_at="2026-01-01")], today="2026-12-01")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        d1 = json.loads(r1.stdout)
        self.assertIsNone(d1["active"]["frontier"])
        self.assertEqual(d1["pending_count"], 1)
        self.assertEqual(d1["last_diff"]["pending"][0]["kind"], "frontier_upgrade")
        self.assertEqual(d1["last_diff"]["pending"][0]["id"], "fr-1")
        self.assertIsNone(d1["last_diff"]["pending"][0]["current_id"])

        fb = json.loads(self.run_cli("resolve", "--flow", "reviewer", "--today", "2026-12-01", "--json").stdout)
        self.assertEqual(fb["model"], "pro")
        self.assertEqual(fb["source"], "fallback")

        app1 = self.run_cli("approve", "--slot", "frontier", "--id", "fr-1")
        self.assertEqual(app1.returncode, 0, app1.stderr)
        self.assertEqual(json.loads(app1.stdout)["active"], "fr-1")
        self.assertEqual(json.loads(app1.stdout)["pending_count"], 0)

        # Stronger frontier model must NOT silently replace active frontier
        r2 = self.ingest_entries([
            make_entry("fr-1", "frontier", rank=10, released_at="2026-01-01"),
            make_entry("fr-2", "frontier", rank=20, released_at="2026-06-01"),
            make_entry("fa-1", "fast", rank=5),
        ], today="2026-12-02")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        st = json.loads(self.run_cli("status", "--today", "2026-12-02", "--json").stdout)
        self.assertEqual(st["active"]["frontier"], "fr-1")
        self.assertEqual(st["pending_count"], 1)
        self.assertEqual(st["pending"][0]["kind"], "frontier_upgrade")
        self.assertEqual(st["pending"][0]["id"], "fr-2")

        # Reject wrong slot / unknown id
        self.assertNotEqual(self.run_cli("approve", "--slot", "frontier", "--id", "fa-1").returncode, 0)
        self.assertNotEqual(self.run_cli("approve", "--slot", "frontier", "--id", "missing").returncode, 0)

        # Approve promotes fr-2 and clears pending
        app = self.run_cli("approve", "--slot", "frontier", "--id", "fr-2")
        self.assertEqual(app.returncode, 0, app.stderr)
        self.assert_mode_0600(self.registry)
        app_data = json.loads(app.stdout)
        self.assertEqual(app_data["active"], "fr-2")
        self.assertEqual(app_data["pending_count"], 0)

        # Deprecated active frontier emits deprecation pending without auto-swap
        r3 = self.ingest_entries([
            make_entry("fr-2", "frontier", rank=20, deprecated=True),
            make_entry("fr-3", "frontier", rank=25, released_at="2026-12-01"),
        ], today="2026-12-05")
        self.assertEqual(r3.returncode, 0, r3.stderr)
        st3 = json.loads(self.run_cli("status", "--today", "2026-12-05", "--json").stdout)
        self.assertEqual(st3["active"]["frontier"], "fr-2")
        self.assertEqual(st3["pending"][0]["kind"], "deprecation")
        self.assertEqual(st3["pending"][0]["id"], "fr-3")
        self.assertNotEqual(self.run_cli("approve", "--slot", "frontier", "--id", "fr-2").returncode, 0)

        res_fr = json.loads(self.run_cli("resolve", "--flow", "reviewer", "--today", "2026-12-05", "--json").stdout)
        self.assertEqual(res_fr["model"], "fr-2")
        self.assertTrue(any("deprecated" in w for w in res_fr["warnings"]))

        # Missing active frontier also queues deprecation
        r4 = self.ingest_entries([make_entry("fr-3", "frontier", rank=25)], today="2026-12-06")
        self.assertEqual(r4.returncode, 0, r4.stderr)
        st4 = json.loads(self.run_cli("status", "--today", "2026-12-06", "--json").stdout)
        self.assertEqual(st4["active"]["frontier"], "fr-2")
        self.assertEqual(st4["pending"][0]["kind"], "deprecation")

    def test_override_persists_warns_and_clears(self) -> None:
        self.assertEqual(self.ingest_entries([
            make_entry("w-1", "workhorse", rank=10),
            make_entry("w-2", "workhorse", rank=20),
        ]).returncode, 0)
        self.assertEqual(self.run_cli("override", "--slot", "workhorse", "--model", "w-1", "--effort", "xhigh").returncode, 0)
        self.assertNotEqual(self.run_cli("override", "--slot", "workhorse", "--model", "w-1", "--effort", "turbo").returncode, 0)
        self.assertNotEqual(self.run_cli("override", "--slot", "workhorse", "--clear", "--effort", "High").returncode, 0)

        # Deprecate overridden model: override preserved, warning queued
        r = self.ingest_entries([
            make_entry("w-1", "workhorse", rank=10, deprecated=True),
            make_entry("w-2", "workhorse", rank=20),
        ])
        self.assertEqual(r.returncode, 0, r.stderr)
        st = json.loads(self.run_cli("status", "--json").stdout)
        self.assertEqual(st["user_overrides"]["workhorse"], {"model": "w-1", "effort": "XHigh"})
        self.assertEqual(st["pending"][0]["kind"], "override_warning")

        resolved = json.loads(self.run_cli("resolve", "--flow", "coding", "--json").stdout)
        self.assertEqual(resolved["model"], "w-1")
        self.assertEqual(resolved["effort"], "XHigh")
        self.assertEqual(resolved["source"], "user_override")
        self.assertTrue(any("deprecated" in w for w in resolved["warnings"]))

        # Clear reverts to active w-2 and clears override_warning
        clr = self.run_cli("override", "--slot", "workhorse", "--clear")
        self.assertEqual(clr.returncode, 0, clr.stderr)
        st2 = json.loads(self.run_cli("status", "--json").stdout)
        self.assertEqual(st2["pending_count"], 0)
        resolved2 = json.loads(self.run_cli("resolve", "--flow", "coding", "--json").stdout)
        self.assertEqual(resolved2["model"], "w-2")
        self.assertEqual(resolved2["effort"], "High")
        self.assertEqual(resolved2["source"], "active")

    def test_resolve_flows_locks_precedence_and_ttl_boundary(self) -> None:
        self.assertEqual(self.ingest_entries([
            make_entry("f-1", "fast", rank=10),
            make_entry("w-1", "workhorse", rank=10),
            make_entry("fr-1", "frontier", rank=10),
        ], today="2026-12-10").returncode, 0)
        self.assertEqual(self.run_cli("approve", "--slot", "frontier", "--id", "fr-1").returncode, 0)

        expected = {
            "lookup": ("fast", "f-1", "Low", False),
            "data_collection": ("fast", "f-1", "Medium", False),
            "coding": ("workhorse", "w-1", "High", False),
            "testing": ("workhorse", "w-1", "High", False),
            "orchestrator": ("workhorse", "w-1", "High", False),
            "deep_synthesis": ("frontier", "fr-1", "Medium", True),
            "spec_author": ("frontier", "fr-1", "Medium", True),
            "reviewer": ("frontier", "fr-1", "High", True),
            "s1_sensitive": ("frontier", "fr-1", "High", True),
            "promote_maker": ("frontier", "fr-1", "High", True),
        }
        for flow, (slot, model, effort, locked) in expected.items():
            res = self.run_cli("resolve", "--flow", flow, "--today", "2026-12-17", "--json")
            self.assertEqual(res.returncode, 0, f"{flow}: {res.stderr}")
            data = json.loads(res.stdout)
            self.assertEqual((data["slot"], data["model"], data["effort"], data["locked"]), (slot, model, effort, locked))
            self.assertFalse(data["stale"])
            self.assertEqual(data["age_days"], 7)

        # TTL boundary: age_days=8 > 7 -> stale, still exit 0
        stale_res = self.run_cli("resolve", "--flow", "coding", "--today", "2026-12-18", "--json")
        self.assertEqual(stale_res.returncode, 0, stale_res.stderr)
        stale_data = json.loads(stale_res.stdout)
        self.assertTrue(stale_data["stale"])
        self.assertEqual(stale_data["age_days"], 8)

        # Explicit CLI override beats active and user_override on unlocked flows
        cli_res = self.run_cli("resolve", "--flow", "coding", "--override-model", "custom-x", "--override-effort", "low", "--json")
        self.assertEqual(cli_res.returncode, 0, cli_res.stderr)
        self.assertEqual(json.loads(cli_res.stdout)["source"], "cli_override")
        self.assertEqual(json.loads(cli_res.stdout)["effort"], "Low")

        # Locked High-floor flows block effort < High, lower-tier models, aliases, case variants, and unknown IDs
        bad_models = ("w-1", "f-1", "F-1", "flash", "FLASH", "flash_lite", "flash-lite", "unknown-model")
        for flow in ("reviewer", "s1_sensitive", "promote_maker"):
            self.assertNotEqual(self.run_cli("resolve", "--flow", flow, "--effort", "Medium").returncode, 0)
            self.assertNotEqual(self.run_cli("resolve", "--flow", flow, "--override-effort", "Low").returncode, 0)
            for bm in bad_models:
                self.assertNotEqual(self.run_cli("resolve", "--flow", flow, "--override-model", bm).returncode, 0, f"{flow} accepted {bm}")
            ok = self.run_cli("resolve", "--flow", flow, "--override-effort", "xhigh", "--json")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["effort"], "XHigh")

        # C-3: Medium-floor locked flows reject < Medium and non-frontier, allow High/XHigh
        for flow in ("deep_synthesis", "spec_author"):
            self.assertNotEqual(self.run_cli("resolve", "--flow", flow, "--effort", "Low").returncode, 0)
            self.assertNotEqual(self.run_cli("resolve", "--flow", flow, "--override-effort", "Minimal").returncode, 0)
            for bm in bad_models:
                self.assertNotEqual(self.run_cli("resolve", "--flow", flow, "--override-model", bm).returncode, 0, f"{flow} accepted {bm}")
            for good_eff in ("High", "XHigh"):
                ok = self.run_cli("resolve", "--flow", flow, "--override-effort", good_eff, "--json")
                self.assertEqual(ok.returncode, 0, ok.stderr)
                self.assertEqual(json.loads(ok.stdout)["effort"], good_eff)

        # override --slot frontier rejects non-frontier catalog models, lower-tier aliases, unknown IDs, and effort < High
        for bm in ("w-1", "f-1", "F-1", "flash", "FLASH", "flash_lite", "flash-lite", "unknown-id"):
            self.assertNotEqual(self.run_cli("override", "--slot", "frontier", "--model", bm).returncode, 0, f"override accepted {bm}")
        self.assertEqual(self.run_cli("override", "--slot", "frontier", "--model", "pro").returncode, 0)
        for bad_eff in ("Medium", "Low", "Minimal"):
            self.assertNotEqual(self.run_cli("override", "--slot", "frontier", "--model", "fr-1", "--effort", bad_eff).returncode, 0)
        self.assertEqual(self.run_cli("override", "--slot", "frontier", "--model", "fr-1", "--effort", "High").returncode, 0)
        self.assertEqual(self.run_cli("override", "--slot", "frontier", "--clear").returncode, 0)

    def test_security_symlinks_validation_and_atomicity(self) -> None:
        # Symlink target (dangling and existing) rejected
        real_target = self.tmpdir / "real.json"
        real_target.write_text("{}", encoding="utf-8")
        sym_file = self.tmpdir / "sym.json"
        sym_file.symlink_to(real_target)
        for cmd in (("init",), ("resolve", "--flow", "coding"), ("status",)):
            r = self.run_cli(*cmd, "--registry", str(sym_file))
            self.assertNotEqual(r.returncode, 0, f"Expected symlink reject for {cmd}")

        dangling = self.tmpdir / "dangling.json"
        dangling.symlink_to(self.tmpdir / "nope.json")
        self.assertNotEqual(self.run_cli("init", "--registry", str(dangling)).returncode, 0)

        # Symlink parent directory rejected
        real_dir = self.tmpdir / "real_dir"
        real_dir.mkdir()
        sym_dir = self.tmpdir / "sym_dir"
        sym_dir.symlink_to(real_dir)
        self.assertNotEqual(self.run_cli("init", "--registry", str(sym_dir / "reg.json")).returncode, 0)

        # Symlink --file rejected on ingest
        sym_cat = self.tmpdir / "sym-cat.json"
        sym_cat.symlink_to(real_target)
        self.assertNotEqual(self.run_cli("ingest", "--file", str(sym_cat)).returncode, 0)

        # Malformed payloads rejected without leaving temp files
        bad_raw_payloads = [
            "{not json",
            json.dumps({"not": "a list"}),
            '[{"id":"a","label":"b","slot":"fast","strength_rank":NaN,"released_at":"2026-01-01","available":true,"source":"s","verified_at":"2026-01-01"}]',
            '[{"id":"a","label":"b","slot":"fast","strength_rank":Infinity,"released_at":"2026-01-01","available":true,"source":"s","verified_at":"2026-01-01"}]',
            json.dumps([make_entry("bad\nid", "fast")]),
            json.dumps([make_entry("bad\x1b[31m", "fast")]),
            json.dumps([make_entry("a", "fast", label="lbl\x00x")]),
            json.dumps([make_entry("a", "fast", source="src\r\n")]),
            json.dumps([make_entry("a", "ultra")]),
            json.dumps([make_entry("a", "fast", released_at="2026-13-01")]),
            json.dumps([make_entry("a", "fast", verified_at="20260101")]),
            json.dumps([make_entry("a", "fast", rank=True)]),
            json.dumps([make_entry("a", "fast", available=1)]),
            json.dumps([make_entry("a", "fast", deprecated="no")]),
            json.dumps([make_entry("a", "fast", efforts=["Extreme"])]),
            json.dumps([make_entry("dup", "fast"), make_entry("dup", "workhorse")]),
            json.dumps([{**make_entry("a", "fast"), "unexpected": 1}]),
        ]
        for payload in bad_raw_payloads:
            res = self.run_cli("ingest", "--stdin", stdin_data=payload)
            self.assertNotEqual(res.returncode, 0, f"Expected reject for payload: {payload}")
        self.assert_no_temp_files(self.tmpdir)

        # Control chars on override rejected
        self.assertNotEqual(self.run_cli("override", "--slot", "fast", "--model", "bad\nid").returncode, 0)

        # Corrupt registry schema rejected on resolve
        self.registry.write_text(json.dumps({"schema_version": 1, "ttl_days": True}), encoding="utf-8")
        self.assertNotEqual(self.run_cli("resolve", "--flow", "coding").returncode, 0)
        self.registry.write_text(json.dumps({"schema_version": 1, "ttl_days": 7, "extra": 1}), encoding="utf-8")
        self.assertNotEqual(self.run_cli("resolve", "--flow", "coding").returncode, 0)
        self.registry.write_text('{"schema_version": 1, "ttl_days": NaN}', encoding="utf-8")
        self.assertNotEqual(self.run_cli("resolve", "--flow", "coding").returncode, 0)

    def test_tampered_active_and_override_fail_closed(self) -> None:
        self.assertEqual(self.ingest_entries([
            make_entry("f-1", "fast", rank=10),
            make_entry("w-1", "workhorse", rank=10),
            make_entry("fr-1", "frontier", rank=10),
        ], today="2026-12-10").returncode, 0)
        self.assertEqual(self.run_cli("approve", "--slot", "frontier", "--id", "fr-1").returncode, 0)
        base = json.loads(self.registry.read_text(encoding="utf-8"))

        # Tampered active.frontier fails closed on all locked flows
        for bad in ("w-1", "f-1", "F-1", "flash", "flash_lite", "flash-lite", "unknown-id"):
            tampered = dict(base, active={**base["active"], "frontier": bad})
            self.registry.write_text(json.dumps(tampered), encoding="utf-8")
            for flow in ("reviewer", "deep_synthesis"):
                res = self.run_cli("resolve", "--flow", flow)
                self.assertNotEqual(res.returncode, 0, f"tampered active {bad} passed {flow}")

        # Tampered user_overrides.frontier fails closed on all locked flows
        for bad in ("w-1", "F-1", "FLASH", "flash_lite", "flash-lite", "dropped-id"):
            tampered = dict(base, user_overrides={"frontier": {"model": bad, "effort": "High"}})
            self.registry.write_text(json.dumps(tampered), encoding="utf-8")
            for flow in ("reviewer", "spec_author"):
                res = self.run_cli("resolve", "--flow", flow)
                self.assertNotEqual(res.returncode, 0, f"tampered override {bad} passed {flow}")

        # Catalog entry named "pro" with slot "fast" must NOT bypass allowlist
        spoofed = dict(base, models=base["models"] + [make_entry("pro", "fast", rank=1)], active={**base["active"], "frontier": "pro"})
        self.registry.write_text(json.dumps(spoofed), encoding="utf-8")
        self.assertNotEqual(self.run_cli("resolve", "--flow", "reviewer").returncode, 0)

    def test_slot_reclassification_guards(self) -> None:
        self.assertEqual(self.ingest_entries([
            make_entry("f-1", "fast", rank=10),
            make_entry("w-1", "workhorse", rank=10),
            make_entry("fr-1", "frontier", rank=10),
            make_entry("fr-2", "frontier", rank=15),
        ], today="2026-12-10").returncode, 0)
        self.assertEqual(self.run_cli("approve", "--slot", "frontier", "--id", "fr-1").returncode, 0)
        before = self.registry.read_text(encoding="utf-8")

        # F-02: upward reclassification into frontier rejected without mutating registry
        for bad_id, old_slot in (("f-1", "fast"), ("F-1", "fast"), ("w-1", "workhorse")):
            res = self.ingest_entries([make_entry(bad_id, "frontier", rank=20)], today="2026-12-11")
            self.assertNotEqual(res.returncode, 0, f"upward reclass {old_slot}->{bad_id} allowed")
            self.assertEqual(self.registry.read_text(encoding="utf-8"), before)

        # C-2: downward reclassification of active frontier queues deprecation without auto-swap
        r = self.ingest_entries([
            make_entry("fr-1", "workhorse", rank=10),
            make_entry("fr-2", "frontier", rank=15),
        ], today="2026-12-12")
        self.assertEqual(r.returncode, 0, r.stderr)
        st = json.loads(self.run_cli("status", "--today", "2026-12-12", "--json").stdout)
        self.assertEqual(st["active"]["frontier"], "fr-1")
        self.assertEqual(st["pending"][0]["kind"], "deprecation")
        self.assertIn("reclassified", st["pending"][0]["reason"])
        self.assertNotEqual(self.run_cli("resolve", "--flow", "reviewer", "--today", "2026-12-12").returncode, 0)
        self.assertEqual(self.run_cli("approve", "--slot", "frontier", "--id", "fr-2").returncode, 0)
        ok = json.loads(self.run_cli("resolve", "--flow", "reviewer", "--today", "2026-12-12", "--json").stdout)
        self.assertEqual(ok["model"], "fr-2")

    def test_fifo_input_rejected_without_blocking(self) -> None:
        if not hasattr(os, "mkfifo"):
            self.skipTest("mkfifo unavailable")
        fifo_cat = self.tmpdir / "cat.fifo"
        os.mkfifo(fifo_cat)
        r_cat = self.run_cli("ingest", "--file", str(fifo_cat), timeout=2.0)
        self.assertNotEqual(r_cat.returncode, 0)
        fifo_reg = self.tmpdir / "reg.fifo"
        os.mkfifo(fifo_reg)
        for cmd in (("resolve", "--flow", "coding"), ("status",)):
            r_reg = self.run_cli(*cmd, "--registry", str(fifo_reg), timeout=2.0)
            self.assertNotEqual(r_reg.returncode, 0, f"FIFO accepted for {cmd}")

    def test_f04_f05_validation_dos_and_ansi_hardening(self) -> None:
        bad_payloads = [
            json.dumps([make_entry("a", "fast", rank=-5)]),
            json.dumps([make_entry("a", "fast", rank=-0.01)]),
            '[{"id":"a","label":"b","slot":"fast","strength_rank":' + ("1" + "0" * 400) + ',"released_at":"2026-01-01","available":true,"source":"s","verified_at":"2026-01-01"}]',
            '[{"id":"a","label":"b","slot":"fast","strength_rank":1e400,"released_at":"2026-01-01","available":true,"source":"s","verified_at":"2026-01-01"}]',
            "[" * 2000 + "]" * 2000,
            '[{"id":"a","id":"b","label":"l","slot":"fast","strength_rank":1,"released_at":"2026-01-01","available":true,"source":"s","verified_at":"2026-01-01"}]',
            json.dumps([make_entry("f-1", "fast"), make_entry("F-1", "fast")]),
        ]
        for payload in bad_payloads:
            res = self.run_cli("ingest", "--stdin", stdin_data=payload)
            self.assertNotEqual(res.returncode, 0, f"Expected reject for: {payload[:60]}")

        # Oversized stdin and file (> 1 MiB)
        oversized = "[" + (" " * 1_048_577) + "]"
        self.assertNotEqual(self.run_cli("ingest", "--stdin", stdin_data=oversized).returncode, 0)
        big_file = self.tmpdir / "big.json"
        big_file.write_text(oversized, encoding="utf-8")
        self.assertNotEqual(self.run_cli("ingest", "--file", str(big_file)).returncode, 0)

        # Duplicate JSON keys in registry and malformed last_diff entries
        self.registry.write_text('{"schema_version":1,"schema_version":1,"ttl_days":7}', encoding="utf-8")
        self.assertNotEqual(self.run_cli("status").returncode, 0)

        base_reg = {
            "schema_version": 1, "ttl_days": 7, "last_verified_at": "2026-12-20",
            "models": [make_entry("fr-1", "frontier", rank=10)], "active": {"frontier": "fr-1"},
            "user_overrides": {}, "pending": [],
            "last_diff": {"added": [], "removed": [], "promoted": [], "deprecated": [], "pending": []},
        }
        bad_diffs = [
            {**base_reg["last_diff"], "added": ["ok\x1b[31m"]},
            {**base_reg["last_diff"], "added": [{"evil": 1}]},
            {**base_reg["last_diff"], "promoted": [{"slot": "fast", "from": None, "to": "x\n"}]},
            {**base_reg["last_diff"], "promoted": [{"extra": 1}]},
            {**base_reg["last_diff"], "pending": [{"bad": "schema"}]},
        ]
        for bd in bad_diffs:
            self.registry.write_text(json.dumps({**base_reg, "last_diff": bd}), encoding="utf-8")
            self.assertNotEqual(self.run_cli("resolve", "--flow", "coding").returncode, 0)

        # Future last_verified_at -> stale: True + future_verified_at warning
        self.registry.write_text(json.dumps({**base_reg, "last_verified_at": "2026-12-25"}), encoding="utf-8")
        fut_res = json.loads(self.run_cli("resolve", "--flow", "reviewer", "--today", "2026-12-20", "--json").stdout)
        self.assertTrue(fut_res["stale"])
        self.assertEqual(fut_res["age_days"], -5)
        self.assertTrue(any("future_verified_at" in w for w in fut_res["warnings"]))
        fut_st = json.loads(self.run_cli("status", "--today", "2026-12-20", "--json").stdout)
        self.assertTrue(fut_st["stale"])
        self.assertTrue(any("future_verified_at" in w for w in fut_st["warnings"]))

        # F-05: ANSI control chars in approve --id and user_overrides keys rejected without echoing raw ESC
        ansi_res = self.run_cli("approve", "--slot", "frontier", "--id", "fr-1\x1b[31m")
        self.assertNotEqual(ansi_res.returncode, 0)
        self.assertNotIn("\x1b", ansi_res.stderr)
        self.registry.write_text(json.dumps({**base_reg, "user_overrides": {"\x1b[31mbad": {"model": "fr-1", "effort": "High"}}}), encoding="utf-8")
        ansi_ov = self.run_cli("status")
        self.assertNotEqual(ansi_ov.returncode, 0)
        self.assertNotIn("\x1b", ansi_ov.stderr)

    def test_transitive_replaces_and_missing_override_warning(self) -> None:
        # C-4: transitive replaces through unavailable/deprecated intermediates; dead-end does not supersede
        r1 = self.ingest_entries([
            make_entry("w-1", "workhorse", rank=50, released_at="2026-01-01"),
            make_entry("w-2", "workhorse", rank=40, available=False, replaces="w-1"),
            make_entry("w-3", "workhorse", rank=5, released_at="2026-03-01", replaces="w-2"),
            make_entry("w-4", "workhorse", rank=99, available=False, replaces="w-3"),
            make_entry("fr-1", "frontier", rank=50, released_at="2026-01-01"),
            make_entry("fr-2", "frontier", rank=40, deprecated=True, replaces="fr-1"),
            make_entry("fr-3", "frontier", rank=5, released_at="2026-03-01", replaces="fr-2"),
            make_entry("fr-4", "frontier", rank=99, available=False, replaces="fr-3"),
        ], today="2026-12-01")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        d1 = json.loads(r1.stdout)
        self.assertEqual(d1["active"]["workhorse"], "w-3")

        # Seed active frontier as fr-1, then re-ingest chain: fr-3 must queue frontier_upgrade via fr-2
        base = json.loads(self.registry.read_text(encoding="utf-8"))
        base["active"]["frontier"] = "fr-1"
        self.registry.write_text(json.dumps(base), encoding="utf-8")
        r2 = self.ingest_entries([
            make_entry("fr-1", "frontier", rank=50, released_at="2026-01-01"),
            make_entry("fr-2", "frontier", rank=40, deprecated=True, replaces="fr-1"),
            make_entry("fr-3", "frontier", rank=5, released_at="2026-03-01", replaces="fr-2"),
            make_entry("fr-4", "frontier", rank=99, available=False, replaces="fr-3"),
        ], today="2026-12-02")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        st2 = json.loads(self.run_cli("status", "--today", "2026-12-02", "--json").stdout)
        self.assertEqual(st2["pending"][0]["kind"], "frontier_upgrade")
        self.assertEqual(st2["pending"][0]["id"], "fr-3")

        # Dead-end unavailable + self-cycle through unavailable intermediate must not queue upgrade
        r3 = self.ingest_entries([
            make_entry("fr-1", "frontier", rank=10, replaces="fr-off"),
            make_entry("fr-off", "frontier", rank=40, available=False, replaces="fr-1"),
            make_entry("fr-2", "frontier", rank=5),
        ], today="2026-12-03")
        self.assertEqual(r3.returncode, 0, r3.stderr)
        st3 = json.loads(self.run_cli("status", "--today", "2026-12-03", "--json").stdout)
        self.assertEqual(st3["pending_count"], 0)

        # C-10: reclassified user_override emits override_warning on ingest and slot mismatch warning on resolve
        self.assertEqual(self.run_cli("override", "--slot", "workhorse", "--model", "w-1").returncode, 0)
        r5 = self.ingest_entries([make_entry("w-1", "fast", rank=10)], today="2026-12-05")
        self.assertEqual(r5.returncode, 0, r5.stderr)
        st5 = json.loads(self.run_cli("status", "--today", "2026-12-05", "--json").stdout)
        self.assertTrue(any(p["kind"] == "override_warning" and "reclassified to 'fast'" in p["reason"] for p in st5["pending"]))
        res_reclass = json.loads(self.run_cli("resolve", "--flow", "coding", "--today", "2026-12-05", "--json").stdout)
        self.assertTrue(any("slot mismatch" in w for w in res_reclass["warnings"]))

        # C-6: missing user_override emits override_warning on ingest and warning on resolve
        self.assertEqual(self.run_cli("override", "--slot", "workhorse", "--model", "gone-model").returncode, 0)
        r4 = self.ingest_entries([make_entry("w-1", "workhorse", rank=10)], today="2026-12-04")
        self.assertEqual(r4.returncode, 0, r4.stderr)
        st4 = json.loads(self.run_cli("status", "--today", "2026-12-04", "--json").stdout)
        self.assertTrue(any(p["kind"] == "override_warning" and "missing" in p["reason"] for p in st4["pending"]))
        res_ov = json.loads(self.run_cli("resolve", "--flow", "coding", "--today", "2026-12-04", "--json").stdout)
        self.assertTrue(any("missing" in w for w in res_ov["warnings"]))

    def test_install_sh_initializes_registry_preserves_overrides_and_doctor(self) -> None:
        install_sh = REPO_ROOT / "install.sh"
        with tempfile.TemporaryDirectory() as iso_tmp:
            iso = Path(iso_tmp)
            plugins_dir = iso / "plugins"
            config_dir = iso / "config"
            env = os.environ.copy()
            env.pop("AGY_MPM_MODELS_FILE", None)
            env.update({
                "AGY_PLUGINS_DIR": str(plugins_dir),
                "AGY_CONFIG_DIR": str(config_dir),
                "HOME": str(iso),
                "AGY_MPM_SKIP_DOCTOR_TESTS": "1",
            })

            res1 = subprocess.run(
                ["bash", str(install_sh), "--lang", "en", "--no-landscape"],
                text=True, capture_output=True, env=env, check=False, timeout=15.0,
            )
            self.assertEqual(res1.returncode, 0, res1.stderr)
            self.assertIn("Initialized model registry:", res1.stdout)

            reg_path = config_dir / "mpm-models.json"
            self.assertTrue(reg_path.is_file())
            self.assert_mode_0600(reg_path)
            reg_data = json.loads(reg_path.read_text(encoding="utf-8"))
            self.assertEqual(reg_data["ttl_days"], 7)

            # Set a user override and confirm re-running install.sh preserves it.
            ov = self.run_cli(
                "override", "--slot", "workhorse", "--model", "pinned-w", "--effort", "High",
                use_registry=False, env_override={"AGY_MPM_MODELS_FILE": str(reg_path)},
            )
            self.assertEqual(ov.returncode, 0, ov.stderr)

            res2 = subprocess.run(
                ["bash", str(install_sh), "--lang", "en", "--no-landscape"],
                text=True, capture_output=True, env=env, check=False, timeout=15.0,
            )
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertNotIn("Initialized model registry:", res2.stdout)
            reg_after = json.loads(reg_path.read_text(encoding="utf-8"))
            self.assertEqual(reg_after["user_overrides"]["workhorse"], {"model": "pinned-w", "effort": "High"})

            # --doctor prints Model Registry status (stale after init) and exits 0.
            doc1 = subprocess.run(
                ["bash", str(install_sh), "--doctor"],
                text=True, capture_output=True, env=env, check=False, timeout=15.0,
            )
            self.assertEqual(doc1.returncode, 0, doc1.stderr)
            self.assertIn("Model Registry: [INFO] stale", doc1.stdout)
            self.assertIn("All doctor health checks passed.", doc1.stdout)

            # Respect AGY_MPM_MODELS_FILE override for fresh and missing status in --doctor.
            custom_reg = iso / "custom-models.json"
            cat_path = iso / "cat.json"
            cat_path.write_text(json.dumps([make_entry("w-1", "workhorse", rank=10)]), encoding="utf-8")
            ing = self.run_cli(
                "ingest", "--file", str(cat_path),
                use_registry=False, env_override={"AGY_MPM_MODELS_FILE": str(custom_reg)},
            )
            self.assertEqual(ing.returncode, 0, ing.stderr)

            fresh_env = dict(env, AGY_MPM_MODELS_FILE=str(custom_reg))
            doc2 = subprocess.run(
                ["bash", str(install_sh), "--doctor"],
                text=True, capture_output=True, env=fresh_env, check=False, timeout=15.0,
            )
            self.assertEqual(doc2.returncode, 0, doc2.stderr)
            self.assertIn("Model Registry: [OK] fresh", doc2.stdout)

            missing_env = dict(env, AGY_MPM_MODELS_FILE=str(iso / "missing-models.json"))
            doc3 = subprocess.run(
                ["bash", str(install_sh), "--doctor"],
                text=True, capture_output=True, env=missing_env, check=False, timeout=15.0,
            )
            self.assertEqual(doc3.returncode, 0, doc3.stderr)
            self.assertIn("Model Registry: [INFO] missing", doc3.stdout)

            corrupt_reg = iso / "corrupt-models.json"
            corrupt_reg.write_text("{not valid json", encoding="utf-8")
            corrupt_env = dict(env, AGY_MPM_MODELS_FILE=str(corrupt_reg))
            doc4 = subprocess.run(
                ["bash", str(install_sh), "--doctor"],
                text=True, capture_output=True, env=corrupt_env, check=False, timeout=15.0,
            )
            self.assertEqual(doc4.returncode, 0, doc4.stderr)
            self.assertIn("Model Registry: [WARN] invalid/unreadable", doc4.stdout)
            self.assertNotIn("Model Registry: [INFO] missing", doc4.stdout)


if __name__ == "__main__":
    unittest.main()
