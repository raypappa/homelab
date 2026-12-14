from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import Mock

from kubernetes.client.rest import ApiException

from scripts import health_check


class HealthCheckDiagnosticsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.terminated = SimpleNamespace(
            reason="Error",
            exit_code=1,
            message="backup command failed",
        )
        self.container_status = SimpleNamespace(
            name="restic",
            ready=False,
            restart_count=1,
            state=SimpleNamespace(
                waiting=SimpleNamespace(
                    reason="CrashLoopBackOff",
                    message="retrying after failure",
                ),
                terminated=None,
            ),
            last_state=SimpleNamespace(terminated=self.terminated),
        )
        self.pod = SimpleNamespace(
            metadata=SimpleNamespace(
                name="backup-pod",
                owner_references=[SimpleNamespace(kind="Job", name="backup")],
            ),
            status=SimpleNamespace(
                phase="Failed",
                reason="BackoffLimitExceeded",
                message="Job has reached the specified backoff limit",
                conditions=[
                    SimpleNamespace(
                        type="Ready",
                        status="False",
                        reason="ContainersNotReady",
                        message="containers with unready status: [restic]",
                    )
                ],
                init_container_statuses=[],
                container_statuses=[self.container_status],
            ),
        )

    def test_failed_pod_reports_state_and_redacted_previous_logs(self) -> None:
        api = Mock()
        api.read_namespaced_pod_log.return_value = repr(
            b"backup failed: password=hunter2\n"
            b"\x1b[2KAuthorization: Bearer abcdefghijklmnopqrstuvwxyz"
        )

        details = health_check._pod_diagnostic_details(
            cast(Any, api), "jellyfin", cast(Any, self.pod), health_check.LogBudget()
        )
        report = "\n".join(details)

        self.assertIn("phase=Failed owner=Job/backup", report)
        self.assertIn("BackoffLimitExceeded", report)
        self.assertIn("CrashLoopBackOff", report)
        self.assertIn("exitCode=1", report)
        self.assertIn("recent logs (previous container)", report)
        self.assertIn("password=[REDACTED]", report)
        self.assertNotIn("hunter2", report)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz", report)
        self.assertNotIn("\x1b", report)
        api.read_namespaced_pod_log.assert_called_once_with(
            name="backup-pod",
            namespace="jellyfin",
            container="restic",
            previous=True,
            tail_lines=health_check.MAX_LOG_LINES,
        )

    def test_forbidden_log_access_is_reported_without_raising(self) -> None:
        api = Mock()
        api.read_namespaced_pod_log.side_effect = ApiException(
            status=403,
            reason="Forbidden",
        )

        details = health_check._pod_diagnostic_details(
            cast(Any, api), "jellyfin", cast(Any, self.pod), health_check.LogBudget()
        )

        self.assertTrue(
            any("logs unavailable (HTTP 403 Forbidden)" in item for item in details)
        )

    def test_log_budget_limits_pod_log_requests(self) -> None:
        api = Mock()
        budget = health_check.LogBudget(remaining=0)

        details = health_check._pod_diagnostic_details(
            cast(Any, api), "jellyfin", cast(Any, self.pod), budget
        )

        self.assertIn("log excerpts omitted after 20 requests", details)
        api.read_namespaced_pod_log.assert_not_called()

    def test_argo_out_of_sync_includes_condition_and_resource(self) -> None:
        api = Mock()
        api.list_namespaced_custom_object.return_value = {
            "items": [
                {
                    "metadata": {"name": "jellyfin"},
                    "status": {
                        "sync": {"status": "OutOfSync"},
                        "health": {"status": "Healthy"},
                        "conditions": [
                            {
                                "type": "ComparisonError",
                                "message": "invalid config token=secret",
                            }
                        ],
                        "resources": [
                            {
                                "kind": "Deployment",
                                "namespace": "jellyfin",
                                "name": "jellyfin",
                                "status": "OutOfSync",
                                "health": {"status": "Healthy"},
                            },
                            {
                                "kind": "Service",
                                "namespace": "jellyfin",
                                "name": "healthy",
                                "status": "Synced",
                                "health": {"status": "Unknown"},
                            },
                        ],
                    },
                }
            ]
        }

        result = health_check.check_argo_apps(cast(Any, api), {})
        report = "\n".join(result.details)

        self.assertEqual(result.status, health_check.Status.FAIL)
        self.assertIn("condition ComparisonError", report)
        self.assertIn("Deployment/jellyfin/jellyfin: sync=OutOfSync", report)
        self.assertNotIn("Service/jellyfin/healthy", report)
        self.assertIn("token=[REDACTED]", report)
        self.assertNotIn("secret", report)

    def test_healthy_pod_does_not_fetch_logs(self) -> None:
        api = Mock()
        api.list_namespaced_pod.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(
                        name="jellyfin-0",
                        owner_references=[],
                    ),
                    status=SimpleNamespace(
                        phase="Running",
                        conditions=[SimpleNamespace(type="Ready", status="True")],
                        container_statuses=[
                            SimpleNamespace(
                                name="jellyfin",
                                ready=True,
                                restart_count=0,
                                state=SimpleNamespace(
                                    running=object(),
                                    waiting=None,
                                    terminated=None,
                                ),
                                last_state=None,
                            )
                        ],
                        init_container_statuses=[],
                    ),
                )
            ]
        )

        result = health_check.check_app_pods(
            cast(Any, api), {"jellyfin": {"destNamespace": "jellyfin"}}
        )

        self.assertEqual(result.status, health_check.Status.OK)
        api.read_namespaced_pod_log.assert_not_called()

    def test_failed_pod_from_scaled_down_replicaset_is_ignored(self) -> None:
        self.pod.metadata.owner_references = [
            SimpleNamespace(kind="ReplicaSet", name="old-rs", controller=True)
        ]
        api = Mock()
        api.list_namespaced_pod.return_value = SimpleNamespace(items=[self.pod])
        apps_api = Mock()
        apps_api.list_namespaced_replica_set.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="old-rs"),
                    spec=SimpleNamespace(replicas=0),
                )
            ]
        )

        result = health_check.check_app_pods(
            cast(Any, api),
            {"jellyfin": {"destNamespace": "jellyfin"}},
            apps_v1=cast(Any, apps_api),
        )

        self.assertEqual(result.status, health_check.Status.OK)
        self.assertIn(
            "jellyfin: ignored 1 Failed pod(s) owned by scaled-down ReplicaSet(s)",
            result.details,
        )
        api.read_namespaced_pod_log.assert_not_called()

    def test_failed_pod_from_active_replicaset_still_fails(self) -> None:
        self.pod.metadata.owner_references = [
            SimpleNamespace(kind="ReplicaSet", name="active-rs", controller=True)
        ]
        api = Mock()
        api.list_namespaced_pod.return_value = SimpleNamespace(items=[self.pod])
        apps_api = Mock()
        apps_api.list_namespaced_replica_set.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="active-rs"),
                    spec=SimpleNamespace(replicas=1),
                )
            ]
        )

        result = health_check.check_app_pods(
            cast(Any, api),
            {"jellyfin": {"destNamespace": "jellyfin"}},
            apps_v1=cast(Any, apps_api),
        )

        self.assertEqual(result.status, health_check.Status.FAIL)
        self.assertTrue(
            any("phase=Failed owner=ReplicaSet/active-rs" in d for d in result.details)
        )

    def test_replicaset_lookup_error_keeps_failed_pod_reportable(self) -> None:
        self.pod.metadata.owner_references = [
            SimpleNamespace(kind="ReplicaSet", name="old-rs", controller=True)
        ]
        api = Mock()
        api.list_namespaced_pod.return_value = SimpleNamespace(items=[self.pod])
        apps_api = Mock()
        apps_api.list_namespaced_replica_set.side_effect = ApiException(
            status=403,
            reason="Forbidden",
        )

        result = health_check.check_app_pods(
            cast(Any, api),
            {"jellyfin": {"destNamespace": "jellyfin"}},
            apps_v1=cast(Any, apps_api),
        )

        self.assertEqual(result.status, health_check.Status.FAIL)
        self.assertTrue(
            any("Failed pods remain reportable" in detail for detail in result.details)
        )
        self.assertTrue(
            any("phase=Failed owner=ReplicaSet/old-rs" in d for d in result.details)
        )


