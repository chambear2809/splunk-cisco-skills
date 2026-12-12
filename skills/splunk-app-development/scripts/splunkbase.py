"""Splunkbase API v2 release workflow.

The sequence follows Splunk's documented API: draft, presigned S3 upload,
upload registration, validation polling, required-fields verification, release
metadata update, and (only when explicitly requested) owner agreement and
submission.  The caller supplies the transport functions from ``remote`` so
tests can exercise the exact request sequence without network access.
"""

from __future__ import annotations

from contextlib import contextmanager
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import remote  # noqa: E402
from validation import (  # noqa: E402
    match_expected_digest,
    qualification_lock,
    verified_package,
    verified_runtime,
)

API = remote.SPLUNKBASE_BASE + "api/v2/"


def configure_parser(parser: Any) -> Any:
    """Add Splunkbase options to an existing ``submit-splunkbase`` parser."""
    parser.add_argument("--app-id")
    parser.add_argument("--name")
    parser.add_argument("--description", default="")
    parser.add_argument("--short-description", default="")
    parser.add_argument("--app-type", choices=("app", "addon"), default="app")
    parser.add_argument(
        "--support", choices=("developer", "not_supported"), default="developer"
    )
    parser.add_argument(
        "--access", choices=("unrestricted", "restricted"), default="unrestricted"
    )
    parser.add_argument("--release-notes", default=None)
    parser.add_argument("--product-version", action="append", default=[])
    parser.add_argument("--cim-version", action="append", default=[])
    parser.add_argument(
        "--clear-cim-versions",
        action="store_true",
        help="Explicitly clear CIM compatibility metadata on the release",
    )
    parser.add_argument(
        "--platform",
        choices=(
            "independent",
            "linux",
            "windows",
            "freebsd",
            "sunos",
            "aix",
            "darwin",
        ),
        help="Qualified operating system. Public releases default to independent and require portability evidence.",
    )
    parser.add_argument("--public", action="store_true", default=None)
    parser.add_argument(
        "--hide",
        dest="public",
        action="store_false",
        help="Explicitly set release visibility to hidden",
    )
    parser.add_argument("--submit-review", action="store_true")
    parser.add_argument("--accept-agreement", action="store_true")
    parser.add_argument(
        "--enterprise-listing-confirmed",
        action="store_true",
        help="confirm Splunkbase's Enterprise selection for an enterprise-only release",
    )
    parser.add_argument("--poll-attempts", type=int, default=30)
    parser.add_argument("--poll-delay", type=float, default=5.0)
    return parser


def _compat_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        if isinstance(item, str) and item.strip():
            result.append(item.strip())
        elif isinstance(item, dict):
            name = item.get("name") or item.get("version") or item.get("title")
            if isinstance(name, str) and name.strip():
                result.append(name.strip())
    return result


def _find_release(url: str, release_id: str, meta: dict, token: str) -> dict | None:
    page_num = 1
    seen = 0
    next_url: str | None = url + "releases/"
    for _ in range(20):
        if not next_url:
            break
        page = remote.request_json(next_url, token=token)
        if not isinstance(page, dict):
            break
        results = page.get("results")
        if not isinstance(results, list):
            break
        for item in results:
            if not isinstance(item, dict):
                continue
            # The v2 collection schema names this field ``release_id``.  Do
            # not accept a bare ``id`` from an undocumented/legacy shape:
            # release identity must be bound to the exact package metadata.
            item_id = item.get("release_id")
            if item_id is None:
                continue
            if str(item_id) != str(release_id):
                continue
            item_sha = item.get("sha256") or item.get("digest")
            # The current v2 release collection requires sha256.  Do not
            # silently trust a matching release ID when the checksum is
            # omitted; that would make an explicit-package workflow lose its
            # byte identity guarantee.
            if (
                not isinstance(item_sha, str)
                or not item_sha.strip()
                or item_sha.lower() != meta["sha256"]
            ):
                raise ValueError(
                    "Splunkbase release SHA-256 does not match the verified archive"
                )
            item_ver = (
                item.get("release_name") or item.get("version") or item.get("name")
            )
            if (
                not isinstance(item_ver, str)
                or not item_ver.strip()
                or item_ver != meta["version"]
            ):
                raise ValueError(
                    "Splunkbase release version does not match the verified archive"
                )
            return item
        seen += len(results)
        nxt = page.get("next")
        total = page.get("total")
        if isinstance(nxt, str) and nxt.startswith(remote.SPLUNKBASE_BASE):
            next_url = nxt
        elif isinstance(total, int) and seen < total and results:
            page_num += 1
            next_url = f"{url}releases/?page={page_num}"
        else:
            next_url = None
    return None


