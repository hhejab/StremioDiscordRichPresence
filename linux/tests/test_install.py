"""Installer regressions; no network, packages, desktop changes or build required."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('rpc_installer', Path(__file__).resolve().parents[1] / 'install.py')
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def test_version_and_pin(self):
        self.assertEqual(installer.VERSION, '1.3.1')
        self.assertEqual(len(installer.PIN), 40)
        self.assertEqual(installer.managed_source().name, 'v1.3.1')

    def test_runtime_uses_release_artifacts_not_old_data_directory(self):
        with tempfile.TemporaryDirectory(prefix='Stremio RPC ') as temp:
            source = Path(temp)
            env = installer.runtime_environment(source)
            self.assertEqual(env['SERVER_PATH'], str(source / 'target/server/server.js'))
            self.assertEqual(env['GSETTINGS_SCHEMA_DIR'], str(source / 'target/schemas'))
            self.assertEqual(env['GETTEXT_DIR'], str(source / 'target/locale'))
            self.assertEqual(env['GSK_RENDERER'], 'opengl')
            self.assertEqual(installer.build_environment(source)['CARGO_TARGET_DIR'], str(source / 'target'))
            self.assertIn('"' + env['SERVER_PATH'] + '"', installer.desktop_argument(env['SERVER_PATH']))
            launcher = installer.desktop_text(source)
            self.assertIn('Name=Stremio (Rich Presence)', launcher)
            self.assertIn('"SERVER_PATH=' + env['SERVER_PATH'] + '"', launcher)
            self.assertIn('"GSETTINGS_SCHEMA_DIR=' + env['GSETTINGS_SCHEMA_DIR'] + '"', launcher)
            self.assertIn('"STREMIO_DISCORD_AUTO=0"', launcher)
            self.assertIn('"STREMIO_DISCORD_AUTO=1"', installer.desktop_text(source, True))

    def test_desktop_exec_escaping(self):
        self.assertIn('%%', installer.desktop_argument('/tmp/100%'))
        with self.assertRaises(ValueError):
            installer.desktop_argument('/tmp/new\nline')


if __name__ == '__main__':
    unittest.main()
