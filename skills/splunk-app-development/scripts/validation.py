#!/usr/bin/env python3
"""Validate the release archive and bind inspection/runtime evidence to its contents."""

from __future__ import annotations

import argparse
import configparser
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills.shared.scripts.safe_extract_tar import inspect_archive  # noqa: E402


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise ValueError(
            f"Cannot read JSON evidence or configuration at {path}: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object at {path}")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            temporary.unlink(missing_ok=True)


def match_expected_digest(metadata: dict, expected: str | None) -> None:
    if expected is not None and metadata["sha256"] != expected.lower():
        raise ValueError("Archive differs from the SHA-256 selected for this operation")


def identity(project: Path, package: Path) -> dict:
    config = read_json(project / "project.json")
    app, version, target = (config.get(key) for key in ("app_id", "version", "target"))
    if (
        not isinstance(app, str)
        or not re.fullmatch(r"[A-Za-z][\w.-]*", app, re.ASCII)
        or app.endswith(".")
    ):
        raise ValueError("Invalid project app_id")
    if not isinstance(version, str) or not re.fullmatch(
        r"\d+\.\d+\.\d+", version, re.ASCII
    ):
        raise ValueError("Expected a three-part release version")
    if target not in ("dual", "enterprise-only"):
        raise ValueError("Select dual or enterprise-only in project.json")
    result = dict(app_id=app, version=version, target=target, sha256=digest(package))
    if target == "enterprise-only":
        reason = config.get("enterprise_only_reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Enterprise-only releases need a recorded reason")
        result["enterprise_only_reason"] = reason
    return result


# Scan release bytes in chunks. Only report paths, never matched material.
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"\b(?:ghp_|github_pat_)[A-Za-z0-9_]{32,}|\bAKIA[A-Z0-9]{16}\b"
)
CONFIG_SECRET = re.compile(
    rb"(?im)^[ \t]*(?:password|client_secret|api[_-]?key|access_token|secret_access_key)[ \t]*=[ \t]*"
    rb"(?![ \t]*(?:$|[\$<]))[^\s#;]+"
)
FORBIDDEN = {
    "local.meta",
    "passwords.conf",
    "credentials",
    ".env",
    ".git",
    "__pycache__",
    "__MACOSX",
}


