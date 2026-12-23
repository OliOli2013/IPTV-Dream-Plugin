"""Offline update checks with a temporary plugin directory and a local ZIP."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]
NAME = "IPTVDream"


class InstallerTransactionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dst = self.root / "Extensions" / NAME
        self.dst.mkdir(parents=True)
        (self.dst / "previous").write_text("intact")
        self.script = self.root / "install.sh"
        source = (ROOT / "installer.sh").read_text(encoding="utf-8")
        target = "/usr/lib/enigma2/python/Plugins/Extensions/" + NAME
        self.assertIn('="' + target + '"', source)
        source = source.replace("/tmp/", str(self.root) + "/").replace(target, str(self.dst))
        self.script.write_text(source, encoding="utf-8")
        self.mock("wget", 'exec /bin/cp "$FIXTURE" "$3"')
        # No package or network operations on the test host.
        self.mock("opkg", "exit 90")
        self.mock("unzip", "exit 90")
        self.mock("python3", 'if [ "$1" = "-c" ]; then exit 0; fi\nexec "$PYTHON" "$@"')
        self.mock("sync", "exit 0")
        self.mock("init", "exit 1")
        self.fixture = self.root / "main.zip"
        self.package()

    def mock(self, command, body):
        executable = self.root / command
        executable.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
        executable.chmod(0o755)

    def install(self):
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"],
                   FIXTURE=str(self.fixture), PYTHON=sys.executable)
        return subprocess.run(["sh", str(self.script), "--no-restart"], cwd=self.root, env=env,
                              capture_output=True, text=True, timeout=30)

    def assert_restored(self):
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(self.dst.iterdir()), [self.dst / "previous"])
        self.assertEqual((self.dst / "previous").read_text(), "intact")
        self.assertEqual(list(self.dst.parent.iterdir()), [self.dst])
        self.assertFalse(list(self.root.glob("*.lock")))

    def test_move_failed(self):
        self.mock("mv", 'case "$1" in */new) exit 1 ;; esac\nexec /bin/mv "$@"')
        self.assert_restored()

    def test_termination_between_renames(self):
        self.mock("mv", '/bin/mv "$@"\ncase "$2" in */old) kill -TERM "$PPID" ;; esac')
        self.assert_restored()

    def test_existing_lock_is_respected(self):
        lock = self.root / "iptvdream_install.lock"
        lock.mkdir()
        self.assertNotEqual(self.install().returncode, 0)
        self.assertTrue(lock.is_dir())
        self.assertEqual((self.dst / "previous").read_text(), "intact")

    def test_update(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.dst / "plugin.py").read_bytes(), (ROOT / "plugin.py").read_bytes())
        self.assertFalse((self.dst / "previous").exists())
        self.assertEqual(list(self.dst.parent.iterdir()), [self.dst])
        self.assertFalse(list(self.root.glob("*.lock")))
        backup, = self.root.glob("IPTVDream_backup_*")
        self.assertEqual((backup / "previous").read_text(), "intact")

    def package(self):
        import json
        manifest = json.loads((ROOT / "runtime.json").read_text())
        paths = [ROOT / f for f in manifest["files"]]
        for folder in manifest["directories"]:
            paths.extend(p for p in (ROOT / folder).rglob("*")
                         if p.is_file() and "__pycache__" not in p.parts)
        with zipfile.ZipFile(self.fixture, "w") as archive:
            for path in paths:
                archive.write(path, "IPTV-Dream-Plugin-main/" + path.relative_to(ROOT).as_posix())

    def test_partial_backup_does_not_replace_the_original(self):
        self.mock("cp", 'touch "$3/partial"\nexit 1')
        self.assert_restored()
        self.assertFalse(list(self.root.glob("IPTVDream_backup_*")))

    def test_failed_validation_after_switch(self):
        self.mock("mv", '/bin/mv "$@"\ncase "$1" in */new) echo "broken(" > "$2/plugin.py" ;; esac')
        self.assert_restored()

    def test_preinstalled_but_broken_module_is_not_reinstalled(self):
        for status in ("install user installed", "install ok installed"):
            with self.subTest(status=status):
                self.mock("python3", "exit 1")
                self.mock("opkg", 'test "$1" = status || exit 80\necho "Status: %s"' % status)
                result = self.install()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("python3-requests jest zainstalowany", result.stderr)
                self.assertEqual((self.dst / "previous").read_text(), "intact")

    def test_missing_dependency_is_installed_before_switch(self):
        self.mock("python3", (
            'if [ "$1" = "-c" ]; then\n'
            '  [ "$2" != "import requests" ] || test -e installed\n'
            '  exit 0\n'
            'fi\nexec "$PYTHON" "$@"'))
        self.mock("opkg", (
            'test "$2" = python3-requests\n'
            'if [ "$1" = status ]; then exit 0; fi\n'
            'test "$1" = install && touch installed'))
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.root / "installed").exists())
