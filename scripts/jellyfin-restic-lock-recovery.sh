#!/usr/bin/env bash
set -Eeuo pipefail

readonly namespace="jellyfin"
readonly replication_source="jellyfin-config-backblaze"
readonly repository_secret="jellyfin-config-volsync-backblaze-secret"
readonly mover_job="volsync-src-jellyfin-config-backblaze"
# Verified in the running VolSync controller image: Restic 0.19.1.
readonly restic_image="quay.io/backube/volsync@sha256:bbc884d4fa108534260025bf1255a1010ebb6bb8dac9ba4f4a77f437ca7f8fbd"

kube_context="${KUBE_CONTEXT:-default}"
mode="${1:-}"
pod_name="jellyfin-restic-lock-${mode}-$(date -u +%Y%m%d%H%M%S)-$$"
pod_created=false

usage() {
	cat <<'EOF'
Usage:
  bash scripts/jellyfin-restic-lock-recovery.sh inspect
  bash scripts/jellyfin-restic-lock-recovery.sh unlock

Environment:
  KUBE_CONTEXT   Kubernetes context to use (default: default)

inspect creates a temporary pod to list and describe repository locks and
confirm snapshots are readable. It does not remove locks.

unlock performs the same inspection, then prompts for explicit confirmation
before running plain `restic unlock` (stale locks only). It refuses to run
while the Jellyfin VolSync source or mover Job is active.

The unlock mode must only be used after confirming no other Restic clients
are using this repository. It does not pause the ReplicationSource schedule.
EOF
}

fail() {
	printf 'ERROR: %s\n' "$*" >&2
	exit 1
}

if [[ $# -ne 1 ]]; then
	usage >&2
	exit 2
fi

case "$mode" in
inspect | unlock) ;;
-h | --help)
	usage
	exit 0
	;;
*)
	usage >&2
	exit 2
	;;
esac

for command_name in kubectl jq; do
	command -v "$command_name" >/dev/null 2>&1 || fail "required command not found: $command_name"
done

if [[ "$mode" == "unlock" && ! -t 0 ]]; then
	fail "unlock mode requires an interactive terminal"
fi

current_context="$(kubectl config current-context)"
[[ "$current_context" == "$kube_context" ]] ||
	fail "current context is '$current_context', expected '$kube_context'"

k() {
	kubectl --context "$kube_context" "$@"
}

assert_quiescent() {
	local source_json repository_ref syncing same_repository_sources jobs_json active_jobs pods_json active_pods

	source_json="$(k -n "$namespace" get replicationsources.volsync.backube "$replication_source" -o json)"
	repository_ref="$(jq -er '.spec.restic.repository' <<<"$source_json")"
	[[ "$repository_ref" == "$repository_secret" ]] ||
		fail "ReplicationSource repository Secret changed; expected '$repository_secret'"

	syncing="$(jq -r '[.status.conditions[]? | select(.type == "Synchronizing" and .status == "True")] | length' <<<"$source_json")"
	[[ "$syncing" == "0" ]] ||
		fail "ReplicationSource is still Synchronizing; wait for its mover to finish"

	same_repository_sources="$(
		k -n "$namespace" get replicationsources.volsync.backube -o json |
			jq -r --arg secret "$repository_secret" \
				'[.items[] | select(.spec.restic.repository == $secret) | .metadata.name] | join(" ")'
	)"
	[[ "$same_repository_sources" == "$replication_source" ]] ||
		fail "the repository Secret is referenced by multiple ReplicationSources in namespace '$namespace'"

	jobs_json="$(k -n "$namespace" get jobs -o json)"
	active_jobs="$(
		jq -r --arg name "$mover_job" \
			'[.items[] | select(.metadata.name == $name) | select((.status.active // 0) > 0)] | length' \
			<<<"$jobs_json"
	)"
	[[ "$active_jobs" == "0" ]] ||
		fail "VolSync mover Job '$mover_job' is active"

	pods_json="$(k -n "$namespace" get pods -l "job-name=$mover_job" -o json)"
	active_pods="$(
		jq -r '[.items[] | select(.status.phase != "Succeeded" and .status.phase != "Failed")] | length' \
			<<<"$pods_json"
	)"
	[[ "$active_pods" == "0" ]] ||
		fail "one or more VolSync mover pods are still active"

	printf 'Preflight passed: no active Jellyfin VolSync mover was found.\n'
}