def inspect_contents(metadata: dict, package: Path, scratch: Path) -> None:
    app = metadata["app_id"]
    with package.open("rb") as blob:
        members, _ = inspect_archive(blob, scratch, {app}, True)
        blob.seek(0)
        with tarfile.open(fileobj=blob, mode="r:gz") as archive:
            for item in members:
                path = PurePosixPath(item.name)
                parts = path.parts[1:]
                if (
                    set(parts) & FORBIDDEN
                    or parts[:1] == ("local",)
                    or path.suffix in {".pyc", ".pyo"}
                    or any(p.startswith(".") for p in parts)
                ):
                    raise ValueError(f"Unexpected release content: {path}")
                if not item.isdir() and not item.isfile():
                    raise ValueError(f"Release contains a link or special file: {path}")
                if item.mode & 0o6002:
                    raise ValueError(f"Unsafe file permissions: {path}")
                if not item.isfile():
                    continue
                with archive.extractfile(item) as source:
                    tail = b""
                    head = b""
                    for block in iter(lambda: source.read(1024 * 1024), b""):
                        if not head:
                            head = block[:64]
                            if metadata["target"] == "dual":
                                magic4 = head[:4]
                                is_macho = magic4 in {
                                    b"\xfe\xed\xfa\xce",
                                    b"\xfe\xed\xfa\xcf",
                                    b"\xce\xfa\xed\xfe",
                                    b"\xcf\xfa\xed\xfe",
                                } or (
                                    magic4 == b"\xca\xfe\xba\xbe"
                                    and path.suffix.lower() != ".class"
                                    and len(head) >= 8
                                    and 1 <= int.from_bytes(head[4:8], "big") <= 20
                                )
                                is_pe = head[:2] == b"MZ" and path.suffix.lower() in {
                                    ".pyd",
                                    ".dll",
                                    ".exe",
                                }
                                if is_macho or is_pe:
                                    raise ValueError(
                                        f"Release targets Splunk Cloud (Linux) but contains non-Linux native binary {path}; build Linux wheels or use pure-Python dependencies"
                                    )
                                if magic4 == b"\x7fELF":
                                    if (
                                        len(head) < 20
                                        or head[4] != 2
                                        or head[5] != 1
                                        or int.from_bytes(head[18:20], "little") != 62
                                    ):
                                        raise ValueError(
                                            f"Release targets Splunk Cloud (Linux x86-64) but contains unsupported ELF binary {path}"
                                        )
                        content = tail + block
                        if SECRET.search(content) or (
                            path.suffix == ".conf" and CONFIG_SECRET.search(content)
                        ):
                            raise ValueError(
                                f"Possible credential in {path}; remove it before release"
                            )
                        tail = block[-128:]
            try:
                conf = configparser.RawConfigParser(inline_comment_prefixes=("#", ";"))
                with archive.extractfile(f"{app}/default/app.conf") as source:
                    conf.read_string(source.read().decode("utf-8-sig"))
                if metadata["target"] == "dual":
                    if conf["package"]["id"] != app:
                        raise ValueError(
                            "Packaged app ID/version does not match project.json"
                        )
                elif conf.has_option("package", "id") and conf["package"]["id"] != app:
                    raise ValueError(
                        "Packaged app ID/version does not match project.json"
                    )
                if conf["launcher"]["version"] != metadata["version"]:
                    raise ValueError(
                        "Packaged app ID/version does not match project.json"
                    )
                if conf.has_section("id") and (
                    conf["id"].get("name", app) != app
                    or conf["id"].get("version", metadata["version"])
                    != metadata["version"]
                ):
                    raise ValueError("Packaged [id] disagrees with release identity")
            except (KeyError, UnicodeError, configparser.Error) as exc:
                raise ValueError(
                    "Invalid or missing packaged default/app.conf"
                ) from exc
            try:
                manifest_member = archive.getmember(f"{app}/app.manifest")
            except KeyError:
                manifest_member = None
            if manifest_member is not None:
                if not manifest_member.isfile():
                    raise ValueError("Expected a regular packaged app.manifest file")
                try:
                    with archive.extractfile(manifest_member) as stream:
                        manifest = json.load(stream)
                    manifest_id = manifest["info"]["id"]
                    name, version = manifest_id["name"], manifest_id["version"]
                except (KeyError, TypeError, ValueError, UnicodeError) as exc:
                    raise ValueError("Invalid packaged app.manifest") from exc
                if name != app or version != metadata["version"]:
                    raise ValueError(
                        "Packaged app.manifest disagrees with release identity"
                    )


