#!/usr/bin/env python3
"""Opt-in, exact-package private installation on Splunk Cloud."""

from __future__ import annotations
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
import hashlib
import json
import math
import time
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from validation import (  # noqa: E402
    match_expected_digest,
    qualification_lock,
    verified_package as _verified_package,
    verified_runtime,
)
from remote import (  # noqa: E402
    journal,
    resolve_token_file,
    upload_body,
    verified_hosted,
)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new):
        raise urllib.error.HTTPError(
            req.full_url, code, "redirect refused", headers, fp
        )


_ACS_OPENER = urllib.request.build_opener(_NoRedirect)
_ACS_MAX_GET_RETRY_SECONDS = 5


class ACSResponseError(RuntimeError):
    """The ACS request was sent, but its response could not be trusted."""


class ACSPreflightError(ValueError):
    """The package failed validation before ACS received a request."""


def _retry_after(headers):
    """Return a validated Retry-After delay, or None for invalid/missing data."""
    value = headers.get("Retry-After") if headers else None
    if value is None:
        return None
    value = value.strip()
    if value.isascii() and value.isdecimal():
        delay = float(value)
        return delay if math.isfinite(delay) else None
    try:
        when = parsedate_to_datetime(value)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def _rate_limit_message(exc, *, action):
    delay = _retry_after(exc.headers)
    if delay is None:
        return f"ACS rate-limited {action}; retry later (Retry-After was missing or invalid)"
    seconds = max(0, int(round(delay)))
    return f"ACS rate-limited {action}; retry after approximately {seconds} seconds"


def _response_app_id(payload):
    if not isinstance(payload, dict):
        return None
    name = payload.get("name") or None
    app_id = payload.get("appID") or None
    if name is not None and app_id is not None and name != app_id:
        raise ValueError("ACS response contains conflicting app identities")
    return name or app_id


def _matches_readback_identity(observed, metadata, package_name, experience):
    app_id = _response_app_id(observed)
    if app_id is not None:
        return app_id == metadata["app_id"]
    # Classic can omit name on the app-specific GET. It supplies the package
    # filename and installed version instead, including during upgrades.
    version = observed.get("version")
    if experience != "classic" or not isinstance(version, str) or not version:
        return False
    canonical = f"{metadata['app_id']}-{version}"
    filenames = {canonical + suffix for suffix in (".tgz", ".tar.gz", ".spl")}
    if version == metadata["version"]:
        filenames.add(package_name)
    return observed.get("package") in filenames


def _open(request, *, timeout):
    return _ACS_OPENER.open(request, timeout=timeout)


def verified_package(project: Path, package: Path) -> dict:
    return _verified_package(Path(project), Path(package))


def _hosted(project, metadata, route):
    if not callable(verified_hosted):
        raise ValueError(
            "hosted AppInspect evidence is required before Cloud installation"
        )
    return verified_hosted(project, metadata, route)


def _read_token(name: str) -> str:
    path = resolve_token_file(None, name)
    from skills.shared.lib.secure_secret_file import read_private_text_file

    return read_private_text_file(path, label=name)


