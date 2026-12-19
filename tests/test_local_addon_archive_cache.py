"""Opt-in, offline integrity checks for the reviewed Splunkbase archive cache.

The cache contains untrusted package bytes.  These tests inspect archive
metadata and configuration text only; they never import, execute, install, or
extract package code.  They are skipped unless ``SPLUNK_LOCAL_ARCHIVE_TEST=1``
is explicitly set.
"""

from __future__ import annotations

import hashlib
import fnmatch
import importlib.util
import json
import os
import re
import tarfile
import unittest
from pathlib import Path, PurePosixPath

from tests.regression_helpers import REPO_ROOT


MAIN_CACHE = REPO_ROOT / "splunk-ta/_unpacked/addon-review-2026-12-18"
RELATED_CACHES = (
    REPO_ROOT / "splunk-ta/_unpacked/related-app-review-2026-12-19",
    REPO_ROOT / "splunk-ta/_unpacked/legacy-handoffs-2026-12-19",
)
SUPPLEMENTAL = REPO_ROOT / "splunk-ta/_unpacked/supplemental-review-2026-12-19"
INVENTORY = REPO_ROOT / "docs/splunkbase-addon-archive-inventory-2026-12-18.json"
REGISTRY = REPO_ROOT / "skills/shared/app_registry.json"


