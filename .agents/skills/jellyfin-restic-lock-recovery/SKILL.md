---
name: jellyfin-restic-lock-recovery
description: Use when investigating or explicitly recovering stale Restic locks for the homelab Jellyfin VolSync backup repository. Preserve backups by proving the repository is quiescent before removing locks.
version: 0.1.0
author: Craig (raypappa), Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [jellyfin, volsync, restic, backup, recovery]
    related_skills: [homelab-cluster-health]
---

# Jellyfin Restic Lock Recovery

## Stance

I treat a repository lock as evidence that a process may still be writing. An
old timestamp is a clue, not permission to delete it: Restic can consider a
lock from another host stale based on age alone. Before recovery, I establish
that every writer is stopped. If I cannot establish that, I stop and leave the
lock in place.

A VolSync job can save a snapshot and then fail during its `forget`/prune
phase. That is a failed mover operation, but it does not by itself mean the
snapshot or repository is corrupt. I do not delete snapshots, run `prune`, or
use `unlock --remove-all` to make the error disappear.

## Use This Skill When

- The user asks to investigate or recover locks for Jellyfin's VolSync Restic
  backup.
- A Jellyfin VolSync mover reports `repository is already locked`.

Do not use it to recover another application's repository, repair a damaged
repository, or perform cleanup as a side effect of a health check. Diagnosis
does not authorize unlocking; require explicit user approval before the
unlock phase.

## Target and Helper

- Namespace: `jellyfin`
- ReplicationSource: `jellyfin-config-backblaze`
- Mover Job: `volsync-src-jellyfin-config-backblaze`
- Repository credential Secret reference:
  `jellyfin-config-volsync-backblaze-secret`
- Helper: `scripts/jellyfin-restic-lock-recovery.sh`
- Verified helper image:
  `quay.io/backube/volsync@sha256:bbc884d4fa108534260025bf1255a1010ebb6bb8dac9ba4f4a77f437ca7f8fbd`
  (Restic 0.19.1)

The helper injects repository credentials through Kubernetes Secret
references. Never read, print, copy, or log secret values. If the deployed
VolSync image changes, verify the new image contains the expected Restic CLI
before changing the helper's pinned image or version check.

## Procedure

1. Confirm the intended Kubernetes context and the exact ReplicationSource.
   The helper defaults to context `default` and checks the source's repository
   Secret reference before proceeding.

1. Ensure the source is not `Synchronizing`, the mover Job has no active
   attempt, and no mover pod is Pending or Running. The helper checks these
   conditions before creating its temporary pod and again immediately before
   unlocking. If a check fails, wait; do not delete or restart the mover.

1. Run inspection only:

   ```bash
   bash scripts/jellyfin-restic-lock-recovery.sh inspect
   ```

   This creates a temporary, hardened pod using the verified VolSync image,
   lists lock IDs with `restic list locks`, and prints each lock's metadata
   with `restic cat lock`. It does not remove repository locks, but it does
   create and delete a temporary Kubernetes pod. Review the lock times,
   hostnames, and PIDs against current and recent mover pods. Do not treat
   timestamps alone as proof that no writer is active.

1. Before unlocking, establish that the repository is dedicated to this
   source and that no other Restic client is using it. The script does not
   pause the ReplicationSource schedule; choose a safe maintenance window.
   If there is any uncertainty about an active client, stop.

1. Only after the user explicitly authorizes recovery, run:

   ```bash
   bash scripts/jellyfin-restic-lock-recovery.sh unlock
   ```

   The script prints lock metadata again, rechecks Kubernetes quiescence, and
   requires the operator to type `UNLOCK STALE JELLYFIN LOCKS`. It runs plain
   `restic unlock`, which removes locks Restic considers stale; it does not
   pass `--remove-all` or delete lock objects directly. This affects every
   stale lock in that repository, not only the IDs previously observed, so
   repository exclusivity is a required precondition.

1. Confirm the helper reports no remaining locks and that
   `restic snapshots --latest 1` can read the repository. Then let the next
   scheduled VolSync backup run and verify the ReplicationSource reports a
   successful mover result and updated `lastSyncTime`.

1. If unlock fails, a lock remains, snapshots cannot be read, or the next
   backup fails, stop. Do not retry with `--remove-all`, manually delete
   backend objects, run `prune`, or trigger repeated backups. Report the exact
   error and ask before broader repository repair.

## Known Evidence and Limits

The observed failed mover attempts scanned about 30 GiB and saved snapshots,
then failed at `forget` because locks named former mover pods. The application
containers and VolSync controller also exited with `Unknown`/255 at the same
time, which is consistent with abrupt node/runtime interruption, but does not
prove a power outage. Keep this distinction explicit.

Restic's lock handling and inspection commands are documented at:

- <https://github.com/restic/restic/blob/master/doc/100_references.rst>
- <https://github.com/restic/restic/blob/master/doc/view_repository.rst>
