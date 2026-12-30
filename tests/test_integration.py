import configparser
import shlex
import tempfile
import unittest
from pathlib import Path

from uphabits.integration import integrate


class Integrate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data, self.config = Path(tmp.name, "data"), Path(tmp.name, "config")
        self.menu = self.data / "applications/io.github.carlosmms1.uphabits.desktop"
        self.auto = self.config / "autostart/io.github.carlosmms1.uphabits.desktop"
        self.icon = self.data / "icons/hicolor/scalable/apps/io.github.carlosmms1.uphabits.svg"

    def run_it(self, appimage, autostart=True):
        integrate(appimage, autostart, self.data, self.config)

    @staticmethod
    def command(path):
        parser = configparser.RawConfigParser()
        parser.optionxform = str
        parser.read(path)
        value = parser["Desktop Entry"]["Exec"].replace("\\\\", "\\")  # string escaping
        value = value.replace("\\$", "$")  # shlex keeps this escape; the desktop spec drops it
        return [part.replace("%%", "%") for part in shlex.split(value)]

    def test_awkward_paths_survive(self):
        for path in ("/home/a/uphabits.AppImage", "/home/a b/App's \"x\" $HOME.AppImage", "/a/100%/u.AppImage", "/a\\b/u"):
            with self.subTest(path):
                self.run_it(path)
                self.assertEqual(self.command(self.menu), [path])
                self.assertEqual(self.command(self.auto), [path, "--background"])
        self.assertTrue(self.icon.read_text().startswith("<svg"))

    def test_moving_the_file_updates_both(self):
        self.run_it("/old/u.AppImage")
        self.run_it("/new/u.AppImage")
        self.assertEqual(self.command(self.menu), ["/new/u.AppImage"])
        self.assertEqual(self.command(self.auto)[0], "/new/u.AppImage")

    def test_autostart_can_be_turned_off(self):
        self.run_it("/a/u.AppImage")
        self.run_it("/a/u.AppImage", autostart=False)
        self.assertTrue(self.menu.exists())
        self.assertFalse(self.auto.exists())

    def test_running_from_source_touches_nothing(self):
        self.run_it(None)
        self.assertFalse(self.data.exists() or self.config.exists())
