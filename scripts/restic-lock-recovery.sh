#!/usr/bin/env bash
set -Eeuo pipefail

readonly source_api="replicationsources.volsync.backube"

kube_context="${KUBE_CONTEXT:-}"
source_ref=""
image_override=""
suspend_mover=false
wait_for_stale_locks=false
mover_suspended=false
suspended_job_names=()
mode="${1:-}"
pod_created=false
pod_name=""

usage() {
	cat <<'EOF'
Usage:
  bash scripts/restic-lock-recovery.sh inspect [--source namespace/name] [--image IMAGE]
  bash scripts/restic-lock-recovery.sh unlock  [--source namespace/name] [--image IMAGE]
       [--suspend-mover] [--wait-for-stale-locks]

Environment:
  KUBE_CONTEXT   Kubernetes context to use (default: current context)

Without --source, the helper selects a unique VolSync Restic source whose
latest mover logs mention a lock, or the only Restic source in the cluster.
If selection is ambiguous, pass --source namespace/name.

inspect creates a temporary pod to inspect repository locks and snapshots.
unlock repeats the inspection, then requires interactive confirmation before
running plain `restic unlock` (stale locks only). `--suspend-mover` also
suspends non-terminal Restic Jobs owned by the selected ReplicationSource and
waits for their Pods to stop. After a successful unlock and snapshot check, it
resumes those Jobs; any failure leaves them suspended.
`--wait-for-stale-locks` may be combined with `--suspend-mover`: if unlock
leaves a fresh lock from the terminated mover, wait 30 minutes, recheck
quiescence, and run plain unlock once more. Neither option pauses a
ReplicationSource schedule.

This helper automates Kubernetes VolSync ReplicationSources. Do not use it
for a non-VolSync Restic client.
EOF
}

fail() {
	printf 'ERROR: %s\n' "$*" >&2
	exit 1
}

if [[ "$mode" == "-h" || "$mode" == "--help" ]]; then
	usage
	exit 0
fi

if [[ "$mode" != "inspect" && "$mode" != "unlock" ]]; then
	usage >&2
	exit 2
fi
shift

while (($# > 0)); do
	case "$1" in
	--source)
		(($# >= 2)) || fail "--source requires namespace/name"
		source_ref="$2"
		shift 2
		;;
	--image)
		(($# >= 2)) || fail "--image requires a container image reference"
		image_override="$2"
		shift 2
		;;
	--suspend-mover)
		[[ "$mode" == "unlock" ]] || fail "--suspend-mover is only valid with unlock"
		suspend_mover=true
		shift
		;;
	--wait-for-stale-locks)
		[[ "$mode" == "unlock" ]] || fail "--wait-for-stale-locks is only valid with unlock"
		wait_for_stale_locks=true
		shift
		;;
	-h | --help)
		usage
		exit 0
		;;
	*)
		fail "unknown argument: $1"
		;;
	esac
done

if [[ "$wait_for_stale_locks" == "true" && "$suspend_mover" != "true" ]]; then
	fail "--wait-for-stale-locks requires --suspend-mover so retries cannot create new locks"
fi

for command_name in kubectl jq; do
	command -v "$command_name" >/dev/null 2>&1 || fail "required command not found: $command_name"
done

if [[ "$mode" == "unlock" && ! -t 0 ]]; then
	fail "unlock mode requires an interactive terminal"
fi

current_context="$(kubectl config current-context)"
if [[ -z "$kube_context" ]]; then
	kube_context="$current_context"
fi
[[ "$current_context" == "$kube_context" ]] ||
	fail "current context is '$current_context', but KUBE_CONTEXT selects '$kube_context'"

k() {
	kubectl --context "$kube_context" "$@"
}

all_sources_json="$(k get "$source_api" --all-namespaces -o json)"
restic_sources_json="$(jq -c '[.items[] | select(.spec.restic != null)]' <<<"$all_sources_json")"
restic_source_count="$(jq -r 'length' <<<"$restic_sources_json")"
[[ "$restic_source_count" != "0" ]] ||
	fail "no VolSync Restic ReplicationSources were found; this helper does not target non-VolSync clients"

