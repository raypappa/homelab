# OpenCode guidance

## Repo-specific gotchas

- Ansible bootstraps hosts/K3s and Argo CD; afterward the ApplicationSet deploys apps under `kubernetes/main/apps/`.
- App `dependencies` determine ApplicationSet waves. `scripts/dependency_graph.py` rewrites `wave` values when app configs change; don't edit waves manually. See [CONTRIBUTING.md](CONTRIBUTING.md) for app conventions.
- The root pnpm package is tooling; the CDK app is under `cdk/` and Pulumi under `pulumi/`. Both currently define GitHub Actions OIDC resources, so confirm resource ownership and inspect `task cdk:diff` or `task pulumi:preview` before applying changes.
- Pulumi Cloudflare tunnel updates replace the complete tunnel config. Preserve ingress order, origin settings, and the catch-all; details are in [pulumi/README.md](pulumi/README.md).

## Setup and checks

- Python must satisfy `>=3.15,<3.16`; the CDK package pins Node `26.14.0` and pnpm `12.27.0`.
- `task configure` installs CDK dependencies, syncs the root uv workspace (including `pulumi`), and installs Ansible roles/collections.
- `task check` runs Ansible lint and `uv run pre-commit run -a`. For focused checks, use `uv run pre-commit run --files <paths...>`.
- For Ansible changes, `task ansible:diff` previews host changes without applying them.
- Kubernetes: `task build:kustomize` requires both `kustomize` and `helm` and enables Helm charts.
- Health-check tests: `uv run python -m unittest discover --start-directory tests --pattern "test_health_check.py" --verbose`.
- CDK: run `task cdk:test:unit`, then `task cdk:synth`; inspect changes with `task cdk:diff`.
- Pulumi tasks run in `pulumi/`; select the intended stack and review the full `task pulumi:preview` before `task pulumi:up`. `task pulumi:destroy` removes every resource in the selected stack.

## Working in this repo

- Use topic worktrees based on `origin/main`; don't commit or push directly to `main`. Stage only intended paths—never use `git add -A`.
