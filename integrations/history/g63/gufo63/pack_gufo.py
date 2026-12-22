#!/usr/bin/env python3
"""Download and safely unpack the pinned Gufo Windows release for CI."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import tempfile
import urllib.request
import zipfile

VERSION = "0.44.0"
ARCHIVE_NAME = f"gufo-v{VERSION}-windows-x86_64.zip"
ARCHIVE_URL = (
    "https://github.com/gufo-org/gufo/releases/download/"
    f"v{VERSION}/{ARCHIVE_NAME}"
)
# GitHub Releases API asset.digest for the immutable v0.44.0 Windows ZIP.
SHA256 = "36ee1a76cc6a70cbde8e1ea41032901c100d9664d5b5d91f253a23b87e8a4d3f"


class PackagingError(RuntimeError):
    """The pinned archive cannot be safely or correctly packaged."""


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "gufo-ci-packager/1.0", "Accept": "application/octet-stream"},
    )
    with urllib.request.urlopen(request, timeout=60) as response, destination.open("wb") as out:
        shutil.copyfileobj(response, out, length=1024 * 1024)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _archive_root(zf: zipfile.ZipFile) -> str:
    """Return a common wrapper prefix, or empty when files are at ZIP root."""
    names = [item.filename.replace("\\", "/") for item in zf.infolist() if not item.is_dir()]
    if not names:
        raise PackagingError("archive contains no files")
    # Absolute paths, drive names, dot segments, and NULs are always rejected.
    parts_list = []
    for name in names:
        if "\x00" in name or name.startswith("/") or (len(name) >= 2 and name[1] == ":"):
            raise PackagingError(f"unsafe archive path: {name!r}")
        parts = PurePosixPath(name).parts
        if not parts or any(part in ("", ".", "..") for part in parts):
            raise PackagingError(f"unsafe archive path: {name!r}")
        parts_list.append(parts)
    if any(parts[0].casefold() == "gufo.exe" for parts in parts_list):
        return ""
    exe_paths = [parts for parts in parts_list if parts[-1].casefold() == "gufo.exe"]
    if len(exe_paths) != 1 or len(exe_paths[0]) < 2:
        raise PackagingError("archive must contain one root gufo.exe, optionally in one wrapper folder")
    prefix = exe_paths[0][0]
    if any(parts[0] != prefix for parts in parts_list):
        raise PackagingError("archive has mixed top-level paths; refusing to flatten it")
    return prefix


def _extract_safely(archive: Path, destination: Path) -> None:
    try:
        with zipfile.ZipFile(archive) as zf:
            prefix = _archive_root(zf)
            seen: set[str] = set()
            for info in zf.infolist():
                raw_name = info.filename.replace("\\", "/")
                if "\x00" in raw_name or raw_name.startswith("/") or (len(raw_name) >= 2 and raw_name[1] == ":"):
                    raise PackagingError(f"unsafe archive path: {raw_name!r}")
                parts = PurePosixPath(raw_name).parts
                if any(part in ("", ".", "..") for part in parts):
                    raise PackagingError(f"unsafe archive path: {raw_name!r}")
                if prefix:
                    if not parts or parts[0] != prefix:
                        raise PackagingError(f"archive path outside wrapper folder: {raw_name!r}")
                    parts = parts[1:]
                    if not parts:
                        continue
                relative = Path(*parts)
                key = str(relative).casefold()
                if key in seen:
                    raise PackagingError(f"duplicate Windows path in archive: {relative}")
                seen.add(key)
                mode = info.external_attr >> 16
                kind = stat.S_IFMT(mode)
                if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise PackagingError(f"non-regular archive entry: {raw_name!r}")
                target = destination / relative
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, target.open("xb") as out:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
    except zipfile.BadZipFile as exc:
        raise PackagingError(f"invalid ZIP archive: {exc}") from exc
    if not (destination / "gufo.exe").is_file():
        raise PackagingError("extracted package does not have gufo.exe at its root")


def package_gufo(home: Path, *, archive: Path | None = None, url: str = ARCHIVE_URL,
                 expected_sha256: str = SHA256) -> str:
    """Verify a pinned archive and atomically install its full contents in home."""
    expected_sha256 = expected_sha256.lower()
    if len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256):
        raise PackagingError("expected SHA-256 must be exactly 64 hexadecimal characters")
    home = home.resolve()
    home.parent.mkdir(parents=True, exist_ok=True)
    if home.exists() and any(home.iterdir()):
        raise PackagingError(f"GUFO_HOME already exists and is not empty: {home}")
    temp_parent = Path(tempfile.mkdtemp(prefix="gufo-pack-", dir=home.parent))
    try:
        zip_path = temp_parent / ARCHIVE_NAME
        if archive is None:
            _download(url, zip_path)
        else:
            shutil.copyfile(archive, zip_path)
        actual = _sha256(zip_path)
        if actual != expected_sha256:
            raise PackagingError(f"SHA-256 mismatch: expected {expected_sha256}, got {actual}")
        stage = temp_parent / "stage"
        stage.mkdir()
        _extract_safely(zip_path, stage)
        if home.exists():
            home.rmdir()
        os.replace(stage, home)
        return actual
    finally:
        shutil.rmtree(temp_parent, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("GUFO_HOME", "GUFO_HOME")),
                        help="destination directory (default: GUFO_HOME env or ./GUFO_HOME)")
    parser.add_argument("--archive", type=Path,
                        help="use a pre-downloaded archive instead of downloading the pinned release")
    args = parser.parse_args(argv)
    try:
        digest = package_gufo(args.home, archive=args.archive)
    except (OSError, PackagingError, urllib.error.URLError) as exc:
        print(f"pack_gufo: {exc}", file=sys.stderr)
        return 1
    print(f"Gufo v{VERSION} ready: {args.home.resolve()} (SHA-256 {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
