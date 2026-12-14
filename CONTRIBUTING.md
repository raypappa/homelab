# Contributing

## Kubernetes applications

Add Argo CD-managed applications under
`kubernetes/main/apps/<category>/<app>/`, with the app's `config.json` and
root `kustomization.yaml` alongside its Helm values.

Put standalone Kubernetes resource manifests in the app's `base/` directory
and give that directory its own `kustomization.yaml`. The root
`kustomization.yaml` should include `./base` in `resources` while composing any
Helm charts or other app-level resources. Keep chart values at the app root.

Do not hand-edit `wave` values in `config.json`; the dependency graph script
computes them from each app's `dependencies`.

Validate Kubernetes changes with:

```bash
kustomize build --enable-helm kubernetes/main/apps/<category>/<app>
```
