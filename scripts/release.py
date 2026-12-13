#!/usr/bin/env python3
"""
Release helper for the Hobby Progress Challenge tracker.

The tracker is plain HTML plus a Python script, so there is nothing to compile.
"Building" it means gathering the files a user needs into one versioned zip.
This script does that, and works out the version number to give it.

    python scripts/release.py next-version [--bump patch|minor|major]
        Print the next version (e.g. 1.4.2), one step on from the highest
        existing "vX.Y.Z" git tag. With no tags yet, the first release is 1.0.0.

    python scripts/release.py package VERSION [--out dist]
        Write dist/HPCTracker-vVERSION.zip and its .sha256 checksum.

Standard library only, and runs on Python 3.8+.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# What a user needs to run the tracker, and the docs that go with it.
PACKAGE_FILES = [
    "hobby-progress-challenge.html",
    "server.py",
    "Start Tracker.cmd",
    "README.md",
    "CHANGELOG.md",
]
EXECUTABLE = {"server.py"}

TAG_PREFIX = "v"
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
FIRST_VERSION = "1.0.0"


# ---- versions -----------------------------------------------------------------

def parse_version(text: str):
    m = SEMVER.match(text)
    if not m:
        raise ValueError("not a version like 1.2.3: %r" % text)
    return tuple(int(part) for part in m.groups())


def latest_version(tags):
    """The highest X.Y.Z among tags written "vX.Y.Z"; None if there are none."""
    found = []
    for tag in tags:
        tag = tag.strip()
        if tag.startswith(TAG_PREFIX) and SEMVER.match(tag[len(TAG_PREFIX):]):
            found.append(parse_version(tag[len(TAG_PREFIX):]))
    return max(found) if found else None


def bump_version(current, bump: str) -> str:
    """Step `current` (a tuple, or None for "no releases yet") on by `bump`."""
    if bump not in ("patch", "minor", "major"):
        raise ValueError("bump must be patch, minor or major, not %r" % bump)
    if current is None:
        return FIRST_VERSION
    major, minor, patch = current
    if bump == "major":
        return "%d.0.0" % (major + 1)
    if bump == "minor":
        return "%d.%d.0" % (major, minor + 1)
    return "%d.%d.%d" % (major, minor, patch + 1)


def git_tags(root: Path = ROOT):
    out = subprocess.run(
        ["git", "tag", "--list", TAG_PREFIX + "[0-9]*"],
        cwd=str(root), check=True, capture_output=True, text=True,
    ).stdout
    return out.splitlines()


# ---- packaging ----------------------------------------------------------------

def package_name(version: str) -> str:
    return "HPCTracker-%s%s" % (TAG_PREFIX, version)


def build_package(version: str, out_dir: Path, root: Path = ROOT, epoch=None) -> Path:
    """Zip the app into `out_dir`/HPCTracker-vX.Y.Z.zip and write its checksum.

    Everything sits inside one HPCTracker-vX.Y.Z/ folder so unzipping never
    scatters files. A VERSION file records which release it is. Entries are
    sorted and timestamped from `epoch` (default: now) so that the same inputs
    always give the same bytes.
    """
    parse_version(version)  # refuse anything that isn't X.Y.Z
    missing = [name for name in PACKAGE_FILES if not (root / name).is_file()]
    if missing:
        raise FileNotFoundError("cannot package, missing: " + ", ".join(missing))

    stamp = time.gmtime(time.time() if epoch is None else epoch)[:6]
    if stamp[0] < 1980:  # the zip format can't hold earlier dates
        stamp = (1980, 1, 1, 0, 0, 0)

    folder = package_name(version)
    entries = [(name, (root / name).read_bytes()) for name in PACKAGE_FILES]
    entries.append(("VERSION", (version + "\n").encode("ascii")))
    entries.sort(key=lambda entry: entry[0])

    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / (folder + ".zip")
    with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            info = zipfile.ZipInfo("%s/%s" % (folder, name), date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if name in EXECUTABLE else 0o644
            info.external_attr = (0o100000 | mode) << 16
            z.writestr(info, data)

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    (out_dir / (zip_path.name + ".sha256")).write_text(
        "%s  %s\n" % (digest, zip_path.name), encoding="ascii")
    return zip_path


# ---- command line -------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    nv = sub.add_parser("next-version", help="print the next version number")
    nv.add_argument("--bump", default="patch", choices=["patch", "minor", "major"])

    pk = sub.add_parser("package", help="build the release zip")
    pk.add_argument("version", help="for example 1.4.2")
    pk.add_argument("--out", default="dist", help="output folder (default: dist)")

    args = parser.parse_args(argv)

    if args.command == "next-version":
        print(bump_version(latest_version(git_tags()), args.bump))
        return 0

    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    zip_path = build_package(args.version, Path(args.out),
                             epoch=int(epoch) if epoch else None)
    print(zip_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