SUPPLEMENTAL_ARCHIVES = {
    "6759": ("splunk-dbx-add-on-for-influxdb-jdbc_103.spl", "Splunk_JDBC_influxDB"),
    "7257": ("tree-layout-custom-visualization_100.tgz", "tree_graph_app"),
    "669": ("cisco-cdr-reporting-and-analytics_920.tar.gz", "cisco_cdr"),
    "4434": ("ta-for-cisco-cdr-reporting-and-analytics_850.tar.gz", "TA_cisco_cdr"),
    "4640": ("supporting-app-for-axl_1213.tar.gz", "SA_cisco_cdr_axl"),
    "8413": (
        "supporting-app-for-cisco-meeting-server_070.tar.gz",
        "SA_cisco_meeting_server",
    ),
    "8592": ("supporting-add-on-for-expressway-cdr_050.tar.gz", "TA_expressway_cdr"),
    "8593": ("supporting-app-for-expressway-cdr_054.tar.gz", "SA_expressway_cdr"),
    "5601": ("splunk-add-on-for-vcenter-logs_422.tgz", "Splunk_TA_vcenter"),
    "5602": (
        "splunk-add-on-for-vmware-metrics-indexes_422.tgz",
        "SA-VMWIndex-inframon",
    ),
    "5603": ("splunk-add-on-for-vmware-esxi-logs_422.tgz", "Splunk_TA_esxilogs"),
    "5640": ("splunk-add-on-for-vmware-indexes_404.tgz", "SA-VMWIndex"),
    "5641": ("splunk-add-on-for-vmware-extractions_404.tgz", "TA-VMW-FieldExtractions"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def one_archive(directory: Path) -> Path:
    files = [item for item in directory.iterdir() if item.is_file()]
    if len(files) != 1 or files[0].is_symlink():
        raise AssertionError(
            f"expected exactly one archive in {directory}, found {files}"
        )
    return files[0]


def archive_root_version(archive: Path) -> tuple[str, str]:
    """Read the primary app root/version from app.conf without running code."""
    app_conf: bytes | None = None
    root = ""
    with tarfile.open(archive, "r:*") as package:
        for member in package:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts:
                raise AssertionError(f"unsafe archive member: {member.name}")
            if len(path.parts) == 3 and path.parts[1:] == ("default", "app.conf"):
                if not member.isfile() or member.size > 2_000_000:
                    raise AssertionError(f"invalid app.conf in {archive}")
                if app_conf is not None:
                    raise AssertionError(f"multiple app.conf roots in {archive}")
                root = path.parts[0]
                stream = package.extractfile(member)
                if stream is None:
                    raise AssertionError(f"unreadable app.conf: {member.name}")
                app_conf = stream.read()
    if app_conf is None:
        raise AssertionError(f"missing app.conf in {archive}")
    section = ""
    version = ""
    for line in app_conf.decode("utf-8-sig", errors="replace").splitlines():
        match = re.match(r"^\s*\[([^]]+)\]", line)
        if match:
            section = match.group(1).lower()
        elif section in {"id", "launcher"}:
            key, _, value = line.partition("=")
            if key.strip().lower() == "version":
                version = value.strip()
    if not root or not version:
        raise AssertionError(f"missing root/version metadata in {archive}")
    return root, version


def compare_module():
    path = REPO_ROOT / "skills/shared/scripts/compare_addon_reviewed_releases.py"
    spec = importlib.util.spec_from_file_location(
        "compare_addon_reviewed_releases", path
    )
    if spec is None or spec.loader is None:
        raise AssertionError(f"unable to load comparison helper: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(
    os.environ.get("SPLUNK_LOCAL_ARCHIVE_TEST") == "1",
    "set SPLUNK_LOCAL_ARCHIVE_TEST=1 to inspect the local archive cache",
)
class LocalAddonArchiveCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
        cls.records = {
            str(item["splunkbase_id"]): item for item in cls.inventory["packages"]
        }
        cls.registry = {
            str(item["splunkbase_id"]): item
            for item in json.loads(REGISTRY.read_text(encoding="utf-8"))["apps"]
            if item.get("splunkbase_id")
        }

    def test_all_reviewed_listing_and_related_ids_are_cached(self) -> None:
        numeric_ids: set[str] = set()
        for root in (MAIN_CACHE, *RELATED_CACHES):
            numeric_ids.update(
                item.name
                for item in root.iterdir()
                if item.is_dir() and item.name.isdigit()
            )
        self.assertEqual(
            numeric_ids, set(self.records) | set(self._catalog_and_related_evidence())
        )
        self.assertEqual(len(numeric_ids), 118)
        self.assertEqual(len(numeric_ids | set(SUPPLEMENTAL_ARCHIVES)), 131)

        # Historical comparison directories may remain for migration review.
        # The selected package set is asserted separately below and always uses
        # the latest listing archive in each ``cache`` directory.

    def test_registry_listing_archives_match_hash_root_inputs_and_views(self) -> None:
        self.assertEqual(len(self.records), 90)
        compare = compare_module()
        for app_id, record in self.records.items():
            archive = one_archive(MAIN_CACHE / app_id / "cache")
            self.assertEqual(sha256(archive), record["sha256"], app_id)
            roots = [
                root["root"]
                for root in record["roots"]
                if root["app_conf_version"] == record["listing_version"]
            ]
            self.assertTrue(roots, app_id)
            primary = (
                record["app_name"]
                if record["app_name"] in roots
                else (roots[0] if len(roots) == 1 else None)
            )
            self.assertIsNotNone(primary, app_id)
            snapshots = [
                compare.snapshot(archive, root, str(record["listing_version"]))
                for root in roots
            ]
            stanzas = {
                value.split(":", 1)[1].split("://", 1)[0]
                for snapshot in snapshots
                for value in snapshot["inputs"]
            }
            self.assertTrue(set(record["input_stanza_types"]).issubset(stanzas), app_id)
            views = {view for snapshot in snapshots for view in snapshot["views"]}
            self.assertTrue(set(record["view_files"]).issubset(views), app_id)

    def test_latest_listing_archives_are_publisher_verified(self) -> None:
        for app_id, record in self.records.items():
            archive = one_archive(MAIN_CACHE / app_id / "cache")
            self.assertEqual(record["sha256"], record["publisher_sha256"], app_id)
            self.assertEqual(sha256(archive), record["sha256"], app_id)
            registry = self.registry[app_id]
            patterns = registry.get("package_patterns", [])
            self.assertTrue(
                any(fnmatch.fnmatchcase(archive.name, pattern) for pattern in patterns),
                (app_id, archive.name, patterns),
            )
            roots = set()
            with tarfile.open(archive, "r:*") as package:
                for member in package:
                    path = PurePosixPath(member.name)
                    if len(path.parts) == 3 and path.parts[1:] == (
                        "default",
                        "app.conf",
                    ):
                        roots.add(path.parts[0])
            root = registry.get("install_app_name", registry.get("app_name"))
            self.assertIn(
                root,
                roots,
                (app_id, root, sorted(roots)),
            )

    def test_catalog_related_and_supplemental_archives_match_dated_evidence(
        self,
    ) -> None:
        evidence = self._catalog_and_related_evidence()
        self.assertEqual(len(evidence), 28)
        for app_id, (version, digest) in evidence.items():
            archive = self._find_cache_archive(app_id)
            self.assertEqual(sha256(archive), digest, app_id)
            root, actual_version = archive_root_version(archive)
            self.assertTrue(root, app_id)
            self.assertEqual(actual_version, version, app_id)

        supplemental_evidence = self._supplemental_evidence()
        self.assertEqual(set(supplemental_evidence), set(SUPPLEMENTAL_ARCHIVES))
        for app_id, (filename, expected_root) in SUPPLEMENTAL_ARCHIVES.items():
            archive = SUPPLEMENTAL / "cache" / filename
            self.assertTrue(archive.is_file(), filename)
            expected_version, expected_digest = supplemental_evidence[app_id]
            self.assertEqual(sha256(archive), expected_digest, app_id)
            root, actual_version = archive_root_version(archive)
            self.assertEqual(root, expected_root, app_id)
            self.assertEqual(actual_version, expected_version, app_id)

    def _find_cache_archive(self, app_id: str) -> Path:
        for root in (MAIN_CACHE, *RELATED_CACHES):
            directory = root / app_id / "cache"
            if directory.is_dir():
                return one_archive(directory)
        raise AssertionError(f"missing cache for related ID {app_id}")

    def _catalog_and_related_evidence(self) -> dict[str, tuple[str, str]]:
        evidence: dict[str, tuple[str, str]] = {}
        catalog_pattern = re.compile(
            r"^\|\s*(\d+)\s*\|\s*[^|]+\s+([^|`]+?)\s*\|\s*`([0-9a-f]{64})`\s*\|"
        )
        coverage_pattern = re.compile(
            r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*`([0-9a-f]{64})`\s*\|"
        )
        alternate_pattern = re.compile(
            r"^\|\s*\[(\d+)\][^|]*\|\s*[^,]+,\s*`([^`]+)`[^|]*\|[^|]*\|\s*`([0-9a-f]{64})`\s*\|"
        )
        files = (
            (
                REPO_ROOT / "docs/splunkbase-catalog-only-package-review-2026-12-18.md",
                catalog_pattern,
            ),
            (REPO_ROOT / "docs/addon-coverage-review-2026-12-18.md", coverage_pattern),
            (
                REPO_ROOT / "docs/splunkbase-alternate-handoffs-2026-12-19.md",
                alternate_pattern,
            ),
        )
        for path, pattern in files:
            for line in path.read_text(encoding="utf-8").splitlines():
                match = pattern.match(line)
                if match:
                    app_id, version, digest = match.groups()
                    evidence[app_id] = (version.strip(), digest)
        return evidence

    def _supplemental_evidence(self) -> dict[str, tuple[str, str]]:
        path = REPO_ROOT / "docs/splunkbase-supplemental-package-review-2026-12-19.md"
        evidence: dict[str, tuple[str, str]] = {}
        package_pattern = re.compile(
            r"^\|\s*(\d+)\s*\|\s*`[^`]+`\s+([0-9][A-Za-z0-9.+-]*)\s*\|"
        )
        vmware_pattern = re.compile(r"^\|[^|]+\|\s*(\d+)\s*/\s*([^|]+?)\s*\|")
        hash_pattern = re.compile(r"^\|\s*(\d+)\s*\|\s*[^|]+\|\s*`([0-9a-f]{64})`\s*\|")
        text = path.read_text(encoding="utf-8").splitlines()
        for line in text:
            if match := package_pattern.match(line):
                evidence[match.group(1)] = (match.group(2).strip(), "")
            elif match := vmware_pattern.match(line):
                evidence.setdefault(match.group(1), (match.group(2).strip(), ""))
            elif match := hash_pattern.match(line):
                version, _ = evidence.get(match.group(1), ("", ""))
                evidence[match.group(1)] = (version, match.group(2))
        return {
            app_id: value for app_id, value in evidence.items() if value[0] and value[1]
        }


if __name__ == "__main__":
    unittest.main()
