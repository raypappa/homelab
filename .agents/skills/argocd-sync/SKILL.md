---
name: argocd-sync
description: Use when a user explicitly requests syncing named Argo CD Applications. Verify identity, scope, and the resulting sync and health states.
version: 0.1.0
author: Craig (raypappa), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [homelab, Argo CD, sync, deployment]
    related_skills: []
---

# Argo CD Sync

Treat a sync as a deployment, not as a read-only health check. An explicit request authorizes syncing only the named Applications; it does not authorize direct Kubernetes changes or syncing unrelated Applications.

## When to Use

- A user explicitly asks to sync one or more named Argo CD Applications.

## Prerequisites

- The Argo CD CLI or an approved Argo CD API/MCP integration is configured and authenticated.
- The authenticated identity has permission to sync the requested Applications. Do not expose, copy, or persist credentials.

## Procedure

1. Confirm the requested Application names and projects. Respect the user's explicit scope and the permissions of the authenticated identity. Do not sync the self-managing Argo CD Application or special-purpose projects unless specifically requested and permitted.
1. Confirm which identity the CLI/API integration is authenticated as. Use the current identity when the user authorizes it; do not silently switch identities or use an unauthenticated/core mode. If the user requires a particular identity, verify it before proceeding.
1. Check for an operation already in progress and review the Application's sync policy/options. A sync may change or prune resources according to that Application's configured policy; do not assume pruning is enabled or disabled globally.
1. Trigger sync only for the named Application(s), using their configured desired revision. Do not add force, prune, or override options unless explicitly requested.
1. Read back each Application's sync and health state after the operation. Report them separately; a successful sync request is not proof that reconciliation completed or that the Application is healthy.

## Permissions and Effects

- Sync applies the Application's configured desired state. The effect on live resources depends on that Application's configuration and the selected sync options.
- Do not use direct `kubectl apply`, elevated access, or a different Argo CD identity as a workaround for a denied sync. Report the permission or configuration blocker instead.
