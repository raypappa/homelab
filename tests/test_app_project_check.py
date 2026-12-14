from __future__ import annotations

import pathlib
import unittest
from typing import Any

from scripts import app_project_check


class AppProjectCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config_path = pathlib.Path(
            "kubernetes/main/apps/selfhosted/example/config.json"
        )
        self.config = {
            "appName": "example",
            "project": "workloads",
            "destNamespace": "example",
        }
        self.projects: dict[str, dict[str, Any]] = {
            "workloads": {
                "document": {
                    "kind": "AppProject",
                    "metadata": {"name": "workloads"},
                    "spec": {
                        "destinations": [
                            {
                                "server": "https://kubernetes.default.svc",
                                "namespace": "example",
                            }
                        ]
                    },
                },
                "file": pathlib.Path("workloads-project.yaml"),
            }
        }

    def test_allowed_destination_passes(self) -> None:
        errors = app_project_check.validate_app_projects(
            [(self.config_path, self.config)],
            self.projects,
            "https://kubernetes.default.svc",
        )

        self.assertEqual(errors, [])

    def test_destination_wildcards_are_supported(self) -> None:
        self.projects["workloads"]["document"]["spec"]["destinations"] = [
            {"server": "*", "namespace": "selfhosted-*"}
        ]
        self.config["destNamespace"] = "selfhosted-example"

        errors = app_project_check.validate_app_projects(
            [(self.config_path, self.config)],
            self.projects,
            "https://kubernetes.default.svc",
        )

        self.assertEqual(errors, [])

    def test_missing_project_is_reported(self) -> None:
        del self.config["project"]

        errors = app_project_check.validate_app_projects(
            [(self.config_path, self.config)],
            self.projects,
            "https://kubernetes.default.svc",
        )

        self.assertEqual(len(errors), 1)
        self.assertIn("is missing project", errors[0])

    def test_disallowed_namespace_is_reported(self) -> None:
        self.config["destNamespace"] = "not-allowed"

        errors = app_project_check.validate_app_projects(
            [(self.config_path, self.config)],
            self.projects,
            "https://kubernetes.default.svc",
        )

        self.assertEqual(len(errors), 1)
        self.assertIn("does not allow destination", errors[0])
        self.assertIn("not-allowed", errors[0])

    def test_unknown_project_is_reported(self) -> None:
        self.config["project"] = "missing"

        errors = app_project_check.validate_app_projects(
            [(self.config_path, self.config)],
            self.projects,
            "https://kubernetes.default.svc",
        )

        self.assertEqual(len(errors), 1)
        self.assertIn("references unknown AppProject", errors[0])

    def test_repository_app_configs_are_allowed(self) -> None:
        errors = app_project_check.validate_app_projects(
            app_project_check.load_app_configs(app_project_check.APP_CONFIGS),
            app_project_check.load_app_projects(app_project_check.APP_PROJECTS),
            app_project_check.load_application_server(
                app_project_check.APPLICATION_SET
            ),
        )

        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
