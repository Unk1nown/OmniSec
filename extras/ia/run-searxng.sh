#!/usr/bin/env bash
set -euo pipefail

workspace_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export SEARXNG_SETTINGS_PATH="$workspace_dir/searxng-settings.yml"
exec "$workspace_dir/searxng-venv/bin/searxng-run"
