"""Opt-in synthetic ingestion against a disposable local Splunk Enterprise server."""

import hashlib
import io
import json
import os
import tarfile

import pytest

from tests.local_splunk import LAB, ROOT, enterprise

VALIDATOR = "skills/cisco-secure-email-web-gateway-setup/scripts/validate.sh"
INVENTORY = ROOT / "docs/splunkbase-addon-archive-inventory-2026-12-18.json"
CACHE = ROOT / "splunk-ta/_unpacked/addon-review-2026-12-18"
GATEWAYS = {"1761": ("esa", "email"), "1747": ("wsa", "netproxy")}


def gateway_files(use_archives):
    """Allow only app identity, macro and XML view files, never package code."""
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    packages = {p["splunkbase_id"]: p for p in inventory["packages"]}
    for app_id, (product, index) in GATEWAYS.items():
        record = packages[app_id]
        app = f"Splunk_TA_cisco-{product}"
        macro = f"Cisco_{product.upper()}_Index"
        view = f"data/ui/views/cisco_{product}_dashboard.xml"
        defaults = {
            "app.conf": f"[launcher]\nversion = {record['reviewed_pin']}\n[ui]\nlabel = Test {product}\n",
            "macros.conf": f'[{macro}]\ndefinition = ("default","{index}")\niseval = 0\n',
            view: (
                '<dashboard version="1.1"><label>Local test</label><row><panel><single>'
                f'<search><query>index IN `{macro}` sourcetype="cisco:{product}:*" | stats count'
                "</query></search></single></panel></row></dashboard>"
            ),
        }
        prefix = f"{app}/default/"
        if use_archives:
            assert record["listing_version"] == record["reviewed_pin"]
            paths = list((CACHE / app_id / "cache").iterdir())
            assert len(paths) == 1 and paths[0].is_file() and not paths[0].is_symlink()
            data = paths[0].read_bytes()
            assert (
                hashlib.sha256(data).hexdigest()
                == record["sha256"]
                == record["publisher_sha256"]
            )
            with tarfile.open(fileobj=io.BytesIO(data)) as package:
                for name in defaults:
                    member = package.getmember(prefix + name)
                    assert member.isfile() and member.size < 2_000_000
                    with package.extractfile(member) as stream:
                        yield prefix + name, stream.read()
        else:
            for name, content in defaults.items():
                yield prefix + name, content.encode()
        yield f"{app}/local/app.conf", b"[ui]\nis_visible = true\n"


def test_synthetic_gateway_bundle_is_self_contained():
    files = dict(gateway_files(False))
    assert len(files) == 8
    for product, index in GATEWAYS.values():
        base = f"Splunk_TA_cisco-{product}/default"
        macro = f"Cisco_{product.upper()}_Index".encode()
        assert macro in files[f"{base}/data/ui/views/cisco_{product}_dashboard.xml"]
        assert macro in files[f"{base}/macros.conf"]
        assert index.encode() in files[f"{base}/macros.conf"]


@pytest.fixture
def local_splunk():
    files = [
        (VALIDATOR, (ROOT / VALIDATOR).read_bytes()),
        (
            "skills/shared/app_registry.json",
            (ROOT / "skills/shared/app_registry.json").read_bytes(),
        ),
    ]
    for path in (ROOT / "skills/shared/lib").iterdir():
        if path.suffix in (".sh", ".py") and path.is_file() and not path.is_symlink():
            files.append((path.relative_to(ROOT).as_posix(), path.read_bytes()))

    with enterprise(
        gateway_files(os.getenv("SPLUNK_LOCAL_ARCHIVE_TEST") == "1"), files
    ) as execute:
        yield execute


def test_live_gateway_completion_rejects_missing_then_accepts_both(local_splunk):
    def validate():
        # The official image sets SPLUNK_USER to its Unix service account.
        # Let the repository helper read only the lab's private credentials file.
        return local_splunk(
            "env",
            "-i",
            "PATH=/usr/bin:/bin",
            f"HOME={LAB}",
            "bash",
            f"{LAB}/{VALIDATOR}",
            "--product",
            "both",
            "--completion",
            check=False,
        )

    local_splunk("python3", f"{LAB}/lab.py", "esa")
    partial = validate()
    assert partial.returncode == 1, partial.stdout
    assert (
        b"Dashboard cisco_esa_dashboard macro resolves to recent data in email"
        in partial.stdout
    )
    assert (
        b"Dashboard cisco_wsa_dashboard count failed or returned no recent events"
        in partial.stdout
    )
    local_splunk("python3", f"{LAB}/lab.py", "wsa")
    complete = validate()
    assert complete.returncode == 0, complete.stdout
    for product, index in GATEWAYS.values():
        assert (
            f"Dashboard cisco_{product}_dashboard macro resolves to recent data in {index}".encode()
            in complete.stdout
        )


def test_lab_rejects_disk_backed_credentials(tmp_path, monkeypatch):
    from tests.fixtures.local_splunk import lab

    mounts = tmp_path / "mounts"
    mounts.write_text("overlay / overlay rw 0 0\ntmpfs /dev/shm tmpfs rw 0 0\n")
    monkeypatch.setattr(lab, "Path", lambda _: mounts)
    monkeypatch.setattr(lab, "LAB", tmp_path)
    with pytest.raises(RuntimeError, match="private tmpfs"):
        lab.private_tmpfs_file("credentials", "synthetic")
    assert not (tmp_path / "credentials").exists()
