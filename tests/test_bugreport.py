"""Comprehensive stdlib unittest suite for scripts/mpm-bugreport.py."""

import ast
import http.server
import importlib.util
import io
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "mpm-bugreport.py"
RU_SCRIPT_PATH = REPO_ROOT / "ru" / "scripts" / "mpm-bugreport.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("mpm_bugreport", str(SCRIPT_PATH))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mpm_bugreport"] = mod
    spec.loader.exec_module(mod)
    return mod


BR = _load_module()

# Construct synthetic test credentials dynamically so repo secret scans stay clean.
FAKE_PEM = "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIEowIBAAKCAQEAtest\n-----END RSA " + "PRIVATE KEY-----"
FAKE_SK = "sk-" + "ProjAbCdEf1234567890"
FAKE_GHP = "ghp_" + "A1B2C3D4E5F6G7H8I9J0K1L2"
FAKE_GHO = "gho_" + "Z9Y8X7W6V5U4T3S2R1Q0P9O8"
FAKE_PAT = "github_pat_" + "11ABCDEFG_0123456789abcd"
FAKE_AKIA = "AKIA" + "IOSFODNN7EXAMPLE"
FAKE_AIZA = "AIza" + "SyA1234567890abcdefghijk"
FAKE_XOXB = "xoxb-" + "123456789-987654321-abcdef"
FAKE_NPM = "npm_" + "AbCdEfGhIjKlMnOpQrStUvWx"
FAKE_JWT = "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0." + "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
FAKE_BEARER = "Bear" + "er " + "tok_9876543210abcdefghij"
FAKE_BASIC_HDR = "Authorization: " + "Bas" + "ic " + "dXNlcjpwYXNzd29yZDE="
FAKE_ASIA = "ASIA" + "IOSFODNN7EXAMPLE"
FAKE_TG = "123456789:" + "AA" + "HdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"
FAKE_GLPAT = "glpat-" + "AbCdEf1234567890"
FAKE_HF = "hf_" + "AbCdEf1234567890XyZ12"
FAKE_R8 = "r8_" + "AbCdEf1234567890XyZ12"
FAKE_SK_LIVE = "sk_" + "live_" + "51HAbCdEf123456"
FAKE_SK_TEST = "sk_" + "test_" + "51HAbCdEf123456"
FAKE_RK_LIVE = "rk_" + "live_" + "51HAbCdEf123456"
FAKE_XOXE = "xoxe-" + "1-AbCdEf12345678"
FAKE_XAPP = "xapp-" + "1-A12345678-xyz"
FAKE_SK_ANT = "sk-" + "ant-" + "api03-AbCdEf123456"
FAKE_GHU = "ghu_" + "A1B2C3D4E5F6G7H8I9J0"
FAKE_GHS = "ghs_" + "A1B2C3D4E5F6G7H8I9J0"
FAKE_GHR = "ghr_" + "A1B2C3D4E5F6G7H8I9J0"
FAKE_JWT_NONE = "eyJhbGciOiJub25lIn0." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0."
FAKE_JWT_SPACED = "eyAiYWxnIjogIm5vbmUifQ." + "eyJzdWIiOiAiMTIzNCJ9."


def _make_draft(**overrides: Any) -> Dict[str, Any]:
    draft: Dict[str, Any] = {
        "component": "swarm-stop-guard",
        "title": "Sample bug title",
        "summary": "Summary of the issue",
        "expected": "Should succeed",
        "actual": "Failed cleanly",
        "repro_steps": ["Step one", "Step two"],
        "error_code": "E_TEST",
        "structural_trace": "main -> helper",
        "user_note": "No extra note",
        "redact_terms": [],
        "edition": "en",
    }
    draft.update(overrides)
    return draft


