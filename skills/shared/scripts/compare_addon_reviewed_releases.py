#!/usr/bin/env python3
"""Compare retained reviewed and listing add-on archives.

This is static evidence only: it does not execute package code, validate
publisher hashes for historical releases, or approve a version change.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path, PurePosixPath
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE = REPO_ROOT / "splunk-ta/_unpacked/addon-review-2026-12-18"
DEFAULT_INVENTORY = (
    REPO_ROOT / "docs/splunkbase-addon-archive-inventory-2026-12-18.json"
)
STANZA = re.compile(r"^\s*\[([^\]\r\n]+)\]\s*(?:[#;].*)?$")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cached_archive(directory: Path) -> Path | None:
    if not directory.is_dir() or directory.is_symlink():
        return None
    entries = list(directory.iterdir())
    if len(entries) != 1 or entries[0].is_symlink() or not entries[0].is_file():
        return None
    return entries[0]


def snapshot(archive: Path, primary: str, version: str) -> dict[str, Any]:
    """Inspect the same archive we fingerprint, ignoring stale extraction folders."""
    files: dict[str, str] = {}
    inputs: set[str] = set()
    views: set[str] = set()
    versions: set[str] = set()
    with tarfile.open(archive, "r:*") as package:
        for member in package:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe archive path")
            if len(path.parts) < 3 or path.parts[1] not in {
                "default",
                "README",
                "metadata",
            }:
                continue
            if member.isdir() or path.suffix.lower() not in {
                ".conf",
                ".spec",
                ".meta",
                ".xml",
                ".json",
            }:
                continue
            relative = path.as_posix()
            if (
                not member.isfile()
                or relative in files
                or member.size > 64 * 1024 * 1024
            ):
                raise ValueError("ambiguous or invalid configuration member")
            stream = package.extractfile(member)
            if stream is None:
                raise ValueError("unreadable configuration member")
            with stream:
                data = stream.read()
            files[relative] = hashlib.sha256(data).hexdigest()
            if relative == f"{primary}/default/app.conf":
                section = ""
                for line in data.decode("utf-8-sig", errors="replace").splitlines():
                    if header := STANZA.match(line):
                        section = header.group(1).lower()
                    elif section in {"launcher", "id"}:
                        key, _, value = line.partition("=")
                        if key.strip().lower() == "version":
                            versions.add(value.strip())
            if path.name in {"inputs.conf", "inputs.conf.spec"}:
                for line in data.decode("utf-8-sig", errors="replace").splitlines():
                    if match := STANZA.match(line):
                        inputs.add(f"{path.parts[0]}:{match.group(1)}")
            if "/data/ui/views/" in relative or "/data/ui/panels/" in relative:
                views.add(relative)
    if versions != {version}:
        raise ValueError("unexpected app root or version")
    return {"files": files, "inputs": inputs, "views": views}


def compare(record: dict[str, Any], cache: Path) -> dict[str, Any]:
    app_id = str(record["splunkbase_id"])
    directory = cache / app_id
    reviewed = str(record["reviewed_pin"])
    listing = str(record["listing_version"])
    output: dict[str, Any] = {
        "splunkbase_id": app_id,
        "label": record["label"],
        "reviewed_pin": reviewed,
        "listing_version": listing,
        "status": "not_compared",
    }
    if not re.fullmatch(r"[1-9][0-9]*", app_id) or directory.is_symlink():
        raise ValueError("invalid package directory")
    old = cached_archive(
        directory / ("verified-cache" if app_id == "742" else "reviewed-cache")
    )
    new = cached_archive(directory / "cache")
    if (
        not new
        or sha256(new) != record["sha256"]
        or record["sha256"] != record["publisher_sha256"]
    ):
        output["reason"] = "missing or mismatched listing archive"
        return output
    output["listing_sha256"] = record["sha256"]
    if not old:
        output["reason"] = "reviewed archive unavailable or ambiguous"
        return output
    roots = [
        root["root"] for root in record["roots"] if root["app_conf_version"] == listing
    ]
    primary = (
        record["app_name"]
        if record["app_name"] in roots
        else (roots[0] if len(roots) == 1 else None)
    )
    if not primary:
        output["reason"] = "ambiguous listing app root"
        return output
    try:
        previous = snapshot(old, primary, reviewed)
        current = snapshot(new, primary, listing)
    except (ValueError, tarfile.TarError, OSError, EOFError) as exc:
        output["reason"] = f"archive inspection failed: {exc}"
        return output
    old_files, new_files = previous["files"], current["files"]
    old_names, new_names = set(old_files), set(new_files)
    reviewed_sha256 = sha256(old)
    output.update(
        {
            "status": "compared",
            "reviewed_archive_sha256": reviewed_sha256,
            "reviewed_digest_publisher_verified": (
                app_id == "742"
                and reviewed == "11.0.2"
                and reviewed_sha256
                == "cf1d7c862a839fa2ded0083c0471f30e2f9655477e8d93930f4a38f55ce1baa5"
            ),
            "added_input_stanzas": sorted(current["inputs"] - previous["inputs"]),
            "removed_input_stanzas": sorted(previous["inputs"] - current["inputs"]),
            "added_views_and_panels": sorted(current["views"] - previous["views"]),
            "removed_views_and_panels": sorted(previous["views"] - current["views"]),
            "added_configuration_files": sorted(new_names - old_names),
            "removed_configuration_files": sorted(old_names - new_names),
            "modified_configuration_files": sorted(
                name
                for name in old_names & new_names
                if old_files[name] != new_files[name]
            ),
        }
    )
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    packages = [
        compare(record, args.cache_root)
        for record in inventory["packages"]
        if record["reviewed_pin"] != record["listing_version"]
    ]
    result = {
        "review_date": "2026-12-19",
        "limitations": "Static configuration and UI file comparisons only. Historical digest is locally computed; publisher verification is recorded separately. No code execution, compatibility qualification or live validation.",
        "packages": packages,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
