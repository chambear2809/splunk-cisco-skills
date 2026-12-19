# Splunk Connect for OTLP Reference

## Audited Release

- Splunkbase app: `8704`
- App/package ID: `splunk-connect-for-otlp`
- Release: `0.167.0`
- Published app record: December 18, 2026
- Splunk compatibility: `9.0–9.4` and `10.0–10.9`
- Splunk Cloud compatible: `false`
- Single-instance Cloud install method: `rejected`
- Distributed Cloud install method: `rejected`
- SHA256: `b8d41de639847f19312d1ee04c4e078cdae504b412dee96a3d99bcc2c4a80d8e`
- MD5: `a9be47506044561eb4e1672c107882cf`

The cached Splunkbase archive hash matches the publisher-verified package inventory.

The Splunk version list and Cloud placement are separate contracts. Version
`10.5` appears in `product_versions`, but the explicit Cloud fields prohibit a
Victoria search-tier ACS install. For Splunk Cloud 10.5, run the modular input
on a customer-managed heavy forwarder or use an IDM only through an approved
Splunk Support workflow; route its HEC-shaped output onward to Cloud.

## Managed Cloud Mutation Boundary

`scripts/setup.sh` refuses app install/update/uninstall, modular-input
create/update/enable/disable/delete, and repair mutations when the selected
credentials resolve to a managed Splunk Cloud profile. Sender rendering,
HEC-handoff rendering, validation, and doctor operations remain available.
Use a customer-managed heavy-forwarder profile for live receiver changes.
Splunk-approved IDM changes remain a Support-coordinated handoff.

## Package Contents

Expected `0.167.0` package file list:

```text
splunk-connect-for-otlp/README/inputs.conf.spec
splunk-connect-for-otlp/default/app.conf
splunk-connect-for-otlp/default/data/ui/manager/splunk-connect-for-otlp.xml
splunk-connect-for-otlp/default/inputs.conf
splunk-connect-for-otlp/default/props.conf
splunk-connect-for-otlp/linux_x86_64/bin/splunk-connect-for-otlp
splunk-connect-for-otlp/metadata/default.meta
splunk-connect-for-otlp/windows_x86_64/bin/splunk-connect-for-otlp
```

Default `inputs.conf` values:

```ini
[splunk-connect-for-otlp]
start_by_shell = false
interval = 0
sourcetype = splunk-connect-for-otlp
grpc_port = 4317
http_port = 4318
listen_address = 0.0.0.0
enableSSL = 0
serverCert =
serverKey =
```

Default `props.conf`:

```ini
[splunk-connect-for-otlp]
INDEXED_EXTRACTIONS = HEC
```

There are no dashboards, saved searches, setup pages, Python files, KV Store
collections, custom REST handlers, or default `bin/` script. The package has
Linux x86_64 and Windows x86_64 binaries only. Validation should flag macOS
and uncertain Windows executable naming rather than assuming support.

## Modular Input Fields

Configure only fields actually present in the inspected package plus implicit
Splunk modular-input fields:

- `grpc_port`
- `http_port`
- `listen_address`
- `enableSSL`
- `serverCert`
- `serverKey`
- `disabled`
- `index`
- `host`
- `source`
- `sourcetype`
- `interval`
- `refresh_interval` (positive duration, default `3m`)
- `refresh_timeout` (positive duration, default `30s`)
- `max_staleness` (positive duration, default `10m`, greater than refresh interval plus refresh timeout)

The skill rejects port `0` for real deployments even though upstream source
tests use it as a local fixture.

## REST Paths

Collection endpoint:

```text
/servicesNS/nobody/splunk-connect-for-otlp/data/inputs/splunk-connect-for-otlp
```

Stanza endpoint:

```text
/servicesNS/nobody/splunk-connect-for-otlp/data/inputs/splunk-connect-for-otlp/{input_name}
```

The stanza name corresponds to `splunk-connect-for-otlp://{input_name}`.

## HEC Token Dependency

Inbound OTLP requests must include the Splunk HEC auth format:

```text
Authorization: Splunk <HEC_TOKEN>
```

The package specification documents HEC token refresh settings. Runtime token
authentication and HEC output require a live supported Splunk tier. Token
creation, token rotation, default index, and allowed-index management remain
delegated to `splunk-hec-service-setup`.

## Sender Configuration

Preferred sender metadata:

- `com.splunk.index`
- `com.splunk.sourcetype`
- `com.splunk.source`
- `host.name`

