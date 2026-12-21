# Home Assistant certificate

The cert-manager app issues `homeassistant.internal.stoneydavis.com` and pushes
the TLS Secret into the `homeassistant-internal-stoneydavis-com-tls` item in the
Homelab 1Password vault.

The Ansible inventory host `homeassistant.stoneydavis.org:2224` is the official
Terminal & SSH app on the Headscale tailnet, not the Home Assistant OS host
shell. The app maps `/ssl` read/write and supports SFTP. Add `python3` to the
app's `apks` option so Ansible modules can run, and authorize the existing
Ansible runner public key. The runner's private key stays outside Kubernetes.
See the [Terminal & SSH app docs](https://github.com/home-assistant/app-ssh/blob/main/ssh/DOCS.md).

Ansible's `copy` module installs the concealed `fullchain.pem` and `privkey.pem`
fields to:

- `/ssl/homeassistant-internal-fullchain.pem` (mode `0644`)
- `/ssl/homeassistant-internal-privkey.pem` (mode `0600`)

The copy tasks are idempotent and notify a handler to restart Core only when
either file changes. The regular scheduled Ansible deployment syncs the
material weekly.

After the first sync, configure **Settings → System → Network → HTTP server**
in Home Assistant to use the paths above. Saving those settings restarts
Home Assistant. The DNS name `homeassistant.internal.stoneydavis.com` must
resolve to Green for HTTPS clients; update client URLs to this name and the
configured HTTPS port.

The documented Home Assistant Core and Supervisor APIs do not expose a
general-purpose endpoint for writing arbitrary files into `/ssl`. Supervisor
host/OS endpoints are specific operations (the SSH API, for example, manages
authorized keys only), and the Core File upload integration is a building block
for other integrations rather than a general file-transfer API. See the
[Supervisor API reference](https://developers.home-assistant.io/docs/api/supervisor/endpoints),
[host and OS endpoint reference](https://contributors.home-assistant.io/apps/supervisor-api/host),
and [File upload integration](https://www.home-assistant.io/integrations/file_upload/).
The SSH app with a normal Ansible host and `copy` module is used here instead.
