# Sources and Version Review

Reviewed 2026-12-02 (initial inventory 2026-08-13). Both
`https://helm.sao.splunkcloud.com` and `https://helm.galileo.ai` serve the
equivalent Splunk Agent Observability On-Premises (`galileo-stack`) Deployment
Portal; `/docs/...` paths require portal authentication (HTTP 401 when
unauthenticated).

Review these official pages and the entitled chart before each supported
release update:

- Installation methods (four methods; galileoctl UI required for first install, CLI as workstation/CI alternative): <https://helm.galileo.ai/docs/getting-started/installation/>
- Deployment process: <https://helm.galileo.ai/docs/deployment/deployment-guide/>
- Umbrella chart and CRD controls: <https://helm.galileo.ai/docs/deployment/galileo-stack/>
- Configuration: <https://helm.galileo.ai/docs/guides/configuration/>
- galileoctl: <https://helm.galileo.ai/docs/guides/galileoctl/>
- Air-gap: <https://helm.galileo.ai/docs/deployment/airgapped-deployment/>
- Operations: <https://helm.galileo.ai/docs/post-deployment/overview/>
- Upgrades and ongoing operations: <https://helm.galileo.ai/docs/post-deployment/upgrades-ongoing-operations/>
- Agent Skills specification: <https://agentskills.io/specification>
- Helm chart hooks: <https://helm.sh/docs/topics/charts_hooks/>
- Helm CRDs: <https://helm.sh/docs/chart_best_practices/custom_resource_definitions/>

The documentation currently contains conflicting examples for Kubernetes
floors (1.24 / 1.25 / 1.27 vs current SAO On-Prem docs specifying 1.32 or
higher — preserve `max(floor, Chart.yaml kubeVersion)`), release names,
timeouts, optional-service ownership, component counts, node-pool layouts
(3-pool vs 4-pool adding `galileo-node-type=galileo-data` for ClickHouse 1
shard / 2 replicas across separate failure zones with x86 AVX2 and backup
sidecar overhead, or optional ClickHouse Cloud mode), core fixed workloads
(ClickHouse Keeper 3 pods, RabbitMQ 3 pods, monitoring/operator overhead),
`Forecast` Tokenomics runner on `galileo-runner`, Wizard GPU baselines (NVIDIA
driver R580+, 324 GiB pod memory limit, `>= 2` replicas HA), storage/external
service baselines (SSD dynamic provisioning 200 MiB/s sustained write, HDD
unsupported, PostgreSQL 16 2 vCPU / 4 GB, Redis 6+ HA non-cluster 1 GB),
object-storage bucket count (4 buckets in SAO sizing guide vs 5 in legacy
Galileo docs), embedded-service production support, storage-provider support,
monitoring components, sizing, and DR. Do not resolve a conflict by guessing.
The pinned chart plus written Galileo/CSE direction is the release-specific
authority.
