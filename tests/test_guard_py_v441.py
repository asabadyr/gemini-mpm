#!/usr/bin/env python3
"""S1 regression and adversarial bypass tests for Wave 1A python_temp_guard / python_inline_guard."""

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS_DIR = os.path.join(REPO_DIR, "scripts")
GUARD_SCRIPT = os.path.join(SCRIPTS_DIR, "destructive-cmd-guard.py")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import shell_guard  # noqa: E402
import python_inline_guard  # noqa: E402

SAFE_OS_PATH_ATTRS = (
    "getmtime", "getctime", "getatime", "getsize", "exists", "isfile", "isdir",
    "islink", "isabs", "join", "basename", "dirname", "abspath", "realpath",
    "relpath", "splitext", "split", "normpath", "commonpath", "expanduser",
)


def _check_ast_budget(tc: unittest.TestCase, path: str, max_loc: int, allowed_local: set) -> None:
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    loc = len(src.splitlines())
    tc.assertLess(loc, max_loc, f"{path} LOC={loc} (expected <{max_loc})")
    tree = ast.parse(src)
    stdlib_names = set(getattr(sys, "stdlib_module_names", None) or ("ast", "os", "re", "typing"))
    allowed = stdlib_names | set(allowed_local)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                tc.assertIn(a.name.split(".")[0], allowed, path)
        elif isinstance(node, ast.ImportFrom) and node.module:
            tc.assertIn(node.module.split(".")[0], allowed, path)
    branch_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.IfExp)
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        fn_loc = (node.end_lineno or node.lineno) - node.lineno + 1
        cc = 1 + sum((len(s.values) - 1) if isinstance(s, ast.BoolOp) else 1 for s in ast.walk(node) if isinstance(s, branch_types + (ast.BoolOp,)))

        def _max_d(n: ast.AST, d: int = 0) -> int:
            best = d
            for ch in ast.iter_child_nodes(n):
                nd = d + 1 if isinstance(ch, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With)) else d
                best = max(best, _max_d(ch, nd))
            return best

        depth = _max_d(node)
        tc.assertLessEqual(fn_loc, 50, f"{path}:{node.name} LOC={fn_loc}")
        tc.assertLessEqual(cc, 15, f"{path}:{node.name} CC={cc}")
        tc.assertLessEqual(depth, 4, f"{path}:{node.name} depth={depth}")


