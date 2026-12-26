# Enterprise 10.6 and 10.9 certificate and secret changes

Enterprise 10.6 and 10.9 support `$8$` encrypted configuration values. Existing
`$7$` values remain readable; conversion occurs only when an operator runs the
Splunk re-encryption commands (`splunk reencrypt secrets`,
`splunk reencrypt shcluster-secrets`). For inter-Splunk TLS, keep TLS 1.2 or
1.3 and review public CA certificates for Client Authentication EKU removal.
Replace public certificates containing both Server Authentication and Client
Authentication EKUs before March 1, 2027.

Enterprise 10.9 also introduces S2S application-layer authentication
(`s2sAuthMode` in `inputs.conf` and `outputs.conf`, defaulting to `audit`).
Splunk explicitly notes that this handshake does not authenticate peer identity
or prove software authenticity — TLS certificate validation and mTLS remain the
required mechanism for forwarder/indexer identity verification. These platform
changes do not qualify any app or package for Enterprise 10.6 or 10.9
compatibility.