def numeric(value, label):
    if not re.fullmatch(r"[1-9][0-9]*", str(value)):
        raise ValueError(f"Missing or invalid Splunkbase {label}")
    return str(value)


def form(url, fields, token):
    prefix, suffix, content_type = remote._form_parts(fields)
    body = prefix + suffix
    return remote.request_json(
        url,
        method="POST",
        body=body,
        token=token,
        headers={"Content-Type": content_type},
    )


def upload_object(response, package, expected_sha256):
    fields = response.get("fields")
    dest = urlparse(response.get("url", ""))
    if (
        dest.scheme != "https"
        or dest.username
        or dest.password
        or dest.port not in (None, 443)
        or not re.fullmatch(
            r"(?:[a-z0-9.-]+\.)?s3(?:[.-][a-z0-9-]+)?\.amazonaws\.com(?:\.cn)?",
            dest.hostname or "",
        )
        or not isinstance(fields, dict)
        or not fields.get("key")
    ):
        raise ValueError("Unexpected Splunkbase presigned upload destination")
    # Only the signed form fields go to S3. The publisher token stays on Splunkbase.
    with remote.upload_body(package, expected_sha256, fields, "file") as (
        body,
        headers,
    ):
        request = Request(dest.geturl(), data=body, method="POST", headers=headers)
        try:
            with remote._OPENER.open(request, timeout=120) as reply:
                if reply.status != 204:
                    raise RuntimeError("Unexpected S3 upload response")
        except OSError:
            raise RuntimeError("Splunkbase object upload failed") from None
    return fields["key"]


def verify_compatibility(
    args,
    meta,
    release_os,
    *,
    product_versions=None,
    cim_versions=None,
    is_public=None,
):
    versions = args.product_version if product_versions is None else product_versions
    cims = args.cim_version if cim_versions is None else cim_versions
    public = args.public if is_public is None else is_public
    if not versions and (public or args.submit_review or release_os or cims):
        raise ValueError("Specify the tested product versions for distribution")
    platforms = ("enterprise", "cloud") if meta["target"] == "dual" else ("enterprise",)
    for version in versions:
        for platform in platforms:
            report = verified_runtime(
                args.project, meta, "nonproduction", platform, product_version=version
            )
            required = {f"cim-{cim}" for cim in cims}
            if platform == "enterprise" and release_os:
                required.add(f"os-{release_os}")
            passed = {
                check["name"]
                for check in report["checks"]
                if check["status"] == "passed"
            }
            missing = required - passed
            if missing:
                raise ValueError(
                    f"Missing {platform} {version} compatibility observations: "
                    + ", ".join(sorted(missing))
                )


