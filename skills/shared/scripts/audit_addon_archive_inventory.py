#!/usr/bin/env python3
"""Check the recorded add-on inventory against the registered package snapshot."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "skills/shared/app_registry.json"
TYPES = ROOT / "docs/splunkbase-package-types-2026-12-18.json"
INVENTORY = ROOT / "docs/splunkbase-addon-archive-inventory-2026-12-18.json"


def index_rows(records: list[dict], source: str, errors: list[str]) -> dict[str, dict]:
    result = {}
    for record in records:
        key = str(record.get("splunkbase_id", "")) if isinstance(record, dict) else ""
        if not re.fullmatch(r"[1-9][0-9]*", key) or key in result:
            errors.append(f"{source}: invalid or duplicate Splunkbase ID {key!r}")
            continue
        result[key] = record
    return result


def audit(registry: dict, types: dict, inventory: dict) -> list[str]:
    errors: list[str] = []
    apps = index_rows(registry["apps"], "registry", errors)
    type_rows = index_rows(types["entries"], "package types", errors)
    rows = index_rows(inventory["packages"], "archive inventory", errors)
    if not apps or set(type_rows) != set(apps):
        errors.append("Package type inventory does not match registry IDs")
    for key, entry in type_rows.items():
        if entry.get("app_type") not in ("addon", "app", "connector"):
            errors.append(f"{key}: unknown package type")
    expected = {
        key for key, entry in type_rows.items() if entry.get("app_type") == "addon"
    }
    if set(rows) != expected:
        errors.append("Archive inventory does not match addon package IDs")
    for key, row in rows.items():
        app = apps.get(key)
        if not app:
            continue
        for field, registry_field in (
            ("listing_version", "latest_release_version"),
            # reviewed_pin records the baseline at inspection time.
            ("listing_version", "latest_verified_version"),
            ("app_name", "app_name"),
            ("skill", "skill"),
        ):
            if not row.get(field) or row[field] != app.get(registry_field):
                errors.append(f"{key}: {field} differs from registry {registry_field}")
        digest = row.get("sha256", "")
        if (
            not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or digest != row.get("publisher_sha256")
        ):
            errors.append(f"{key}: missing or mismatched publisher archive digest")
        roots = row.get("roots")
        if not isinstance(roots, list) or not roots:
            errors.append(f"{key}: archive roots are missing")
            continue
        versions = {}
        for root in roots:
            name = root.get("root") if isinstance(root, dict) else None
            if (
                not isinstance(name, str)
                or not name.strip()
                or name in (".", "..")
                or "/" in name
                or name in versions
                or not root.get("app_conf_version")
            ):
                errors.append(f"{key}: invalid or duplicate archive root")
                continue
            versions[name] = root["app_conf_version"]
        # Bundles can include supporting apps with their own release numbers.
        primary = app.get("install_app_name", app.get("app_name"))
        if not versions.get(primary) or versions[primary] != row.get("listing_version"):
            errors.append(f"{key}: primary app.conf version does not match listing")
    return errors


def main() -> int:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    types = json.loads(TYPES.read_text(encoding="utf-8"))
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    errors = audit(registry, types, inventory)
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print(f"Archive inventory matches {len(inventory['packages'])} registered add-ons.")
    print(
        "Static inventory only; deployment and feature coverage require separate evidence."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
