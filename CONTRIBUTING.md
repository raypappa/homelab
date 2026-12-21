# Contributing

## Kubernetes applications

Add Argo CD-managed applications under
`kubernetes/main/apps/<category>/<app>/`, with the app's `config.json` and
root `kustomization.yaml` alongside its Helm values.

Put standalone Kubernetes resource manifests in the app's `base/` directory.
List each manifest from the app's root `kustomization.yaml` using paths such as
`./base/resource.yaml`, alongside any Helm charts or other app-level resources.
Keep chart values at the app root.

When adding an application namespace, ensure its Argo CD `AppProject` allows
that namespace in `spec.destinations`. If the ApplicationSet creates the
namespace, also allow the named `Namespace` resource in
`spec.clusterResourceWhitelist`. For apps in the `platform` project, update
`kubernetes/main/bootstrap/argocd/base/platform-project.yaml`.

Do not hand-edit `wave` values in `config.json`; the dependency graph script
computes them from each app's `dependencies`.

For internal DNS, annotate the app's Service or Ingress for External-DNS.
External-DNS watches those resources, so consumers do not need an
`external-dns` app dependency.

Validate Kubernetes changes with:

```bash
kustomize build --enable-helm kubernetes/main/apps/<category>/<app>
```

## Repository tooling

Tool entries in `mise.toml` use `[tools.<name>]` tables; follow that form when
adding tools. If typos flags a valid term, add it to `.typos.toml` under
`[default.extend-words]` or `[default.extend-identifiers]`, as appropriate.
