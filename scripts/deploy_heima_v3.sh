#!/usr/bin/env bash
set -euo pipefail

# Deploy the Heima V3 custom component to a remote Home Assistant instance.
#
# Derived from the V2 scripts/deploy_heima.sh (rsync|tar over ssh). V3 additions:
# - preflight: clean ./custom_components/heima in Git, V3 gates (unless --skip-gates);
# - remote backup before any change: a consistent SQLite `.backup` of heima_v3.sqlite3
#   and a tar of the deployed component, both under <base>/heima_v3_backups/<id>/;
# - a deploy record with the deployed commit;
# - printed rollback commands (the rollback itself stays manual: the database must be
#   restored only while Home Assistant is stopped).
#
# The script never deletes or rewrites heima_v3.sqlite3. Bootstrap restages the stored
# composition at the next HA start (Layer 0 §4.7).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="${HEIMA_DEPLOY_ENV:-$SCRIPT_DIR/.env}"
# shellcheck source=/dev/null
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"

REMOTE_HOST="${REMOTE_HOST:-user@ha-host}"
REMOTE_PROD_BASE="${REMOTE_PROD_BASE:-HA/config}"
REMOTE_DEV_BASE="${REMOTE_DEV_BASE:-HA/HA-dev/config}"
DEV_CONTAINER_NAME="${DEV_CONTAINER_NAME:-homeassistant-dev}"
PROD_CONTAINER_NAME="${PROD_CONTAINER_NAME:-}"
DB_NAME="heima_v3.sqlite3"
SOURCE_DIR="custom_components/heima/"

usage() {
  cat <<'EOF'
Usage:
  scripts/deploy_heima_v3.sh --target prod|dev [--mode rsync|tar] [--dry-run]
                             [--skip-gates] [--restart] [--yes]

Options:
  --target, -t   prod or dev.
  --mode, -m     rsync (default) or tar.
  --dry-run, -n  Show what would change; no backup, no copy, no restart.
  --skip-gates   Do not run scripts/v3_gates.sh before deploying.
  --restart      Restart HA after the copy (dev: DEV_CONTAINER_NAME; prod: only if
                 PROD_CONTAINER_NAME is set). Without it, restart HA yourself.
  --yes, -y      Do not ask for confirmation on prod.

Environment (scripts/.env or HEIMA_DEPLOY_ENV, not committed):
  REMOTE_HOST, REMOTE_PROD_BASE, REMOTE_DEV_BASE, DEV_CONTAINER_NAME,
  PROD_CONTAINER_NAME (optional).
EOF
}

TARGET=""
MODE="rsync"
DRY_RUN=false
SKIP_GATES=false
RESTART=false
ASSUME_YES=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target|-t) TARGET="${2:-}"; shift 2 ;;
    --mode|-m) MODE="${2:-}"; shift 2 ;;
    --dry-run|-n) DRY_RUN=true; shift ;;
    --skip-gates) SKIP_GATES=true; shift ;;
    --restart) RESTART=true; shift ;;
    --yes|-y) ASSUME_YES=true; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 1 ;;
  esac
done

case "$TARGET" in
  prod) REMOTE_BASE="$REMOTE_PROD_BASE" ;;
  dev) REMOTE_BASE="$REMOTE_DEV_BASE" ;;
  *) echo "Error: --target must be prod or dev." >&2; usage; exit 1 ;;
esac
case "$MODE" in
  rsync|tar) ;;
  *) echo "Error: --mode must be rsync or tar." >&2; exit 1 ;;
esac

cd "$REPO_DIR"
if [[ ! -d "$SOURCE_DIR" ]]; then
  echo "Error: source directory not found: $SOURCE_DIR" >&2
  exit 1
fi

# --- Preflight -------------------------------------------------------------------

COMMIT="$(git rev-parse --short HEAD)"
BRANCH="$(git branch --show-current)"
if [[ -n "$(git status --porcelain -- "$SOURCE_DIR")" ]]; then
  echo "Error: uncommitted changes in $SOURCE_DIR; deploy only a committed tree." >&2
  git status --short -- "$SOURCE_DIR" >&2
  exit 1
