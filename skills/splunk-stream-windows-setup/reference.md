# Splunk Stream Windows operator reference

The comprehensive, cited design and product research is maintained with the
parent skill at
[`../splunk-stream-setup/references/windows.md`](../splunk-stream-setup/references/windows.md).
Use it for:

- the Splunk Stream and Splunk platform support matrix;
- the Windows Enterprise 10.4 service-identity conflict;
- package placement across search, index, and capture tiers;
- local, OpenSSH, WinRM, SSM Run Command, Distributor, and Deployment Server
  method details;
- Npcap OEM silent-install exit codes and licensing boundaries;
- required host, data, `_internal`, macro, and dashboard evidence;
- feature coverage, upgrade, rollback, and known-issue behavior; and
- direct links to the official Splunk, Microsoft, AWS, and Npcap sources.

## Manual/RDP target entry point

When remote automation is unavailable, copy these two files to a private local
staging directory on the Windows host:

- `scripts/Invoke-SplunkStreamWindows.ps1`
- the hash-verified ZIP produced by `setup.sh plan`

Run `Investigate` first from elevated PowerShell and retain its compact JSON:

```powershell
.\Invoke-SplunkStreamWindows.ps1 -Operation Investigate `
  -StreamAppUrl 'https://splunk.example.com:8000/en-US/custom/splunk_app_stream'
```

Use the controller-generated `plan.json` values for Apply. Do not invent a plan
hash or bypass the controller's inventory-drift check. Manual apply is an
operator handoff and cannot make a production-completion claim until the same
host and parent completion validation have passed.

## WinRM controller notes

`scripts/Invoke-SplunkStreamWinRM.ps1` creates one PSSession, copies the target
script and optional package with `Copy-Item -ToSession`, invokes Windows
PowerShell remotely, and removes staging in `finally`. The Python controller
uses it automatically for `--transport winrm`.

- Domain path: prefer Kerberos with the caller's signed-in identity.
- Workgroup path: use WinRM HTTPS with a validated certificate and a narrowly
  scoped host trust decision.
- Basic authentication is rejected without `--winrm-use-ssl`.
- If a password is unavoidable, create a mode-600 file with the shared secret
  helper and pass only its path.

## Deployment Server boundary

Deployment Server and Agent Management distribute Splunk apps/configuration;
they do not install the Windows UF MSI and should not silently take ownership of
a shared packet-capture driver. Use this child once per Windows host (or a
reviewed Systems Manager Distributor package) to establish Npcap. Then publish
the unchanged `Splunk_TA_stream` payload plus reviewed `local` configuration
through `splunk-agent-management-setup`, backed by
`splunk-deployment-server-setup`. Canary one server class before broad rollout.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for Stream Wire Data (5234)

Reviewed pin `8.1.7` · Inspected listing `8.1.7` · `Splunk_TA_stream_wire_data`

Related workflow: [splunk-stream-setup](../splunk-stream-setup/SKILL.md).

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify wire-data parsing on the receiving tier with a known protocol event and confirm its fields in the Stream app.

### Splunk Add-on for Stream Forwarders (5238)

Reviewed pin `8.1.8` · Inspected listing `8.1.8` · `Splunk_TA_stream`

Related workflow: [splunk-stream-setup](../splunk-stream-setup/SKILL.md).

Input stanzas observed in defaults or specs, including internal tasks: `streamfwd`.

No view or panel files were found in the inspected archive.

Confirm the intended capture interface and enabled stream definitions. Verify protocol events reach the target index without duplicate capture.
