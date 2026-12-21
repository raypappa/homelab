#!/usr/bin/env python3
"""Refresh vendored Grafana.com dashboards when their published revisions change."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DIR = ROOT / "kubernetes/main/apps/monitoring/grafana/dashboard/vendor"
DASHBOARDS = {
    12132: "12132-node-exporter-full.json",
    15398: "15398-kubernetes-monitor.json",
    2842: "2842-ceph-cluster.json",
}
PROMETHEUS_INPUT = {
    "name": "DS_PROMETHEUS",
    "label": "Prometheus",
    "description": "",
    "type": "datasource",
    "pluginId": "prometheus",
    "pluginName": "Prometheus",
}
TEXT_FIXES = {
    "Avali\u0061ble": "Available",
    "Memory Comm\u0069ted": "Memory Committed",
    "mmap\u0065d": "mapped",
    "conti\u0067ious": "contiguous",
    "commi\u0074ed": "committed",
    "Syn\u0063ronized": "Synchronized",
    "wa\u0074ing": "waiting",
    "Oct\u0065cts": "Octets",
    "Di\u006eamic": "Dynamic",
}


def fetch_json(url: str) -> dict:
    with urlopen(url, timeout=30) as response:
        return json.load(response)


def normalize_dashboard(value):
    """Keep local compatibility fixes applied to each upstream dashboard revision."""
    if isinstance(value, dict):
        return {key: normalize_dashboard(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_dashboard(item) for item in value]
    if isinstance(value, str):
        for old, new in TEXT_FIXES.items():
            value = value.replace(old, new)
        return value.replace("$node:$port", "$node")
    return value


def normalize_node_exporter_variables(dashboard: dict) -> None:
    variables = dashboard.get("templating", {}).get("list", [])
    dashboard["templating"]["list"] = [
        variable for variable in variables if variable.get("name") != "port"
    ]
    for variable in dashboard["templating"]["list"]:
        if variable.get("name") == "node":
            # The cluster's node-exporter ServiceMonitor uses the Kubernetes
            # node name as `instance`, not host:port.
            variable.pop("regex", None)


def main() -> None:
    for dashboard_id, filename in DASHBOARDS.items():
        metadata = fetch_json(f"https://grafana.com/api/dashboards/{dashboard_id}")
        dashboard = normalize_dashboard(
            fetch_json(
                f"https://grafana.com/api/dashboards/{dashboard_id}/revisions/"
                f"{metadata['revision']}/download"
            )
        )
        if metadata.get("statusCode") != "active":
            raise RuntimeError(f"Grafana dashboard {dashboard_id} is not active")
        if dashboard_id == 12132:
            normalize_node_exporter_variables(dashboard)

        # Keep provenance/revision metadata next to the Grafana.com ID. This is
        # intentionally ignored by Grafana when importing dashboard JSON.
        with_revision = {}
        for key, value in dashboard.items():
            with_revision[key] = value
            if key == "gnetId":
                with_revision["x-dashboard-revision"] = metadata["revision"]
        dashboard = with_revision

        # All three dashboards use this input for Prometheus. Some upstream JSON
        # omits __inputs, so make the operator's datasource mapping consistent.
        inputs = dashboard.setdefault("__inputs", [])
        if not any(item.get("name") == PROMETHEUS_INPUT["name"] for item in inputs):
            inputs.append(PROMETHEUS_INPUT)

        path = DASHBOARD_DIR / filename
        path.write_text(json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n")
        print(
            f"Updated Grafana dashboard {dashboard_id} to revision {metadata['revision']}"
        )


if __name__ == "__main__":
    main()
