"""Tests for scripts/release.py: version numbering and packaging."""

import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import release  # noqa: E402


class VersionTests(unittest.TestCase):
    def test_no_tags_starts_at_first_version_whatever_the_bump(self):
        for bump in ("patch", "minor", "major"):
            self.assertEqual(release.bump_version(release.latest_version([]), bump), "1.0.0")

    def test_bumps(self):
        cur = (1, 4, 2)
        self.assertEqual(release.bump_version(cur, "patch"), "1.4.3")
        self.assertEqual(release.bump_version(cur, "minor"), "1.5.0")
        self.assertEqual(release.bump_version(cur, "major"), "2.0.0")

    def test_unknown_bump_is_an_error(self):
        with self.assertRaises(ValueError):
            release.bump_version((1, 0, 0), "huge")

    def test_latest_is_numeric_not_alphabetical(self):
        tags = ["v1.2.0", "v1.10.0", "v1.9.9"]
        self.assertEqual(release.latest_version(tags), (1, 10, 0))

    def test_latest_ignores_tags_that_are_not_releases(self):
        tags = ["v1.0.0", "v2.0", "v3.0.0-rc1", "latest", "1.9.9", "vx.y.z", ""]
        self.assertEqual(release.latest_version(tags), (1, 0, 0))

    def test_parse_version_rejects_junk(self):
        for text in ("1.2", "v1.2.3", "1.2.3.4", "a.b.c", ""):
            with self.assertRaises(ValueError, msg=text):
                release.parse_version(text)


class PackageTests(unittest.TestCase):
    def make_root(self, tmp, skip=()):
        root = Path(tmp) / "src"
        root.mkdir()
        for name in release.PACKAGE_FILES:
            if name not in skip:
                (root / name).write_bytes(("contents of " + name).encode())
        (root / "data.json").write_text("{}")  # user data must never be packaged
        return root

    def test_zip_has_one_versioned_folder_with_the_app_and_a_version_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp)
            zip_path = release.build_package("1.2.3", Path(tmp) / "out", root=root, epoch=1_700_000_000)
            self.assertEqual(zip_path.name, "HPCTracker-v1.2.3.zip")
            with zipfile.ZipFile(str(zip_path)) as z:
                self.assertIsNone(z.testzip())
                names = z.namelist()
                expected = ["HPCTracker-v1.2.3/" + n for n in release.PACKAGE_FILES + ["VERSION"]]
                self.assertEqual(sorted(names), sorted(expected))
                self.assertEqual(z.read("HPCTracker-v1.2.3/VERSION"), b"1.2.3\n")
                self.assertEqual(z.read("HPCTracker-v1.2.3/server.py"), b"contents of server.py")
                mode = z.getinfo("HPCTracker-v1.2.3/server.py").external_attr >> 16
                self.assertEqual(mode & 0o777, 0o755)

    def test_checksum_file_matches_the_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = release.build_package("1.0.0", Path(tmp) / "out", root=self.make_root(tmp))
            line = (zip_path.parent / (zip_path.name + ".sha256")).read_text()
            digest, name = line.split()
            self.assertEqual(name, zip_path.name)
            self.assertEqual(digest, hashlib.sha256(zip_path.read_bytes()).hexdigest())

    def test_same_inputs_give_identical_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp)
            a = release.build_package("1.0.0", Path(tmp) / "a", root=root, epoch=1_700_000_000)
            b = release.build_package("1.0.0", Path(tmp) / "b", root=root, epoch=1_700_000_000)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_missing_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, skip=("server.py",))
            with self.assertRaises(FileNotFoundError):
                release.build_package("1.0.0", Path(tmp) / "out", root=root)

    def test_bad_version_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                release.build_package("1.0", Path(tmp) / "out", root=self.make_root(tmp))

    def test_the_real_repository_can_be_packaged(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = release.build_package("0.0.1", Path(tmp))
            with zipfile.ZipFile(str(zip_path)) as z:
                self.assertIn("HPCTracker-v0.0.1/hobby-progress-challenge.html", z.namelist())
                self.assertFalse(any("data.json" in n or "photos" in n for n in z.namelist()))


if __name__ == "__main__":
    unittest.main()