if [[ -n "$source_ref" ]]; then
	[[ "$source_ref" == */* && "${source_ref#*/}" != */* ]] ||
		fail "--source must be namespace/name"
	selected_source_json="$(
		jq -c --arg ref "$source_ref" \
			'.items[] | select("\(.metadata.namespace)/\(.metadata.name)" == $ref and .spec.restic != null)' \
			<<<"$all_sources_json"
	)"
	[[ -n "$selected_source_json" ]] ||
		fail "no VolSync Restic ReplicationSource found at '$source_ref'"
else
	mapfile -t lock_candidates < <(
		jq -r '
			.items[]
			| select(.spec.restic != null)
			| select((.status.latestMoverStatus.result // "") == "Failed")
			| select((.status.latestMoverStatus.logs // "") | test("already locked|unable to create lock"; "i"))
			| "\(.metadata.namespace)/\(.metadata.name)"
		' <<<"$all_sources_json"
	)
	if ((${#lock_candidates[@]} == 1)); then
		source_ref="${lock_candidates[0]}"
	elif ((${#lock_candidates[@]} > 1)); then
		printf 'Multiple lock-failing Restic sources found; select one with --source:\n' >&2
		printf '  %s\n' "${lock_candidates[@]}" >&2
		exit 2
	elif [[ "$restic_source_count" == "1" ]]; then
		source_ref="$(jq -r '.[0] | "\(.metadata.namespace)/\(.metadata.name)"' <<<"$restic_sources_json")"
	else
		printf 'Multiple VolSync Restic sources found; select one with --source:\n' >&2
		jq -r '.[] | "  \(.metadata.namespace)/\(.metadata.name) result=\(.status.latestMoverStatus.result // "unknown")"' \
			<<<"$restic_sources_json" >&2
		exit 2
	fi

	selected_source_json="$(
		jq -c --arg ref "$source_ref" \
			'.items[] | select("\(.metadata.namespace)/\(.metadata.name)" == $ref)' \
			<<<"$all_sources_json"
	)"
fi

source_namespace="$(jq -er '.metadata.namespace' <<<"$selected_source_json")"
source_name="$(jq -er '.metadata.name' <<<"$selected_source_json")"
source_uid="$(jq -er '.metadata.uid' <<<"$selected_source_json")"
repository_secret="$(jq -er '.spec.restic.repository | strings' <<<"$selected_source_json")"
source_ref="${source_namespace}/${source_name}"

same_repository_sources="$(
	jq -r --arg namespace "$source_namespace" --arg secret "$repository_secret" \
		'[.items[] | select(.metadata.namespace == $namespace and .spec.restic.repository == $secret) | .metadata.name] | join(" ")' \
		<<<"$all_sources_json"
)"
[[ "$same_repository_sources" == "$source_name" ]] ||
	fail "multiple Restic ReplicationSources in '$source_namespace' reference Secret '$repository_secret'"

secret_json="$(k -n "$source_namespace" get secret "$repository_secret" -o json)"
jq -e '(.data | has("RESTIC_REPOSITORY")) and (.data | has("RESTIC_PASSWORD"))' \
	<<<"$secret_json" >/dev/null ||
	fail "Secret '$source_namespace/$repository_secret' lacks RESTIC_REPOSITORY or RESTIC_PASSWORD keys"

if [[ -n "$image_override" ]]; then
	[[ "$image_override" =~ ^[A-Za-z0-9][A-Za-z0-9._/:@+-]*$ ]] ||
		fail "--image contains unsupported characters"
	restic_image="$image_override"
else
	jobs_json="$(k -n "$source_namespace" get jobs -o json)"
	mapfile -t source_job_images < <(
		jq -r --arg uid "$source_uid" '
			[
				.items[]
				| select(any(.metadata.ownerReferences[]?; .kind == "ReplicationSource" and .uid == $uid))
				| .spec.template.spec.containers[]?
				| select(.name == "restic")
				| .image
			]
			| unique[]
		' <<<"$jobs_json"
	)

	if ((${#source_job_images[@]} == 1)); then
		restic_image="${source_job_images[0]}"
	else
		deployments_json="$(k get deployments --all-namespaces -o json)"
		mapfile -t controller_images < <(
			jq -r '
				[
					.items[]
					| .spec.template.spec.containers[]?
					| ((.command // []) + (.args // []))[]?
					| select(startswith("--restic-container-image="))
					| sub("^--restic-container-image="; "")
				]
				| unique[]
			' <<<"$deployments_json"
		)
		if ((${#controller_images[@]} == 1)); then
			restic_image="${controller_images[0]}"
		else
			printf 'Could not identify one Restic mover image; pass --image. Candidates:\n' >&2
			if ((${#source_job_images[@]} > 0)); then
				printf '  source Job: %s\n' "${source_job_images[@]}" >&2
			fi
			if ((${#controller_images[@]} > 0)); then
				printf '  controller: %s\n' "${controller_images[@]}" >&2
			fi
			exit 2
		fi
	fi
fi

printf 'Target: %s (repository Secret reference: %s)\n' "$source_ref" "$repository_secret"
printf 'Restic helper image: %s\n' "$restic_image"

assert_source_identity() {
	local live_source
	live_source="$(k -n "$source_namespace" get "$source_api" "$source_name" -o json)"
	[[ "$(jq -r '.metadata.uid' <<<"$live_source")" == "$source_uid" ]] ||
		fail "ReplicationSource identity changed during recovery"
	[[ "$(jq -r '.spec.restic.repository' <<<"$live_source")" == "$repository_secret" ]] ||
		fail "ReplicationSource repository Secret changed during recovery"
	printf '%s\n' "$live_source"
}

suspend_source_jobs() {
	local jobs_json syncing job_name job_json job_terminal suspend active local_jobs_clear
	local deadline=$((SECONDS + 120))
	local source_job_names=()

	jobs_json="$(k -n "$source_namespace" get jobs -o json)"
	mapfile -t source_job_names < <(
		jq -r --arg uid "$source_uid" '
			.items[]
			| select(any(.metadata.ownerReferences[]?; .kind == "ReplicationSource" and .uid == $uid))
			| select(any(.spec.template.spec.containers[]?; .name == "restic"))
			| .metadata.name
		' <<<"$jobs_json"
	)

	syncing="$(jq -r '[.status.conditions[]? | select(.type == "Synchronizing" and .status == "True")] | length' \
		<<<"$(assert_source_identity)")"
	if ((${#source_job_names[@]} == 0)); then
		[[ "$syncing" == "0" ]] || fail "ReplicationSource is Synchronizing but has no owner-linked Restic Job to suspend"
		mover_suspended=true
		printf 'No non-terminal owner-linked Restic Job needs suspension.\n'
		return
	fi

	for job_name in "${source_job_names[@]}"; do
		job_json="$(k -n "$source_namespace" get job "$job_name" -o json)"
		job_terminal="$(jq -r 'any(.status.conditions[]?; (.type == "Complete" or .type == "Failed") and .status == "True")' <<<"$job_json")"
		[[ "$job_terminal" == "true" ]] && continue
		suspended_job_names+=("$job_name")

		suspend="$(jq -r '.spec.suspend // false' <<<"$job_json")"
		if [[ "$suspend" != "true" ]]; then
			printf 'Suspending VolSync Restic Job %s/%s.\n' "$source_namespace" "$job_name"
			k -n "$source_namespace" patch job "$job_name" --type=merge -p '{"spec":{"suspend":true}}' >/dev/null
		fi
		k -n "$source_namespace" wait --for=condition=Suspended "job/$job_name" --timeout=90s >/dev/null
	done

	while ((SECONDS < deadline)); do
		local_jobs_clear=true
		for job_name in "${source_job_names[@]}"; do
			job_json="$(k -n "$source_namespace" get job "$job_name" -o json)"
			job_terminal="$(jq -r 'any(.status.conditions[]?; (.type == "Complete" or .type == "Failed") and .status == "True")' <<<"$job_json")"
			active="$(jq -r '.status.active // 0' <<<"$job_json")"
			suspend="$(jq -r '.spec.suspend // false' <<<"$job_json")"
			if [[ "$job_terminal" != "true" && ("$suspend" != "true" || "$active" != "0") ]]; then
				local_jobs_clear=false
				break
			fi
			local job_pods active_job_pods
			job_pods="$(k -n "$source_namespace" get pods -l "job-name=$job_name" -o json)"
			active_job_pods="$(jq -r '[.items[] | select(.status.phase != "Succeeded" and .status.phase != "Failed")] | length' <<<"$job_pods")"
			if [[ "$active_job_pods" != "0" ]]; then
				local_jobs_clear=false
				break
			fi
		done
		[[ "$local_jobs_clear" == "true" ]] && break
		sleep 2
	done
	((SECONDS < deadline)) || fail "timed out waiting for suspended VolSync Restic Jobs and Pods to stop"

	mover_suspended=true
	printf 'Owner-linked VolSync Restic Jobs are suspended or terminal; their active Pods have stopped.\n'
}

resume_source_jobs() {
	local job_name job_json job_terminal owner_matches restic_job suspend
	assert_quiescent "$mover_suspended"
	assert_source_identity >/dev/null
	if ((${#suspended_job_names[@]} == 0)); then
		printf 'No non-terminal owner-linked Restic Jobs need resuming.\n'
		return
	fi

	for job_name in "${suspended_job_names[@]}"; do
		job_json="$(k -n "$source_namespace" get job "$job_name" -o json)" ||
			fail "suspended VolSync Restic Job '$job_name' disappeared before recovery completed"
		owner_matches="$(jq -r --arg uid "$source_uid" 'any(.metadata.ownerReferences[]?; .kind == "ReplicationSource" and .uid == $uid)' <<<"$job_json")"
		restic_job="$(jq -r 'any(.spec.template.spec.containers[]?; .name == "restic")' <<<"$job_json")"
		[[ "$owner_matches" == "true" && "$restic_job" == "true" ]] ||
			fail "Job '$job_name' no longer matches the selected ReplicationSource; leaving it suspended"
		job_terminal="$(jq -r 'any(.status.conditions[]?; (.type == "Complete" or .type == "Failed") and .status == "True")' <<<"$job_json")"
		[[ "$job_terminal" != "true" ]] ||
			fail "Job '$job_name' became terminal before resumption; leaving it unchanged"
		suspend="$(jq -r '.spec.suspend // false' <<<"$job_json")"
		if [[ "$suspend" == "true" ]]; then
			printf 'Resuming verified VolSync Restic Job %s/%s.\n' "$source_namespace" "$job_name"
			k -n "$source_namespace" patch job "$job_name" --type=merge -p '{"spec":{"suspend":false}}' >/dev/null
		fi
		job_json="$(k -n "$source_namespace" get job "$job_name" -o json)"
		[[ "$(jq -r '.spec.suspend // false' <<<"$job_json")" == "false" ]] ||
			fail "Job '$job_name' did not confirm spec.suspend=false"
	done
	printf 'All target Restic Jobs suspended by this recovery are resumed.\n'
}

assert_quiescent() {
	local allow_suspended_sync="${1:-false}"
	local live_source syncing source_jobs unsuspended_source_jobs jobs_in_namespace active_jobs pods_in_namespace active_pods
	live_source="$(assert_source_identity)"

	syncing="$(jq -r '[.status.conditions[]? | select(.type == "Synchronizing" and .status == "True")] | length' <<<"$live_source")"
	if [[ "$syncing" != "0" ]]; then
		[[ "$allow_suspended_sync" == "true" && "$mover_suspended" == "true" ]] ||
			fail "ReplicationSource is still Synchronizing; wait for its mover to finish or explicitly use --suspend-mover"
	fi

	if [[ "$mover_suspended" == "true" ]]; then
		source_jobs="$(k -n "$source_namespace" get jobs -o json)"
		unsuspended_source_jobs="$(jq -r --arg uid "$source_uid" '
			[
				.items[]
				| select(any(.metadata.ownerReferences[]?; .kind == "ReplicationSource" and .uid == $uid))
				| select(any(.spec.template.spec.containers[]?; .name == "restic"))
				| select((any(.status.conditions[]?; (.type == "Complete" or .type == "Failed") and .status == "True")) | not)
				| select((.spec.suspend // false) != true)
				| .metadata.name
			] | join(", ")
		' <<<"$source_jobs")"
		[[ -z "$unsuspended_source_jobs" ]] ||
			fail "owner-linked Restic Job(s) are no longer suspended: $unsuspended_source_jobs"
	fi

	jobs_in_namespace="$(k -n "$source_namespace" get jobs -o json)"
	active_jobs="$(
		jq -r --arg uid "$source_uid" '
			[
				.items[]
				| select(
					any(.metadata.ownerReferences[]?; .kind == "ReplicationSource" and .uid == $uid)
					or (
						.metadata.labels["app.kubernetes.io/created-by"] == "volsync"
						and any(.spec.template.spec.containers[]?; .name == "restic")
					)
				)
				| select((.status.active // 0) > 0)
				| .metadata.name
			]
			| join(", ")
		' <<<"$jobs_in_namespace"
	)"
	[[ -z "$active_jobs" ]] || fail "active VolSync Restic Job(s) found: $active_jobs"

	pods_in_namespace="$(k -n "$source_namespace" get pods -o json)"
	active_pods="$(
		jq -r --arg uid "$source_uid" '
			[
				.items[]
				| select(
					any(.metadata.ownerReferences[]?; .uid == $uid)
					or (
						.metadata.labels["app.kubernetes.io/created-by"] == "volsync"
						and any(.spec.containers[]?; .name == "restic")
					)
				)
				| select(.status.phase != "Succeeded" and .status.phase != "Failed")
				| .metadata.name
			]
			| join(", ")
		' <<<"$pods_in_namespace"
	)"
	[[ -z "$active_pods" ]] || fail "active VolSync Restic pod(s) found: $active_pods"

	printf 'Preflight passed: no active VolSync Restic mover found in %s.\n' "$source_namespace"
}

cleanup() {
	if [[ "$pod_created" == "true" ]]; then
		k -n "$source_namespace" delete pod "$pod_name" --ignore-not-found --wait=true >/dev/null 2>&1 || true
	fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ "$mode" == "unlock" && "$suspend_mover" == "true" ]]; then
	assert_source_identity >/dev/null
	printf '\nThis will suspend non-terminal Restic Jobs owned by %s. They resume only after locks are clear and snapshots verify.\n' "$source_ref"
	printf 'If any recovery check fails, the Jobs remain suspended.\n'
	printf 'The ReplicationSource schedule itself is not paused.\n'
	printf 'Type SUSPEND VOLSYNC MOVER to continue: '
	read -r suspend_confirmation
	[[ "$suspend_confirmation" == "SUSPEND VOLSYNC MOVER" ]] ||
		fail "confirmation did not match; no mover Job was suspended"
	suspend_source_jobs
	assert_quiescent true
else
	assert_quiescent
fi

pod_name="restic-lock-recovery-$(date -u +%Y%m%d%H%M%S)-$$"
printf 'Creating temporary Restic inspection pod %s in namespace %s.\n' "$pod_name" "$source_namespace"
k -n "$source_namespace" create -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: ${pod_name}
  namespace: ${source_namespace}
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
      envFrom:
        - secretRef:
            name: ${repository_secret}
      env:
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

k -n "$source_namespace" wait --for=condition=Ready "pod/$pod_name" --timeout=90s >/dev/null

restic_version="$(k -n "$source_namespace" exec "$pod_name" -- restic version)"
printf 'Using %s\n' "$restic_version"
[[ "$restic_version" == restic* ]] || fail "the selected image does not provide the Restic CLI"

lock_ids="$(k -n "$source_namespace" exec "$pod_name" -- restic list locks -q)"
if [[ -z "$lock_ids" ]]; then
	printf 'No repository locks found.\n'
else
	printf 'Repository lock metadata:\n'
	while IFS= read -r lock_id; do
		[[ -n "$lock_id" ]] || continue
		printf '\nLock ID: %s\n' "$lock_id"
		k -n "$source_namespace" exec "$pod_name" -- restic cat lock "$lock_id" -q
	done <<<"$lock_ids"
fi

if [[ "$mode" == "inspect" ]]; then
	printf '\nInspection only; no repository locks were removed.\n'
	exit 0
fi

if [[ -z "$lock_ids" ]]; then
	printf '\nNothing to unlock. Checking that snapshots remain readable:\n'
	latest_snapshots="$(k -n "$source_namespace" exec "$pod_name" -- restic snapshots --latest 1 -q)"
	[[ -n "$latest_snapshots" ]] || fail "Restic returned no latest snapshot; leaving the mover suspended"
	printf '%s\n' "$latest_snapshots"
	if [[ "$mover_suspended" == "true" ]]; then
		cleanup
		pod_created=false
		resume_source_jobs
	fi
	exit 0
fi

if [[ ! -t 0 ]]; then
	fail "unlock mode requires an interactive terminal"
fi

printf '\nConfirm the repository is quiesced and no other Restic client is using it.\n'
if [[ "$mover_suspended" == "true" ]]; then
	printf 'Target Jobs suspended by this run resume only after locks are clear and snapshots verify.\n'
fi
printf 'Type UNLOCK STALE RESTIC LOCKS to continue: '
read -r confirmation
[[ "$confirmation" == "UNLOCK STALE RESTIC LOCKS" ]] ||
	fail "confirmation did not match; no locks were removed"

# Recheck immediately before the repository write.
assert_quiescent "$mover_suspended"

printf '\nRunning plain restic unlock (stale locks only; never --remove-all).\n'
k -n "$source_namespace" exec "$pod_name" -- restic unlock

remaining_locks="$(k -n "$source_namespace" exec "$pod_name" -- restic list locks -q)"
if [[ -n "$remaining_locks" ]]; then
	printf '\nLocks remain after the first plain unlock:\n%s\n' "$remaining_locks"
	while IFS= read -r lock_id; do
		[[ -n "$lock_id" ]] || continue
		printf '\nLock metadata for %s:\n' "$lock_id"
		k -n "$source_namespace" exec "$pod_name" -- restic cat lock "$lock_id" -q
	done <<<"$remaining_locks"

	if [[ "$wait_for_stale_locks" != "true" ]]; then
		printf '\nChecking that the latest snapshot remains readable despite the remaining lock(s):\n'
		latest_snapshots="$(k -n "$source_namespace" exec "$pod_name" -- restic snapshots --latest 1 -q)"
		[[ -n "$latest_snapshots" ]] || fail "Restic returned no latest snapshot; leaving the mover suspended"
		printf '%s\n' "$latest_snapshots"
		fail "locks remain, possibly because a terminated mover left a fresh lock; recheck after it is at least 30 minutes old and rerun plain unlock"
	fi

	printf "\nWaiting up to 30 minutes for remaining locks to pass Restic's stale-lock age threshold.\n"
	local_wait_seconds=0
	while ((local_wait_seconds < 1800)); do
		assert_quiescent "$mover_suspended"
		sleep 30
		local_wait_seconds=$((local_wait_seconds + 30))
		remaining_locks="$(k -n "$source_namespace" exec "$pod_name" -- restic list locks -q)"
		[[ -n "$remaining_locks" ]] || break
		printf 'Still waiting for the remaining lock(s) (%s/1800 seconds).\n' "$local_wait_seconds"
	done

	if [[ -n "$remaining_locks" ]]; then
		assert_quiescent "$mover_suspended"
		printf '\nRunning plain restic unlock once more after the stale-lock wait.\n'
		k -n "$source_namespace" exec "$pod_name" -- restic unlock
		remaining_locks="$(k -n "$source_namespace" exec "$pod_name" -- restic list locks -q)"
	fi

	if [[ -n "$remaining_locks" ]]; then
		printf '\nLocks remain after the one permitted stale-lock retry; checking snapshot readability before stopping:\n'
		latest_snapshots="$(k -n "$source_namespace" exec "$pod_name" -- restic snapshots --latest 1 -q)"
		[[ -n "$latest_snapshots" ]] || fail "Restic returned no latest snapshot; leaving the mover suspended"
		printf '%s\n' "$latest_snapshots"
		fail "locks remain after the one permitted stale-lock retry: $remaining_locks; stop and inspect manually"
	fi
fi

printf 'Lock list is clear. Confirming snapshots are readable:\n'
latest_snapshots="$(k -n "$source_namespace" exec "$pod_name" -- restic snapshots --latest 1 -q)"
[[ -n "$latest_snapshots" ]] || fail "Restic returned no latest snapshot; leaving the mover suspended"
printf '%s\n' "$latest_snapshots"
printf 'Recovery verification passed.\n'
if [[ "$mover_suspended" == "true" ]]; then
	cleanup
	pod_created=false
	resume_source_jobs
fi
