# Headscale Role

Manages the headscale coordination server and its ACL policy.

## Layout

- `tasks/main.yaml` — service install, config + policy deploy, Headscale user setup
- `templates/config.yaml.j2` — headscale server config (rendered to /etc/headscale/config.yaml)
- `files/policy.json` — Tailscale ACL policy (rendered to /etc/headscale/policy.json)
- `handlers/main.yml` — restart handler, fired on config or policy change

## Policy

The ACL policy at `files/policy.json` is the source of truth. It is
deployed to the headscale host as `/etc/headscale/policy.json` and
headscale is restarted when it changes. The server config template is
deployed to `/etc/headscale/config.yaml` and also triggers a restart when
changed. **Do not edit the policy live on the server** — it will be
overwritten on the next role run.

The `cdavis@stoneydavis.com` user can use Tailscale SSH as `root` to all
tagged devices and their own devices. This covers the homelab hosts, including
weasel (`tag:headscale`), without granting other users additional SSH access.

The current tag layout:

| Tag                    | Purpose                                                |
| ---------------------- | ------------------------------------------------------ |
| `tag:headscale`        | the headscale host itself (weasel)                     |
| `tag:home-assistant`   | Home Assistant Green Tailscale app; approved exit node |
| `tag:homelab-server`   | non-k8s homelab nodes (storage, ...)                   |
| `tag:k8s-controlplane` | k3s control plane nodes                                |
| `tag:k8s-agent`        | k3s agent nodes (panda)                                |
| `tag:k8s-service`      | services running on k8s (advertised via subnet routes) |
| `tag:ci`               | GitHub Action runners                                  |
| `tag:ssh-target`       | OpenSSH targets, including Home Assistant Green        |

## Home Assistant Green

The Tailscale app configuration is managed in Home Assistant, not by this
Ansible role. Keep its existing Headscale `login_server`, and set these app
options:

```yaml
advertise_tags:
  - tag:home-assistant
  - tag:ssh-target
advertise_exit_node: true
```

The existing ops-owned login is authorized by `tagOwners` to apply
`tag:home-assistant`. Once tagged, Headscale treats the node as a tagged
device rather than leaving it owned by a personal user. The `tag:ssh-target`
tag preserves the existing CI/OpenSSH access. `advertise_exit_node` makes
Green offer itself as an exit node; Headscale automatically approves those
routes only for nodes tagged `tag:home-assistant`.

Save and restart the app. Then verify `homeassistant` appears with both tags
and its exit-node routes are approved in Headscale. The Tailscale app sends
`advertise_tags` itself, so do not pair these settings with a pre-auth key
that already has the tags baked in. If the app must be reauthenticated, do so
through its UI; never store the key in this repository.

See the [Tailscale app configuration docs](https://github.com/hassio-addons/app-tailscale/blob/main/tailscale/DOCS.md).

## Pre-auth keys

Pre-auth keys are created and managed manually; Ansible does not create
them or store them in AWS Secrets Manager. Create a key on the Headscale
server for the intended user and tag, then supply it to `tailscale up`
manually on the node. For example, the migration steps below show how to
register a node with a `homelab`-owned key.

## Migration from `stoney@`-owned keys

The legacy fleet was registered with pre-auth keys owned by
`stoney@`. To migrate a node to the new `homelab@`-owned keys:

1. **On weasel**, mint a single-use pre-auth key for the new tag. `--single`
   is the default, so don't pass it; `--tags` bakes the tag into the
   registration so the client doesn't need `--advertise-tags`:

   ```bash
   KEY=$(headscale preauthkeys create -u homelab \
     --tags tag:homelab-server --expiration 8760h -o json \
     | jq -r .key)
   ```

1. **On the node**, re-register with the new key. **Do not pass
   `--advertise-tags`**: headscale already pinned the tag to the
   pre-auth key, and asking the client to advertise it again causes
   the registration to be rejected with "requested tags [...] are
   invalid or not permitted". The tag is set at the headscale
   layer; the client only sends the authkey:

   ```bash
   sudo tailscale up --login-server=https://headscale.<your-domain> \
     --authkey="$KEY"
   ```

1. **After all nodes have migrated**, expire the old stoney keys:

   ```bash
   for ID in $(headscale preauthkeys list -u stoney -o json | jq -r '.[].id'); do
     headscale preauthkeys expire -u stoney -i "$ID"
   done
   ```

1. The old nodes continue to work (they're already registered);
   only new registrations are blocked by expired keys.

## CI runner key

The GitHub Action's Tailscale step uses a `ci-node@`-owned pre-auth
key with `--tags tag:ci` baked in. The key must be marked
`--reusable` (multiple ephemeral runners may consume it) and live as
the `TAILSCALE_AUTHKEY` GitHub repository secret.

To rotate:

1. **On weasel**, mint a fresh CI key:

   ```bash
   headscale preauthkeys create -u ci-node \
     --tags tag:ci --expiration 8760h --reusable -o json
   ```

1. **In GitHub repo settings → Secrets**, replace `TAILSCALE_AUTHKEY`
   with the new value.

1. The next CI run re-registers as `ci-node@` with `tag:ci`. The
   `tailscale/github-action` correctly omits `--advertise-tags` when
   the auth key has tags baked in; the tag is set at the headscale
   layer.

**Important**: never pass `--advertise-tags` on the `tailscale up`
invocation when the pre-auth key already has `--tags`. headscale
returns "requested tags [...] are invalid or not permitted" in
that case even when the policy is correct.