def check_report(
    report: dict,
    metadata: dict,
    exceptions: dict,
    *,
    require_all_dispositions: bool = True,
    hosted: bool = False,
) -> dict:
    reports = report.get("reports")
    if not isinstance(reports, list) or not reports or not isinstance(reports[0], dict):
        raise ValueError("AppInspect returned no usable reports")
    totals = {}
    used = set()
    blocking = []
    for result in reports:
        if not isinstance(result, dict):
            raise ValueError("Invalid AppInspect report")
        if result.get("app_version") != metadata["version"]:
            raise ValueError(
                "AppInspect report identifies a different package or version"
            )
        if hosted:
            if (
                not isinstance(result.get("app_name"), str)
                or not result["app_name"].strip()
            ):
                raise ValueError("Hosted AppInspect report has no application name")
            if (
                not isinstance(result.get("app_hash"), str)
                or not result["app_hash"].strip()
            ):
                raise ValueError("Hosted AppInspect report has no application hash")
            if result.get("app_package_id") not in (None, metadata["app_id"]):
                raise ValueError("AppInspect report identifies a different package")
        elif result.get("app_package_id") is None:
            if metadata["target"] != "enterprise-only":
                raise ValueError(
                    "AppInspect report omitted app_package_id; [package] id is required for Cloud/Splunkbase packages"
                )
        elif result.get("app_package_id") != metadata["app_id"]:
            raise ValueError(
                "AppInspect report identifies a different package or version"
            )
        summary = result.get("summary", {})
        if (
            not isinstance(summary, dict)
            or not summary
            or any(type(n) is not int or n < 0 for n in summary.values())
        ):
            raise ValueError("Invalid AppInspect summary")
        if not summary.get("success") or summary.get("error"):
            raise ValueError("AppInspect checks did not complete successfully")
        for key, count in summary.items():
            totals[key] = totals.get(key, 0) + count
        if not {"success", "failure", "error"}.issubset(summary):
            raise ValueError("AppInspect omitted required check counts")
        groups = result.get("groups")
        if not isinstance(groups, list) or not groups:
            raise ValueError("AppInspect report omitted detailed check groups")
        failures = 0
        successes = 0
        errors = 0
        manual_checks = 0
        future_failures = 0
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("name"), str):
                raise ValueError("Invalid AppInspect group")
            checks = group.get("checks")
            if not isinstance(checks, list):
                raise ValueError("Invalid AppInspect checks list")
            for check in checks:
                if not isinstance(check, dict) or not isinstance(
                    check.get("name"), str
                ):
                    raise ValueError("Invalid AppInspect check")
                outcome = check.get("result")
                if outcome == "success":
                    successes += 1
                    continue
                if outcome == "error":
                    errors += 1
                    continue
                if outcome == "manual_check":
                    manual_checks += 1
                    continue
                if outcome == "future_failure":
                    future_failures += 1
                    continue
                if outcome != "failure":
                    continue
                failures += 1
                name = check["name"]
                tags = check.get("tags", [])
                if not isinstance(tags, list) or not all(
                    isinstance(tag, str) for tag in tags
                ):
                    raise ValueError("Invalid AppInspect check tags")
                # ``cloud`` is the Splunkbase/general Cloud tag.  Private tags
                # describe routing, not Enterprise applicability.  Only the
                # documented Cloud Operations group is safe to disposition as
                # Cloud-only for an Enterprise-only package.
                group_name = group["name"].strip().lower().replace("_", " ")
                cloud_operations = group_name in {
                    "cloud operations",
                    "check cloud operations",
                }
                cloud_only = "cloud" in tags and cloud_operations
                if (
                    metadata["target"] == "enterprise-only"
                    and cloud_only
                    and name in exceptions
                    and isinstance(exceptions[name], str)
                    and exceptions[name].strip()
                ):
                    used.add(name)
                else:
                    blocking.append(name)
        if (
            failures != summary.get("failure", 0)
            or successes != summary.get("success", 0)
            or errors != summary.get("error", 0)
            or manual_checks != summary.get("manual_check", 0)
            or future_failures != summary.get("future_failure", 0)
        ):
            raise ValueError(
                "AppInspect report summary counts disagree with its detailed checks"
            )
    if blocking:
        raise ValueError("AppInspect failed: " + ", ".join(sorted(set(blocking))))
    if require_all_dispositions and set(exceptions) != used:
        raise ValueError(
            "Enterprise-only dispositions must name actual Cloud-only findings"
        )
    return totals


def local_evidence(project: Path, meta: dict) -> Path:
    return project / "evidence" / "local" / meta["sha256"] / meta["target"]


@contextmanager
def qualification_lock(project: Path, meta: dict, *, runtime: bool = False):
    """Serialize qualification reads/writes in a stable local-then-runtime order."""
    local = local_evidence(project, meta)
    local.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (local / ".lock").open("a+") as local_lock:
        fcntl.flock(local_lock, fcntl.LOCK_EX)
        if not runtime:
            yield
            return
        runtime_dir = project / "evidence" / "runtime" / meta["sha256"]
        runtime_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (runtime_dir / ".runtime.lock").open("a+") as runtime_lock:
            fcntl.flock(runtime_lock, fcntl.LOCK_EX)
            yield


class SmokeIdentityError(ValueError):
    """A runtime report reached a required check but identified the wrong app."""

    def __init__(self, message: str, *, check_name: str = "installed-version"):
        super().__init__(message)
        self.check_name = check_name


