---
name: restic-lock-recovery
description: Use when diagnosing or explicitly recovering stale locks in a Restic repository. Identify the repository and every possible writer before removing stale locks; preserve backup data and stop when ownership is ambiguous.
version: 0.2.0
author: Craig (raypappa), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [restic, backups, lock, recovery]
    related_skills: [homelab-cluster-health]
---

# Restic Lock Recovery

## Stance

I treat a repository lock as evidence that some process may still be writing.
An old timestamp is a clue, not permission to remove it: Restic can consider a
lock from another host stale based on age alone. Before recovery, I establish
which repository the lock belongs to and account for every possible writer. If
I cannot establish that the repository is quiescent, I stop and leave the
locks in place.

I also separate backup success from maintenance success. A backup can save a
snapshot and then fail during `forget` or `prune`; that is a failed job, but it
does not by itself mean the snapshot or repository is corrupt. I do not delete
snapshots, run `prune`, or use `unlock --remove-all` to make the error
disappear.

## When to Use

- The user asks to investigate a Restic lock error.
- The user explicitly asks to remove stale locks from a Restic repository.

Diagnosis does not authorize unlocking. Require explicit user approval before
the unlock phase. Do not use this workflow as a side effect of a health check,
and do not improvise recovery for a damaged repository.

## Locate the Repository and Its Writers

1. Establish the exact repository and backup orchestrator from the failing
   command, container, job, or controller. Never infer the repository from a
   pod name alone.
1. Locate every configured writer to that repository: scheduled jobs, retries,
   manual jobs, other hosts, and any separate application using the same
   repository credentials. If repository identity or ownership is ambiguous,
   stop and ask.
1. If the workload is Kubernetes/VolSync, inspect the `ReplicationSource`,
   its repository Secret reference, owner-linked Jobs and Pods, and the
   VolSync controller's `--restic-container-image` setting. Select a single
   Restic source explicitly if discovery returns more than one candidate.
1. Do not read, print, copy, or log credential values. Use Kubernetes Secret
   references when launching a helper container.

## Inspect Before Changing State

1. Confirm no active backup, restore, `forget`, `prune`, or other Restic
   process is using the repository. Check both controller status and actual
   active jobs/pods; a failed health check or a failed Job alone does not prove
   all writers have stopped.
1. Inspect lock IDs with `restic list locks -q`. Inspect each candidate with
   `restic cat lock <lock-id>` and compare its time, host, PID, and UID/GID
   with the owner workload and available logs.
1. A timestamp alone is not proof of staleness. Restic's stale-lock logic
   considers locks older than 30 minutes stale; for locks created on a
   different host, that age check may not be able to verify whether the
   original process is still alive. Confirm quiescence independently.
1. Report uncertainty rather than automatically clearing a lock.

## Kubernetes/VolSync Helper

The in-repo helper automates Kubernetes VolSync `ReplicationSource` objects
that use Restic. It is not a universal runner for host, Docker, systemd, or
other non-VolSync Restic clients; for those, map the same repository and writer
checks in the correct environment instead of guessing.

```bash
bash scripts/restic-lock-recovery.sh inspect
bash scripts/restic-lock-recovery.sh inspect --source <namespace>/<source>
```

The helper looks across VolSync Restic sources. It selects a unique
lock-failing candidate when possible; if selection is ambiguous, pass
`--source namespace/name`. It finds the repository Secret from the source,
follows owner references to its mover Jobs/Pods, and discovers the Restic
image from the VolSync controller. If the image cannot be determined
unambiguously, pass `--image` explicitly. The helper verifies `restic version`
before accessing the repository.

Even `inspect` creates and deletes a temporary Kubernetes Pod. It injects
Secret data via `envFrom` without displaying values. Explain this cluster
effect before running it.

## Explicit Stale-Lock Removal

Only after the user authorizes recovery, the source is quiescent, and all
repository clients are accounted for:

```bash
bash scripts/restic-lock-recovery.sh unlock --source <namespace>/<source>
```

The script repeats its preflight, prints the lock metadata, and asks for an
interactive confirmation. It then runs plain `restic unlock`, which removes
locks Restic considers stale; it does not pass `--remove-all` or delete
backend objects directly. Plain `unlock` can remove *all* stale locks in the
repository, not only the IDs shown during inspection, so repository
exclusivity is a required precondition. The helper does not pause the
ReplicationSource schedule; choose a safe maintenance window.

After unlock, verify that no locks remain and that `restic snapshots --latest 1` can read the repository. Then let the normal scheduled backup run and
confirm the orchestrator reports success and an updated last-sync time.

If unlock fails, a lock remains, snapshots cannot be read, or the next backup
fails, stop. Do not retry with `--remove-all`, run `prune`, or manually remove
repository objects. Report the exact error and ask before broader repair.

## References

- [Restic lock design](https://github.com/restic/restic/blob/master/doc/100_references.rst)
- [Restic repository inspection](https://github.com/restic/restic/blob/master/doc/view_repository.rst)
