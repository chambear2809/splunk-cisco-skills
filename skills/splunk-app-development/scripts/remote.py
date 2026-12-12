#!/usr/bin/env python3
"""Submit a verified archive to hosted AppInspect or Splunkbase with explicit opt-in."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
from http.client import HTTPException
import json
import os
import re
import sys
import time
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validation as _validation  # noqa: E402
from skills.shared.lib.secure_secret_file import read_private_text_file  # noqa: E402

verified_package = _validation.verified_package
APPINSPECT_BASE = "https://appinspect.splunk.com/v1/"
SPLUNKBASE_BASE = "https://api.splunkbase.splunk.com/"
ROUTE_TAGS = {
    "general": None,
    "public": "cloud",
    "private-classic": "private_classic",
    "private-victoria": "private_victoria",
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("The release service attempted an unexpected redirect")


_OPENER = build_opener(_NoRedirect)


class ServiceHTTPError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(
            f"Service returned HTTP {code}. Check the operation journal before retrying."
        )


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
        raise ValueError("Invalid service identifier")
    return value


def _json_body(response):
    raw = response.read()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        raise RuntimeError("Service returned an unreadable response") from None
    if not isinstance(value, dict):
        raise RuntimeError("Service returned a JSON value instead of an object")
    return value


def request_json(url, *, method="GET", token=None, body=None, headers=None, timeout=60):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in {
        "api.splunkbase.splunk.com",
        "appinspect.splunk.com",
    }:
        raise ValueError("Invalid release service URL")
    hdr = {"Accept": "application/json", **(headers or {})}
    if token:
        hdr["Authorization"] = f"Bearer {token}"
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode()
        hdr["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            with _OPENER.open(
                Request(url, data=body, headers=hdr, method=method), timeout=timeout
            ) as response:
                return _json_body(response)
        except HTTPError as error:
            after = error.headers.get("Retry-After", "2") if error.headers else "2"
            if (
                method == "GET"
                and attempt < 2
                and error.code in (423, 429, 503)
                and after.isdecimal()
                and int(after) <= 30
            ):
                time.sleep(int(after))
                continue
            raise ServiceHTTPError(error.code) from None
        except (URLError, TimeoutError, HTTPException):
            raise RuntimeError(
                "Network request did not complete. Reconcile the operation journal."
            ) from None


def _form_parts(fields, name="", filename=""):
    boundary = "splunk-" + uuid.uuid4().hex
    prefix = bytearray()
    for key, value in fields.items():
        if not isinstance(key, str) or not re.fullmatch(r"[\w.-]+", key, re.ASCII):
            raise ValueError("Invalid multipart field name")
        if not isinstance(value, str) or boundary in value:
            raise ValueError("Invalid multipart field value")
        prefix.extend(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
        )
    if name:
        if (
            not isinstance(name, str)
            or not isinstance(filename, str)
            or not re.fullmatch(r"[\w.-]+", name, re.ASCII)
            or not re.fullmatch(r"[\w.-]+", filename, re.ASCII)
        ):
            raise ValueError(
                "Use a release filename containing letters, numbers, dot, underscore or hyphen"
            )
        prefix.extend(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
        )
    suffix = (b"\r\n" if name else b"") + f"--{boundary}--\r\n".encode()
    return bytes(prefix), suffix, f"multipart/form-data; boundary={boundary}"


@contextmanager
def upload_body(package, expected_sha256, fields=None, name=""):
    """Snapshot and hash the archive before sending. Bound RAM even on large releases."""
    prefix, suffix, content_type = (
        _form_parts(fields, name, package.name)
        if fields is not None
        else (b"", b"", "application/octet-stream")
    )
    digest = hashlib.sha256()
    with tempfile.TemporaryFile() as body:
        body.write(prefix)
        with package.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
                body.write(block)
        if digest.hexdigest() != expected_sha256:
            raise ValueError("Package changed after local verification")
        body.write(suffix)
        headers = {"Content-Type": content_type, "Content-Length": str(body.tell())}
        body.seek(0)
        yield body, headers


class Journal(dict):
    def __init__(self, path):
        super().__init__(_validation.read_json(path) if path.exists() else {})
        self.path = path

    def flush(self):
        _validation.save(self.path, self)


@contextmanager
def journal(project):
    directory = project / "release-evidence"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / ".journal.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = Journal(directory / "journal.json")
        try:
            yield record
        finally:
            record.flush()


def save_evidence(project, name, value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.json", name):
        raise ValueError("Invalid evidence filename")
    path = project / "release-evidence" / name
    _validation.save(path, value)
    return path


def _gate(report, meta, route, project=None):
    exceptions = {}
    if (
        project is not None
        and route == "general"
        and meta["target"] == "enterprise-only"
    ):
        local = _validation.local_evidence(project, meta) / "inspection.json"
        exceptions = _validation.read_json(local)["exceptions"]
    # A hosted run may exercise a subset of the locally reviewed Cloud checks.
    totals = _validation.check_report(
        report, meta, exceptions, require_all_dispositions=False, hosted=True
    )
    for key in ("error", "failure", "success"):
        if key not in totals:
            raise ValueError("Hosted inspection returned an incomplete summary")
    if route.startswith("private-"):
        if any("manual_check" not in result["summary"] for result in report["reports"]):
            raise ValueError("Hosted private inspection omitted the manual check count")
        if totals["manual_check"]:
            raise ValueError(
                "Private installation requires manual review by Splunk Support"
            )
    return totals


def verified_hosted(project, meta, route):
    if route not in ROUTE_TAGS:
        raise ValueError("Invalid inspection route")
    directory = project / "release-evidence" / "hosted" / meta["sha256"] / route
    receipt = _validation.read_json(directory / "receipt.json")
    if (
        receipt.get("identity") != meta
        or receipt.get("route") != route
        or receipt.get("state") != "passed"
        or receipt.get("binding") != "request-upload-v1"
    ):
        raise ValueError(
            "Hosted inspection evidence does not match the selected release and route"
        )
    request_id = safe_id(receipt.get("request_id"))
    key = f"appinspect:{meta['sha256']}:{meta['target']}:{route}"
    entry = _validation.read_json(project / "release-evidence" / "journal.json").get(
        key
    )
    if not isinstance(entry, dict) or any(
        entry.get(field) != expected
        for field, expected in {
            "identity": meta,
            "route": route,
            "state": "passed",
            "request_id": request_id,
            "binding": "request-upload-v1",
            "upload_sha256": meta["sha256"],
        }.items()
    ):
        raise ValueError(
            "Hosted receipt does not match the current journaled inspection"
        )
    report = directory / "report.json"
    if _validation.digest(report) != receipt.get("report_sha256"):
        raise ValueError("Hosted report has changed")
    _gate(_validation.read_json(report), meta, route, project)
    return receipt


def resolve_token_file(token_file: str | None, *env_names: str) -> str:
    if token_file:
        return token_file
    root = Path(__file__).resolve().parents[3]
    for name in env_names:
        val = os.environ.get(name, "").strip()
        if val:
            return val
    # SPLUNK_CREDENTIALS_FILE is an explicit alternate configuration source,
    # not an extra fallback layered over the project and home files.  Falling
    # through would silently select credentials for a different account when
    # the requested key is absent from the selected file.
    alt = os.environ.get("SPLUNK_CREDENTIALS_FILE", "").strip()
    if alt:
        candidates = [Path(alt).expanduser()]
    else:
        project_credentials = root / "credentials"
        candidates = [
            project_credentials
            if project_credentials.exists()
            else Path.home() / ".splunk" / "credentials"
        ]
    for cred_file in candidates:
        if not cred_file.is_file():
            continue
        try:
            contents = read_private_text_file(
                cred_file, label="credentials file", single_line=False
            )
        except ValueError as exc:
            raise ValueError(str(exc)) from exc
        lines = contents.splitlines()
        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            if key.startswith("export "):
                key = key[7:].strip()
            if key not in env_names:
                continue
            val = val.strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
                val = val[1:-1]
            if val:
                return val
    raise ValueError(
        f"Provide --token-file or set {' / '.join(env_names)} in environment or credentials"
    )


def inspect_hosted(args, *, read_only=False):
    meta = verified_package(args.project, args.package)
    _validation.match_expected_digest(meta, args.expected_sha256)
    route = args.route
    if read_only and getattr(args, "new_inspection", False):
        raise ValueError("--new-inspection is available only on inspect-hosted")
    if meta["target"] == "enterprise-only" and route != "general":
        raise ValueError(
            "Enterprise-only projects require the general inspection route"
        )
    if not read_only and not args.opt_in:
        raise ValueError("Hosted submission requires explicit opt-in")
    if not (1 <= args.poll_attempts <= 100 and 0 <= args.poll_delay <= 60):
        raise ValueError("Use 1–100 polls with a 0–60 second interval")
    token = read_private_text_file(
        resolve_token_file(args.token_file, "SPLUNK_APPINSPECT_TOKEN_FILE"),
        label="AppInspect token",
    )
    key = f"appinspect:{meta['sha256']}:{meta['target']}:{route}"
    directory = args.project / "release-evidence" / "hosted" / meta["sha256"] / route
    with journal(args.project) as state:
        entry = state.get(key)
        has_evidence = any(
            (directory / name).exists() for name in ("receipt.json", "report.json")
        )
        fresh = getattr(args, "new_inspection", False)
        if entry is None and has_evidence and not fresh:
            raise ValueError(
                "Hosted evidence has no matching journal entry. Reconcile the prior inspection before using --new-inspection."
            )
        if (entry is not None or has_evidence) and fresh:
            attempt = uuid.uuid4().hex
            archived = directory / "superseded" / attempt
            for filename in ("receipt.json", "report.json"):
                current = directory / filename
                if current.exists():
                    archived.mkdir(mode=0o700, parents=True, exist_ok=True)
                    current.replace(archived / filename)
            if entry is not None:
                state[f"{key}:superseded:{attempt}"] = entry
            state.pop(key, None)
            entry = None
        if entry is None:
            if read_only:
                raise ValueError("No matching inspection to resume")
            fields = {"included_tags": ROUTE_TAGS[route]} if ROUTE_TAGS[route] else {}
            with _validation.qualification_lock(args.project, meta):
                # Re-read the complete qualification identity after taking the
                # lock. A package/project edit can otherwise race the preflight
                # digest check and upload bytes that no longer have matching
                # local inspection evidence.
                locked_meta = verified_package(args.project, args.package)
                if (
                    locked_meta != meta
                    or _validation.digest(args.package) != meta["sha256"]
                ):
                    raise ValueError("Package changed after local verification")
                with upload_body(
                    args.package, meta["sha256"], fields, "app_package"
                ) as (
                    payload,
                    headers,
                ):
                    entry = state[key] = {
                        "state": "submitting",
                        "identity": meta,
                        "route": route,
                        "binding": "request-upload-v1",
                        "upload_sha256": meta["sha256"],
                    }
                    state.flush()
                    try:
                        submission = request_json(
                            APPINSPECT_BASE + "app/validate",
                            method="POST",
                            token=token,
                            headers=headers,
                            body=payload,
                        )
                    except ServiceHTTPError as exc:
                        if exc.code in (400, 401, 403, 404, 413, 422, 429):
                            del state[key]
                        raise
            entry.update(
                state="submitted", request_id=safe_id(submission.get("request_id"))
            )
            state.flush()
        if entry.get("identity") != meta:
            raise ValueError(
                "Prior submission is ambiguous. Reconcile it with AppInspect before a new upload."
            )
        if (
            entry.get("binding") != "request-upload-v1"
            or entry.get("upload_sha256") != meta["sha256"]
        ):
            raise ValueError(
                "Prior hosted inspection lacks a verified-byte upload marker. Use --new-inspection with explicit opt-in."
            )
        if not entry.get("request_id"):
            raise ValueError(
                "Prior submission is ambiguous. Reconcile the upload with AppInspect, then use --new-inspection to authorize a fresh upload."
            )
        request_id = safe_id(entry["request_id"])
        if getattr(args, "request_id", None) and request_id != args.request_id:
            raise ValueError("Request ID disagrees with the project receipt")
        if entry["state"] == "error":
            raise ValueError(
                "Prior hosted AppInspect run failed with ERROR. Use --new-inspection to authorize a fresh upload."
            )
        if entry["state"] == "passed":
            return verified_hosted(args.project, meta, route)
        suffix = (
            "?" + urlencode({"included_tags": ROUTE_TAGS[route]})
            if ROUTE_TAGS[route]
            else ""
        )
        for attempt in range(args.poll_attempts):
            result = request_json(
                f"{APPINSPECT_BASE}app/validate/status/{request_id}{suffix}",
                token=token,
            )
            status = result.get("status")
            if result.get("request_id", request_id) != request_id or status not in (
                "PROCESSING",
                "SUCCESS",
                "ERROR",
            ):
                raise ValueError("Unexpected AppInspect status response")
            if status == "SUCCESS":
                break
            if status == "ERROR":
                entry["state"] = "error"
                raise ValueError("Hosted AppInspect reported a processing error")
            if attempt + 1 < args.poll_attempts:
                time.sleep(args.poll_delay)
        else:
            raise ValueError(
                f"Inspection {request_id} is pending. Resume with status or repeat the same command."
            )
        report = request_json(
            f"{APPINSPECT_BASE}app/report/{request_id}{suffix}",
            token=token,
            headers={"Content-Type": "application/json"},
        )
        if report.get("request_id", request_id) != request_id:
            raise ValueError("Hosted report request ID mismatch")
        _validation.save(directory / "report.json", report)
        entry["state"] = "review"
        summary = _gate(report, meta, route, args.project)
        receipt = dict(
            identity=meta,
            route=route,
            request_id=request_id,
            binding="request-upload-v1",
            state="passed",
            summary=summary,
            report_sha256=_validation.digest(directory / "report.json"),
        )
        _validation.save(directory / "receipt.json", receipt)
        entry["state"] = "passed"
        return receipt


def build_parser():
    import splunkbase

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    inspect = sub.add_parser("inspect-hosted", help="submit to hosted AppInspect")
    inspect.add_argument(
        "--new-inspection",
        action="store_true",
        help="Supersede an ambiguous or legacy attempt and submit a fresh inspection",
    )
    submit = sub.add_parser(
        "submit-splunkbase", help="prepare or submit a Splunkbase release"
    )
    status = sub.add_parser("status", help="read or resume a service operation")
    for child in (inspect, submit, status):
        child.add_argument("--project", type=Path, required=True)
        child.add_argument("--package", type=Path, required=True)
        child.add_argument(
            "--expected-sha256", help="SHA-256 reviewed for this operation"
        )
        child.add_argument("--token-file", default=None)
    for child in (inspect, submit):
        child.add_argument("--opt-in", action="store_true", required=True)
    for child in (inspect, status):
        child.add_argument("--route", choices=tuple(ROUTE_TAGS), default="general")
        child.add_argument("--poll-attempts", type=int, default=30)
        child.add_argument("--poll-delay", type=float, default=5)
    status.add_argument(
        "--service", choices=("appinspect", "splunkbase"), required=True
    )
    status.add_argument("--request-id", type=safe_id, required=True)
    splunkbase.configure_parser(submit)
    return parser


def main(argv=None):
    import splunkbase

    args = build_parser().parse_args(argv)
    try:
        if args.action == "inspect-hosted":
            result = inspect_hosted(args)
        elif args.action == "submit-splunkbase":
            result = splunkbase.submit_splunkbase(args)
        elif args.service == "appinspect":
            result = inspect_hosted(args, read_only=True)
        else:
            result = splunkbase.status_splunkbase(args)
        print(json.dumps(result, indent=2))
    except (ValueError, RuntimeError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")


if __name__ == "__main__":
    main()
