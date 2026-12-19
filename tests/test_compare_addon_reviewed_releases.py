"""Release comparisons must be grounded in the retained package bytes."""

import hashlib
import io
import tarfile
from pathlib import Path

import pytest

from skills.shared.scripts.compare_addon_reviewed_releases import compare


def package(path: Path, version: str, stanza: str, view: str, root: str = "app") -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as archive:
        for name, content in {
            "app.conf": f"[launcher]\nversion = {version}\n",
            "inputs.conf": f"[{stanza}]\n",
            f"data/ui/views/{view}.xml": view,
        }.items():
            member = tarfile.TarInfo(f"{root}/default/{name}")
            member.size = len(content.encode())
            archive.addfile(member, io.BytesIO(content.encode()))
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def record(tmp_path):
    digest = package(tmp_path / "100/cache/new.spl", "2.0", "new://two", "new")
    return {
        "splunkbase_id": "100",
        "label": "Example",
        "reviewed_pin": "1.0",
        "listing_version": "2.0",
        "sha256": digest,
        "publisher_sha256": digest,
        "roots": [{"root": "app", "app_conf_version": "2.0"}],
        "app_name": "app",
    }


def test_static_diff_reports_inputs_views_and_changed_configs(tmp_path, record):
    digest = package(
        tmp_path / "100/reviewed-cache/package.tgz", "1.0", "old://one", "old"
    )
    result = compare(record, tmp_path)
    assert result["status"] == "compared"
    assert result["reviewed_archive_sha256"] == digest
    assert result["reviewed_digest_publisher_verified"] is False
    assert result["added_input_stanzas"] == ["app:new://two"]
    assert result["removed_input_stanzas"] == ["app:old://one"]
    assert result["added_views_and_panels"] == ["app/default/data/ui/views/new.xml"]
    assert result["removed_views_and_panels"] == ["app/default/data/ui/views/old.xml"]
    assert "app/default/inputs.conf" in result["modified_configuration_files"]


def test_missing_reviewed_archive_is_explicit(tmp_path, record):
    assert compare(record, tmp_path)["status"] == "not_compared"


@pytest.mark.parametrize("root, version", [("other", "1.0"), ("app", "1.1")])
def test_wrong_reviewed_package_is_rejected(tmp_path, record, root, version):
    package(tmp_path / "100/reviewed-cache/old.spl", version, "old", "old", root)
    assert compare(record, tmp_path)["status"] == "not_compared"


def test_invalid_archive_cannot_use_stale_extractions(tmp_path, record):
    base = tmp_path / "100"
    (base / "reviewed-extracted/app-1.0").mkdir(parents=True)
    (base / "extracted/app-2.0").mkdir(parents=True)
    (base / "reviewed-cache").mkdir()
    (base / "reviewed-cache/old.spl").write_bytes(b"invalid")
    assert compare(record, tmp_path)["status"] == "not_compared"


def test_listing_digest_is_checked(tmp_path, record):
    package(tmp_path / "100/reviewed-cache/old.spl", "1.0", "old", "old")
    (tmp_path / "100/cache/new.spl").write_bytes(b"changed")
    result = compare(record, tmp_path)
    assert result["status"] == "not_compared"
    assert "listing_sha256" not in result
