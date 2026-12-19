#!/usr/bin/env python3
"""Render the Splunk AI Assistant onboarding handoff plan."""

from __future__ import annotations

import argparse
import json
import shlex
from pathlib import Path
from typing import Any


SETUP_SCRIPT = "skills/splunk-ai-assistant-setup/scripts/setup.sh"
VALIDATE_SCRIPT = "skills/splunk-ai-assistant-setup/scripts/validate.sh"
APP_NAME = "Splunk_AI_Assistant_Cloud"
SPLUNKBASE_ID = "7245"
REGISTRY = Path(__file__).resolve().parents[2] / "shared/app_registry.json"
# Prior reviewed pin, withdrawn from the public Splunkbase release API.
PRIOR_REVIEWED_APP_VERSION = "2.0.0"


def shell_join(parts: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in parts)


def package_selection(app_version: str | None) -> tuple[dict[str, str], dict[str, Any]]:
    """Describe the selected release without authorizing a replacement for a held pin."""
    apps = json.loads(REGISTRY.read_text(encoding="utf-8"))["apps"]
    app = next(row for row in apps if row["splunkbase_id"] == SPLUNKBASE_ID)
    verified = app["latest_verified_version"]
    latest = app["latest_release_version"]
    selected = app_version or verified
    status = app.get("verified_release_evidence_status", "source-verified-current-release-api")
    metadata = {
        "latest_verified_version": verified,
        "latest_release_version": latest,
        "selected_version": selected,
        "prior_reviewed_version": PRIOR_REVIEWED_APP_VERSION,
        "package_verification_status": status,
    }
    step: dict[str, Any] = {
        "name": "Review the exact Splunkbase release and target compatibility",
        "automation": "operator-check",
    }
    if selected == verified and status == "source-verified-current-release-api":
        step["automation"] = "supported"
        step["name"] = "Install or update public Splunkbase app"
    elif selected == verified:
        step["details"] = [
            f"The reviewed pin {verified} lacks current release evidence. Stop before installation.",
            f"Review package availability and platform approval independently. The listing default {latest} requires separate review.",
        ]
        return metadata, step
    elif selected != latest:
        step["details"] = [f"Release {selected} has no current registry evidence. Stop before installation."]
        return metadata, step
    else:
        step["details"] = [f"Review release {selected} independently before running this command."]
    step["command"] = shell_join(["bash", SETUP_SCRIPT, "--install", "--app-version", selected])
    return metadata, step


def cloud_plan(args: argparse.Namespace) -> dict[str, Any]:
    package, install = package_selection(args.app_version)
    steps = [
        install,
        {
            "name": "Validate app visibility and REST reachability",
            "automation": "supported",
            "command": shell_join(["bash", VALIDATE_SCRIPT]),
        },
        {
            "name": "Open the app in Splunk Web and complete eligible Cloud-side onboarding",
            "automation": "manual-gate",
            "details": [
                "Use the public Splunkbase install path; do not private-upload the app archive.",
                "Confirm the stack is in a supported AWS or Azure commercial region, or an eligible IL2 FedRAMP deployment.",
                "Agent Mode in 2.0.0 is limited to supported AWS commercial regions and requires Splunk platform 10.1+.",
                "In IL2 FedRAMP, Agent Mode is unavailable, data for training/fine-tuning defaults off, and Model Runtime uses Splunk-hosted models only.",
                "If the UI blocks onboarding, open a Splunk Support or Cloud App Request and include app ID 7245.",
            ],
        },
        {
            "name": "Re-run validation after onboarding",
            "automation": "supported",
            "command": shell_join(["bash", VALIDATE_SCRIPT, "--expect-configured", "true"]),
        },
    ]
    if args.stack:
        steps.insert(
            1,
            {
                "name": "Confirm ACS stack context",
                "automation": "operator-check",
                "command": shell_join(["acs", "--stack", args.stack, "status", "current-stack"]),
            },
        )
    if args.support_case:
        gate_step = next(step for step in steps if step["automation"] == "manual-gate")
        gate_step["details"].append(f"Track Cloud-side progress in support case {args.support_case}.")
    return {
        "workflow": "splunk-ai-assistant-cloud-onboarding",
        "mode": "plan-only",
        "platform": "cloud",
        "app": APP_NAME,
        "splunkbase_id": SPLUNKBASE_ID,
        **package,
        "steps": steps,
        "notes": [
            "Splunk AI Assistant for SPL was renamed to Splunk AI Assistant in the 2.0.0 documentation.",
            "Continue onboarding only after the exact selected release is approved and installed.",
            "This plan does not collect secrets and does not drive browser-only Cloud onboarding screens.",
            "Cloud installs remain ACS/public Splunkbase only; Enterprise cloud-connected activation uses setup.sh handlers instead.",
            "After install, use the app UI to review Context settings and Model Runtime.",
        ],
    }


