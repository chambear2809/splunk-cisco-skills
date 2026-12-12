# Deprecated Skill Alias Migration Guide

_Generated from `skills/catalog.yaml` (schema 1, SHA-256 `2ba7a7c2c19288ca8bc0bedbbe0b1aa2c7c84aea56084934d8b92f2a6c008be3`) by `skills/shared/scripts/generate_skill_catalog.py`; do not edit manually._

Deprecated names are help-only compatibility aliases. Their setup, validation,
and renderer entrypoints fail closed and name the canonical replacement.

| Deprecated name | Canonical replacement | Migration / omission boundary |
| --- | --- | --- |
| `galileo-on-prem-kubernetes-setup` | `splunk-agent-observability-on-prem-kubernetes-setup` | Renamed to `splunk-agent-observability-on-prem-kubernetes-setup` under Splunk Agent Observability branding; underlying `galileo-stack` and `galileoctl` chart identifiers are unchanged. |
| `galileo-on-prem-stack-setup` | `splunk-agent-observability-on-prem-stack-setup` | Renamed to `splunk-agent-observability-on-prem-stack-setup` under Splunk Agent Observability branding; umbrella chart `galileo-stack` and `galileoctl` identifiers remain unchanged. |
| `galileo-on-prem-agent-control-setup` | `splunk-agent-observability-on-prem-agent-control-setup` | Renamed to `splunk-agent-observability-on-prem-agent-control-setup` under Splunk Agent Observability branding. |
| `galileo-on-prem-luna-studio-setup` | `splunk-agent-observability-on-prem-luna-studio-setup` | Renamed to `splunk-agent-observability-on-prem-luna-studio-setup` under Splunk Agent Observability branding. |
| `galileo-on-prem-air-gap-setup` | `splunk-agent-observability-on-prem-air-gap-setup` | Renamed to `splunk-agent-observability-on-prem-air-gap-setup` under Splunk Agent Observability branding. |
| `galileo-mcp-server-setup` | `splunk-agent-observability-mcp-server-setup` | Renamed to `splunk-agent-observability-mcp-server-setup` under Splunk Agent Observability branding; legacy Galileo MCP endpoints remain supported inside the canonical skill. |
| `galileo-platform-setup` | `splunk-agent-observability-platform-setup` | Renamed to `splunk-agent-observability-platform-setup` under Splunk Agent Observability branding; existing Galileo tenants remain supported inside the canonical skill. |
| `galileo-lemonade-instrumentation-setup` | `splunk-agent-observability-lemonade-instrumentation-setup` | Renamed to `splunk-agent-observability-lemonade-instrumentation-setup` under Splunk Agent Observability branding. |
| `galileo-agent-control-setup` | `splunk-agent-observability-agent-control-setup` | Renamed to `splunk-agent-observability-agent-control-setup` under Splunk Agent Observability branding. |
