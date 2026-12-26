#!/usr/bin/env bash
# Install project dependencies and initialize the local database and name catalog.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: ./setup.sh [--refresh-data]

Create .venv, install requirements.txt, download SSA data if needed, and
build babynames.db. Existing raw/names.zip is reused unless --refresh-data
is supplied. Name profiles, relations and tags are initialized too;
existing background data and online cache are preserved on rebuild.
The web server is not started automatically.

Set PYTHON to choose an interpreter, e.g. PYTHON=python3.12 ./setup.sh.
Set SSA_USER_AGENT to override the browser-style header used for SSA downloads.
EOF
}

refresh_data=false
while [[ $# -gt 0 ]]; do
    case "$1" in
        --refresh-data) refresh_data=true ;;
        -h|--help) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 1 ;;
    esac
    shift
done

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python_command="${PYTHON:-python3}"
if ! command -v "$python_command" >/dev/null 2>&1; then
    echo 'Python not found. Install Python 3.10+ or set PYTHON to its path.' >&2
    exit 1
fi
"$python_command" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ is required.")
try:
    import sqlite3
    import venv
except ImportError as exc:
    raise SystemExit(f"Missing Python module: {exc}. Install Python with venv and SQLite support.")
PY

echo '[1/4] Preparing Python virtual environment...'
if [[ ! -x .venv/bin/python ]]; then
    "$python_command" -m venv .venv
fi
.venv/bin/python - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Existing .venv needs Python 3.10+. Rename it and run build.sh again.")
PY

echo '[2/4] Installing Python dependencies...'
.venv/bin/python -m pip install -r requirements.txt

mkdir -p raw
build_tmp="$(mktemp -d "$PWD/raw/.build.XXXXXX")"
trap 'rm -rf -- "$build_tmp"' EXIT

# Accept the SSA ZIP or the mirror's raw/year directory without extracting
# arbitrary archive paths into the project.
normalize_archive() {
    .venv/bin/python - "$build_tmp/download.zip" "$build_tmp/names.zip" <<'PY'
import re
import sys
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

try:
    with ZipFile(sys.argv[1]) as source:
        annual_files = []
        for member in source.namelist():
            match = re.fullmatch(r"(?:[^/]+/raw/year/)?(yob(\d{4})\.txt)", member)
            if match:
                annual_files.append((member, match[1]))
        if not annual_files:
            raise ValueError("ZIP contains no annual SSA data files")
        with ZipFile(sys.argv[2], "w", ZIP_DEFLATED) as target:
            for member, filename in sorted(annual_files):
                target.writestr(filename, source.read(member))
except (BadZipFile, OSError, ValueError) as exc:
    raise SystemExit(f"Invalid data archive: {exc}")
PY
}

echo '[3/4] Preparing baby-name data...'
if [[ "$refresh_data" == true || ! -s raw/names.zip ]]; then
    if ! command -v curl >/dev/null 2>&1; then
        echo 'curl is required to download data. Install curl and run build.sh again.' >&2
        exit 1
    fi
    official_url='https://www.ssa.gov/oact/babynames/names.zip'
    mirror_url='https://codeload.github.com/askbloom/popular-baby-name-ranking-trends/zip/refs/heads/main'
    # Verified against the public SSA download. A generic Mozilla/5.0 or an
    # older Chrome header still receives 403; no browser installation is needed.
    ssa_user_agent="${SSA_USER_AGENT:-Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.8078.159 Electron/45.8.2 Safari/537.36}"
    data_url="$official_url"
    echo 'Downloading data from SSA...'
    if ! { curl --fail --location --retry 2 --connect-timeout 15 --max-time 180 \
        --user-agent "$ssa_user_agent" --output "$build_tmp/download.zip" "$data_url" && normalize_archive; }; then
        echo 'SSA download failed; trying the GitHub mirror (its latest year may differ).'
        data_url="$mirror_url"
        if ! { curl --fail --location --retry 2 --connect-timeout 15 --max-time 180 \
            --output "$build_tmp/download.zip" "$data_url" && normalize_archive; }; then
            echo 'Both downloads failed. Check your connection or put the SSA names.zip in raw/ and rerun.' >&2
            exit 1
        fi
    fi
    mv -- "$build_tmp/names.zip" raw/names.zip
    printf 'Source: %s\nDownloaded at (UTC): %s\n' \
        "$data_url" "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" > raw/SOURCE.txt
else
    echo 'Reusing raw/names.zip (use --refresh-data to download again).'
fi

echo '[4/4] Building and checking SQLite database...'
.venv/bin/python build_db.py raw/names.zip "$build_tmp/babynames.db" --preserve-profiles-from babynames.db
.venv/bin/python - "$build_tmp/babynames.db" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as db:
    result = db.execute("PRAGMA quick_check").fetchone()[0]
    if result != "ok":
        raise SystemExit(f"Database check failed: {result}")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise SystemExit("Name profile references failed validation.")
    count, first, last = db.execute("SELECT COUNT(*), MIN(year), MAX(year) FROM names").fetchone()
    if not count:
        raise SystemExit("No names imported. Run ./setup.sh --refresh-data to download a valid archive.")
    print(f"Data ready: {count:,} records, {first}–{last}.")
PY
mv -- "$build_tmp/babynames.db" babynames.db

printf '\nSetup complete. Start the app from the project directory:\n  .venv/bin/python app.py\n\nOpen http://127.0.0.1:8765/\n'