def _validate_smoke_schema(
    data: dict, meta: dict, environment: str, platform: str
) -> None:
    """Validate the writer input before any receipt/index state is touched."""
    if not isinstance(data, dict):
        raise ValueError("Smoke report must be a JSON object")
    for key in ("app_id", "version", "target", "sha256"):
        if data.get(key) != meta[key]:
            raise ValueError(
                "Smoke report must identify the exact release, environment and platform"
            )
    if environment not in ("nonproduction", "production") or platform not in (
        "cloud",
        "enterprise",
    ):
        raise ValueError("Smoke report has an invalid environment or platform")
    if (
        not isinstance(data.get("platform_build"), str)
        or not data["platform_build"].strip()
    ):
        raise ValueError("Missing runtime platform_build")
    if not isinstance(data.get("topology"), str) or not data["topology"].strip():
        raise ValueError("Missing runtime topology")
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("Record observed runtime checks")
    if any(
        data[key].strip().startswith("REPLACE_WITH_")
        for key in ("platform_build", "topology")
    ):
        raise ValueError("Replace template placeholders with runtime observations")
    names = set()
    for check in checks:
        if (
            not isinstance(check, dict)
            or not isinstance(check.get("name"), str)
            or not check["name"].strip()
            or not isinstance(check.get("observed"), str)
            or not check["observed"].strip()
            or check.get("status") not in ("passed", "failed")
        ):
            raise ValueError(
                "Each runtime check needs name, observed result and passed/failed status"
            )
        if check["observed"].strip().startswith("REPLACE_WITH_"):
            raise ValueError("Replace template placeholders with runtime observations")
        if check["name"] in names:
            raise ValueError("Runtime checks must have unique names")
        names.add(check["name"])
    if data.get("status") not in ("passed", "failed"):
        raise ValueError("Smoke report status must be passed or failed")
    if platform == "cloud" and data.get("cloud_experience") not in (
        "classic",
        "victoria",
    ):
        raise ValueError(
            "Cloud runtime evidence requires cloud_experience classic or victoria"
        )


