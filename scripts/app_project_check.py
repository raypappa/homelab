#!/usr/bin/env python3
import fnmatch
import json
import pathlib
import sys
from typing import Any

import yaml


ROOT = pathlib.Path(__file__).resolve().parents[1]
APP_CONFIGS = ROOT / "kubernetes/main/apps"
APP_PROJECTS = ROOT / "kubernetes/main/bootstrap/argocd/base"
APPLICATION_SET = ROOT / "kubernetes/main/bootstrap/appset.yaml"


def load_app_configs(
    apps_dir: pathlib.Path,
) -> list[tuple[pathlib.Path, dict[str, Any]]]:
    configs = []
    for path in sorted(apps_dir.rglob("config.json")):
        with path.open() as file:
            configs.append((path, json.load(file)))
    return configs


def load_app_projects(projects_dir: pathlib.Path) -> dict[str, dict[str, Any]]:
    projects = {}
    project_paths = sorted(
        [*projects_dir.rglob("*.yaml"), *projects_dir.rglob("*.yml")]
    )
    for path in project_paths:
        with path.open() as file:
            for document in yaml.safe_load_all(file):
                if (
                    not isinstance(document, dict)
                    or document.get("kind") != "AppProject"
                ):
                    continue
                metadata = document.get("metadata", {})
                name = metadata.get("name") if isinstance(metadata, dict) else None
                if not isinstance(name, str) or not name:
                    raise ValueError(f"{path}: AppProject is missing metadata.name")
                if name in projects:
                    raise ValueError(
                        f"{path}: duplicate AppProject name {name!r} "
                        f"(also declared in {projects[name]['file']})"
                    )
                projects[name] = {"document": document, "file": path}
    return projects


def load_application_server(appset_path: pathlib.Path) -> str:
    with appset_path.open() as file:
        appset = yaml.safe_load(file)
    try:
        server = appset["spec"]["template"]["spec"]["destination"]["server"]
    except (KeyError, TypeError) as error:
        raise ValueError(
            f"{appset_path}: missing spec.template.spec.destination.server"
        ) from error
    if not isinstance(server, str) or not server:
        raise ValueError(
            f"{appset_path}: spec.template.spec.destination.server must be a string"
        )
    return server


def destination_is_allowed(destinations: Any, server: str, namespace: str) -> bool:
    if not isinstance(destinations, list):
        return False
    return any(
        isinstance(destination, dict)
        and isinstance(destination.get("server"), str)
        and isinstance(destination.get("namespace"), str)
        and fnmatch.fnmatchcase(server, destination["server"])
        and fnmatch.fnmatchcase(namespace, destination["namespace"])
        for destination in destinations
    )


def validate_app_projects(
    app_configs: list[tuple[pathlib.Path, dict[str, Any]]],
    app_projects: dict[str, dict[str, Any]],
    server: str,
) -> list[str]:
    errors = []
    for config_path, config in app_configs:
        app_name = config.get("appName", config_path.parent.name)
        project_name = config.get("project")
        namespace = config.get("destNamespace")
        if not isinstance(project_name, str) or not project_name:
            errors.append(f"{config_path}: app {app_name!r} is missing project")
            continue
        if not isinstance(namespace, str) or not namespace:
            errors.append(f"{config_path}: app {app_name!r} is missing destNamespace")
            continue
        project = app_projects.get(project_name)
        if project is None:
            errors.append(
                f"{config_path}: app {app_name!r} references unknown "
                f"AppProject {project_name!r}"
            )
            continue
        spec = project["document"].get("spec", {})
        destinations = spec.get("destinations") if isinstance(spec, dict) else None
        if not destination_is_allowed(destinations, server, namespace):
            errors.append(
                f"{config_path}: AppProject {project_name!r} does not allow "
                f"destination server {server!r}, namespace {namespace!r} "
                f"(declared in {project['file']})"
            )
    return errors


def main() -> int:
    try:
        app_configs = load_app_configs(APP_CONFIGS)
        app_projects = load_app_projects(APP_PROJECTS)
        server = load_application_server(APPLICATION_SET)
        errors = validate_app_projects(app_configs, app_projects, server)
    except (OSError, ValueError, json.JSONDecodeError, yaml.YAMLError) as error:
        print(f"AppProject destination check failed: {error}", file=sys.stderr)
        return 1

    if errors:
        print("AppProject destination check failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("All active app destinations are allowed by their AppProjects.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
