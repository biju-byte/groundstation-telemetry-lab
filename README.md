# Ground Station Telemetry Lab

[![CI](https://github.com/biju-byte/groundstation-telemetry-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/biju-byte/groundstation-telemetry-lab/actions/workflows/ci.yml)

A small, self-contained DevOps lab that shows how to **build, ship, deploy and monitor** a containerized
service on Kubernetes. The sample application simulates satellite downlink telemetry (SNR, battery
voltage, packet counts and errors) so the monitoring and alerting pipeline has something realistic to watch.

Everything runs locally on [kind](https://kind.sigs.k8s.io/) and the whole workflow is automated.

## What this demonstrates

- **CI/CD** with GitHub Actions: lint, unit tests, manifest validation, image build, vulnerability scan
  (Trivy), push to GHCR, and an end-to-end smoke test on a throwaway kind cluster. A `Jenkinsfile` with
  the equivalent core stages is included as an alternative.
- **Containers:** small non-root image, pinned dependencies, `.dockerignore`.
- **Kubernetes:** probes, resource requests/limits, hardened `securityContext`
  (non-root, read-only root filesystem, dropped capabilities, seccomp).
- **Observability:** Prometheus metrics, `ServiceMonitor`, alerting and recording rules, Alertmanager
  routing to a webhook receiver, and a provisioned Grafana dashboard (kube-prometheus-stack).
- **Infrastructure as code:** the cluster, monitoring stack, alert rules and dashboard are all declared in
  version-controlled files and brought up with one command.

## Architecture

```mermaid
flowchart LR
    subgraph ns_gs["namespace: groundstation"]
        SIM["telemetry-sim<br/>(FastAPI, /metrics)"]
        SINK["alert-sink<br/>(webhook receiver)"]
    end
    subgraph ns_mon["namespace: monitoring"]
        PROM["Prometheus"]
        AM["Alertmanager"]
        GRAF["Grafana"]
    end
    PROM -- "scrapes (ServiceMonitor)" --> SIM
    PROM -- "firing alerts" --> AM
    AM -- "webhook" --> SINK
    GRAF -- "queries" --> PROM
```

CI/CD flow:

```mermaid
flowchart LR
    A["push / PR"] --> B["lint + tests"]
    A --> C["validate manifests"]
    B --> D["build image + Trivy scan"]
    C --> D
    B --> E["kind e2e smoke test"]
    C --> E
    D -- "main only" --> F["push to GHCR"]
```

## Prerequisites

Docker, [kind](https://kind.sigs.k8s.io/), `kubectl`, [Helm](https://helm.sh/), `make`, and Python 3.12
(only for running tests locally).

## Quick start

```bash
make up          # kind cluster + kube-prometheus-stack + the app, alert rules and dashboard
make help        # list all targets
```

Open the UIs (each command blocks, so use separate terminals):

```bash
make grafana       # http://localhost:3000  (admin / admin), dashboard "Ground Station Telemetry"
make prometheus    # http://localhost:9090  -> Alerts
make alertmanager  # http://localhost:9093
```

## Demo: trigger an alert end to end

```bash
make fault SAT=SAT-B     # degrade the downlink of SAT-B
```

1. In Grafana, the SNR of `SAT-B` drops from about 18 dB to about 3 dB.
2. After about a minute, Prometheus shows `TelemetryLinkSNRLow` (critical) and
   `TelemetryPacketErrorRateHigh` (warning) as firing.
3. Alertmanager groups and routes them to the webhook receiver. Check with:
   ```bash
   make alerts
   ```
4. Remove the fault and watch the alerts resolve:
   ```bash
   make clear
   ```
### Screenshots

**Healthy baseline**
![Grafana dashboard, no fault](docs/img/grafana-nofault.png)

**After `make fault`: SAT-B downlink degrades**
![Grafana dashboard with fault](docs/img/grafana-withfault.png)

**Prometheus: SNR per satellite**
![Prometheus SNR graph](docs/img/prometheus.png)

**Alertmanager: grouped alerts routed to the webhook receiver**
![Alertmanager alerts](docs/img/alerts.png)

## Local development

```bash
make dev && source .venv/bin/activate
make lint
make test
uvicorn app.main:app --reload     # http://localhost:8000/telemetry and /metrics
```

## Repository layout

```
app/                     FastAPI telemetry simulator + alert webhook sink
tests/                   pytest unit tests
Dockerfile               non-root container image
k8s/namespace.yaml       namespace
k8s/app/                 Deployments and Services
k8s/monitoring/          ServiceMonitor, PrometheusRule, Grafana dashboard
monitoring/              Helm values for kube-prometheus-stack (incl. Alertmanager routing)
kind/                    local cluster definition
.github/workflows/       CI pipeline
Jenkinsfile              alternative Jenkins pipeline
Makefile                 one-command workflows
```

## Alerts

| Alert | Condition | Severity |
|-------|-----------|----------|
| `TelemetryLinkSNRLow` | SNR < 8 dB for 1 min | critical |
| `TelemetryPacketErrorRateHigh` | more than 5% packet errors over 2 min, for 1 min | warning |
| `TelemetrySimulatorDown` | scrape target down for 1 min | critical |

## Design notes

- **One replica for `telemetry-sim`:** the injected fault state lives in the pod's memory. This is a
  simulator, not a production service.
- **Own webhook sink instead of Slack/e-mail:** the lab works without any credentials. To use a real
  channel, replace the receiver in `monitoring/kube-prometheus-stack-values.yaml`.
- **CRD-based resources are applied after the monitoring stack:** `ServiceMonitor` and `PrometheusRule`
  need the Prometheus Operator CRDs, so `make up` installs the stack first. The CI smoke test therefore
  deploys only the app.
- **Trivy runs in report-only mode:** set `exit-code: "1"` in `.github/workflows/ci.yml` to turn the scan
  into a gate.
- **Reproducibility:** pin the chart with `make monitoring CHART_VERSION=<version>`. Dependabot keeps
  Python packages, the base image and GitHub Actions up to date.
- **Grafana password** is a demo value. Do not reuse this configuration outside a local lab.

## Ideas for extension

- Provision the cluster with Terraform (for example on a cloud provider) instead of kind.
- GitOps deployment with Argo CD or Flux.
- Package the app as a Helm chart.
- Add Loki for logs and OpenTelemetry tracing.
- Add SLO-based alerts (burn rate) and an Alertmanager receiver for Slack or e-mail.

## License

MIT, see [LICENSE](LICENSE).