class GuardPyV441Test(unittest.TestCase):
    """Tests for safe tempfile cleanup exemption and read-only __import__('os') calls."""

    def run_guard(self, cmd_line: str) -> dict:
        payload = {
            "hookEventName": "PreToolUse",
            "cwd": "/opt/repo",
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd_line}},
        }
        proc = subprocess.run([sys.executable, GUARD_SCRIPT, "--lang", "en"], input=json.dumps(payload), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_ast_loc_and_stdlib_budgets(self):
        _check_ast_budget(self, os.path.join(SCRIPTS_DIR, "python_inline_guard.py"), 550, {"python_temp_guard"})
        _check_ast_budget(self, os.path.join(SCRIPTS_DIR, "python_temp_guard.py"), 400, set())

    def test_safe_tempfile_cleanups_allowed(self):
        safe_scripts = [
            "import tempfile, shutil\ntmpd = tempfile.mkdtemp(prefix='dkim-mig-')\ntry:\n    pass\nfinally:\n    shutil.rmtree(tmpd, ignore_errors=True)\n",
            "import os, tempfile\ndef fn():\n    import tempfile, os\n    fd, path = tempfile.mkstemp(prefix='k8s-sec-', suffix='.json')\n    try:\n        sm_fd, sm_path = tempfile.mkstemp(prefix='sm-sec-', suffix='.json')\n        try:\n            pass\n        finally:\n            os.unlink(sm_path)\n    finally:\n        os.unlink(path)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp(prefix='ek-', suffix='.json')\ntry:\n    pass\nfinally:\n    os.unlink(p)\n",
            "import os, tempfile\ntf = tempfile.NamedTemporaryFile('wb', suffix='.json', delete=False)\ntf.write(b'x')\ntf.close()\ntry:\n    pass\nfinally:\n    os.unlink(tf.name)\n",
            "import json, tempfile\nfrom pathlib import Path\nwith tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf:\n    json.dump({'a': 1}, tf)\n    tpath = tf.name\nPath(tpath).unlink()\n",
            "import os, tempfile\nfrom pathlib import Path\nd = tempfile.mkdtemp(dir=None)\nif os.path.exists(d):\n    Path(d).unlink(missing_ok=True)\n",
            "import os, tempfile, shutil\nd = tempfile.mkdtemp(dir='/tmp')\nshutil.rmtree(d, True)\n",
            "import os, tempfile, shutil\nd = tempfile.mkdtemp(dir='/tmp/safe_sub')\nshutil.rmtree(d)\n",
            "import os, tempfile\nd = tempfile.mkdtemp(dir='/var/tmp/safe_sub')\nos.remove(d)\n",
            "import os, tempfile\nd: str = tempfile.mkdtemp()\nd.unlink()\n",
            "import os as o, shutil as s\nfrom tempfile import mkdtemp as md\nd = md()\ns.rmtree(d, ignore_errors=True)\n",
            "import os\nfrom tempfile import mkstemp\n[fd, p] = mkstemp(suffix='.tmp')\nos.unlink(p)\n",
            "import json, os, tempfile\nfrom json import dump\nfrom tempfile import NamedTemporaryFile as NTF\nwith NTF(delete=False) as tf:\n    dump({}, tf)\n    p = tf.name\nos.unlink(p)\n",
            "import os, tempfile, shutil\nd = tempfile.mkdtemp()\ne = os.environ.copy()\nx = os.environ.get('HOME')\nprint('eval setattr globals()', str(x))\nshutil.rmtree(d)\n",
            "import os, tempfile\nasync def run():\n    _, p = tempfile.mkstemp()\n    os.unlink(p)\n",
            "import os, tempfile\nif True:\n    fd, p = tempfile.mkstemp()\n    os.unlink(p)\n",
            "import os, tempfile\nfrom pathlib import Path\np = tempfile.mkdtemp()\nPath(p).unlink(True)\n",
        ]
        for code in safe_scripts:
            with self.subTest(safe=code):
                self.assertFalse(python_inline_guard.is_dangerous_python_code(code), code)
                cmd = f"python3 - << 'EOF'\n{code}EOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "allow", code)

    def test_tempfile_cleanup_bypasses_fail_closed(self):
        with tempfile.TemporaryDirectory() as base:
            escape_link = os.path.join(base, "escape_link")
            os.symlink("/etc", escape_link)
            blocked_scripts = [
                # Unsafe dir= (literal outside temp, var, traversal, prefix collision, symlink, positional, star/kwargs)
                "import tempfile, shutil\np = tempfile.mkdtemp(dir='/Users/alice/repo')\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp(dir='/etc')\nshutil.rmtree(p)\n",
                "import tempfile, shutil\nd = '/tmp'\np = tempfile.mkdtemp(dir=d)\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp(dir='/tmp/a/../etc')\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp(dir='/tmpfoo')\nshutil.rmtree(p)\n",
                f"import tempfile, shutil\np = tempfile.mkdtemp(dir={escape_link!r})\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp(None, None, '/etc')\nshutil.rmtree(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp(None, None, '/etc')\nos.unlink(p)\n",
                "import os, tempfile\ntf = tempfile.NamedTemporaryFile('w', -1, None, None, None, None, '/etc')\nos.unlink(tf.name)\n",
                "import tempfile, shutil\nargs = [None, None, '/etc']\np = tempfile.mkdtemp(*args)\nshutil.rmtree(p)\n",
                "import tempfile, shutil\nkw = {'dir': '/etc'}\np = tempfile.mkdtemp(**kw)\nshutil.rmtree(p)\n",
                # Unsafe prefix / suffix path traversal
                "import os, tempfile\nfd, p = tempfile.mkstemp(prefix='/etc/evil-')\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp(prefix='../../etc/')\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp(suffix='/../x')\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp(prefix='a\\\\b')\nos.unlink(p)\n",
                "import os, tempfile\nx = 'ok'\nfd, p = tempfile.mkstemp(prefix=x)\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp('/../x')\nos.unlink(p)\n",
                # Reassignment, mutation, conditional/multi-bind, derived paths
                "import tempfile, shutil\np = tempfile.mkdtemp()\np = '/etc'\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\np = some_func(p)\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\np += '/../etc'\nshutil.rmtree(p)\n",
                "import os, tempfile\nif True:\n    p = '/etc'\nelse:\n    p = tempfile.mkdtemp()\nos.unlink(p)\n",
                "import os, tempfile\np = tempfile.mkdtemp()\nif False:\n    p = '/etc'\nos.unlink(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\nfor p in ['/etc']:\n    pass\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\nwith open('/dev/null') as p:\n    pass\nshutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\ntry:\n    pass\nexcept Exception as p:\n    pass\nshutil.rmtree(p)\n",
                "import os, tempfile\np = tempfile.mkdtemp()\ndel p\nos.unlink(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\n[p := '/etc']\nshutil.rmtree(p)\n",
                "import os, tempfile\np = tempfile.mkdtemp()\n[p for p in ['/etc']]\nos.unlink(p)\n",
                "import os, tempfile\np = None\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
                "import tempfile, shutil\na = p = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(fd)\n",
                "import os, tempfile\np = tempfile.mkstemp()\nos.unlink(p)\n",
                "import os, tempfile\na, p, c = tempfile.mkstemp()\nos.unlink(p)\n",
                "import tempfile\nfrom pathlib import Path\np = Path(tempfile.mkstemp(dir='/etc')[1])\np.unlink()\n",
                "import tempfile\nfrom pathlib import Path\np = Path(tempfile.mkstemp()[1])\np.unlink()\n",
                "import os, tempfile, shutil\np = tempfile.mkdtemp()\nshutil.rmtree(os.path.join(p, '..'))\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\nshutil.rmtree(other_var)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\nos.unlink('/etc/passwd')\n",
                # Scope / closure / global / nonlocal / param / class
                "import os, tempfile\ndef f(p='/etc'):\n    p = tempfile.mkdtemp()\n    os.unlink(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\ndef f():\n    global p\n    p = '/etc'\nf()\nshutil.rmtree(p)\n",
                "import tempfile, shutil\ndef outer():\n    p = tempfile.mkdtemp()\n    def inner():\n        nonlocal p\n        p = '/etc'\n    inner()\n    shutil.rmtree(p)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\ndef f():\n    shutil.rmtree(p)\n",
                "import os, tempfile\np = tempfile.mkdtemp()\nf = lambda: p\nos.unlink(p)\n",
                "import tempfile, shutil\nclass C:\n    p = tempfile.mkdtemp()\n    shutil.rmtree(p)\n",
                # Dynamic / reflection / environ / modules / tf mutation disqualifiers
                "import os, tempfile\nfd, p = tempfile.mkstemp()\neval('1')\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nexec('x=1')\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nglobals()['p'] = '/etc'\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nlocals()\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nsetattr(object(), 'x', 1)\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\ndelattr(object(), 'x')\nos.unlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nvars()\nos.unlink(p)\n",
                "import os, tempfile\ntf = tempfile.NamedTemporaryFile(delete=False)\ntf.name = '/etc/passwd'\nos.unlink(tf.name)\n",
                "import os, tempfile\ndef evil(x):\n    x.name = '/etc/passwd'\ntf = tempfile.NamedTemporaryFile(delete=False)\nos.unlink(tf.name)\n",
                "import os, tempfile\ntf = tempfile.NamedTemporaryFile(delete=False)\nevil(tf)\nos.unlink(tf.name)\n",
                "import json, os, tempfile\ntf = tempfile.NamedTemporaryFile(delete=False)\njson.dump(tf, object())\nos.unlink(tf.name)\n",
                "import os, tempfile, shutil\nos.environ['TMPDIR'] = '/etc'\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import os, tempfile, shutil\ne = os.environ\ne['TMPDIR'] = '/etc'\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import os, tempfile, shutil\nos.environ.update({'TMPDIR': '/etc'})\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import os, tempfile, shutil\nos.putenv('TMPDIR', '/etc')\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import sys, os, tempfile\nsys.modules['__main__'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
                "import sys, os, tempfile\nsys.modules['tempfile'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
                "import sys, os, tempfile\nm = sys.modules\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
                "import os, tempfile\ntf = tempfile.NamedTemporaryFile(delete=False)\ntf.__dict__['name'] = '/etc'\nos.unlink(tf.name)\n",
                # Shadowing / monkeypatching / invalid kwargs / dir_fd / bare alias
                "import tempfile, shutil\ntempfile.mkdtemp = lambda: '/etc'\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import tempfile, shutil\ntempfile.tempdir = '/etc'\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import tempfile, shutil\ntempfile = fake\np = tempfile.mkdtemp()\nshutil.rmtree(p)\n",
                "import shutil\ndef mkdtemp():\n    return '/etc'\np = mkdtemp()\nshutil.rmtree(p)\n",
                "from evil import mkdtemp\nimport shutil\np = mkdtemp()\nshutil.rmtree(p)\n",
                "from tempfile import *\nimport shutil\np = mkdtemp()\nshutil.rmtree(p)\n",
                "import os, tempfile\nos = fake\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
                "import tempfile\nfrom pathlib import Path\nPath = fake\nfd, p = tempfile.mkstemp()\nPath(p).unlink()\n",
                "from os import unlink\nimport tempfile\nfd, p = tempfile.mkstemp()\nunlink(p)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p, dir_fd=0)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.remove(p, dir_fd=0)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\nshutil.rmtree(p, dir_fd=0)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\nshutil.rmtree(p, onerror=lambda *a: None)\n",
                "import tempfile, shutil\np = tempfile.mkdtemp()\nkw = {}\nshutil.rmtree(p, **kw)\n",
                "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(*[p])\n",
                "import tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath(p).unlink(bad=True)\n",
                "import tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath(p, 'extra').unlink()\n",
                "import os, tempfile\ntf = tempfile.NamedTemporaryFile(delete=False)\ntf = other\nos.unlink(tf.name)\n",
                "import os, tempfile\np = tempfile.mkdtemp()\nfn = os.unlink\nfn(p)\n",
                "import os, tempfile\nasync def f():\n    async with tempfile.NamedTemporaryFile() as tf:\n        os.unlink(tf.name)\n",
                "import os, tempfile\nfrom os import environ\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
                "import os, tempfile\ntf = tempfile.NamedTemporaryFile(delete=False)\np = tf.name\np = '/etc'\nos.unlink(p)\n",
            ]
            if sys.version_info >= (3, 10):
                blocked_scripts.append("import os, tempfile\nfd, p = tempfile.mkstemp()\nmatch '/etc':\n    case p:\n        pass\nos.unlink(p)\n")
            for code in blocked_scripts:
                with self.subTest(blocked=code):
                    self.assertTrue(python_inline_guard.is_dangerous_python_code(code), f"Expected block: {code!r}")
                    cmd = f"python3 - << 'EOF'\n{code}EOF"
                    self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)

    def test_dunder_import_os_readonly_allow_and_bypasses_blocked(self):
        for attr in SAFE_OS_PATH_ATTRS:
            with self.subTest(safe_attr=attr):
                code = f"sorted(['a'], key=lambda x: __import__('os').path.{attr}(x))"
                self.assertFalse(python_inline_guard.is_dangerous_python_code(code), code)
                self.assertEqual(self.run_guard(f'python3 -c "{code}"').get("decision"), "allow", code)
        self.assertFalse(python_inline_guard.is_dangerous_python_code("sorted(__import__('os').listdir('.'))"))
        self.assertEqual(self.run_guard("python3 -c \"sorted(__import__('os').listdir('.'))\"").get("decision"), "allow")

        blocked = [
            "__import__('os').system('id')",
            "__import__('os').unlink('a')",
            "__import__('os').remove('a')",
            "__import__('os').rmdir('a')",
            "__import__('os').popen('ls')",
            "__import__('os').walk('.')",
            "__import__('os').path.getmtime",
            "x = __import__('os').path.getmtime",
            "x = __import__('os').path",
            "x = __import__('os')",
            "x = __import__('os').listdir",
            "__import__('shutil').rmtree('a')",
            "__import__('shutil').copy('a', 'b')",
            "__import__(var).path.getmtime('a')",
            "getattr(__import__('os'), 'system')",
            "getattr(__import__('os').path, 'getmtime')",
            "__import__('os', globals()).path.getmtime('a')",
            "__import__('os', fromlist=['path']).path.getmtime('a')",
            "__import__(name='os').path.getmtime('a')",
            "(m := __import__('os')).path.getmtime('a')",
            "import builtins; builtins.__import__('os').path.getmtime('a')",
            "import os; __import__('os').path.getmtime(os.unlink('a'))",
            "__import__('os').path.getmtime(__import__('os').unlink('a'))",
            "__import__('os').path.fake_attr('a')",
            "eval('__import__(\"os\").path.getmtime(\"a\")')",
        ]
        for code in blocked:
            with self.subTest(blocked_imp=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), code)
                self.assertEqual(self.run_guard(f'python3 -c "{code}"').get("decision"), "force_ask", code)

    def test_round2_security_hardening_regressions(self):
        """Regression tests for SEC-01..SEC-04, C-1, C-2, C-4, C-5, C-6/SEC-07."""
        blocked_temp = [
            # SEC-01 / SEC-02: attribute mutation, unittest.mock / patch, getattr abuse
            "import os, tempfile\no = object()\no.x = 1\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nclass Box: pass\nb = Box()\nb.v = 1\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ndel os.path\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nfrom unittest.mock import patch\nwith patch('tempfile.mkdtemp', return_value='/etc'):\n    p = tempfile.mkdtemp()\n    os.unlink(p)\n",
            "import os, tempfile, unittest.mock\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile, mock\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ngetattr(tempfile, 'mkdtemp')\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ngetattr(object, '__subclasses__')\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nk = 'tempdir'\ngetattr(tempfile, k)\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ng = getattr\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ngetattr(sys, 'modules')\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ntempfile.__getattribute__('tempdir')\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile as t\nt = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nfrom tempfile import mkdtemp\nmkdtemp = lambda: '/etc'\np = mkdtemp()\nos.unlink(p)\n",
            # SEC-03 / C-1: from sys import modules, alias, stdlib/imported sys.modules swap
            "from sys import modules\nimport os, tempfile\nmodules['os'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from sys import modules as m\nimport os, tempfile\nm['os'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile\nsys.modules['posixpath'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile\nsys.modules['stat'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile\nsys.modules['sitecustomize'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile\nsys.modules['_custom'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile, mypkg\nsys.modules['mypkg'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys as s, os, tempfile\ns = object()\ns.modules['foo'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from sys import *\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # SEC-04: __import__ shadowing and builtins import
            "from builtins import __import__\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from builtins import getattr as g\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ndef __import__(x): return os\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # C-2: arbitrary foo(env=os.environ) and shadowed subprocess
            "import os, tempfile\nfoo(env=os.environ)\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, subprocess, tempfile\nsubprocess = object()\nsubprocess.run(['echo'], env=os.environ)\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nfrom subprocess import run\nrun = lambda *a, **kw: None\nrun(['echo'], env=os.environ)\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ncopy_fn = os.environ.copy\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # C-4: sys._getframe().f_globals / currentframe / f_locals / f_builtins
            "import sys, os, tempfile\nsys._getframe().f_globals['p'] = '/etc'\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from sys import _getframe as gf\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from inspect import currentframe\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nx.f_locals\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nx.f_builtins\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # C-5: symlink / link
            "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.symlink('/etc', p)\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.link('/etc/hosts', p)\nos.unlink(p)\n",
            "from os import symlink\nimport tempfile\nfd, p = tempfile.mkstemp()\nsymlink('/etc', p)\nos.unlink(p)\n",
            # C-6 / SEC-07: trailing newline / CR in dir=, prefix=, suffix=
            "import os, tempfile\nfd, p = tempfile.mkstemp(dir='/tmp\\n')\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp(dir='/tmp\\r')\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp(prefix='a\\nb')\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp(suffix='a\\rb')\nos.unlink(p)\n",
        ]
        for code in blocked_temp:
            with self.subTest(blocked_temp=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), code)
                cmd = f"python3 - << 'EOF'\n{code}EOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)

        # SEC-01 / SEC-03 / SEC-04: collect_os_imp_calls fails closed on patching, modules, mock, __import__ shadow, danger refs
        blocked_os_imp = [
            "import os; os.listdir = lambda x: []; __import__('os').listdir('.')",
            "import os; os.path.getmtime = lambda x: 0; __import__('os').path.getmtime('a')",
            "import sys; sys.modules['os'] = object(); __import__('os').listdir('.')",
            "import sys; sys.modules['mpm_bugreport'] = object(); __import__('os').listdir('.')",
            "from sys import modules; __import__('os').listdir('.')",
            "import unittest.mock; __import__('os').listdir('.')",
            "from unittest.mock import patch; __import__('os').listdir('.')",
            "import os; fn = os.unlink; __import__('os').listdir('.')",
            "import os; fn = os.remove; __import__('os').listdir('.')",
            "import os; fn = os.system; __import__('os').listdir('.')",
            "import os; fn = os.popen; __import__('os').listdir('.')",
            "from os import unlink; __import__('os').listdir('.')",
            "__import__ = lambda m: object(); __import__('os').listdir('.')",
            "def __import__(m): return object()\n__import__('os').listdir('.')",
            "def f(__import__): return __import__('os').listdir('.')",
            "class __import__: pass\n__import__('os').listdir('.')",
            "import builtins; __import__('os').listdir('.')",
            "from builtins import __import__; __import__('os').listdir('.')",
            "import evil as __import__; __import__('os').listdir('.')",
            "f = __import__; __import__('os').listdir('.')",
            "import os; os = object(); __import__('os').listdir('.')",
            "import os; from os import path as os; __import__('os').listdir('.')",
            "import os; os.symlink('/etc', 'x'); __import__('os').listdir('.')",
            "import sys; sys._getframe(); __import__('os').listdir('.')",
        ]
        for code in blocked_os_imp:
            with self.subTest(blocked_os_imp=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), code)
                cmd = f"python3 - << 'EOF'\n{code}\nEOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)

        # SEC-02: tempfile is in python_inline_guard._SENSITIVE_IMPORTS
        self.assertIn("tempfile", python_inline_guard._SENSITIVE_IMPORTS)
        self.assertTrue(python_inline_guard.is_dangerous_python_code("__import__('tempfile').mkdtemp()"))
        self.assertTrue(python_inline_guard.is_dangerous_python_code("import importlib; importlib.import_module('tempfile')"))

        # SEC-R3-02: subprocess is banned in python_temp_guard (_BANNED_IMPORT_ROOTS)
        for fn_nm in ("run", "Popen", "call", "check_call", "check_output"):
            code = f"import os, subprocess, tempfile\nfd, p = tempfile.mkstemp()\nsubprocess.{fn_nm}(['echo'], env=os.environ)\nos.unlink(p)\n"
            with self.subTest(subproc_fn=fn_nm):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), code)
        code_from = "import os, tempfile\nfrom subprocess import run as srun\nfd, p = tempfile.mkstemp()\nsrun(['echo'], env=os.environ)\nos.unlink(p)\n"
        self.assertTrue(python_inline_guard.is_dangerous_python_code(code_from))

    def test_round3_allowlist_hardening_regressions(self):
        """Regression tests for F-1..F-4, R2-01, R2-07 and strict import allowlist."""
        blocked = [
            # F-1: rename, replace, move, symlink_to, hardlink_to (+ getattr forms)
            "import os, shutil, tempfile\nd = tempfile.mkdtemp()\nos.rename('/victim_dir', d)\nshutil.rmtree(d)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp()\nos.replace('/victim_file', p)\nos.unlink(p)\n",
            "import shutil, tempfile\nd = tempfile.mkdtemp()\nshutil.move('/victim_dir', d)\nshutil.rmtree(d)\n",
            "import os, tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath('/victim').replace(p)\nos.unlink(p)\n",
            "import os, tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath('/victim').rename(p)\nos.unlink(p)\n",
            "import tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath(p).symlink_to('/victim')\nPath(p).unlink()\n",
            "import os, tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath(p).hardlink_to('/victim')\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp()\ngetattr(os, 'rename')('/victim', p)\nos.unlink(p)\n",
            # F-2: __globals__ and frame-hop attributes
            "import os, tempfile\ndef evil():\n    evil.__globals__['p'] = '/etc/victim'\nfd, p = tempfile.mkstemp()\nevil()\nos.unlink(p)\n",
            "import os, tempfile\ndef evil():\n    getattr(evil, '__globals__')['p'] = '/etc/victim'\nfd, p = tempfile.mkstemp()\nevil()\nos.unlink(p)\n",
            "import os, tempfile\ndef evil():\n    evil.__globals__.update({'p': '/etc/victim'})\nfd, p = tempfile.mkstemp()\nevil()\nos.unlink(p)\n",
            "import os, tempfile\ngen = (x for x in [1])\n_ = gen.gi_frame\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\n_ = coro.cr_frame\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\n_ = agen.ag_frame\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\n_ = tb.tb_frame\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\n_ = fr.f_back\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # F-3 / R2-07: relative imports and wildcard imports
            "import shutil\nfrom .tempfile import mkdtemp\nd = mkdtemp()\nshutil.rmtree(d)\n",
            "import shutil\nfrom ..tempfile import mkdtemp\nd = mkdtemp()\nshutil.rmtree(d)\n",
            "import os, tempfile\nfrom .pathlib import Path\nfd, p = tempfile.mkstemp()\nPath(p).unlink()\n",
            "import os, tempfile\nfrom . import os\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import shutil\nfrom . import mkdtemp\nd = mkdtemp()\nshutil.rmtree(d)\n",
            "import os, tempfile\nfrom . import *\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nfrom evil_mod import *\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile\nfrom . import custom\nsys.modules['custom'] = object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # F-4 / R2-07: allow_sys_mod_store dropped (all modules references fail closed)
            "import json, sys, tempfile\nfrom pathlib import Path\nsys.modules['mpm_bugreport'] = object()\nwith tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf:\n    json.dump({'a': 1}, tf)\n    tpath = tf.name\nPath(tpath).unlink()\n",
            "import sys, os, tempfile\nsys.modules['evil_a'] += object()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import sys, os, tempfile, importlib\nsys.modules['mpm_bugreport'] = object()\nimportlib.import_module('mpm_bugreport')\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # R2-01: operator / importlib / reflective gadgets (both collect_os_imp_calls and collect_temp_calls)
            "from operator import attrgetter, setitem\nimport os\nsetitem(attrgetter('__dict__')(os), 'listdir', attrgetter('unlink')(os))\n__import__('os').listdir('/etc/passwd')\n",
            "from operator import methodcaller\nimport os\nmethodcaller('__setattr__', 'listdir', lambda p: p)(os)\n__import__('os').listdir('/etc/passwd')\n",
            "from operator import attrgetter\nimport os\nattrgetter('unlink')(os)('/etc/passwd')\n",
            "import operator, os\noperator.attrgetter('path.unlink')(os)('/etc/passwd')\n",
            "from operator import attrgetter as ag\nimport os\nag('__dict__')(os)\n",
            "import operator as op, os\nf = op.methodcaller\nf('__setattr__', 'listdir', None)(os)\n",
            "from operator import *\nimport os\nattrgetter('remove')(os)('/etc/passwd')\n",
            "from operator import attrgetter, setitem\nimport sys, os, tempfile\nsetitem(attrgetter('modules')(sys), 'os', object())\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from operator import attrgetter, setitem\nimport os, tempfile\nsetitem(attrgetter('__dict__')(tempfile), 'mkdtemp', lambda: '/etc')\np = tempfile.mkdtemp()\nos.unlink(p)\n",
            "from operator import methodcaller\nimport os, tempfile\nmethodcaller('__setattr__', 'tempdir', '/etc')(tempfile)\np = tempfile.mkdtemp()\nos.unlink(p)\n",
            "from operator import attrgetter, setitem\nimport os, tempfile\nsetitem(attrgetter('environ')(os), 'TMPDIR', '/etc')\np = tempfile.mkdtemp()\nos.unlink(p)\n",
            "import importlib, os, tempfile\nimportlib.reload(tempfile)\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nobject.__subclasses__()\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\n_ = ().__class__.__bases__[0].__mro__\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nfrom operator import itemgetter, delitem\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\nfrom gc import get_referents, get_objects\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
        ]
        # Strict allowlist: all banned & non-allowlisted modules rejected in BOTH temp and os.__import__ paths
        banned_mods = (
            "operator", "_operator", "importlib", "_imp", "gc", "types", "inspect", "ctypes",
            "builtins", "__builtins__", "mock", "unittest.mock", "_thread", "threading",
            "multiprocessing", "signal", "atexit", "codecs", "pickle", "marshal", "runpy", "site", "evil_mod",
        )
        for mod in banned_mods:
            blocked.append(f"import {mod}, os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n")
            blocked.append(f"import {mod}\n__import__('os').listdir('.')\n")
        blocked.append("from unittest import mock\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n")
        blocked.append("from unittest import mock\n__import__('os').listdir('.')\n")
        for code in blocked:
            with self.subTest(r3_blocked=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), f"Expected block: {code!r}")
                cmd = f"python3 - << 'EOF'\n{code}EOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)

        # Benign operator.attrgetter/methodcaller on non-dangerous literal attrs stay allowed in python_inline_guard
        self.assertFalse(python_inline_guard.is_dangerous_python_code("import operator; sorted([], key=operator.attrgetter('name'))"))
        self.assertFalse(python_inline_guard.is_dangerous_python_code("import operator; f = operator.methodcaller('get', 'name')"))
        self.assertFalse(python_inline_guard.is_dangerous_python_code("from operator import methodcaller as mc; f = mc('get', 'name')"))
        self.assertFalse(python_inline_guard.is_dangerous_python_code("import unittest; print(unittest.TestCase)"))

    def test_final_hardening_c1_c3_sec_r3_regressions(self):
        """Regression tests for C-1, C-2, C-3, SEC-R3-01, SEC-R3-02, and SEC-R3-05."""
        blocked = [
            # C-1: renames, link_to
            "import os, shutil, tempfile\nd = tempfile.mkdtemp()\nos.renames('/victim', d)\nshutil.rmtree(d)\n",
            "import posix, shutil, tempfile\nd = tempfile.mkdtemp()\nposix.renames('/victim', d)\nshutil.rmtree(d)\n",
            "from os import renames\nimport shutil, tempfile\nd = tempfile.mkdtemp()\nrenames('/victim', d)\nshutil.rmtree(d)\n",
            "import os, tempfile\nfrom pathlib import Path\nfd, p = tempfile.mkstemp()\nPath('/victim').link_to(p)\nos.unlink(p)\n",
            # C-2: environb (os, posix, from-import, getattr)
            "import os, tempfile\nos.environb[b'TMPDIR'] = b'/etc'\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import posix, tempfile\nposix.environb[b'TMPDIR'] = b'/etc'\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from os import environb\nimport tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\ngetattr(x, 'environb')\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # C-3: __closure__ and cell_contents
            "import os, tempfile\ndef outer():\n    x = 1\n    def inner(): return x\n    return inner\n_ = outer().__closure__\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import os, tempfile\n_ = c.cell_contents\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            # SEC-R3-02: subprocess banned in temp/os.__import__ paths
            "import subprocess, shutil, tempfile\nd = tempfile.mkdtemp()\nsubprocess.run(['mv', '/victim', d])\nshutil.rmtree(d)\n",
            "import subprocess\n__import__('os').listdir('.')\n",
            # SEC-R3-01 / SEC-R3-05: operator.itemgetter, dynamic/non-literal/*args/**kwargs
            "import operator, os\noperator.itemgetter('remove')(os.__dict__)('/etc/passwd')\n",
            "import operator, os\noperator.itemgetter('renames')(os.__dict__)\n",
            "import operator, os\noperator.attrgetter('environb')(os)\n",
            "import operator, os\noperator.attrgetter('link_to')(os)\n",
            "import operator, os\noperator.attrgetter(k)(os)\n",
            "import operator, os\noperator.attrgetter('un'+'link')(os)\n",
            "import operator, os\noperator.attrgetter(*args)(os)\n",
            "import operator, os\noperator.attrgetter('name', *args)(os)\n",
            "import operator, os\noperator.attrgetter()(os)\n",
            "import operator, os\noperator.methodcaller(k, p)(os)\n",
            "import operator, os\noperator.methodcaller('rm'+'dir', p)(os)\n",
            "import operator, os\noperator.methodcaller(*args)(os)\n",
            "import operator, os\noperator.methodcaller('get', **kw)(d)\n",
            "import operator, os\noperator.methodcaller()(os)\n",
            "from operator import attrgetter as ag\nag(k)(os)\n",
            "from operator import methodcaller as mc\nmc(k, p)(os)\n",
            "from operator import attrgetter, methodcaller\nf = attrgetter\nf = methodcaller\nf('get', k)(d)\n",
            "from operator import itemgetter as ig\nig('remove')(os.__dict__)\n",
        ]
        for code in blocked:
            with self.subTest(final_blocked=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), f"Expected block: {code!r}")
                cmd = f"python3 - << 'EOF'\n{code}EOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)

        # Positive checks via full guard CLI
        for code in (
            "import operator; sorted([], key=operator.attrgetter('name'))",
            "import operator; operator.methodcaller('get', 'name')",
            "from operator import attrgetter; attrgetter('name')",
            "from operator import methodcaller; methodcaller('get', 'name')",
        ):
            with self.subTest(final_allowed=code):
                self.assertFalse(python_inline_guard.is_dangerous_python_code(code), code)
                self.assertEqual(self.run_guard(f'python3 -c "{code}"').get("decision"), "allow", code)

    def test_sec_r4_01_02_regressions(self):
        """Regression tests for SEC-R4-01 (asyncio + exec/spawn/kill) and SEC-R4-02 (_operator/operator)."""
        blocked = [
            "import asyncio, os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import asyncio\nasync def f(): await asyncio.create_subprocess_exec('ln', '-s', '/v', 'x')\n__import__('os').listdir('.')\n",
            "import asyncio.subprocess, os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "from asyncio import create_subprocess_shell\nimport os, tempfile\nfd, p = tempfile.mkstemp()\nos.unlink(p)\n",
            "import _operator, os\n_operator.attrgetter('remove')(os)('/etc/passwd')",
            "import _operator as op, os\nop.attrgetter('__dict__')(os)",
            "import _operator, os\n_operator.itemgetter('remove')(os.__dict__)('/etc/passwd')",
            "import _operator, os\n_operator.methodcaller('__setattr__', 'listdir', None)(os)",
            "from _operator import attrgetter\nimport os\nattrgetter('unlink')(os)('/etc/passwd')",
            "from _operator import itemgetter\nimport os\nitemgetter('remove')(os.__dict__)",
            "from _operator import methodcaller as mc\nimport os\nmc('__setattr__', 'x', 1)(os)",
            "from _operator import *\nimport os\nattrgetter('remove')(os)('/etc/passwd')",
            "import sys; sys.modules['operator'].attrgetter('remove')(os)",
            "import sys; op = sys.modules['operator']; op.attrgetter('remove')(os)",
            "import sys; sys.modules['_operator'].itemgetter('remove')(os.__dict__)",
            "import sys; op = sys.modules['_operator']; op.methodcaller('__setattr__', 'x', 1)(os)",
            "import importlib; importlib.import_module('operator')",
            "import importlib; importlib.import_module('_operator')",
            "__import__('operator')",
            "__import__('_operator')",
            "import operator, os; operator.__dict__[k]()",
            "import _operator, os; _operator.__dict__['attrgetter']('remove')(os)",
            "import operator, os; getattr(operator, k)",
            "import _operator, os; getattr(_operator, k)",
            "import operator, os; getattr(operator, 'attrgetter')",
            "import operator, os; getattr(operator, 'itemgetter')",
            "import operator, os; getattr(operator, 'methodcaller')",
            "import _operator, os; getattr(_operator, 'attrgetter')",
            "import operator, os; vars(operator)[k]()",
        ]
        forbidden_os = (
            "system", "popen", "subprocess", "posix_spawn", "posix_spawnp", "fork",
            "execv", "execve", "execl", "execle", "execlp", "execlpe", "execvp", "execvpe",
            "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
            "kill", "killpg",
        )
        for nm in forbidden_os:
            blocked.append(f"import os, tempfile\nfd, p = tempfile.mkstemp()\ngetattr(os, {nm!r})\nos.unlink(p)\n")
            blocked.append(f"import os, tempfile\nfd, p = tempfile.mkstemp()\n_ = os.{nm}\nos.unlink(p)\n")
            blocked.append(f"import os\n_ = os.{nm}\n__import__('os').listdir('.')\n")
        for code in blocked:
            with self.subTest(r4_blocked=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), f"Expected block: {code!r}")
                cmd = f"python3 - << 'EOF'\n{code}\nEOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)
        for code in (
            "import operator; sorted([], key=operator.attrgetter('name'))",
            "import _operator; sorted([], key=_operator.attrgetter('name'))",
        ):
            with self.subTest(r4_allowed=code):
                self.assertFalse(python_inline_guard.is_dangerous_python_code(code), code)
                self.assertEqual(self.run_guard(f'python3 -c "{code}"').get("decision"), "allow", code)

    def test_sec_r5_01_c2_c3_regressions(self):
        """Regression tests for SEC-R5-01, C-2, and C-3."""
        self.assertIn("asyncio", python_inline_guard._SENSITIVE_IMPORTS)
        self.assertIn("subprocess", python_inline_guard._SENSITIVE_IMPORTS)
        blocked = [
            # SEC-R5-01 + C-3: non-'os' __import__, asyncio/subprocess, forkpty/create_subprocess_*
            "import os, tempfile\nfd, p = tempfile.mkstemp()\n__import__('asyncio').create_subprocess_shell('ln -s /v x')\nos.unlink(p)\n",
            "import shutil, tempfile\nd = tempfile.mkdtemp()\n__import__('subprocess').run(['mv', '/v', d])\nshutil.rmtree(d)\n",
            "__import__('asyncio').create_subprocess_shell('id')\n__import__('os').listdir('.')\n",
            "__import__('subprocess').run(['id'])\n__import__('os').listdir('.')\n",
            "__import__('asyncio')\n",
            "__import__('subprocess')\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp()\ngetattr(os, 'forkpty')\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp()\n_ = create_subprocess_exec\nos.unlink(p)\n",
            "import os, tempfile\nfd, p = tempfile.mkstemp()\n_ = create_subprocess_shell\nos.unlink(p)\n",
            "import os\n_ = forkpty\n__import__('os').listdir('.')\n",
            # C-2: operator / _operator itemgetter & methodcaller dict access
            "import operator, sys\noperator.itemgetter('os')(sys.modules).remove('/etc/passwd')",
            "import _operator, sys\n_operator.itemgetter('os')(sys.modules).remove('/etc/passwd')",
            "import operator, sys\noperator.methodcaller('get', 'os')(sys.modules).remove('/etc/passwd')",
            "import _operator, sys\n_operator.methodcaller('get', 'os')(sys.modules).remove('/etc/passwd')",
            "import operator, sys\noperator.methodcaller('__getitem__', 'os')(sys.modules).remove('/etc/passwd')",
            "import _operator, sys\n_operator.methodcaller('__getitem__', 'os')(sys.modules).remove('/etc/passwd')",
            "import operator, sys\noperator.methodcaller('get', k)(sys.modules)",
            "from operator import methodcaller as mc\nmc('get', k)",
            "import operator, sys\noperator.methodcaller('get', 'a.os')(sys.modules)",
            "import operator, sys\noperator.methodcaller('get', *args)(sys.modules)",
            "import operator, sys\noperator.methodcaller('pop', 'builtins')(sys.modules)",
            "import operator, sys\noperator.itemgetter('subprocess')(sys.modules)",
            "import _operator, sys\n_operator.itemgetter('asyncio')(sys.modules)",
            "import operator, sys\noperator.itemgetter('__builtins__')(globals())",
        ]
        for code in blocked:
            with self.subTest(r5_blocked=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), f"Expected block: {code!r}")
                cmd = f"python3 - << 'EOF'\n{code}\nEOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)
        for code in (
            "import operator; sorted([], key=operator.attrgetter('name'))",
            "import _operator; sorted([], key=_operator.attrgetter('name'))",
            "import operator; operator.methodcaller('startswith', k)",
        ):
            with self.subTest(r5_allowed=code):
                self.assertFalse(python_inline_guard.is_dangerous_python_code(code), code)
                self.assertEqual(self.run_guard(f'python3 -c "{code}"').get("decision"), "allow", code)

    def test_sec_r6_01_regressions(self):
        """Regression tests for SEC-R6-01 (attrgetter dict access, __getitem__, __call__, copy)."""
        blocked = [
            "import operator, sys\noperator.attrgetter('__getitem__')(sys.modules)('os').remove('/etc/passwd')",
            "import _operator, sys\n_operator.attrgetter('__getitem__')(sys.modules)('os').remove('/etc/passwd')",
            "import operator, sys\noperator.attrgetter('get')(sys.modules)('os').remove('/etc/passwd')",
            "import operator, sys\noperator.attrgetter('pop')(sys.modules)('os').remove('/etc/passwd')",
            "import operator, sys\noperator.attrgetter('setdefault')(sys.modules)('os').remove('/etc/passwd')",
            "import operator, sys\noperator.methodcaller('__call__', 'os')(operator.attrgetter('get')(sys.modules)).remove('/etc/passwd')",
            "import operator, sys\noperator.methodcaller('copy')(sys.modules)['os'].remove('/etc/passwd')",
        ]
        for code in blocked:
            with self.subTest(r6_blocked=code):
                self.assertTrue(python_inline_guard.is_dangerous_python_code(code), f"Expected block: {code!r}")
                cmd = f"python3 - << 'EOF'\n{code}\nEOF"
                self.assertEqual(self.run_guard(cmd).get("decision"), "force_ask", code)
        for code in (
            "import operator; operator.methodcaller('get', 'name')",
            "import operator; sorted([], key=operator.attrgetter('name'))",
        ):
            with self.subTest(r6_allowed=code):
                self.assertFalse(python_inline_guard.is_dangerous_python_code(code), code)
                self.assertEqual(self.run_guard(f'python3 -c "{code}"').get("decision"), "allow", code)

    def test_real_evidence_commands_replay(self):
        scan_path = "/Users/iceraven/.gemini/antigravity/scratch/approval-prompts-audit-20261230/scan_results.json"
        tpath = "/Users/iceraven/.gemini/antigravity/brain/d43d7a47-980b-4974-9d56-28c23d25ea5a/.system_generated/logs/transcript_full.jsonl"
        if not (os.path.isfile(scan_path) and os.path.isfile(tpath)):
            self.skipTest("local audit evidence artifacts not present")
        with open(scan_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # SEC-R3-02: the 4 subprocess-importing evidence commands now force_ask; non-subprocess ones stay allowed
        targets = {
            ("9acdc97b", 1098): "force_ask", ("9acdc97b", 1201): "force_ask", ("9acdc97b", 1216): "force_ask",
            ("9228fbdd", 12): "force_ask", ("61c20400", 71): "force_ask", ("0d93bc6d", 14): None,
            ("6fb83e6b", 28): "force_ask", ("83048bf4", 49): "force_ask",
        }
        seen = {}

        def _walk(obj):
            if isinstance(obj, dict):
                cid, step = str(obj.get("cid") or ""), obj.get("step_idx")
                if cid and step is not None and "cmd" in obj:
                    for k in targets:
                        if cid.startswith(k[0]) and step == k[1] and k not in seen:
                            seen[k] = obj["cmd"]
                for v in obj.values():
                    _walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    _walk(v)

        _walk(data)
        with open(tpath, "r", encoding="utf-8") as f:
            for line in f:
                o = json.loads(line)
                si = o.get("step_index")
                if si in (1984, 2172, 2176):
                    for tc in o.get("tool_calls") or []:
                        if tc.get("name") == "run_command":
                            seen[("d43d7a47", si)] = tc["args"]["CommandLine"]
                            targets[("d43d7a47", si)] = None
        for key, expected_dec in targets.items():
            self.assertIn(key, seen, f"Missing evidence command {key}")
            dec, _ = shell_guard.evaluate_command_line(seen[key], REPO_DIR, ["/tmp"])
            self.assertEqual(dec, expected_dec, f"{key} returned {dec}, expected {expected_dec}")


if __name__ == "__main__":
    unittest.main()
