# Syslog, Web, And Proxy Add-ons Reference

## Profiles

| Selector | App directory | Splunkbase | Verified | Default transport |
| --- | --- | --- | --- | --- |
| `apache` | `Splunk_TA_apache` | `3186` | `3.0.0` | Local file / UF monitor |
| `nginx` | `Splunk_TA_nginx` | `3258` | `3.3.1` | Local file / UF monitor |
| `iis` | `Splunk_TA_microsoft-iis` | `3185` | `2.0.0` | Windows UF / IIS log files |
| `tomcat` | `Splunk_TA_tomcat` | `2911` | `4.0.4` | Local file / UF monitor; optional JMX input |
| `haproxy` | `Splunk_TA_haproxy` | `3135` | `2.0.0` | Local file / UF monitor |
| `squid` | `Splunk_TA_squid` | `2965` | `2.1.0` | SC4S/syslog handoff |
| `bluecoat` | `Splunk_TA_bluecoat-proxysg` | `2758` | `3.9.0` | SC4S/syslog handoff |
| `forcepoint` | `Splunk_TA_websense-cg` | `2966` | `1.1.0` | SC4S/syslog handoff |
| `checkpoint` | `Splunk_TA_checkpoint_log_exporter` | `5478` | `1.2.0` | SC4S/syslog handoff |
| `f5` | `Splunk_TA_f5-bigip` | `2680` | `7.0.0` | SC4S/syslog or package iControl/Telemetry inputs |
| `citrix` | `Splunk_TA_citrix-netscaler` | `2770` | `8.2.4` | SC4S/syslog or NITRO/IPFIX inputs |
| `infoblox` | `Splunk_TA_infoblox` | `2934` | `2.2.0` | SC4S/syslog handoff |

### Tomcat `10.5` and Enterprise `10.6` compatibility note

The repo-verified Tomcat package is `4.0.4`. Its Splunkbase release metadata
lists Enterprise `10.6` and Cloud `10.5`; its downloaded archive was inspected
to verify package identity and version. The shared installer still refuses
app `2911` before mutation when the selected release does not advertise the
target platform, and `--accept-unsupported-platform` remains the only override —
usable only when separately reviewed vendor evidence and the operator's exception
record explicitly cover that package and target.

## Guardrails

- Do not match broad generic source types such as `syslog`, `_json`,
  `httpevent`, or `access_combined` as product readiness. Use exact package
  source types or constrain by source/product.
- Keep transport ownership explicit in each rendered plan.
- Deploy search-time knowledge objects on the search tier and transport inputs
  on the collection owner: UF, HF/syslog, SC4S, or product-specific API input.

## Add-on package checks · December 2026

Use the reviewed pin for planning. The [December 18 archive inventory](../../docs/splunkbase-addon-archive-inventory-2026-12-18.json) describes the listing release. Confirm the installed build before using its inputs or views. Follow the [TA completion gate](../shared/ta_completion_gate.md) for ingest, dashboard visibility, macros and search results. Record the consuming workflow when no operational dashboard ships.

Check the [release differences](../../docs/addon-version-drift-review-2026-12-19.md) before migration. A static comparison does not qualify a new release.

### Splunk Add-on for F5 BIG-IP (2680)

Reviewed pin `7.0.0` · Inspected listing `7.0.1` · `Splunk_TA_f5-bigip`

Input stanzas observed in defaults or specs, including internal tasks: `f5_task`, `script`.

Shipped views and panels, including setup screens: `configuration`, `f5bigip_dasboard`, `inputs`.

Verify device identity and pool state for API collection and test syslog independently. Check the packaged dashboard against the selected index.

### Splunk Add-on for Symantec Blue Coat ProxySG (2758)

Reviewed pin `3.9.0` · Inspected listing `3.9.0` · `Splunk_TA_bluecoat-proxysg`

No input stanza types were identified in the scanned defaults or specs.

Shipped views and panels, including setup screens: `bluecoat_proxysg_monitoring_dashboard`.

Check a ProxySG request against the configured access-log format, client address, URL and action.

### Splunk Add-on for Citrix NetScaler (2770)

Reviewed pin `8.2.5` · Inspected listing `8.2.5` · `Splunk_TA_citrix-netscaler`

Input stanzas observed in defaults or specs, including internal tasks: `citrix_netscaler`.

Shipped views and panels, including setup screens: `configuration`, `inputs`.

Check a NetScaler appliance and selected virtual server against the API results. Verify syslog independently if selected.

### Splunk Add-on for Tomcat (2911)

Reviewed pin `4.0.4` · Inspected listing `4.0.4` · `Splunk_TA_tomcat`

Input stanzas observed in defaults or specs, including internal tasks: `tomcat`.

Shipped views and panels, including setup screens: `configuration`, `inputs`.

Compare selected Tomcat JVM observations with the intended instance. Verify access and application logs independently.

### Splunk Add-on for Infoblox (2934)

Reviewed pin `2.2.0` · Inspected listing `2.2.1` · `Splunk_TA_infoblox`

The held archive was unavailable for comparison. Verify its identity and obtain approval before use.

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Check selected DNS and DHCP events against the original Infoblox appliance, timestamp and client identity.

### Splunk Add-on for Squid Proxy (2965)

Reviewed pin `2.1.0` · Inspected listing `2.1.0` · `Splunk_TA_squid`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Match a Squid access record by request, result code and elapsed time.

### Splunk Add-on for Forcepoint Web Security (2966)

Reviewed pin `1.1.0` · Inspected listing `1.1.0` · `Splunk_TA_websense-cg`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify URL, policy and disposition against Forcepoint Web Security logs. Do not reuse Websense DLP parsing.

### Splunk Add-on for HAProxy (3135)

Reviewed pin `2.0.0` · Inspected listing `2.0.0` · `Splunk_TA_haproxy`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Compare a HAProxy request to its frontend, backend, status and timing fields.

### Splunk Add-on for Microsoft IIS (3185)

Reviewed pin `2.0.0` · Inspected listing `2.0.0` · `Splunk_TA_microsoft-iis`

Input stanzas observed in defaults or specs, including internal tasks: `powershell`.

Shipped views and panels, including setup screens: `microsoft_iis_dashboard`.

Verify IIS site and W3C header alignment, including status and client fields. Test any selected PowerShell collection separately.

### Splunk Add-on for Apache Web Server (3186)

Reviewed pin `3.0.0` · Inspected listing `3.0.0` · `Splunk_TA_apache`

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Check the selected Apache access and error logs independently, including custom log format and timestamp parsing.

### Splunk Add-on for NGINX (3258)

Reviewed pin `3.3.2` · Inspected listing `3.3.2` · `Splunk_TA_nginx`

Input stanzas observed in defaults or specs, including internal tasks: `nginx_status`.

Shipped views and panels, including setup screens: `inputs`.

Check access and error logs independently. For status collection, compare the endpoint counters to the same NGINX instance.

### Splunk Add-on for Check Point Log Exporter (5478)

Reviewed pin `1.2.0` · Inspected listing `1.2.1` · `Splunk_TA_checkpoint_log_exporter`

The held archive was unavailable for comparison. Verify its identity and obtain approval before use.

No input stanza types were identified in the scanned defaults or specs.

No view or panel files were found in the inspected archive.

Verify the Check Point exporter format and reconcile a firewall event by origin, action and rule.