fi

if [[ "$SKIP_GATES" == "false" ]]; then
  echo "Running V3 gates..."
  bash scripts/v3_gates.sh
else
  echo "V3 gates skipped (--skip-gates)."
fi

REMOTE_COMPONENT="${REMOTE_BASE}/custom_components/heima"
REMOTE_DB="${REMOTE_BASE}/${DB_NAME}"
BACKUP_ID="$(date -u +%Y%m%dT%H%M%SZ)-${COMMIT}"
REMOTE_BACKUP_DIR="${REMOTE_BASE}/heima_v3_backups/${BACKUP_ID}"
LOCAL_BACKUP_DIR="${HEIMA_LOCAL_BACKUP_DIR:-$HOME/heima_v3_backups}/${TARGET}/${BACKUP_ID}"

echo "Target:  ${TARGET} (${REMOTE_HOST}:${REMOTE_BASE})"
echo "Commit:  ${COMMIT} on ${BRANCH}"
echo "Backup:  ${REMOTE_BACKUP_DIR}"

if [[ "$TARGET" == "prod" && "$DRY_RUN" == "false" && "$ASSUME_YES" == "false" ]]; then
  read -r -p "Deploy ${COMMIT} to prod? [y/N] " answer
  [[ "$answer" == "y" || "$answer" == "Y" ]] || { echo "Aborted."; exit 1; }
fi

# --- Remote backup ---------------------------------------------------------------

backup_remote() {
  if [[ "$DRY_RUN" == "true" ]]; then
    echo "[dry-run] Would back up ${REMOTE_DB} and ${REMOTE_COMPONENT} to ${REMOTE_BACKUP_DIR}"
    return 0
  fi
  echo "Backing up the remote database and component..."
  # shellcheck disable=SC2087
  ssh "$REMOTE_HOST" bash -s <<EOF
set -euo pipefail
mkdir -p '${REMOTE_BACKUP_DIR}'
if [ -f '${REMOTE_DB}' ]; then
  command -v sqlite3 >/dev/null || { echo "sqlite3 missing on remote host" >&2; exit 1; }
  # The backup API copies pages; it works with an old remote sqlite3 that cannot
  # parse STRICT tables. The integrity check runs locally (verify_backup_locally).
  sqlite3 '${REMOTE_DB}' ".backup '${REMOTE_BACKUP_DIR}/${DB_NAME}'"
else
  echo "No ${DB_NAME} yet: database backup skipped."
fi
if [ -d '${REMOTE_COMPONENT}' ]; then
  tar -C '${REMOTE_BASE}/custom_components' -cf '${REMOTE_BACKUP_DIR}/heima_component.tar' heima
  [ -f '${REMOTE_COMPONENT}/.heima_deploy' ] \
    && cp '${REMOTE_COMPONENT}/.heima_deploy' '${REMOTE_BACKUP_DIR}/previous_deploy.txt' || true
fi
EOF
}

verify_backup_locally() {
  [[ "$DRY_RUN" == "true" ]] && return 0
  if ! ssh "$REMOTE_HOST" "test -f '${REMOTE_BACKUP_DIR}/${DB_NAME}'"; then
    return 0
  fi
  mkdir -p "$LOCAL_BACKUP_DIR"
  echo "Fetching the database backup to ${LOCAL_BACKUP_DIR} ..."
  rsync -a "${REMOTE_HOST}:${REMOTE_BACKUP_DIR}/${DB_NAME}" "${LOCAL_BACKUP_DIR}/"
  local result
  result="$(sqlite3 "file:${LOCAL_BACKUP_DIR}/${DB_NAME}?mode=ro&immutable=1" 'PRAGMA integrity_check;')"
  if [[ "$result" != "ok" ]]; then
    echo "Error: backup integrity check failed: $result" >&2
    exit 1
  fi
  echo "Backup integrity check: ok"
}