def submit_splunkbase(args: Any) -> dict:
    if not args.opt_in:
        raise ValueError("Splunkbase writes require --opt-in")
    meta = verified_package(args.project, args.package)
    match_expected_digest(meta, args.expected_sha256)
    if args.submit_review and not args.accept_agreement:
        raise ValueError("Owner agreement acceptance requires --accept-agreement")
    if not (1 <= args.poll_attempts <= 100 and 0 <= args.poll_delay <= 60):
        raise ValueError("Use 1–100 polls at intervals of 0–60 seconds")
    if args.public or args.submit_review:
        if (
            meta["target"] == "enterprise-only"
            and not args.enterprise_listing_confirmed
        ):
            raise ValueError(
                "Confirm the Enterprise-only listing selection in the publisher portal"
            )
    release_os = args.platform or (
        "independent" if args.public or args.submit_review else None
    )
    token = remote.read_private_text_file(
        remote.resolve_token_file(
            args.token_file, "SPLUNKBASE_TOKEN_FILE", "SPLUNK_BASE_TOKEN_FILE"
        ),
        label="Splunkbase token",
    )
    key = f"splunkbase:{meta['sha256']}"
    selection = {
        "public": args.public,
        "review": args.submit_review,
        "product_versions": args.product_version,
        "CIM_versions": args.cim_version,
        "clear_cim_versions": getattr(args, "clear_cim_versions", False),
        "platform": release_os,
        "release_notes": args.release_notes,
    }
    with remote.journal(args.project) as records:
        verify_compatibility(args, meta, release_os)
        if args.public or args.submit_review:
            remote.verified_hosted(
                args.project, meta, "public" if meta["target"] == "dual" else "general"
            )
        entry = records.setdefault(key, {"identity": meta, "state": "new"})

        def checkpoint(state, **values):
            entry.update(state=state, **values)
            records.flush()

        @contextmanager
        def writing(stage):
            prior = dict(entry)
            checkpoint(stage)
            try:
                yield
            except remote.ServiceHTTPError as exc:
                if exc.code in {400, 401, 403, 404, 409, 422, 429}:
                    # A definite service rejection did not produce an unknown
                    # write outcome. Restore the complete journal entry so
                    # transient intent fields cannot affect a later retry.
                    entry.clear()
                    entry.update(prior)
                raise

        if entry.get("identity") != meta:
            raise ValueError(
                "Splunkbase journal identity differs from project metadata"
            )
        if entry["state"].endswith("_uncertain"):
            raise ValueError(
                "Previous write has an unknown outcome. Reconcile the journal with the publisher portal."
            )
        app_id = entry.get("app_id")
        if args.app_id:
            selected = numeric(args.app_id, "listing ID")
            if app_id and app_id != selected:
                raise ValueError("Selected listing differs from the journal")
            app_id = selected
        if not app_id:
            if not args.name or not 3 <= len(args.name) <= 80:
                raise ValueError("Specify a 3–80 character name for a new listing")
            fields = dict(
                draft="true",
                name=args.name,
                app_type=args.app_type,
                support=args.support,
                access=args.access,
            )
            if args.description:
                fields["description"] = args.description
            if args.short_description:
                fields["short_description"] = args.short_description
            with writing("draft_uncertain"):
                draft = form(API + "apps/", fields, token)
                app_id = numeric(draft.get("id"), "draft ID")
            checkpoint("draft", app_id=app_id, created=True)
        url = f"{API}apps/{app_id}/"
        listing = remote.request_json(url, token=token)
        if listing.get("app_id") != meta["app_id"] and not (
            listing.get("draft") is True and not listing.get("app_id")
        ):
            raise ValueError(
                "Splunkbase listing and archive have different package IDs"
            )
        if not entry.get("app_id"):
            checkpoint("selected", app_id=app_id)
        if args.submit_review and entry.get("submitted"):
            original = entry.get("submission_selection", entry.get("selection"))
            if original != selection:
                raise ValueError(
                    "This release has already been submitted with different metadata"
                )
            return entry
        if args.submit_review and listing.get("draft") is not True:
            raise ValueError(
                "Submission requires a verified draft listing. Omit --submit-review to update an existing published release."
            )
        package_id = entry.get("package_id")
        if not package_id:
            pre = remote.request_json(
                API + "presigned_url/",
                method="POST",
                token=token,
                body={"filename": args.package.name},
            )
            object_key = upload_object(pre, args.package, meta["sha256"])
            with writing("registration_uncertain"):
                registration = form(
                    url + "upload/",
                    {"filename": args.package.name, "s3_key": object_key},
                    token,
                )
                package_id = numeric(registration.get("id"), "package ID")
            checkpoint("validating", package_id=package_id)
        for attempt in range(args.poll_attempts):
            result = remote.request_json(
                f"{API}apps/validation/{package_id}/", token=token
            ).get("result")
            if result == "Pass":
                break
            if result != "Pending":
                raise ValueError(
                    "Splunkbase package validation failed or returned an unknown result"
                )
            if attempt + 1 < args.poll_attempts:
                time.sleep(args.poll_delay)
        else:
            raise ValueError(
                f"Package {package_id} is pending. Repeat the command to resume."
            )
        package = remote.request_json(url + f"packages/{package_id}/", token=token)
        release_id = numeric(package.get("release_id"), "release ID")
        checkpoint("validated", release_id=release_id)
        body = {}
        if args.public is not None:
            body["public"] = args.public
        if args.product_version:
            body["product_versions"] = args.product_version
        if args.cim_version or getattr(args, "clear_cim_versions", False):
            body["CIM_versions"] = args.cim_version
        if release_os is not None:
            body["platform"] = release_os
        if args.release_notes is not None:
            body["release_notes"] = args.release_notes
        current_release = {}
        if body:
            found = _find_release(url, release_id, meta, token)
            if found is None:
                if args.public is None:
                    raise ValueError(
                        "Cannot establish the validated release in Splunkbase; repeat after the release collection is consistent"
                    )
                if not args.cim_version and not getattr(
                    args, "clear_cim_versions", False
                ):
                    raise ValueError(
                        "The release collection is not yet consistent; explicitly provide --cim-version or --clear-cim-versions before publishing"
                    )
                # An explicit public/hidden claim can be used when the newly
                # validated release has not reached the collection yet.  All
                # other effective claims still come from explicit arguments.
            elif args.public is None and not isinstance(found.get("public"), bool):
                raise ValueError(
                    "Cannot establish existing release visibility from Splunkbase release collection; pass --public or --hide explicitly"
                )
            else:
                current_release = found
        effective_public = (
            args.public
            if args.public is not None
            else bool(current_release.get("public"))
        )
        effective_os = (
            release_os if release_os is not None else current_release.get("platform")
        )
        effective_versions = (
            args.product_version
            if args.product_version
            else (
                _compat_list(current_release.get("version_compatibility"))
                or _compat_list(current_release.get("product_versions"))
            )
        )
        effective_cim = (
            args.cim_version
            if (args.cim_version or getattr(args, "clear_cim_versions", False))
            else (
                _compat_list(current_release.get("cim_compatibility"))
                or _compat_list(current_release.get("CIM_versions"))
            )
        )
        verify_compatibility(
            args,
            meta,
            effective_os,
            product_versions=effective_versions,
            cim_versions=effective_cim,
            is_public=effective_public,
        )
        if effective_public or args.submit_review:
            if (
                meta["target"] == "enterprise-only"
                and not args.enterprise_listing_confirmed
            ):
                raise ValueError(
                    "Confirm the Enterprise-only listing selection in the publisher portal"
                )
            remote.verified_hosted(
                args.project, meta, "public" if meta["target"] == "dual" else "general"
            )

        def publication_checks():
            locked_meta = verified_package(args.project, args.package)
            if locked_meta != meta:
                raise ValueError(
                    "Package qualification changed; repeat the Splunkbase workflow"
                )
            verify_compatibility(
                args,
                locked_meta,
                effective_os,
                product_versions=effective_versions,
                cim_versions=effective_cim,
                is_public=effective_public,
            )
            if effective_public or args.submit_review:
                remote.verified_hosted(
                    args.project,
                    locked_meta,
                    "public" if locked_meta["target"] == "dual" else "general",
                )

        if body:
            with qualification_lock(args.project, meta, runtime=True):
                # Re-read exact package and runtime qualification immediately
                # before changing publisher metadata.
                publication_checks()
                # Persist the desired patch while the operation is uncertain.
                # A timeout after Splunkbase applies the PATCH must not be
                # retried blindly; the journal will force reconciliation.
                with writing("metadata_uncertain"):
                    entry["pending_metadata"] = {
                        "release_id": release_id,
                        "body": body,
                    }
                    records.flush()
                    remote.request_json(
                        url + f"releases/{release_id}/",
                        method="PATCH",
                        body=body,
                        token=token,
                    )
                entry.pop("pending_metadata", None)
                checkpoint("validated")
        if args.submit_review:
            required = remote.request_json(url + "required_fields/", token=token)
            missing = required.get("missing_fields")
            if not isinstance(missing, list) or missing:
                raise ValueError(
                    f"Complete required fields in the publisher portal for listing {app_id}, then resume"
                )
            if not entry.get("agreement_id"):
                agreement = remote.request_json(API + "agreement/", token=token)
                nested = agreement.get("agreement")
                agreement_obj = nested if isinstance(nested, dict) else agreement
                agreement_id = numeric(agreement_obj.get("id"), "agreement ID")
                with writing("agreement_uncertain"):
                    remote.request_json(
                        url + f"agreements/{agreement_id}/owner_accept/",
                        method="POST",
                        token=token,
                    )
                checkpoint("agreement_accepted", agreement_id=agreement_id)
            with qualification_lock(args.project, meta, runtime=True):
                publication_checks()
                with writing("submission_uncertain"):
                    remote.request_json(url + "submit/", method="POST", token=token)
        if args.submit_review:
            entry["submission_selection"] = selection
        elif entry.get("submitted") and entry.get("selection", {}).get("review"):
            entry.setdefault("submission_selection", entry["selection"])
        was_submitted = bool(entry.get("submitted"))
        is_submitted = was_submitted or args.submit_review
        checkpoint(
            "submitted" if is_submitted else "prepared",
            submitted=is_submitted,
            selection=selection,
        )
        return entry


def status_splunkbase(args: Any) -> dict:
    meta = verified_package(args.project, args.package)
    match_expected_digest(meta, args.expected_sha256)
    with remote.journal(args.project) as records:
        entry = records.get(f"splunkbase:{meta['sha256']}", {})
        if entry.get("identity") != meta or entry.get("package_id") != args.request_id:
            raise ValueError(
                "Package ID does not match this project's Splunkbase receipt"
            )
        token = remote.read_private_text_file(
            remote.resolve_token_file(
                args.token_file, "SPLUNKBASE_TOKEN_FILE", "SPLUNK_BASE_TOKEN_FILE"
            ),
            label="Splunkbase token",
        )
        result = remote.request_json(
            f"{API}apps/validation/{args.request_id}/", token=token
        ).get("result")
        if result not in ("Pending", "Pass", "Fail"):
            raise ValueError("Unknown Splunkbase package status")
        return {**entry, "package_validation": result}