class _MockWorkerHandler(http.server.BaseHTTPRequestHandler):
    responses: Dict[str, Tuple[int, Dict[str, Any]]] = {}
    requests: List[Dict[str, Any]] = []

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        self.requests.append({
            "path": self.path,
            "headers": {k.lower(): v for k, v in self.headers.items()},
            "body": body,
        })
        code, payload = self.responses.get(self.path, (201, {"ok": True, "reportId": "rpt-12345", "delivered": ["github"]}))
        if code in (301, 302, 307):
            self.send_response(code)
            self.send_header("Location", "http://127.0.0.1:9/never")
            self.end_headers()
            return
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class TestRedaction(unittest.TestCase):
    def test_secrets_paths_network_and_url_allowlist(self) -> None:
        ctx = BR.create_redact_context()
        sample = "\n".join([
            FAKE_PEM,
            f"keys: {FAKE_SK} {FAKE_GHP} {FAKE_GHO} {FAKE_PAT} {FAKE_AKIA}",
            f"more: {FAKE_AIZA} {FAKE_XOXB} {FAKE_NPM} {FAKE_JWT}",
            f"auth: {FAKE_BEARER} | {FAKE_BASIC_HDR}",
            'assign: api_key="mysecretval123" password=hunter2 token: tok999 secret=s3cr',
            "paths: /Users/alice/work/a.py /home/bob/src/b.py C:\\Users\\carol\\doc\\c.txt",
            "contact: alice.smith+tag@corp.example.org 192.168.10.22 2001:db8::1 +1 (415) 555-0199 415-555-0123",
            "phones: +44 20 7946 0958 | +7 999 123-45-67 | +49 30 123456 | +14155550199 | +1 (415) 555-0199 2026-12-26",
            "urls: https://internal.corp.example/api?x=1 postgres://u:p@db.local/app",
            "evil: https://github.com/asabadyr/gemini-mpm-evil/repo https://github.com/other/priv https://x.antigravity.google/",
            "keep: https://github.com/asabadyr/gemini-mpm/issues/42 https://antigravity.google/docs",
            "safe: std::vector aa::bb 2026-12-26 python 3.11.6",
        ])
        out = BR.redact_text(sample, ctx)
        for leak in (
            FAKE_SK, FAKE_GHP, FAKE_GHO, FAKE_PAT, FAKE_AKIA, FAKE_AIZA,
            FAKE_XOXB, FAKE_NPM, FAKE_JWT, "tok_9876543210abcdefghij",
            "dXNlcjpwYXNzd29yZDE=", "mysecretval123", "hunter2", "tok999", "s3cr",
            "PRIVATE KEY", "alice", "bob", "carol", "alice.smith+tag@corp.example.org",
            "192.168.10.22", "2001:db8::1", "555-0199", "555-0123", "7946 0958", "123-45-67", "123456", "+14155550199",
            "internal.corp.example", "db.local", "gemini-mpm-evil", "other/priv",
            "x.antigravity.google",
        ):
            self.assertNotIn(leak, out)
        self.assertIn("<REDACTED:PEM_KEY>", out)
        self.assertIn("<REDACTED:SECRET>", out)
        self.assertIn("<HOME>/work/a.py", out)
        self.assertIn("<HOME>/src/b.py", out)
        self.assertIn("<HOME>\\doc\\c.txt", out)
        self.assertIn("<EMAIL>", out)
        self.assertIn("<IP>", out)
        self.assertIn("<PHONE>", out)
        self.assertIn("<URL>", out)
        self.assertIn("https://github.com/asabadyr/gemini-mpm/issues/42", out)
        self.assertIn("https://antigravity.google/docs", out)
        self.assertIn("std::vector", out)
        self.assertIn("aa::bb", out)
        self.assertIn("2026-12-26", out)
        self.assertIn("3.11.6", out)
        self.assertEqual(BR.scan_secrets(out), [])

    def test_deterministic_uuid_and_project_terms(self) -> None:
        u1 = "123e4567-e89b-12d3-a456-426614174000"
        u2 = "99999999-8888-7777-6666-555555555555"
        ctx = BR.create_redact_context(["Acme", "Acme-Payments"], cwd_basename="mysecretrepo")
        t1 = BR.redact_text(f"id={u1} proj=Acme-Payments repo=mysecretrepo", ctx)
        t2 = BR.redact_text(f"again={u1.upper()} other={u2} base=acme url=https://github.com/asabadyr/gemini-mpm", ctx)
        self.assertIn("<ID_1>", t1)
        self.assertIn("<ID_1>", t2)
        self.assertIn("<ID_2>", t2)
        self.assertIn("<PROJECT_1>", t1)
        self.assertIn("<PROJECT_2>", t1)
        self.assertIn("<PROJECT_3>", t2)
        self.assertNotIn("acme", t2.lower())
        self.assertNotIn("mysecretrepo", t1.lower())
        self.assertIn("https://github.com/asabadyr/gemini-mpm", t2)

        generic_ctx = BR.create_redact_context([], cwd_basename="src")
        self.assertEqual(generic_ctx["terms"], [])
        allow_ctx = BR.create_redact_context([], cwd_basename="gemini-mpm")
        kept = BR.redact_text("see https://github.com/asabadyr/gemini-mpm/issues/1 and gemini-mpm", allow_ctx)
        self.assertIn("https://github.com/asabadyr/gemini-mpm/issues/1", kept)
        self.assertTrue(kept.endswith("<PROJECT_1>"))

    def test_unclosed_pem_redacted(self) -> None:
        ctx = BR.create_redact_context()
        raw = "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIEowIBAAKCAQEApartial"
        out = BR.redact_text(raw, ctx)
        self.assertEqual(out, "<REDACTED:PEM_KEY>")
        self.assertEqual(BR.scan_secrets(out), [])

    def test_expanded_tokens_headers_escaped_quotes_and_url_first(self) -> None:
        ctx = BR.create_redact_context(["AcmeCorp"])
        tokens = [
            FAKE_ASIA, FAKE_AKIA, FAKE_TG, FAKE_GLPAT, FAKE_HF, FAKE_R8,
            FAKE_SK_LIVE, FAKE_SK_TEST, FAKE_RK_LIVE, FAKE_XOXB, FAKE_XOXE,
            FAKE_XAPP, FAKE_SK, FAKE_SK_ANT, FAKE_GHP, FAKE_GHO, FAKE_GHU,
            FAKE_GHS, FAKE_GHR, FAKE_PAT, FAKE_JWT_NONE, FAKE_JWT_SPACED,
        ]
        for tok in tokens:
            self.assertTrue(BR.scan_secrets(tok), f"scan_secrets missed {tok[:12]}")
            red = BR.redact_text(f"val {tok} end", ctx)
            self.assertNotIn(tok, red, f"redact_text leaked {tok[:12]}")
            self.assertEqual(BR.scan_secrets(red), [], f"post-redact hit for {tok[:12]}: {red}")

        sample = "\n".join([
            f"url1: https://evil.example/api?token=abc;tenant=foo",
            f"url2: https://evil.example/cb?token={FAKE_GHP}&tenant=AcmeCorp",
            "hdr1: Authorization: Token my_tok_val_12345",
            'hdr2: Authorization: Digest username="Mufasa", realm="testrealm", response="deadbeef123"',
            "hdr3: Authorization: ApiKey my_api_val_987",
            f"hdr4: Authorization: AWS4-HMAC-SHA256 Credential={FAKE_AKIA}/us-east-1, Signature=sig999",
            "hdr5: Proxy-Authorization: Token proxy_tok_xyz",
            "hdr6: Cookie: sid=abc123; csrf=xyz789",
            "hdr7: Set-Cookie: sid=sess999; HttpOnly; Secure; Path=/",
            'hdr8: {"Cookie": "sid=a\\"b; c=d", "keep": "ok"}',
            'hdr9: {"Authorization": "Token q\\"val", "keep2": "ok"}',
            'assign1: api_key="foo\\"bar\\"baz" keep3=1',
            "assign2: password='it\\'s_secret' keep4=1",
            "assign3: AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYsecret",
            'assign4: secret_access_key="s_acc_99" access_key="acc_88" x-api-key="xak_77"',
        ])
        out = BR.redact_text(sample, ctx)
        for leak in (
            "tenant=foo", "AcmeCorp", "<URL><REDACTED:SECRET>", "my_tok_val_12345", "Mufasa",
            "testrealm", "deadbeef123", "my_api_val_987", "sig999", "proxy_tok_xyz",
            "abc123", "xyz789", "sess999", 'a\\"b', 'q\\"val', 'foo\\"bar\\"baz',
            "it\\'s_secret", "wJalrXUtnFEMI", "s_acc_99", "acc_88", "xak_77",
        ):
            self.assertNotIn(leak, out, f"leak={leak}\nout={out}")
        for kept in ('"keep": "ok"', '"keep2": "ok"', "keep3=1", "keep4=1"):
            self.assertIn(kept, out)
        self.assertEqual(BR.scan_secrets(out), [])
        self.assertEqual(BR.scan_secrets(json.dumps({"s": out})), [])

    def test_strict_url_allowlist_and_malformed(self) -> None:
        ctx = BR.create_redact_context(["AcmeCorp"])
        bad_urls = [
            "http://github.com/asabadyr/gemini-mpm",
            "https://github.com:8443/asabadyr/gemini-mpm",
            "https://github.com:443/asabadyr/gemini-mpm",
            "https://github.com/asabadyr/gemini-mpm?tenant=AcmeCorp",
            "https://github.com/asabadyr/gemini-mpm#AcmeCorp",
            "https://github.com/asabadyr/gemini-mpm/../other",
            "https://github.com/asabadyr/gemini-mpm/issues/../other",
            "https://github.com/asabadyr/gemini-mpm/%2e%2e/secret",
            "https://github.com/asabadyr/gemini-mpm\\secret",
            "https://antigravity.google/#AcmeCorp",
            "https://antigravity.google:8443/docs",
            "https://github.com/asabadyr/gemini-mpm-evil/repo",
            "https://user:pass@antigravity.google/docs",
            "https://[invalid/url",
        ]
        for u in bad_urls:
            self.assertFalse(BR._is_allowed_url(u), u)
            self.assertNotIn("AcmeCorp", BR._redact_terms(u, ctx), u)
        for ok_u in (
            "https://github.com/asabadyr/gemini-mpm",
            "https://github.com/asabadyr/gemini-mpm/issues/42",
            "https://antigravity.google/docs",
        ):
            self.assertTrue(BR._is_allowed_url(ok_u), ok_u)
        self.assertEqual(BR.redact_text("bad https://[invalid/url ok", ctx), "bad <URL> ok")

    def test_balanced_url_parens_and_brackets(self) -> None:
        ctx = BR.create_redact_context()
        self.assertEqual(BR.redact_text("https://evil.example/foo(1)/secret_tail", ctx), "<URL>")
        self.assertEqual(BR.redact_text("(see https://evil.example/foo(1)/secret_tail)", ctx), "(see <URL>)")
        self.assertEqual(BR.redact_text("[https://evil.example/a[0]/b]", ctx), "[<URL>]")
        self.assertEqual(BR.redact_text("[d](https://antigravity.google/docs(v2))", ctx), "[d](https://antigravity.google/docs(v2))")

    def test_auth_scan_json_escape_false_positive_and_positives(self) -> None:
        for clean in (
            r'{"s": "Authorization: \"<REDACTED:SECRET>\""}',
            r'{"s": "Cookie: \"none\""}',
            r'{"s": "Authorization: \"\""}',
            "Authorization: <REDACTED:SECRET>",
        ):
            self.assertEqual(BR.scan_secrets(clean), [], clean)
        for dirty in (
            r'{"s": "Authorization: \"Token abc123\""}',
            r'{"s": "Cookie: \"sid=123\""}',
            r'{"s": "Authorization: \"none extra\""}',
            r'prefix\nCookie: sid=123',
        ):
            self.assertTrue(BR.scan_secrets(dirty), dirty)

    def test_url_scrubbed_before_secret_and_assignment(self) -> None:
        ctx = BR.create_redact_context(["AcmeCorp"])
        raw = f"https://evil.example/api?token={FAKE_GHP};tenant=AcmeCorp&x=1"
        self.assertEqual(BR.redact_text(raw, ctx), "<URL>")

    def test_json_escape_secret_scan_and_redos_timing(self) -> None:
        for esc in (r"\n", r"\t", r"\r"):
            self.assertTrue(BR.scan_secrets(f"prefix{esc}{FAKE_GHP}"), esc)
            self.assertTrue(BR.scan_secrets(f"prefix{esc}{FAKE_ASIA}"), esc)
            self.assertNotIn(FAKE_GHP, BR.redact_text(f"prefix{esc}{FAKE_GHP}", BR.create_redact_context()))
        probes = [
            "a" * 12000 + "!",
            ("a." * 6000) + "@x",
            "Basic " + "A" * 12000,
            "Bearer " + "A" * 12000,
            ("a_" * 6000) + "secret",
            ("a-" * 6000) + "token",
            'Authorization: "' + "\\a" * 6000,
            'token="' + "\\a" * 6000,
            "https://evil.example/" + "a" * 10000 + ")" * 2000,
        ]
        ctx = BR.create_redact_context()
        for probe in probes:
            t0 = time.perf_counter()
            BR.redact_text(probe, ctx)
            elapsed = time.perf_counter() - t0
            self.assertLess(elapsed, 0.1, f"ReDoS slow ({elapsed:.3f}s) on {probe[:32]!r}")

    def test_utf16_cap_without_splitting_surrogates(self) -> None:
        capped = BR._cap_str("🔥" * 160, 160)
        self.assertLessEqual(len(capped.encode("utf-16-le")) // 2, 160)
        self.assertEqual(capped.encode("utf-16-le").decode("utf-16-le"), capped)
        self.assertTrue(capped.endswith(BR.TRUNC_SUFFIX))
        small = BR._cap_str("🔥" * 20, 10)
        self.assertEqual(len(small.encode("utf-16-le")) // 2, 10)
        self.assertEqual(small, "🔥" * 5)
        draft = _make_draft(title="🔥" * 160)
        env = BR.collect_environment("en", REPO_ROOT)
        payload, _ = BR.build_payload(draft, env, BR.create_redact_context())
        self.assertLessEqual(len(payload["title"].encode("utf-16-le")) // 2, 160)

    def test_dynamic_markdown_fence_and_inline_sanitization(self) -> None:
        payload = _make_draft(
            title="bad\n# injected `t`", component="comp\n- fake `c`",
            error_code="E1\r\n`err`", repro_steps=["step\n# inject `s`"],
            structural_trace="line1\n````\n# breakout\n```\nend",
            plugin_version="4.1.0", edition="en", os="macOS",
            python_version="3.11.0", node_version=None, hooks_active=[], schema_version=1,
        )
        md = BR.render_markdown(payload)
        self.assertIn("# bad # injected 't'", md)
        self.assertIn("- **Component:** `comp - fake 'c'`", md)
        self.assertIn("- **Error Code:** `E1 'err'`", md)
        self.assertIn("1. step # inject 's'", md)
        self.assertIn("`````text\nline1\n````\n# breakout\n```\nend\n`````", md)

    def test_precap_giant_field_performance_and_bounds(self) -> None:
        giant = "a" * 500000
        draft = _make_draft(structural_trace=giant, summary=giant)
        env = BR.collect_environment("en", REPO_ROOT)
        t0 = time.perf_counter()
        payload, serialized = BR.build_payload(draft, env, BR.create_redact_context())
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.2, f"precap slow: {elapsed:.3f}s")
        self.assertLessEqual(len(payload["structural_trace"]), 12000)
        self.assertTrue(payload["structural_trace"].endswith(BR.TRUNC_SUFFIX))
        self.assertLessEqual(len(serialized.encode("utf-8")), 61440)


class TestCliAndSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.draft_file = self.tmp_path / "draft.json"
        self.draft_file.write_text(json.dumps(_make_draft()), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_main(self, argv: List[str], stdin_text: str = "") -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)):
            with redirect_stdout(out), redirect_stderr(err):
                code = BR.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_no_hostname_username_or_cwd_leakage(self) -> None:
        fake_cwd = str(self.tmp_path / "UniqueSecretRepoXYZ")
        Path(fake_cwd).mkdir()
        with mock.patch.object(os, "getcwd", return_value=fake_cwd), \
             mock.patch.object(socket, "gethostname", return_value="secret-host-99"):
            code, out, err = self._run_main(["--input", str(self.draft_file), "--format", "json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["schema_version"], 1)
        self.assertIn("PreToolUse", payload["hooks_active"])
        self.assertIn("Stop", payload["hooks_active"])
        for forbidden in ("hostname", "username", "cwd", "env", "redact_terms"):
            self.assertNotIn(forbidden, payload)
        self.assertNotIn("secret-host-99", out)
        self.assertNotIn("UniqueSecretRepoXYZ", out)
        self.assertNotIn(str(self.tmp_path), out)

    def test_preview_disclaimer_outputs_and_stdin(self) -> None:
        md_out = self.tmp_path / "report.md"
        js_out = self.tmp_path / "report.json"
        raw = json.dumps(_make_draft(repro_steps="Line 1\r\nLine 2\n"))
        code, out, err = self._run_main(
            ["--input", "-", "--out", str(md_out), "--json-out", str(js_out)],
            stdin_text=raw,
        )
        self.assertEqual(code, 0, err)
        self.assertIn(BR.DISCLAIMER, out)
        self.assertTrue(md_out.is_file())
        self.assertTrue(js_out.is_file())
        self.assertEqual(json.loads(js_out.read_text(encoding="utf-8"))["repro_steps"], ["Line 1", "Line 2"])

    def test_fail_closed_exit_2_via_redactor_and_scan_monkeypatch(self) -> None:
        md_out = self.tmp_path / "blocked.md"
        js_out = self.tmp_path / "blocked.json"
        with mock.patch.object(BR, "redact_text", side_effect=lambda text, _ctx: f"{text} {FAKE_GHP}"):
            code, out, err = self._run_main([
                "--input", str(self.draft_file), "--out", str(md_out),
                "--json-out", str(js_out), "--send-worker", "--worker-url", "https://example.com/r", "--confirmed",
            ])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("BLOCKED", err)
        self.assertNotIn(FAKE_GHP, err)
        self.assertFalse(md_out.exists())
        self.assertFalse(js_out.exists())

        with mock.patch.object(BR, "scan_secrets", return_value=["Injected Finding"]):
            code2, _, err2 = self._run_main(["--input", str(self.draft_file)])
        self.assertEqual(code2, 2)
        self.assertIn("Injected Finding", err2)

        self.draft_file.write_text(json.dumps(_make_draft(summary=f"ok\n{FAKE_GHP}", repro_steps=[f"x\t{FAKE_ASIA}"])), encoding="utf-8")
        with mock.patch.object(BR, "redact_text", side_effect=lambda text, _ctx: text):
            code3, _, err3 = self._run_main(["--input", str(self.draft_file)])
        self.assertEqual(code3, 2)
        self.assertNotIn(FAKE_GHP, err3)
        self.assertNotIn(FAKE_ASIA, err3)

    def test_delivery_refuses_without_confirmed(self) -> None:
        with mock.patch.object(BR, "send_to_worker") as m_send, \
             mock.patch.object(BR, "create_gh_issue") as m_gh, \
             mock.patch.object(BR, "copy_to_clipboard") as m_copy:
            for flag in ("--send-worker", "--gh-issue", "--copy"):
                code, _, err = self._run_main(["--input", str(self.draft_file), flag])
                self.assertEqual(code, 3, f"flag={flag}")
                self.assertIn("--confirmed", err)
        m_send.assert_not_called()
        m_gh.assert_not_called()
        m_copy.assert_not_called()

    def test_https_enforced_and_invalid_inputs_rejected(self) -> None:
        for bad_url in (
            "http://example.com/report",
            "http://127.0.0.1.evil.com/report",
            "https://user:pass@example.com/report",
            "ftp://example.com/report",
            " https://example.com/report",
            "https://example.com/report ",
            "https://example.com/\nreport",
            "https://example.com/\x7freport",
            "https://[invalid/report",
            "",
        ):
            code, res = BR.send_to_worker(bad_url, b"{}", "4.1.0")
            self.assertEqual(code, 1, bad_url)
            self.assertFalse(res["delivered"])

        mock_resp = mock.MagicMock()
        mock_resp.status = 201
        mock_resp.read.return_value = b'{"reportId":"r1","delivered":true}'
        mock_resp.__enter__.return_value = mock_resp
        with mock.patch.object(BR.urllib.request, "HTTPSHandler") as m_https, \
             mock.patch.object(BR.urllib.request, "build_opener") as m_opener:
            m_opener.return_value.open.return_value = mock_resp
            code_u, res_u = BR.send_to_worker("HTTPS://example.com/report", b"{}", "4.1.0")
        self.assertEqual(code_u, 0, res_u)
        m_https.assert_called_once()
        self.assertIn("context", m_https.call_args[1])

        bad_draft = self.tmp_path / "bad.json"
        bad_draft.write_text(json.dumps({"title": "Only title"}), encoding="utf-8")
        code, _, _ = self._run_main(["--input", str(bad_draft)])
        self.assertEqual(code, 1)
        bad_draft.write_text(json.dumps(_make_draft(edition="fr")), encoding="utf-8")
        code2, _, _ = self._run_main(["--input", str(bad_draft)])
        self.assertEqual(code2, 1)

    def test_default_worker_url_and_overrides(self) -> None:
        self.assertEqual(BR.DEFAULT_WORKER_URL, "https://gemini-mpm-bugreport-worker.icehive.workers.dev/v1/report")
        ok_ret = (0, {"ok": True, "status": 201, "reportId": "r1", "delivered": True})
        with mock.patch.object(BR, "send_to_worker", return_value=ok_ret) as m_send:
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("AGY_MPM_BUGREPORT_URL", None)
                c1, _, e1 = self._run_main(["--input", str(self.draft_file), "--send-worker", "--confirmed"])
                self.assertEqual(c1, 0, e1)
                self.assertEqual(m_send.call_args[0][0], BR.DEFAULT_WORKER_URL)

            with mock.patch.dict(os.environ, {"AGY_MPM_BUGREPORT_URL": "   "}, clear=False):
                c2, _, e2 = self._run_main(["--input", str(self.draft_file), "--send-worker", "--confirmed"])
                self.assertEqual(c2, 0, e2)
                self.assertEqual(m_send.call_args[0][0], BR.DEFAULT_WORKER_URL)

            with mock.patch.dict(os.environ, {"AGY_MPM_BUGREPORT_URL": "https://env.example/v1/report"}, clear=False):
                c3, _, e3 = self._run_main(["--input", str(self.draft_file), "--send-worker", "--confirmed"])
                self.assertEqual(c3, 0, e3)
                self.assertEqual(m_send.call_args[0][0], "https://env.example/v1/report")

                c4, _, e4 = self._run_main([
                    "--input", str(self.draft_file), "--send-worker", "--worker-url", "https://cli.example/v1/report", "--confirmed",
                ])
                self.assertEqual(c4, 0, e4)
                self.assertEqual(m_send.call_args[0][0], "https://cli.example/v1/report")

    def test_make_ssl_context_strict_and_ca_fallback(self) -> None:
        real_ctx = BR._make_ssl_context()
        self.assertEqual(real_ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(real_ctx.check_hostname)

        fake_ctx = mock.MagicMock()
        fake_ctx.verify_mode = ssl.CERT_REQUIRED
        fake_ctx.check_hostname = True
        fake_ctx.cert_store_stats.return_value = {"x509_ca": 0}
        with mock.patch.object(BR.ssl, "create_default_context", return_value=fake_ctx), \
             mock.patch.object(BR.importlib, "import_module", side_effect=ImportError("no certifi")), \
             mock.patch.object(BR.os.path, "isfile", side_effect=lambda p: p == "/etc/ssl/cert.pem"):
            got = BR._make_ssl_context()
        self.assertIs(got, fake_ctx)
        self.assertEqual(got.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(got.check_hostname)
        fake_ctx.load_verify_locations.assert_called_once_with(cafile="/etc/ssl/cert.pem")

        weak_ctx = mock.MagicMock()
        weak_ctx.verify_mode = ssl.CERT_NONE
        weak_ctx.check_hostname = False
        with mock.patch.object(BR.ssl, "create_default_context", return_value=weak_ctx):
            with self.assertRaises(ssl.SSLError):
                BR._make_ssl_context()

    def test_github_url_encoding_and_length_cap(self) -> None:
        huge = "A" * 9000
        self.draft_file.write_text(json.dumps(_make_draft(structural_trace=huge)), encoding="utf-8")
        code, out, err = self._run_main(["--input", str(self.draft_file), "--github-url"])
        self.assertEqual(code, 0, err)
        parsed = urllib.parse.urlsplit(out.strip())
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "github.com")
        self.assertEqual(parsed.path, "/asabadyr/gemini-mpm/issues/new")
        params = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(params["template"], ["bug_report.yml"])
        self.assertEqual(params["title"], ["Sample bug title"])
        body = params["body"][0]
        self.assertLessEqual(len(body), 5800)
        self.assertLessEqual(len(out.strip()), 7800)
        self.assertIn("Truncated", body)

    def test_cyrillic_github_url_under_7800(self) -> None:
        cyr_draft = _make_draft(edition="ru", title="Ошибка " * 30, structural_trace="Ошибка безопасности системы " * 400)
        self.draft_file.write_text(json.dumps(cyr_draft), encoding="utf-8")
        c_ru, out_ru, err_ru = self._run_main(["--input", str(self.draft_file), "--github-url"])
        self.assertEqual(c_ru, 0, err_ru)
        self.assertLessEqual(len(out_ru.strip()), 7800)
        ru_body = urllib.parse.parse_qs(urllib.parse.urlsplit(out_ru.strip()).query)["body"][0]
        self.assertLessEqual(len(ru_body), 5800)
        self.assertIn("Truncated", ru_body)

    def test_raw_draft_size_limit_rejected(self) -> None:
        oversized = self.tmp_path / "huge.json"
        oversized.write_text('{"component":"x","title":"y","summary":"' + "a" * (BR.MAX_DRAFT_BYTES + 10) + '"}', encoding="utf-8")
        code, _, err = self._run_main(["--input", str(oversized)])
        self.assertEqual(code, 1)
        self.assertIn("2 MiB", err)

    def test_utf8_payload_capped_under_60_kib(self) -> None:
        cyrillic_trace = "Ошибка проверки " * 4000
        long_steps = ["s" * 500 for _ in range(30)]
        self.draft_file.write_text(json.dumps(_make_draft(edition="ru", structural_trace=cyrillic_trace, repro_steps=long_steps, title="T" * 200)), encoding="utf-8")
        code, out, err = self._run_main(["--input", str(self.draft_file), "--format", "json"])
        self.assertEqual(code, 0, err)
        self.assertLessEqual(len(out.strip().encode("utf-8")), 61440)
        parsed = json.loads(out)
        self.assertEqual(parsed["edition"], "ru")
        self.assertLessEqual(len(parsed["title"]), 160)
        self.assertLessEqual(len(parsed["structural_trace"]), 12000)
        self.assertLessEqual(len(parsed["repro_steps"]), 20)
        self.assertTrue(all(len(s) <= 400 for s in parsed["repro_steps"]))

    def test_gh_issue_and_copy_use_list_args_no_shell(self) -> None:
        ok_proc = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"https://github.com/asabadyr/gemini-mpm/issues/9\n", stderr=b"")
        with mock.patch.object(BR.shutil, "which", return_value="/usr/bin/gh"), \
             mock.patch.object(BR.subprocess, "run", return_value=ok_proc) as m_run:
            code, out, err = self._run_main(["--input", str(self.draft_file), "--gh-issue", "--confirmed"])
        self.assertEqual(code, 0, err)
        self.assertIn("/issues/9", out)
        args, kwargs = m_run.call_args
        self.assertIsInstance(args[0], list)
        self.assertFalse(kwargs.get("shell"))

        self.draft_file.write_text(json.dumps(_make_draft(title="Bad\n# title `code`")), encoding="utf-8")
        with mock.patch.object(BR.shutil, "which", return_value="/usr/bin/gh"), \
             mock.patch.object(BR.subprocess, "run", return_value=ok_proc) as m_run_san:
            c_san, _, e_san = self._run_main(["--input", str(self.draft_file), "--gh-issue", "--confirmed"])
        self.assertEqual(c_san, 0, e_san)
        gh_cmd = m_run_san.call_args[0][0]
        self.assertEqual(gh_cmd[gh_cmd.index("--title") + 1], "Bad # title 'code'")

        with mock.patch.object(BR.shutil, "which", return_value=None):
            code2, _, err2 = self._run_main(["--input", str(self.draft_file), "--copy", "--confirmed"])
        self.assertEqual(code2, 1)
        self.assertIn("clipboard", err2.lower())

        with mock.patch.object(BR.shutil, "which", side_effect=lambda name: "/usr/bin/pbcopy" if name == "pbcopy" else None), \
             mock.patch.object(BR.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"", b"")) as m_cp:
            code3, _, err3 = self._run_main(["--input", str(self.draft_file), "--copy", "--confirmed"])
        self.assertEqual(code3, 0, err3)
        self.assertEqual(m_cp.call_args[0][0], ["/usr/bin/pbcopy"])
        self.assertFalse(m_cp.call_args[1].get("shell"))


class TestLoopbackWorker(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockWorkerHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        _MockWorkerHandler.requests.clear()
        _MockWorkerHandler.responses.clear()

    def test_post_schema_headers_and_status_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            draft_path = Path(tmp) / "d.json"
            draft_path.write_text(json.dumps(_make_draft(summary=f"Leak {FAKE_SK}")), encoding="utf-8")
            url = f"http://127.0.0.1:{self.port}/report"
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = BR.main(["--input", str(draft_path), "--send-worker", "--worker-url", url, "--confirmed"])
            self.assertEqual(code, 0, err.getvalue())
            res = json.loads(out.getvalue())
            self.assertEqual(res, {"ok": True, "status": 201, "reportId": "rpt-12345", "delivered": ["github"]})
            self.assertEqual(len(_MockWorkerHandler.requests), 1)
            req = _MockWorkerHandler.requests[0]
            self.assertEqual(req["headers"]["content-type"], "application/json")
            self.assertEqual(req["headers"]["x-report-client"], "gemini-mpm")
            self.assertTrue(req["headers"]["user-agent"].startswith("gemini-mpm-bugreport/"))
            self.assertLessEqual(len(req["body"]), 65536)
            sent = json.loads(req["body"].decode("utf-8"))
            expected_keys = {
                "schema_version", "plugin_version", "edition", "os", "python_version",
                "node_version", "hooks_active", "component", "title", "summary",
                "expected", "actual", "repro_steps", "error_code", "structural_trace", "user_note",
            }
            self.assertEqual(set(sent.keys()), expected_keys)
            self.assertNotIn(FAKE_SK, req["body"].decode("utf-8"))

            for status in (400, 413, 429, 500, 503, 302):
                _MockWorkerHandler.requests.clear()
                path = f"/err-{status}"
                _MockWorkerHandler.responses[path] = (status, {"error": f"fail {status}"})
                c, r = BR.send_to_worker(f"http://127.0.0.1:{self.port}{path}", req["body"], "4.1.0")
                self.assertEqual(c, 1, status)
                self.assertFalse(r["ok"])
                self.assertFalse(r["delivered"])
                self.assertEqual(r["status"], status)
                self.assertEqual(len(_MockWorkerHandler.requests), 1)


class TestStaticConstraints(unittest.TestCase):
    def test_loc_stdlib_only_no_shell_true_and_symlink(self) -> None:
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        self.assertLessEqual(len(source.splitlines()), 500)
        self.assertTrue(RU_SCRIPT_PATH.is_file())
        self.assertEqual(RU_SCRIPT_PATH.resolve(), SCRIPT_PATH.resolve())
        tree = ast.parse(source)
        stdlib = set(getattr(sys, "stdlib_module_names", ()))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if stdlib:
                        self.assertIn(top, stdlib | {"guard_common"})
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if stdlib:
                    self.assertIn(top, stdlib | {"guard_common"})
            elif isinstance(node, ast.keyword) and node.arg == "shell":
                self.assertIsInstance(node.value, ast.Constant)
                self.assertFalse(node.value.value)
            elif isinstance(node, ast.FunctionDef):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                self.assertLessEqual(length, 50, f"{node.name} is {length} LOC")
                cc = 1 + sum(
                    (len(n.values) - 1) if isinstance(n, ast.BoolOp) else 1
                    for n in ast.walk(node)
                    if isinstance(n, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.With, ast.comprehension, ast.BoolOp))
                )
                self.assertLessEqual(cc, 15, f"{node.name} CC={cc}")


if __name__ == "__main__":
    unittest.main()