# --- Copy ------------------------------------------------------------------------

deploy_rsync() {
  local -a args=(-av --delete --exclude='__pycache__/' --exclude='*.pyc' --exclude='*.pyo'
    --exclude='.heima_deploy')
  [[ "$DRY_RUN" == "true" ]] && args+=(--dry-run)
  echo "Deploying with rsync to ${REMOTE_HOST}:${REMOTE_COMPONENT}/"
  rsync "${args[@]}" "$SOURCE_DIR" "${REMOTE_HOST}:${REMOTE_COMPONENT}/"
}

deploy_tar() {
  local -a tar_args=(--exclude='./__pycache__' --exclude='./*/__pycache__' --exclude='*.pyc'
    --exclude='*.pyo' -C "$SOURCE_DIR" -cf - .)
  # macOS/BSD tar metadata creates noisy warnings on Linux extraction.
  if tar --help 2>/dev/null | grep -q -- '--no-xattrs'; then tar_args=(--no-xattrs "${tar_args[@]}"); fi
  if tar --help 2>/dev/null | grep -q -- '--no-mac-metadata'; then
    tar_args=(--no-mac-metadata "${tar_args[@]}")
  fi
  if [[ "$DRY_RUN" == "true" ]]; then
    echo "[dry-run] Would replace ${REMOTE_HOST}:${REMOTE_COMPONENT}/ with a tar stream"
    return 0
  fi
  echo "Deploying with tar stream to ${REMOTE_HOST}:${REMOTE_COMPONENT}/"
  ssh "$REMOTE_HOST" "mkdir -p '${REMOTE_BASE}/custom_components' && rm -rf '${REMOTE_COMPONENT}' && mkdir -p '${REMOTE_COMPONENT}'"
  COPYFILE_DISABLE=1 tar "${tar_args[@]}" | ssh "$REMOTE_HOST" "tar -C '${REMOTE_COMPONENT}' -xf -"
}

write_deploy_record() {
  [[ "$DRY_RUN" == "true" ]] && return 0
  printf 'commit=%s\nbranch=%s\ndeployed_at=%s\nbackup=%s\n' \
    "$(git rev-parse HEAD)" "$BRANCH" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$REMOTE_BACKUP_DIR" \
    | ssh "$REMOTE_HOST" "cat > '${REMOTE_COMPONENT}/.heima_deploy'"
}

restart_remote() {
  local container=""
  if [[ "$TARGET" == "dev" ]]; then container="$DEV_CONTAINER_NAME"; else container="$PROD_CONTAINER_NAME"; fi
  if [[ "$RESTART" == "false" || -z "$container" ]]; then
    echo "Restart Home Assistant now to load ${COMMIT}."
    return 0
  fi
  if [[ "$DRY_RUN" == "true" ]]; then
    echo "[dry-run] Would restart container ${container}"
    return 0
  fi
  echo "Restarting container ${container}..."
  ssh "$REMOTE_HOST" "docker restart '${container}' >/dev/null"
}

backup_remote
verify_backup_locally
if [[ "$MODE" == "rsync" ]]; then deploy_rsync; else deploy_tar; fi
write_deploy_record
restart_remote

if [[ "$DRY_RUN" == "false" ]]; then
  cat <<EOF

Deploy of ${COMMIT} completed. Backup: ${REMOTE_HOST}:${REMOTE_BACKUP_DIR}
Local database copy: ${LOCAL_BACKUP_DIR}/${DB_NAME}

Rollback (manual; stop Home Assistant first, the database must not be in use):
  ssh ${REMOTE_HOST}
  rm -rf '${REMOTE_COMPONENT}' && tar -C '${REMOTE_BASE}/custom_components' -xf '${REMOTE_BACKUP_DIR}/heima_component.tar'
  rm -f '${REMOTE_DB}-wal' '${REMOTE_DB}-shm' && cp '${REMOTE_BACKUP_DIR}/${DB_NAME}' '${REMOTE_DB}'
  # then start Home Assistant
EOF
fi
