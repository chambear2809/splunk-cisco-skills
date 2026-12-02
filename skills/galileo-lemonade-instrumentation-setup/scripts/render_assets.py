#!/usr/bin/env python3
"""Help-only fail-closed compatibility alias for galileo-lemonade-instrumentation-setup."""

from __future__ import annotations

import sys

LEGACY_SKILL = "galileo-lemonade-instrumentation-setup"
CANONICAL_SKILL = "splunk-agent-observability-lemonade-instrumentation-setup"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args in (["-h"], ["--help"]):
        print(
            f"DEPRECATED ALIAS: {LEGACY_SKILL} (help-only compatibility alias; replaced_by {CANONICAL_SKILL})\n"
            f"Use skills/{CANONICAL_SKILL}/scripts/setup.sh --help instead."
        )
        return 0
    print(
        f"ERROR: {LEGACY_SKILL} is a deprecated help-only compatibility alias "
        f"(replaced_by '{CANONICAL_SKILL}'). Use skills/{CANONICAL_SKILL}/scripts/setup.sh instead.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
