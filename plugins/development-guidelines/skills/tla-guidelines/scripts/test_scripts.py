"""Tests for check-configs and tla-outline, run on the fixture in testdata/.

Run from this directory: python3 -m unittest

The check-configs tests need TLC: set TLA2TOOLS to tla2tools.jar and have
java on PATH. Without them those tests are skipped, with the reason.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "testdata")
CHECK = os.path.join(HERE, "check-configs")
OUTLINE = os.path.join(HERE, "tla-outline")
DEF_LINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*(\(.*\))? *==|LOCAL )")


def tlc_command():
    jar = os.environ.get("TLA2TOOLS", "")
    if not jar or not os.path.isfile(jar):
        return None, "set TLA2TOOLS to tla2tools.jar to run the TLC tests"
    if shutil.which("java") is None:
        return None, "java is not on PATH"
    return "java -jar " + jar, ""


def run(*argv, cwd=None):
    return subprocess.run([sys.executable, "-I", *argv], capture_output=True,
                          text=True, timeout=240, cwd=cwd)


def rows(stdout):
    """Map cfg name to its tab-separated columns."""
    out = {}
    for line in stdout.splitlines():
        cols = line.split("\t")
        if len(cols) >= 9:
            out[os.path.basename(cols[0])] = cols
    return out


class CheckConfigs(unittest.TestCase):
    def setUp(self):
        tlc, why = tlc_command()
        if tlc is None:
            self.skipTest(why)
        self.tlc = tlc
        self.tmp = tempfile.mkdtemp(prefix="check-configs-test.")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.model = os.path.join(self.tmp, "model")
        shutil.copytree(FIXTURE, self.model)

    def check(self, *extra):
        res = run(CHECK, "--tlc", self.tlc, "--workers", "2", *extra,
                  self.model)
        first = res.stdout.split("\n", 1)[0]
        if first.startswith("# logs: "):
            self.addCleanup(shutil.rmtree, first[len("# logs: "):], True)
        return res

    def test_verdicts_against_expect(self):
        res = self.check("--jobs", "2")
        got = rows(res.stdout)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertEqual(got["Counter.cfg"][3], "pass")
        self.assertEqual(got["Counter.cfg"][7], "ok")
        self.assertEqual(got["CounterTinyBug.cfg"][3], "violated:Tiny")
        self.assertEqual(got["CounterTinyBug.cfg"][7], "ok")
        self.assertEqual(got["CounterOvershootsBug.cfg"][3], "violated:Overshoots")
        self.assertEqual(got["CounterWrongPropBug.cfg"][2], "Even")
        self.assertEqual(got["CounterWrongPropBug.cfg"][3], "violated:Tiny")
        self.assertEqual(got["CounterWrongPropBug.cfg"][7], "WRONG")
        self.assertEqual(got["Counter.cfg"][4], "4")
        self.assertIn("4 configs: 3 ok, 1 WRONG", res.stdout)
        self.assertNotIn("Parsing file", res.stdout + res.stderr)
        self.assertNotIn("Error:", res.stdout + res.stderr)

    def test_bare_cfg_name_from_its_folder(self):
        res = run(CHECK, "--tlc", self.tlc, "--workers", "2", "Counter.cfg",
                  cwd=self.model)
        first = res.stdout.split("\n", 1)[0]
        if first.startswith("# logs: "):
            self.addCleanup(shutil.rmtree, first[len("# logs: "):], True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(rows(res.stdout)["Counter.cfg"][7], "ok")

    def test_record_then_compare(self):
        record = os.path.join(self.tmp, "before.tsv")
        self.check("--record", record)
        same = self.check("--compare", record)
        self.assertNotIn("CHANGED", same.stdout)

        cfg = os.path.join(self.model, "Counter.cfg")
        with open(cfg, encoding="utf-8") as fh:
            text = fh.read()
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write(text.replace("Max = 3", "Max = 5"))
        changed = self.check("--compare", record)
        got = rows(changed.stdout)
        self.assertIn("CHANGED", got["Counter.cfg"])
        self.assertEqual(got["Counter.cfg"][5], "4")
        self.assertEqual(got["Counter.cfg"][4], "6")
        self.assertNotIn("CHANGED", got["CounterTinyBug.cfg"])


class UnnamedActionProperty(unittest.TestCase):
    """TLC gives an action property's position when it has no name for it."""

    def verdict(self, properties):
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "fake-tlc")
            with open(fake, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\necho 'Error: Action property line 776, "
                         "col 17 to line 776, col 29 of module M is "
                         "violated.'\nexit 13\n")
            os.chmod(fake, 0o755)
            with open(os.path.join(tmp, "M.tla"), "w", encoding="utf-8") as fh:
                fh.write("---- MODULE M ----\n====\n")
            cfg = os.path.join(tmp, "MBug.cfg")
            with open(cfg, "w", encoding="utf-8") as fh:
                fh.write("\\* EXPECT: Refines\nSPECIFICATION Spec\n"
                         "PROPERTY " + properties + "\n")
            res = run(CHECK, "--tlc", fake, cfg)
            logs = res.stdout.split("\n", 1)[0][len("# logs: "):]
            self.addCleanup(shutil.rmtree, logs, True)
            cols = rows(res.stdout)["MBug.cfg"]
            return cols[3], cols[7]

    def test_the_only_property_is_the_one_violated(self):
        self.assertEqual(self.verdict("Refines"), ("violated:Refines", "ok"))

    def test_two_properties_leave_it_unnamed(self):
        self.assertEqual(self.verdict("Refines Other"), ("violated:?", "WRONG"))


