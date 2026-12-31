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

### Shared `/library` NFS mounts

Apps that need the existing shared `/library` tree should define a static NFS
CSI `PersistentVolume` and a namespaced `PersistentVolumeClaim` in the app's
`base/` directory, then mount the claim at `/library` with `existingClaim` in
the Helm values. See
`kubernetes/main/apps/downloads/prowlarr/base/library-pvc.yaml` and
`kubernetes/main/apps/downloads/prowlarr/values.yaml` for an example.

`PersistentVolume` is cluster-scoped. Add its exact name to
`kubernetes/main/bootstrap/argocd/base/workloads-project.yaml` under
`spec.clusterResourceWhitelist`; the `workloads` project intentionally allows
only named PVs. Do not add a wildcard PV permission.

The `nfs-ip` StorageClass dynamically provisions a per-claim subdirectory under
the NFS export. Use that for isolated directories; it does not expose the
existing shared `/library` root used by apps that exchange files under paths
such as `/library/downloads`.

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
