#!/usr/bin/env bash
# Backwards-compatible entry point; setup.sh owns the setup/build workflow.
set -euo pipefail
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/setup.sh" "$@"
