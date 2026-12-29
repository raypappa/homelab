# onepasswordSDK

<!-- spell-checker: disable -->

The connect server with external-secrets is deprecated. As such this is moving towards the sdk method using service tokens.

The `onepassword-connect` `ClusterSecretStore` uses the 1Password SDK provider and a service-account token; it does not connect to a Connect server. Its read cache is enabled for one hour (up to 256 values). The active `ExternalSecret` resources continue to refresh every 24 hours. Cache entries are in-memory and may delay observing a rotated 1Password value by up to the cache TTL in addition to the ExternalSecret refresh interval.

## Deployment

```shell
op.exe read "op://Homelab/2hjc2nmfmurqbjsuzk6i4whelm/credential" > .token
kubectl create -n external-secrets secret generic onepassword-connect-token-homelab --from-file=token=.token

```

TODO: Securely store this in the repository to enable bootstrapping the cluster.