cleanup() {
	if [[ "$pod_created" == "true" ]]; then
		k -n "$namespace" delete pod "$pod_name" --ignore-not-found --wait=true >/dev/null 2>&1 || true
	fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

assert_quiescent

printf 'Creating temporary Restic inspection pod %s in namespace %s.\n' "$pod_name" "$namespace"
k -n "$namespace" create -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: ${pod_name}
  namespace: ${namespace}
  labels:
    app.kubernetes.io/created-by: restic-lock-recovery
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    fsGroup: 1001
    fsGroupChangePolicy: OnRootMismatch
    runAsGroup: 1001
    runAsNonRoot: true
    runAsUser: 1001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: restic
      image: ${restic_image}
      imagePullPolicy: IfNotPresent
      command:
        - sleep
        - "3600"
      env:
        - name: RESTIC_REPOSITORY
          valueFrom:
            secretKeyRef:
              name: ${repository_secret}
              key: RESTIC_REPOSITORY
        - name: RESTIC_PASSWORD
          valueFrom:
            secretKeyRef:
              name: ${repository_secret}
              key: RESTIC_PASSWORD
        - name: RESTIC_PACK_SIZE
          valueFrom:
            secretKeyRef:
              name: ${repository_secret}
              key: RESTIC_PACK_SIZE
              optional: true
        - name: AWS_ACCESS_KEY_ID
          valueFrom:
            secretKeyRef:
              name: ${repository_secret}
              key: AWS_ACCESS_KEY_ID
              optional: true
        - name: AWS_SECRET_ACCESS_KEY
          valueFrom:
            secretKeyRef:
              name: ${repository_secret}
              key: AWS_SECRET_ACCESS_KEY
              optional: true
        - name: RESTIC_CACHE_DIR
          value: /tmp/restic-cache
      resources:
        requests:
          cpu: 10m
          memory: 64Mi
        limits:
          cpu: 100m
          memory: 512Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
EOF
pod_created=true

k -n "$namespace" wait --for=condition=Ready "pod/$pod_name" --timeout=90s >/dev/null

restic_version="$(k -n "$namespace" exec "$pod_name" -- restic version)"
printf 'Using %s\n' "$restic_version"
case "$restic_version" in
"restic 0.19.1"*) ;;
*) fail "unexpected Restic version in the helper image: $restic_version" ;;
esac

lock_ids="$(k -n "$namespace" exec "$pod_name" -- restic list locks -q)"
if [[ -z "$lock_ids" ]]; then
	printf 'No repository locks found.\n'
else
	printf 'Repository lock metadata:\n'
	while IFS= read -r lock_id; do
		[[ -n "$lock_id" ]] || continue
		printf '\nLock ID: %s\n' "$lock_id"
		k -n "$namespace" exec "$pod_name" -- restic cat lock "$lock_id" -q
	done <<<"$lock_ids"
fi

if [[ "$mode" == "inspect" ]]; then
	printf '\nInspection only; no repository locks were removed.\n'
	exit 0
fi

if [[ -z "$lock_ids" ]]; then
	printf '\nNothing to unlock. Checking that snapshots remain readable:\n'
	k -n "$namespace" exec "$pod_name" -- restic snapshots --latest 1 -q
	exit 0
fi

printf '\nThis does not pause the ReplicationSource schedule.\n'
printf 'Confirm the repository is quiesced and no other Restic client is using it.\n'
printf 'Type UNLOCK STALE JELLYFIN LOCKS to continue: '
read -r confirmation
[[ "$confirmation" == "UNLOCK STALE JELLYFIN LOCKS" ]] ||
	fail "confirmation did not match; no locks were removed"

# Recheck immediately before the repository write.
assert_quiescent

printf '\nRunning plain restic unlock (stale locks only; no --remove-all).\n'
k -n "$namespace" exec "$pod_name" -- restic unlock

remaining_locks="$(k -n "$namespace" exec "$pod_name" -- restic list locks -q)"
[[ -z "$remaining_locks" ]] ||
	fail "locks remain after unlock: $remaining_locks"

printf 'Lock list is clear. Confirming snapshots are readable:\n'
k -n "$namespace" exec "$pod_name" -- restic snapshots --latest 1 -q
printf 'Recovery verification passed.\n'