class ViolationMessage(unittest.TestCase):
    """Each wording TLC uses for a violated property gives its name."""

    def verdict(self, message, properties="Other Lives"):
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "fake-tlc")
            with open(fake, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\necho 'Error: " + message + "'\nexit 13\n")
            os.chmod(fake, 0o755)
            with open(os.path.join(tmp, "M.tla"), "w", encoding="utf-8") as fh:
                fh.write("---- MODULE M ----\n====\n")
            cfg = os.path.join(tmp, "MBug.cfg")
            with open(cfg, "w", encoding="utf-8") as fh:
                fh.write("\\* EXPECT: Lives\nSPECIFICATION Spec\nPROPERTY "
                         + properties + "\n")
            res = run(CHECK, "--tlc", fake, cfg)
            shutil.rmtree(res.stdout.split("\n", 1)[0][len("# logs: "):], True)
            cols = rows(res.stdout)["MBug.cfg"]
            return cols[3], cols[7]

    def test_one_temporal_property(self):
        self.assertEqual(self.verdict("Temporal property Lives was violated."),
                         ("violated:Lives", "ok"))

    def test_another_temporal_property(self):
        self.assertEqual(self.verdict("Temporal property Other was violated."),
                         ("violated:Other", "WRONG"))

    def test_several_temporal_properties(self):
        got = self.verdict("Temporal properties A, Other and Lives were violated.")
        self.assertEqual(got, ("violated:A,Other,Lives", "ok"))

    def test_unnamed_temporal_property(self):
        self.assertEqual(self.verdict("Temporal properties were violated.", "Lives"),
                         ("violated:Lives", "ok"))

    def test_property_false_in_the_initial_state(self):
        got = self.verdict("Property Lives is violated by the initial state:")
        self.assertEqual(got, ("violated:Lives", "ok"))


class TimeLimit(unittest.TestCase):
    """A run is stopped at its limit, counted from TLC's first output line."""

    def verdict(self, script, cfg_text="", *extra):
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "fake-tlc")
            with open(fake, "w", encoding="utf-8") as fh:
                fh.write("#!/bin/sh\n" + script)
            os.chmod(fake, 0o755)
            for name, text in (("M.tla", "---- MODULE M ----\n====\n"),
                               ("M.cfg", cfg_text + "SPECIFICATION Spec\n")):
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as fh:
                    fh.write(text)
            res = run(CHECK, "--tlc", fake, *extra, os.path.join(tmp, "M.cfg"))
            shutil.rmtree(res.stdout.split("\n", 1)[0][len("# logs: "):], True)
            return rows(res.stdout)["M.cfg"][3]

    RUN = "echo 'TLC2 Version 0'; sleep 3\n"

    def test_a_long_run_is_stopped(self):
        self.assertEqual(self.verdict(self.RUN, "", "--timeout", "1"), "error:timeout")

    def test_waiting_before_tlc_starts_is_not_counted(self):
        got = self.verdict("sleep 3; echo 'TLC2 Version 0'\n", "", "--timeout", "1")
        self.assertNotEqual(got, "error:timeout")

    def test_a_config_sets_its_own_limit(self):
        got = self.verdict(self.RUN, "\\* TIMEOUT: 20 a reason\n", "--timeout", "1")
        self.assertNotEqual(got, "error:timeout")

    def test_a_config_limit_needs_a_reason(self):
        got = self.verdict(self.RUN, "\\* TIMEOUT: 20\n", "--timeout", "1")
        self.assertEqual(got, "error:timeout")


class Outline(unittest.TestCase):
    def outline(self, path):
        res = run(OUTLINE, path)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout.splitlines()

    def test_names_and_ranges(self):
        out = self.outline(os.path.join(FIXTURE, "Counter.tla"))
        self.assertEqual(out[0], "1  MODULE Counter")
        self.assertIn("6-7  CONSTANT", out)
        names = [line.split("  ", 1)[1] for line in out]
        for want in ("CONSTANT", "VARIABLE", "vars", "Init", "Up", "Stay",
                     "Next", "Spec", "Small", "Tiny", "Even"):
            self.assertIn(want, names)
        self.assertEqual(out[-1].split("  ", 1)[1], "END MODULE")

    def test_every_definition_line_in_one_range(self):
        for name in sorted(os.listdir(FIXTURE)):
            if not name.endswith(".tla"):
                continue
            path = os.path.join(FIXTURE, name)
            ranges = []
            for line in self.outline(path):
                m = re.match(r"(\d+)-(\d+)  ", line)
                if m:
                    ranges.append((int(m.group(1)), int(m.group(2))))
            with open(path, encoding="utf-8") as fh:
                defs = [n for n, text in enumerate(fh, 1) if DEF_LINE.match(text)]
            self.assertTrue(defs)
            for n in defs:
                hits = [r for r in ranges if r[0] <= n <= r[1]]
                self.assertEqual(len(hits), 1, "%s line %d: %r" % (name, n, hits))

    def test_comment_text_is_not_an_item(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "C.tla")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("---- MODULE C ----\n(*\nFake == 1\n*)\nReal == 2\n====\n")
            out = self.outline(path)
        self.assertEqual(out, ["1  MODULE C", "5-5  Real", "6  END MODULE"])


if __name__ == "__main__":
    unittest.main()
