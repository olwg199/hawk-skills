import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / "environment/environment.py"


class BrowserSetupTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("setup_environment", SCRIPT)
        self.setup = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.setup)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.setup.HOME = Path(folder.name)
        self.setup.BACKUPS = self.setup.HOME / "backups"
        self.root = self.setup.HOME / self.setup.BROWSER
        self.state = {}
        self.source = self.setup.HOME / "checkout/tools/browser"
        self.original_repo = self.setup.REPO
        self.setup.REPO = self.source.parent.parent / "environment"
        self.files = {
            "src/mcp-server.js": b"server",
            "src/bridge.js": b"bridge",
            "extension/manifest.json": b"{}",
            "extension/workspace.js": b"extension",
            "extension/icons/example.png": bytes([0, 255]),
        }
        package = {"name": "hawkbrowser", "files": list(self.files) + ["scripts/install-host.mjs"]}
        self.files.update({"package.json": json.dumps(package).encode(), "LICENSE": b"license",
                           "package-lock.json": b'{"packages":{"":{"name":"hawkbrowser"}}}'})
        for name, data in self.files.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def sync(self, *, dry=False, replace=False, local=True):
        return self.setup.sync_browser(dry, local, replace, self.state, "stamp")

    def install(self):
        shutil.copytree(self.source, self.root)
        self.assertFalse(self.sync()[1])

    def test_absent_runtime_is_skipped_without_loading_source(self):
        self.assertFalse(self.sync(local=False)[1])
        self.assertFalse(self.root.exists())

    def test_head_uses_committed_files_even_with_a_different_local_source(self):
        self.setup.REPO = self.original_repo
        if not (self.original_repo.parent / ".git").exists():
            self.skipTest("Requires a checkout")
        expected = subprocess.check_output(["git", "show", "HEAD:tools/browser/extension/workspace.js"],
                                           cwd=self.original_repo.parent)
        head = self.setup.browser_source(False)
        self.assertEqual(head["extension/workspace.js"], expected)
        self.assertNotIn("scripts/install-host.mjs", head)
        self.setup.REPO = self.source.parent.parent / "environment"
        self.assertEqual(self.setup.browser_source(True)["extension/workspace.js"], b"extension")

    def test_preview_update_and_repeat_preserve_runtime_and_skip_npm(self):
        self.install()
        launcher = self.root / "native-host"
        launcher.write_bytes(b"launcher")
        (self.source / "extension/workspace.js").write_bytes(b"updated")
        (self.source / "src/bridge.js").write_bytes(b"updated server")
        self.assertIn("outdated", self.sync(dry=True)[0][0])
        self.assertEqual((self.root / "extension/workspace.js").read_bytes(), b"extension")
        with patch.object(shutil, "which", return_value=None):
            self.assertIn("Reload", self.sync()[0][0])
            self.assertIn("ok ", self.sync()[0][0])
        self.assertEqual((self.root / "extension/workspace.js").read_bytes(), b"updated")
        self.assertEqual((self.root / "src/bridge.js").read_bytes(), b"updated server")
        self.assertEqual(launcher.read_bytes(), b"launcher")
        self.assertFalse((self.root / "scripts").exists())

    def test_conflict_blocks_the_whole_update_until_backed_up(self):
        self.install()
        target = self.root / "extension/workspace.js"
        target.write_bytes(b"edited")
        (self.source / "src/bridge.js").write_bytes(b"new")
        lines, problem = self.sync()
        self.assertTrue(problem)
        self.assertIn("CHANGED", lines[0])
        self.assertEqual(target.read_bytes(), b"edited")
        self.assertEqual((self.root / "src/bridge.js").read_bytes(), b"bridge")
        self.assertFalse(self.sync(replace=True)[1])
        self.assertEqual(target.read_bytes(), b"extension")
        backup = self.setup.BACKUPS / "stamp" / self.setup.BROWSER / "extension/workspace.js"
        self.assertEqual(backup.read_bytes(), b"edited")

    def test_dependency_failure_keeps_the_previous_runtime(self):
        self.install()
        lock = self.source / "package-lock.json"
        lock.write_bytes(b'{"packages":{"node_modules/example":{"version":"2"}}}')
        (self.source / "src/bridge.js").write_bytes(b"changed")
        with patch.object(shutil, "which", return_value="npm"), patch.object(
                subprocess, "run", side_effect=subprocess.CalledProcessError(1, "npm")):
            self.assertIn("npm ci", self.sync(dry=True)[0][0])
            with self.assertRaises(subprocess.CalledProcessError):
                self.sync()
        self.assertEqual((self.root / "package-lock.json").read_bytes(), self.files["package-lock.json"])
        self.assertEqual((self.root / "src/bridge.js").read_bytes(), b"bridge")

    def test_failed_replacement_restores_files_already_updated(self):
        self.install()
        (self.source / "extension/workspace.js").write_bytes(b"new")
        (self.source / "src/bridge.js").write_bytes(b"new")
        replace = Path.replace

        def locked(path, destination):
            if path == self.root / "src/bridge.js":
                raise PermissionError()
            return replace(path, destination)

        with patch.object(Path, "replace", locked), self.assertRaises(PermissionError):
            self.sync()
        self.assertEqual((self.root / "extension/workspace.js").read_bytes(), b"extension")
        self.assertEqual((self.root / "src/bridge.js").read_bytes(), b"bridge")
        self.assertIn("outdated", self.sync(dry=True)[0][0])

    def test_removed_package_entry_is_cleaned_up_only_if_managed(self):
        self.install()
        unrelated = self.root / "src/custom.js"
        unrelated.write_bytes(b"personal")
        package = self.source / "package.json"
        metadata = json.loads(package.read_bytes())
        metadata["files"].remove("extension/icons/example.png")
        package.write_bytes(json.dumps(metadata).encode())
        self.assertFalse(self.sync()[1])
        self.assertFalse((self.root / "extension/icons/example.png").exists())
        self.assertEqual(unrelated.read_bytes(), b"personal")

    def test_missing_dependency_is_repaired_without_changing_the_lock(self):
        lock = self.source / "package-lock.json"
        lock.write_bytes(b'{"packages":{"node_modules/example":{"version":"1"}}}')
        shutil.copytree(self.source, self.root)

        def npm(args, cwd, **kwargs):
            package = cwd / "node_modules/example/package.json"
            package.parent.mkdir(parents=True)
            package.write_bytes(b'{"version":"1"}')

        with patch.object(shutil, "which", return_value="npm"), patch.object(subprocess, "run", npm):
            self.assertIn("npm ci", self.sync(dry=True)[0][0])
            self.assertFalse(self.sync()[1])
        self.assertEqual((self.root / "package-lock.json").read_bytes(), lock.read_bytes())
        self.assertIn("ok ", self.sync(dry=True)[0][0])
        (self.root / "node_modules/example/package.json").write_bytes(b'{"version":"0"}')
        self.assertIn("npm ci", self.sync(dry=True)[0][0])

    def test_linked_extension_is_left_alone_even_with_replace(self):
        self.install()
        target = self.root / "extension"
        other = self.root / "other"
        target.rename(other)
        try:
            target.symlink_to(other, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        (self.source / "extension/workspace.js").write_bytes(b"new")
        self.assertTrue(self.sync(replace=True)[1])
        self.assertEqual((other / "workspace.js").read_bytes(), b"extension")