OTLP HTTP paths must be signal-specific:

- `/v1/logs`
- `/v1/metrics`
- `/v1/traces`

gRPC senders use `host:4317`. HTTP senders use `http(s)://host:4318`.

The telemetrygen CLI requires its custom header on argv. This skill therefore
renders a nonzero handoff instead of an executable token-bearing smoke command;
use the Collector or SDK examples for file-backed token loading.

## Conservative Repair IDs

Repair is intentionally narrow. The setup wrapper can apply low-risk state
changes or render handoffs, while the doctor report explains the operator step.
Handoff-only and unknown fix IDs return nonzero outside `--dry-run` so callers
cannot mistake rendered guidance for a completed repair.

| Fix ID | Behavior |
| --- | --- |
| `APP_MISSING` | Install app `8704` on a customer-managed supported runtime; managed Cloud uses the HF/approved-IDM handoff. |
| `APP_OUTDATED` | Update app `8704` on its customer-managed runtime; managed IDM updates remain Support-coordinated. |
| `APP_DISABLED` | Report required manual/app-management action. |
| `WRONG_TIER` | Report topology handoff. |
| `PLATFORM_UNSUPPORTED_LOCAL_BINARY` | Report Linux/Windows x86_64 package caveat. |
| `INPUT_MISSING` | Configure a default modular input with reviewed values. |
| `INPUT_DISABLED` | Enable the named modular input. |
| `BAD_PORT` | Reconfigure with ports `4317` and `4318`. |
| `PORT_CONFLICT` | Report listener conflict and keep Splunk config unchanged. |
| `BAD_LISTEN_ADDRESS` | Reconfigure to `0.0.0.0` or a supplied listen address. |
| `PLAINTEXT_REMOTE_LISTENER` | Enable receiver TLS or bind a lab-only sender to loopback. |
| `CLOUD_MANAGED_REQUIRES_IDM_OR_HF` | Render customer-managed heavy-forwarder or approved-IDM handoff; never self-service Victoria ACS. |
| `TLS_FILES_MISSING` | Report cert/key file repair. |
| `TLS_SENDER_RECEIVER_MISMATCH` | Re-render sender assets matching receiver TLS mode. |
| `HEC_GLOBAL_DISABLED` | Delegate HEC enablement to `splunk-hec-service-setup`. |
| `HEC_TOKEN_MISSING` | Render a HEC handoff. |
| `HEC_TOKEN_DISABLED` | Delegate token enablement to `splunk-hec-service-setup`. |
| `HEC_ALLOWED_INDEX_MISSING` | Render a HEC allowed-index handoff. |
| `SENDER_INDEX_FORBIDDEN` | Re-render sender metadata with an allowed index. |
| `SENDER_AUTH_HEADER_MISSING` | Re-render sender examples with HEC auth header. |
| `SENDER_HTTP_PATH_INVALID` | Re-render sender HTTP paths. |
| `SENDER_PORT_MISMATCH` | Re-render sender endpoint ports. |
| `INTERNAL_EXEC_ERROR` | Report `_internal` error context. |
| `INTERNAL_BIND_FAILURE` | Report bind failure and port conflict checks. |
| `INTERNAL_AUTH_FAILURE` | Report HEC auth failure and sender/token checks. |
| `INTERNAL_INDEX_DENIED` | Report allowed-index mismatch. |

## Validation Checklist

- App installed, enabled, and version visible.
- Runtime platform has a packaged binary.
- Modular input stanzas exist and are enabled where expected.
- `grpc_port` and `http_port` are valid non-zero TCP ports.
- Listen address is explicit and reachable from expected sender networks.
- Non-loopback listeners use TLS; plaintext requires an explicit lab-only acceptance gate.
- TLS receiver settings and sender scheme agree.
- HEC global input is enabled.
- HEC token exists, is enabled, and allows `com.splunk.index`.
- `_internal` has no recent bind, auth, ExecProcessor, ModularInputs, or
  index-denied errors for the app.
- A smoke search sees events routed to the expected index.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Connect for OTLP (8704)

Reviewed pin `0.167.0` · Inspected listing `0.167.0` · `splunk-connect-for-otlp`

The held archive was unavailable for comparison. Verify its identity and obtain approval before use.

Input stanzas observed in defaults or specs, including internal tasks: `splunk-connect-for-otlp`.

No view or panel files were found in the inspected archive.

Send an approved test signal through the configured OTLP path and verify its resource identity and timestamp at the destination.