def enterprise_plan(args: argparse.Namespace) -> dict[str, Any]:
    package, install = package_selection(args.app_version)
    steps = [
        install,
        {
            "name": "Submit cloud-connected onboarding form",
            "automation": "supported",
            "command": shell_join(
                [
                    "bash",
                    SETUP_SCRIPT,
                    "--submit-onboarding-form",
                    "--email",
                    "<contact-email>",
                    "--region",
                    args.region or "usa",
                    "--company-name",
                    "<company-name>",
                    "--tenant-name",
                    "<tenant-name>",
                ]
            ),
        },
        {
            "name": "Complete activation from local activation-code file",
            "automation": "supported-with-secret-file",
            "command": shell_join(
                [
                    "bash",
                    SETUP_SCRIPT,
                    "--complete-onboarding",
                    "--activation-code-file",
                    "/path/to/saia_activation_code",
                ]
            ),
        },
        {
            "name": "Validate configured state",
            "automation": "supported",
            "command": shell_join(
                ["bash", VALIDATE_SCRIPT, "--expect-configured", "true", "--expect-onboarded", "true"]
            ),
        },
    ]
    return {
        "workflow": "splunk-ai-assistant-enterprise-onboarding",
        "mode": "plan-only",
        "platform": "enterprise",
        "app": APP_NAME,
        "splunkbase_id": SPLUNKBASE_ID,
        **package,
        "steps": steps,
        "notes": [
            "Splunk AI Assistant for SPL was renamed to Splunk AI Assistant in the 2.0.0 documentation.",
            "Continue onboarding only after the exact selected release is approved and installed.",
            "Check the target against the selected release’s supported Splunk versions.",
            "Activation codes and proxy passwords must be stored in local files, never chat or command-line arguments.",
            "The search head must be able to reach Splunk-managed cloud services on HTTPS.",
            "Agent Mode is not enabled by this Cloud Connected workflow; it is Cloud-region gated.",
        ],
    }


def render_text(plan: dict[str, Any]) -> str:
    lines = [
        f"Workflow: {plan['workflow']}",
        f"Platform: {plan['platform']}",
        f"App: {plan['app']} ({plan['splunkbase_id']})",
        f"Reviewed pin: {plan['latest_verified_version']} ({plan['package_verification_status']})",
        f"Listing default: {plan['latest_release_version']}",
        f"Selected version: {plan['selected_version']}",
        f"Prior reviewed version: {plan['prior_reviewed_version']} (withdrawn from Splunkbase)",
        "",
        "Steps:",
    ]
    for index, step in enumerate(plan["steps"], start=1):
        lines.append(f"{index}. {step['name']} [{step['automation']}]")
        if step.get("command"):
            lines.append(f"   {step['command']}")
        for detail in step.get("details", []):
            lines.append(f"   - {detail}")
    lines.append("")
    lines.append("Notes:")
    lines.extend(f"- {note}" for note in plan["notes"])
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render Splunk AI Assistant onboarding plan.")
    parser.add_argument("--platform", choices=["cloud", "enterprise"], default="cloud")
    parser.add_argument("--stack", help="Optional Splunk Cloud stack name for ACS status commands")
    parser.add_argument("--app-version", help="Optional Splunkbase app version pin")
    parser.add_argument("--support-case", help="Optional Splunk Support case number for Cloud tracking")
    parser.add_argument("--region", help="Enterprise onboarding region token, for example usa")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    plan = cloud_plan(args) if args.platform == "cloud" else enterprise_plan(args)
    if args.json:
        print(json.dumps(plan, indent=2, sort_keys=True))
    else:
        print(render_text(plan), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