def verify_local(project: Path, package: Path, exceptions: dict) -> dict:
    meta = identity(project, package)
    directory = local_evidence(project, meta)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (directory / ".lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        (directory / "inspection.json").unlink(missing_ok=True)
        return run_inspection(project, package, exceptions, meta, directory)


def run_inspection(
    project: Path, package: Path, exceptions: dict, meta: dict, directory: Path
) -> dict:
    if not shutil.which("splunk-appinspect"):
        raise ValueError(
            "splunk-appinspect is required; install the documented toolchain"
        )
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        copy = scratch / package.name
        shutil.copyfile(package, copy)
        if digest(copy) != meta["sha256"]:
            raise ValueError("Package changed before inspection")
        inspect_contents(meta, copy, scratch / "unpacked")
        report_path = scratch / "report.json"
        cmd = [
            "splunk-appinspect",
            "inspect",
            str(copy),
            "--mode",
            "precert",
            "--data-format",
            "json",
            "--output-file",
            str(report_path),
        ]
        if meta["target"] == "dual":
            for tag in (
                "splunk_appinspect",
                "cloud",
                "private_classic",
                "private_victoria",
            ):
                cmd.extend(["--included-tags", tag])
        completed = subprocess.run(cmd, check=False)
        if completed.returncode:
            message = f"AppInspect exited {completed.returncode}"
            if report_path.is_file():
                diagnostic = directory / "appinspect.json"
                try:
                    save(diagnostic, read_json(report_path))
                except ValueError as exc:
                    raise ValueError(f"{message} with an unreadable report") from exc
                message += f". See {diagnostic}"
            raise ValueError(message)
        report = read_json(report_path)
        save(directory / "appinspect.json", report)
        totals = check_report(report, meta, exceptions)
        if identity(project, package) != meta:
            raise ValueError("Project target or package changed during inspection")
        result = dict(
            meta,
            summary=totals,
            exceptions=exceptions,
            appinspect_exit=completed.returncode,
            report_sha256=digest(directory / "appinspect.json"),
            tool=report["reports"][0]
            .get("run_parameters", {})
            .get("appinspect_version"),
        )
        save(directory / "inspection.json", result)
        return result


def verified_package(project: Path, package: Path) -> dict:
    meta = identity(project, package)
    directory = local_evidence(project, meta)
    evidence = read_json(directory / "inspection.json")
    if any(evidence.get(k) != v for k, v in meta.items()) or digest(
        directory / "appinspect.json"
    ) != evidence.get("report_sha256"):
        raise ValueError(
            "Local inspection evidence does not match this package and target"
        )
    if evidence.get("exceptions") and evidence.get("appinspect_exit") != 0:
        raise ValueError(
            "Enterprise-only evidence with exceptions lacks a verified successful AppInspect process exit"
        )
    check_report(
        read_json(directory / "appinspect.json"), meta, evidence.get("exceptions", {})
    )
    return meta


def runtime_path(
    project: Path,
    meta: dict,
    environment: str,
    platform: str,
    experience: str | None = None,
    product_version: str | None = None,
) -> Path:
    if environment not in ("production", "nonproduction") or platform not in (
        "enterprise",
        "cloud",
    ):
        raise ValueError("Invalid runtime environment or platform")
    if experience is not None and (
        platform != "cloud" or experience not in ("classic", "victoria")
    ):
        raise ValueError("Invalid Cloud experience")
    selector = f"{environment}-{platform}" + (f"-{experience}" if experience else "")
    if product_version is not None:
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", product_version):
            raise ValueError("Invalid tested product version")
        selector += "-" + product_version.replace(".", "_")
    return project / "evidence" / "runtime" / meta["sha256"] / f"{selector}.json"


def observed_version(report: dict) -> str | None:
    """An opaque build ID can accompany an explicit numeric product version."""
    build = re.match(
        r"^([0-9]+(?:\.[0-9]+){1,3})(?=\s|$)", report["platform_build"].strip()
    )
    explicit = report.get("product_version")
    if explicit is None:
        return build[1] if build else None
    if not isinstance(explicit, str) or not re.fullmatch(
        r"[0-9]+(?:\.[0-9]+){1,3}", explicit
    ):
        raise ValueError("Invalid smoke report product_version")
    if build and build[1] != explicit and not build[1].startswith(explicit + "."):
        raise ValueError("Smoke report product_version disagrees with platform_build")
    return build[1] if build else explicit


REQUIRED_OBSERVATIONS = {
    "parsing": {"ingest", "fields", "dashboard-inventory"},
    "ucc": {"ingest", "checkpoint", "dashboard-inventory"},
    "dashboard": {"dashboard-visible", "panel-results"},
    "spl2": {"module-export", "module-result"},
}


def validate_smoke(
    data: dict,
    meta: dict,
    environment: str,
    platform: str,
    starter: str,
    *,
    allow_incomplete_failure: bool = False,
) -> None:
    _validate_smoke_schema(data, meta, environment, platform)
    if any(
        data.get(k) != v
        for k, v in {**meta, "environment": environment, "platform": platform}.items()
    ):
        raise ValueError(
            "Smoke report must identify the exact release, environment and platform"
        )
    if platform == "cloud" and meta["target"] == "enterprise-only":
        raise ValueError("Enterprise-only release excludes Splunk Cloud Platform")
    if platform == "cloud" and data.get("cloud_experience") not in (
        "classic",
        "victoria",
    ):
        raise ValueError(
            "Cloud runtime evidence requires cloud_experience classic or victoria"
        )
    checks = data["checks"]
    required = {"installed-version"} | REQUIRED_OBSERVATIONS.get(starter, set())
    if starter not in REQUIRED_OBSERVATIONS:
        raise ValueError("Unknown starter in project configuration")
    missing = required - {c["name"] for c in checks}
    if (
        allow_incomplete_failure
        and data.get("status") == "failed"
        and any(c["status"] == "failed" for c in checks)
    ):
        missing = set()
    if missing:
        raise ValueError("Missing runtime observations: " + ", ".join(sorted(missing)))
    expected = "passed" if all(c["status"] == "passed" for c in checks) else "failed"
    if data.get("status") != expected:
        raise ValueError("Smoke report status disagrees with its checks")
    if expected == "passed":
        installed = [c for c in checks if c["name"] == "installed-version"]
        if len(installed) != 1:
            raise ValueError(
                "Runtime evidence needs exactly one installed-version check"
            )
        installed_check = installed[0]
        if installed_check.get("app_id") != meta["app_id"]:
            raise SmokeIdentityError(
                "Installed app identity is missing or does not match archive"
            )
        structured_ver = installed_check.get("app_version") or installed_check.get(
            "version"
        )
        if structured_ver is not None:
            if structured_ver != meta["version"]:
                raise SmokeIdentityError(
                    "Installed app version does not match archive identity"
                )
        else:
            raise SmokeIdentityError(
                "Installed app check must provide structured app_id and app_version identity"
            )


def runtime_evidence(index: Path) -> tuple[dict, dict]:
    """Keep historical observations until the same deployment has been retested."""
    store = read_json(index) if index.exists() else {"reports": {}, "selectors": {}}
    reports, selectors = store.get("reports"), store.get("selectors")
    if not isinstance(reports, dict) or not isinstance(selectors, dict):
        raise ValueError("Invalid runtime evidence index")

    def deployment(report):
        try:
            return (
                report["sha256"],
                report["target"],
                report["environment"],
                report["platform"],
                report.get("cloud_experience"),
                observed_version(report) or report["platform_build"],
                report["topology"].strip(),
            )
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid runtime evidence report") from exc

    indexed = {deployment(report) for report in reports.values()}
    combined = dict(reports)
    for path in sorted(index.parent.glob("*-*.json")):
        if path.stem.startswith(("production-", "nonproduction-")):
            legacy = read_json(path)
            if deployment(legacy) not in indexed:
                combined["legacy:" + path.stem] = legacy
    return combined, selectors


def verified_runtime(
    project: Path,
    metadata: dict,
    environment="nonproduction",
    platform="cloud",
    experience=None,
    product_version=None,
) -> dict:
    path = runtime_path(
        project, metadata, environment, platform, experience, product_version
    )
    index = path.with_name("receipts.json")
    data = None
    reports, selectors = runtime_evidence(index)
    for candidate in reports.values():
        if not isinstance(candidate, dict):
            continue
        if (
            candidate.get("environment") != environment
            or candidate.get("platform") != platform
        ):
            continue
        if experience is not None and candidate.get("cloud_experience") != experience:
            continue
        try:
            obs = observed_version(candidate)
        except (KeyError, AttributeError, TypeError) as exc:
            raise ValueError("Invalid runtime evidence report") from exc
        if product_version is None or (
            obs == product_version or (obs and obs.startswith(product_version + "."))
        ):
            if candidate.get("status") != "passed":
                topo = candidate.get("topology", "unknown topology")
                raise ValueError(
                    f"Runtime qualification failed: unresolved {environment} failure for {platform} {obs or product_version or ''} ({topo})"
                )
    key = selectors.get(path.stem)
    if key is not None:
        if not isinstance(key, str) or not isinstance(reports.get(key), dict):
            raise ValueError("Invalid runtime evidence selector")
        data = reports[key]
    if data is None:
        # Older releases wrote a receipt for each platform and Cloud experience.
        # Their observed build can still qualify a compatible version claim.
        data = reports.get("legacy:" + path.stem)
        if data is None and product_version:
            generic = runtime_path(project, metadata, environment, platform, experience)
            data = reports.get("legacy:" + generic.stem)
        if data is None:
            raise ValueError(
                f"Missing {environment} runtime evidence for {platform} {product_version or ''}".rstrip()
            )
    if experience is not None and data.get("cloud_experience") != experience:
        raise ValueError("Runtime evidence identifies a different Cloud experience")
    validate_smoke(
        data,
        metadata,
        environment,
        platform,
        read_json(project / "project.json").get("starter"),
    )
    if data["status"] != "passed":
        raise ValueError("Runtime qualification failed")
    if product_version is not None:
        observed = observed_version(data)
        if observed != product_version and not (
            observed and observed.startswith(product_version + ".")
        ):
            raise ValueError(
                "Runtime evidence does not match the claimed product version"
            )
    return data


def record_runtime(project: Path, meta: dict, data: dict) -> None:
    environment, platform = data.get("environment"), data.get("platform")
    starter = read_json(project / "project.json").get("starter")
    version_mismatch: ValueError | None = None
    _validate_smoke_schema(data, meta, environment, platform)
    try:
        validate_smoke(data, meta, environment, platform, starter)
    except SmokeIdentityError as exc:
        version_mismatch = exc
        data = {**data, "status": "failed", "failure_reason": str(exc)}
        data["checks"] = [
            {
                **check,
                "status": "failed"
                if check["name"] == exc.check_name
                else check["status"],
                "observed": str(exc)
                if check["name"] == exc.check_name
                else check["observed"],
            }
            for check in data["checks"]
        ]
        validate_smoke(
            data, meta, environment, platform, starter, allow_incomplete_failure=True
        )
    except ValueError:
        # A deployment may stop after the first required check fails. Preserve
        # that failure so it supersedes an older passing receipt.
        if data.get("status") != "failed" or not any(
            check["status"] == "failed" for check in data["checks"]
        ):
            raise
        validate_smoke(
            data, meta, environment, platform, starter, allow_incomplete_failure=True
        )
    experience = data.get("cloud_experience") if platform == "cloud" else None
    version = observed_version(data)
    path = runtime_path(project, meta, environment, platform, experience, version)
    index = path.with_name("receipts.json")
    index.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    versions = [None]
    if version:
        parts = version.split(".")
        versions.extend(".".join(parts[:i]) for i in range(2, len(parts) + 1))
    # Atomically move all matching selectors to this observation, including failed rechecks.
    topology = data["topology"].strip()
    topo_hash = hashlib.sha256(topology.encode("utf-8")).hexdigest()[:12]
    report_key = f"{path.stem}:{topo_hash}"
    with (index.parent / ".runtime.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        store = read_json(index) if index.exists() else {"reports": {}, "selectors": {}}
        if not isinstance(store.get("reports"), dict) or not isinstance(
            store.get("selectors"), dict
        ):
            raise ValueError("Invalid runtime evidence index")
        for legacy_key in list(store["reports"]):
            if ":" in legacy_key:
                continue
            legacy = store["reports"][legacy_key]
            if (
                isinstance(legacy, dict)
                and legacy.get("environment") == environment
                and legacy.get("platform") == platform
                and (experience is None or legacy.get("cloud_experience") == experience)
                and observed_version(legacy) == version
                and isinstance(legacy.get("topology"), str)
                and legacy["topology"].strip() == topology
            ):
                del store["reports"][legacy_key]
                for selector, selected in list(store["selectors"].items()):
                    if selected == legacy_key:
                        del store["selectors"][selector]
        store["reports"][report_key] = data
        for scope in {None, experience}:
            for prefix in versions:
                selector = runtime_path(
                    project, meta, environment, platform, scope, prefix
                )
                store["selectors"][selector.stem] = report_key
        save(index, store)
    if version_mismatch is not None:
        raise version_mismatch
    if data["status"] != "passed":
        raise ValueError("Runtime qualification failed")


def smoke_template(
    project: Path,
    package: Path,
    *,
    environment: str = "nonproduction",
    platform: str = "enterprise",
    experience: str | None = None,
) -> dict:
    meta = identity(project, package)
    if environment not in ("production", "nonproduction") or platform not in (
        "enterprise",
        "cloud",
    ):
        raise ValueError("Invalid runtime environment or platform")
    if platform == "cloud" and meta["target"] == "enterprise-only":
        raise ValueError("Enterprise-only release excludes Splunk Cloud Platform")
    if platform == "cloud" and experience not in ("classic", "victoria"):
        raise ValueError("Select the observed Cloud experience")
    starter = read_json(project / "project.json").get("starter")
    if starter not in REQUIRED_OBSERVATIONS:
        raise ValueError("Unknown starter in project configuration")
    checks = [
        {
            "name": "installed-version",
            "app_id": "",
            "app_version": "",
            "observed": "",
            "status": "pending",
        }
    ]
    for name in sorted(REQUIRED_OBSERVATIONS[starter]):
        checks.append({"name": name, "observed": "", "status": "pending"})
    template = {
        **meta,
        "environment": environment,
        "platform": platform,
        "platform_build": "",
        "topology": "",
        "status": "pending",
        "checks": checks,
    }
    if platform == "cloud":
        template["cloud_experience"] = experience
    return template


def release_summary(project: Path, package: Path) -> dict:
    meta = identity(project, package)
    sha = meta["sha256"]
    try:
        local = verified_package(project, package)
        local_status = {"status": "passed", "target": local["target"]}
    except (ValueError, OSError) as exc:
        local_status = {"status": "unverified", "reason": str(exc)}

    starter = read_json(project / "project.json").get("starter")
    runtime_reports = []
    runtime_index = project / "evidence" / "runtime" / sha / "receipts.json"
    reports, _ = runtime_evidence(runtime_index)
    for key, report in sorted(reports.items()):
        if isinstance(report, dict):
            try:
                validate_smoke(
                    report,
                    meta,
                    report.get("environment"),
                    report.get("platform"),
                    starter,
                    allow_incomplete_failure=True,
                )
                status = report["status"]
            except ValueError:
                status = "unverified"
            runtime_reports.append(
                {
                    "key": key,
                    "environment": report.get("environment"),
                    "platform": report.get("platform"),
                    "cloud_experience": report.get("cloud_experience"),
                    "platform_build": report.get("platform_build"),
                    "topology": report.get("topology"),
                    "status": status,
                }
            )

    hosted = {}
    hosted_root = project / "release-evidence" / "hosted" / sha
    if hosted_root.is_dir():
        for route_dir in sorted(hosted_root.iterdir()):
            receipt_file = route_dir / "receipt.json"
            if receipt_file.is_file():
                from remote import verified_hosted

                try:
                    receipt = verified_hosted(project, meta, route_dir.name)
                    hosted[route_dir.name] = {
                        "state": "passed",
                        "request_id": receipt["request_id"],
                    }
                except (ValueError, OSError) as exc:
                    hosted[route_dir.name] = {"state": "unverified", "reason": str(exc)}

    journal_entries = {}
    journal_file = project / "release-evidence" / "journal.json"
    if journal_file.is_file():
        journal_data = read_json(journal_file)
        for key, entry in sorted(journal_data.items()):
            if sha in key and isinstance(entry, dict):
                journal_entries[key] = entry.get("status") or entry.get("state")

    return {
        "identity": meta,
        "local_inspection": local_status,
        "runtime_observations": runtime_reports,
        "hosted_inspections": hosted,
        "release_journal": journal_entries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=["inspect", "verify", "record-runtime", "summary", "smoke-template"],
    )
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument(
        "--enterprise-exceptions",
        type=Path,
        help="JSON object mapping Cloud-only check names to reviewed reasons",
    )
    parser.add_argument(
        "--smoke-report",
        type=Path,
        help="Sanitized JSON observations from the tested deployment",
    )
    parser.add_argument(
        "--environment",
        choices=["nonproduction", "production"],
        default="nonproduction",
    )
    parser.add_argument(
        "--platform",
        choices=["enterprise", "cloud"],
        default="enterprise",
    )
    parser.add_argument(
        "--experience",
        choices=["classic", "victoria"],
        default=None,
    )
    args = parser.parse_args()
    if args.action == "inspect":
        result = verify_local(
            args.project,
            args.package,
            read_json(args.enterprise_exceptions) if args.enterprise_exceptions else {},
        )
    elif args.action == "summary":
        result = release_summary(args.project, args.package)
    elif args.action == "smoke-template":
        result = smoke_template(
            args.project,
            args.package,
            environment=args.environment,
            platform=args.platform,
            experience=args.experience,
        )
    else:
        result = verified_package(args.project, args.package)
        if args.action == "record-runtime":
            if not args.smoke_report:
                parser.error("--smoke-report is required")
            data = read_json(args.smoke_report)
            record_runtime(args.project, result, data)
            result = data
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, tarfile.TarError) as error:
        sys.exit(f"ERROR: {error}")
