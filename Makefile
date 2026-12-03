CLUSTER       ?= groundstation
IMAGE         ?= telemetry-sim:dev
NS            ?= groundstation
SAT           ?= SAT-B
CHART_VERSION ?=

.PHONY: help dev lint test build cluster monitoring deploy up fault clear alerts grafana prometheus alertmanager down

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

dev: ## Create a virtualenv with dev dependencies
	python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

lint: ## Lint with ruff (activate the venv first)
	python -m ruff check .

test: ## Run unit tests (activate the venv first)
	python -m pytest

build: ## Build the container image
	docker build -t $(IMAGE) .

cluster: ## Create a local kind cluster
	kind create cluster --name $(CLUSTER) --config kind/kind-config.yaml

monitoring: ## Install kube-prometheus-stack (Prometheus, Alertmanager, Grafana)
	helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
	helm repo update
	helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
		--namespace monitoring --create-namespace \
		-f monitoring/kube-prometheus-stack-values.yaml \
		$(if $(CHART_VERSION),--version $(CHART_VERSION),) \
		--wait --timeout 10m

deploy: build ## Load the image into kind and deploy the app, alert rules and dashboard
	kind load docker-image $(IMAGE) --name $(CLUSTER)
	kubectl apply -f k8s/namespace.yaml
	kubectl apply -f k8s/app/
	kubectl apply -f k8s/monitoring/
	kubectl -n $(NS) rollout status deploy/telemetry-sim --timeout=120s
	kubectl -n $(NS) rollout status deploy/alert-sink --timeout=120s

up: cluster monitoring deploy ## Everything: cluster, monitoring stack, app

fault: ## Inject a link fault (make fault SAT=SAT-B)
	kubectl -n $(NS) exec deploy/telemetry-sim -- python -c "import urllib.request as u; print(u.urlopen(u.Request('http://localhost:8000/fault/degrade/$(SAT)', method='POST')).read().decode())"

clear: ## Clear all injected faults
	kubectl -n $(NS) exec deploy/telemetry-sim -- python -c "import urllib.request as u; print(u.urlopen(u.Request('http://localhost:8000/fault/clear', method='POST')).read().decode())"

alerts: ## Show alerts received by the webhook sink
	kubectl -n $(NS) logs deploy/alert-sink --tail=20

grafana: ## Port-forward Grafana to http://localhost:3000 (admin / admin)
	kubectl -n monitoring port-forward svc/kube-prometheus-stack-grafana 3000:80

prometheus: ## Port-forward Prometheus to http://localhost:9090
	kubectl -n monitoring port-forward svc/kube-prometheus-stack-prometheus 9090:9090

alertmanager: ## Port-forward Alertmanager to http://localhost:9093
	kubectl -n monitoring port-forward svc/kube-prometheus-stack-alertmanager 9093:9093

down: ## Delete the kind cluster
	kind delete cluster --name $(CLUSTER)