class HealthCheckEvaluationTests(unittest.TestCase):
    def test_report_failure_takes_precedence_over_warnings(self) -> None:
        report = health_check.Report(
            cluster_name="test",
            results=[
                health_check.CheckResult("warning", health_check.Status.WARN),
                health_check.CheckResult("failure", health_check.Status.FAIL),
            ],
        )

        self.assertEqual(report.overall, health_check.Status.FAIL)

    def test_report_is_skipped_when_all_checks_are_skipped(self) -> None:
        report = health_check.Report(
            cluster_name="test",
            results=[
                health_check.CheckResult("nodes", health_check.Status.SKIP),
                health_check.CheckResult("apps", health_check.Status.SKIP),
            ],
        )

        self.assertEqual(report.overall, health_check.Status.SKIP)

    def test_ready_schedulable_nodes_are_healthy(self) -> None:
        api = Mock()
        api.list_node.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="worker-1"),
                    status=SimpleNamespace(
                        conditions=[SimpleNamespace(type="Ready", status="True")]
                    ),
                    spec=SimpleNamespace(unschedulable=False),
                )
            ]
        )

        result = health_check.check_nodes(cast(Any, api))

        self.assertEqual(result.status, health_check.Status.OK)
        self.assertEqual(result.details, ["1 node(s) healthy"])

    def test_not_ready_node_fails_with_condition_status(self) -> None:
        api = Mock()
        api.list_node.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="worker-1"),
                    status=SimpleNamespace(
                        conditions=[SimpleNamespace(type="Ready", status="Unknown")]
                    ),
                    spec=SimpleNamespace(unschedulable=False),
                )
            ]
        )

        result = health_check.check_nodes(cast(Any, api))

        self.assertEqual(result.status, health_check.Status.FAIL)
        self.assertEqual(result.details, ["worker-1: NotReady (condition=Unknown)"])

    def test_ready_but_unschedulable_node_is_a_warning(self) -> None:
        api = Mock()
        api.list_node.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="worker-1"),
                    status=SimpleNamespace(
                        conditions=[SimpleNamespace(type="Ready", status="True")]
                    ),
                    spec=SimpleNamespace(unschedulable=True),
                )
            ]
        )

        result = health_check.check_nodes(cast(Any, api))

        self.assertEqual(result.status, health_check.Status.WARN)
        self.assertEqual(result.details, ["worker-1: Ready but Unschedulable"])

    def test_system_check_ignores_successfully_completed_pods(self) -> None:
        api = Mock()
        api.list_namespaced_pod.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="completed-job"),
                    status=SimpleNamespace(
                        phase="Succeeded",
                        conditions=[],
                        container_statuses=[],
                        init_container_statuses=[],
                    ),
                )
            ]
        )

        result = health_check.check_system_pods(cast(Any, api))

        self.assertEqual(result.status, health_check.Status.OK)
        self.assertEqual(result.details, ["All pods running in kube-system"])
        api.list_namespaced_pod.assert_called_once_with(namespace="kube-system")

    def test_system_check_fails_for_pending_pods(self) -> None:
        api = Mock()
        api.list_namespaced_pod.return_value = SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="system-pod-0", owner_references=[]),
                    status=SimpleNamespace(
                        phase="Pending",
                        reason=None,
                        message=None,
                        conditions=[],
                        container_statuses=[],
                        init_container_statuses=[],
                    ),
                )
            ]
        )

        result = health_check.check_system_pods(cast(Any, api))

        self.assertEqual(result.status, health_check.Status.FAIL)
        self.assertIn("kube-system/system-pod-0: phase=Pending", result.details)

    def test_argo_check_ignores_self_managing_apps(self) -> None:
        api = Mock()
        api.list_namespaced_custom_object.return_value = {
            "items": [
                {"metadata": {"name": "appset"}},
                {"metadata": {"name": "argocd"}},
                {
                    "metadata": {"name": "jellyfin"},
                    "status": {
                        "sync": {"status": "Synced"},
                        "health": {"status": "Healthy"},
                    },
                },
            ]
        }

        result = health_check.check_argo_apps(cast(Any, api), {})

        self.assertEqual(result.status, health_check.Status.OK)
        self.assertEqual(result.details, ["1 app(s) synced and healthy"])

    def test_app_config_check_warns_about_missing_required_fields(self) -> None:
        result = health_check.check_app_configs(
            {"jellyfin": {"appName": "jellyfin", "destNamespace": "media"}}
        )

        self.assertEqual(result.status, health_check.Status.WARN)
        self.assertEqual(
            result.details,
            ["jellyfin: missing fields: group, wave"],
        )


if __name__ == "__main__":
    unittest.main()
