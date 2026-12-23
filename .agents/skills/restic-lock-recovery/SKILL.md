---
name: restic-lock-recovery
description: Use when diagnosing or explicitly recovering stale locks in a Restic repository. Identify the repository and every possible writer before removing stale locks; preserve backup data and stop when ownership is ambiguous.
version: 0.3.0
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
   all writers have stopped. A retrying Job with `active: 0` can start another
   attempt, so it is not quiescent until it is suspended or terminal.
1. Inspect lock IDs with `restic list locks -q`. Inspect each candidate with
   `restic cat lock <lock-id>` and compare its time, host, PID, and UID/GID
   with the owner workload and available logs.
1. A timestamp alone is not proof of staleness. Restic considers locks older
   than 30 minutes stale. A lock created by a recently terminated mover may be
   less than 30 minutes old; plain `restic unlock` can remove older stale locks
   and leave this fresh lock behind. Do not force-remove it. Confirm quiescence
   independently, let the lock age, then run plain `restic unlock` again.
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

Only after the user authorizes recovery and all repository clients are
accounted for. If the mover is actively retrying and the user explicitly
authorizes interruption, the helper can suspend its generated Job and wait for
the mover Pod to stop. Suspending may interrupt a backup and leave a fresh
lock. With the helper's suspend option, the Job is resumed only after lock
cleanup succeeds and the latest snapshot is readable; any failure leaves it
suspended.

```bash
bash scripts/restic-lock-recovery.sh unlock --source <namespace>/<source> \
  --suspend-mover --wait-for-stale-locks
```

The script asks for explicit confirmation before suspending Jobs and a second
confirmation before unlocking. It verifies the target Job remains suspended,
has no active count, and its mover Pods are terminal before accessing the
repository. It also checks the ReplicationSource identity and Secret reference
again before each repository write. Suspending a Job does not pause the
ReplicationSource schedule.

The script runs plain `restic unlock`, which removes only locks Restic considers
stale; it never passes `--remove-all` or deletes backend objects directly.
Plain `unlock` can remove *all* stale locks in the repository, not only the IDs
shown during inspection, so repository exclusivity is a required precondition.
If the terminated mover left a fresh lock, the first unlock may remove older
locks and leave the fresh one. With `--wait-for-stale-locks`, the helper waits
up to 30 minutes, rechecks that the mover is still quiescent, then runs plain
unlock at most once more. Without that option, it stops and tells the operator
to retry after the lock is at least 30 minutes old. It never uses force unlock.

After unlock, the helper verifies that no locks remain and that
`restic snapshots --latest 1` can read the repository. When `--suspend-mover`
was used, it then rechecks quiescence and resumes the non-terminal owner-linked
Restic Jobs suspended for recovery. If no locks were present initially, it
still verifies the latest snapshot before resuming. If unlock, lock-list
verification, snapshot verification, or a guard fails, it leaves those Jobs
suspended. Confirm the orchestrator reports success and an updated last-sync
time after the resumed run.

If unlock fails, locks remain after the one permitted stale-lock retry, snapshots
cannot be read, or the next backup fails, stop. Do not retry with
`--remove-all`, run `prune`, or manually remove repository objects. Report the
exact error and ask before broader repair.

## References

- [Restic lock design](https://github.com/restic/restic/blob/master/doc/100_references.rst)
- [Restic repository inspection](https://github.com/restic/restic/blob/master/doc/view_repository.rst)