def acs_request(
    stack,
    experience,
    app_id,
    package,
    *,
    expected_sha256,
    scope,
    target_search_head,
    update,
    legal,
):
    if not legal:
        raise ValueError(
            "Private installation requires explicit ACS legal acknowledgement"
        )
    # ACS v2 uses POST for both private app installation and updates.
    _ = bool(update)
    prefix = f"{target_search_head}." if scope == "local" else ""
    base = f"https://admin.splunk.com/{prefix}{stack}/adminconfig/v2"
    suffix = "apps/victoria" if experience == "victoria" else "apps"
    query = "?scope=local" if scope == "local" else ""
    url = f"{base}/{suffix}{query}"
    with ExitStack() as resources:
        try:
            cloud_token = _read_token("SPLUNK_CLOUD_JWT_FILE")
            appinspect_token = _read_token("SPLUNK_APPINSPECT_TOKEN_FILE")
            headers = {"Authorization": f"Bearer {cloud_token}", "ACS-Legal-Ack": "Y"}
            fields = None
            if experience == "victoria":
                headers["X-Splunk-Authorization"] = appinspect_token
            else:
                fields = {"token": appinspect_token}
            body, content_headers = resources.enter_context(
                upload_body(package, expected_sha256, fields, "package")
            )
            request = urllib.request.Request(
                url, data=body, headers={**headers, **content_headers}, method="POST"
            )
        except (OSError, ValueError) as exc:
            raise ACSPreflightError(str(exc)) from exc
        with _open(request, timeout=60) as response:
            try:
                return json.loads(response.read().decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                # ACS may have accepted the request before a proxy or service
                # returned an incomplete body. Keep the attempt journaled so a
                # retry cannot submit the package a second time.
                raise ACSResponseError(
                    "ACS accepted an installation request but returned an unreadable response; reconcile the stack before retrying"
                ) from exc


def acs_readback(stack, experience, app_id, *, scope, target_search_head):
    prefix = f"{target_search_head}." if scope == "local" else ""
    base = f"https://admin.splunk.com/{prefix}{stack}/adminconfig/v2"
    suffix = "apps/victoria" if experience == "victoria" else "apps"
    query = "?scope=local" if scope == "local" else ""
    token = _read_token("SPLUNK_CLOUD_JWT_FILE")
    url = f"{base}/{suffix}/{urllib.parse.quote(app_id, safe='')}{query}"
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    retried = False
    while True:
        try:
            with _open(request, timeout=30) as response:
                try:
                    payload = json.loads(response.read().decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError(
                        "ACS returned an unreadable app status response"
                    ) from exc
                if not isinstance(payload, dict) or not payload:
                    raise ValueError("ACS returned an invalid app status response")
                return payload
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                delay = _retry_after(exc.headers)
                exc.close()
                if (
                    not retried
                    and delay is not None
                    and delay <= _ACS_MAX_GET_RETRY_SECONDS
                ):
                    retried = True
                    time.sleep(delay)
                    continue
                raise ValueError(
                    _rate_limit_message(exc, action="status readback")
                ) from None
            if exc.code != 404:
                raise
            # ACS also returns 404 for an unknown stack. Only the app-not-found
            # response identifies an absent app on the selected destination.
            with exc:
                try:
                    detail = json.loads(exc.read(8192))
                except (ValueError, UnicodeError):
                    detail = None
            if isinstance(detail, dict) and detail.get("code") == "404-app-not-found":
                return None
            raise ValueError(
                "ACS could not confirm app absence; verify the stack and search head"
            ) from None


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument(
        "--expected-sha256", help="SHA-256 reviewed for this installation"
    )
    parser.add_argument("--stack", required=True)
    parser.add_argument("--experience", choices=("victoria", "classic"), required=True)
    parser.add_argument(
        "--environment", choices=("nonproduction", "production"), required=True
    )
    parser.add_argument("--scope", choices=("all", "local"), required=True)
    parser.add_argument("--target-search-head", default="")
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--opt-in", action="store_true")
    parser.add_argument("--accept-acs-legal", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--readback-only", action="store_true")
    parser.add_argument("--poll-attempts", type=int, default=30)
    parser.add_argument("--poll-delay", type=float, default=5)
    return parser.parse_args(argv)


def _validate_args(args, metadata):
    if metadata["target"] == "enterprise-only":
        raise ValueError(
            "project is explicitly Enterprise-only and cannot be installed in Cloud"
        )
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", args.stack):
        raise ValueError(
            "--stack must be a Cloud stack name, not a URL or credential selector"
        )
    if args.experience == "classic" and args.scope == "local":
        raise ValueError("--scope local is supported only for Victoria experience")
    if args.scope == "local" and not re.fullmatch(
        r"[a-z0-9][a-z0-9-]{0,62}", args.target_search_head
    ):
        raise ValueError(
            "--target-search-head is required and must be a host identifier for local scope"
        )
    if args.scope == "all" and args.target_search_head:
        raise ValueError("a target search head requires local scope")
    if not (1 <= args.poll_attempts <= 100 and 0 <= args.poll_delay <= 60):
        raise ValueError("Use 1–100 polls at intervals of 0–60 seconds")
    if args.dry_run and args.environment == "production":
        verified_runtime(
            args.project, metadata, "nonproduction", "cloud", args.experience
        )


def _submit_install(args, metadata, route, entries, key, record, observed, options):
    production = args.environment == "production"
    with qualification_lock(args.project, metadata, runtime=production):
        if verified_package(args.project, args.package) != metadata:
            raise ValueError(
                "Local qualification changed during installation preflight"
            )
        hosted = _hosted(args.project, metadata, route)
        receipt = dict(record, hosted_request_id=hosted.get("request_id"))
        if production:
            runtime = verified_runtime(
                args.project, metadata, "nonproduction", "cloud", args.experience
            )
            receipt.update(
                runtime_build=runtime.get("platform_build"),
                runtime_topology=runtime.get("topology"),
                runtime_sha256=hashlib.sha256(
                    json.dumps(runtime, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
            )
        entries[key] = dict(
            receipt,
            status="submitting",
            previous_version=observed.get("version") if observed else None,
        )
        entries.flush()
        try:
            return acs_request(
                args.stack,
                args.experience,
                metadata["app_id"],
                args.package,
                expected_sha256=metadata["sha256"],
                update=args.update,
                legal=args.accept_acs_legal,
                **options,
            )
        except ACSPreflightError:
            entries.pop(key)
            raise
        except urllib.error.HTTPError as exc:
            if exc.code in {400, 401, 403, 404, 413, 415, 422, 429}:
                entries.pop(key)
                if exc.code == 429:
                    raise urllib.error.HTTPError(
                        exc.url,
                        exc.code,
                        _rate_limit_message(exc, action="installation request"),
                        exc.headers,
                        exc.fp,
                    ) from None
            raise


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        metadata = verified_package(args.project, args.package)
        match_expected_digest(metadata, args.expected_sha256)
        _validate_args(args, metadata)
        if not args.dry_run and not args.readback_only and not args.opt_in:
            raise ValueError("Cloud install requires --opt-in")
        if not args.dry_run and not args.readback_only and not args.accept_acs_legal:
            raise ValueError("Cloud install requires --accept-acs-legal")
        record = dict(
            metadata,
            stack=args.stack,
            experience=args.experience,
            environment=args.environment,
            scope=args.scope,
            target_search_head=args.target_search_head,
            operation="update" if args.update else "install",
        )
        if args.dry_run:
            print(json.dumps({**record, "status": "planned"}, indent=2))
            return 0
        route = "private-" + args.experience
        binding = ":".join(
            str(record[k])
            for k in (
                "stack",
                "experience",
                "scope",
                "target_search_head",
                "app_id",
                "sha256",
                "environment",
                "operation",
            )
        )
        key = "cloud:" + binding
        options = dict(scope=args.scope, target_search_head=args.target_search_head)

        def readback():
            return acs_readback(
                args.stack, args.experience, metadata["app_id"], **options
            )

        pending = {
            "uploaded",
            "pending",
            "installing",
            "updating",
            "processing",
            "queued",
            "in_progress",
            "in-progress",
        }
        with journal(args.project) as entries:
            prior = entries.get(key)
            destination = {
                "stack": args.stack,
                "experience": args.experience,
                "app_id": metadata["app_id"],
            }
            unresolved = {"submitting", "submitted", "pending"}
            for prior_key, candidate in entries.items():
                if prior_key == key or not isinstance(candidate, dict):
                    continue
                if candidate.get("status") not in unresolved:
                    continue
                if not all(
                    candidate.get(field) == value
                    for field, value in destination.items()
                ):
                    continue
                if (
                    candidate.get("scope") == "all"
                    or args.scope == "all"
                    or candidate.get("target_search_head") == args.target_search_head
                ):
                    raise ValueError(
                        "A previous ACS installation attempt for this destination and app has an uncertain outcome. Reconcile the stack before starting another release."
                    )
            if args.readback_only and prior is None:
                raise ValueError("No matching Cloud installation to poll")
            observed = readback()
            if observed and not _matches_readback_identity(
                observed, metadata, args.package.name, args.experience
            ):
                raise ValueError("ACS returned a different app")
            if prior is not None and prior.get("status") == "installed":
                if not observed or (
                    observed.get("status") == "installed"
                    and observed.get("version") != metadata["version"]
                ):
                    if args.readback_only:
                        raise ValueError(
                            "Previously installed app is no longer present at this version on the stack"
                        )
                    # An administrator removed or rolled back this installation.
                    # Reapply the normal install/upgrade preconditions.
                    prior = None
            if prior is not None and prior.get("status") == "submitting":
                if not observed or (
                    observed.get("status") == "installed"
                    and observed.get("version") != metadata["version"]
                ):
                    raise ValueError(
                        "Previous ACS installation attempt has an uncertain outcome. Reconcile the stack state before retrying."
                    )
            if prior is None:
                if observed and (
                    observed.get("status") != "installed"
                    or observed.get("version") == metadata["version"]
                ):
                    raise ValueError(
                        "An installation already exists or is in progress. Reconcile its release before installing."
                    )
                if bool(observed) != args.update:
                    raise ValueError(
                        "Select --update for an existing app or install for an absent app"
                    )
                if observed:
                    installed = observed.get("version")
                    if not isinstance(installed, str) or not re.fullmatch(
                        r"[0-9]+(?:\.[0-9]+){1,2}", installed
                    ):
                        raise ValueError(
                            "Verify the installed version before upgrading"
                        )
                    current = [int(part) for part in installed.split(".")]
                    candidate = [int(part) for part in metadata["version"].split(".")]
                    if candidate <= (current + [0])[:3]:
                        raise ValueError(
                            "Select a newer version for a private app upgrade"
                        )
                if observed and observed.get("splunkbaseID"):
                    raise ValueError("Existing app is a Splunkbase installation")
                response = _submit_install(
                    args, metadata, route, entries, key, record, observed, options
                )
                if not isinstance(response, dict) or response.get(
                    "status"
                ) not in pending | {"installed"}:
                    raise ValueError(
                        "Unrecognized private installation response. Reconcile the recorded attempt."
                    )
                if _response_app_id(response) not in (None, metadata["app_id"]):
                    raise ValueError("ACS response identifies a different app")
                entries[key]["status"] = "submitted"
                entries.flush()
                observed = readback()
            for attempt in range(args.poll_attempts):
                if observed:
                    if not _matches_readback_identity(
                        observed, metadata, args.package.name, args.experience
                    ):
                        raise ValueError("ACS readback identifies a different app")
                    if observed.get("status") == "installed":
                        version = observed.get("version")
                        if not isinstance(version, str) or not version.strip():
                            raise ValueError(
                                "ACS reports the app is installed but did not return its version. Verify the installed release before retrying."
                            )
                        if version == metadata["version"]:
                            entries[key]["status"] = "installed"
                            print(json.dumps(entries[key], indent=2))
                            return 0
                        if version != entries[key].get("previous_version"):
                            raise ValueError(
                                f"ACS reports unexpected version {version}. Reconcile the installed release before retrying."
                            )
                    if observed.get("status") not in pending | {"installed"}:
                        raise ValueError(
                            "ACS reports an unsuccessful or unknown installation state"
                        )
                if attempt + 1 < args.poll_attempts:
                    time.sleep(args.poll_delay)
                    observed = readback()
            print(
                json.dumps(
                    {
                        **record,
                        "status": "pending",
                        "resume": "Repeat this command for readback.",
                    },
                    indent=2,
                )
            )
            return 3
    except (ValueError, OSError, RuntimeError, HTTPException) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
