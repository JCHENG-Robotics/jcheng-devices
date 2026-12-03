#!/usr/bin/env bash
# Repository gate for jcheng-devices. Run locally or from CI.
#
#   bash scripts/check_repo_gate.sh
#
# It checks the required document set, the absence of a LICENSE file, secrets,
# recordings, weights and binary meshes, oversized files, relative links, the
# registry and the tests. It touches no robot and opens no device.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

fail=0
require_file() {
  if [[ ! -f "$1" ]]; then
    echo "MISSING: $1" >&2
    fail=1
  fi
}

for f in \
  README.md \
  README.zh-CN.md \
  ROADMAP.md \
  CHANGELOG.md \
  ACCEPTANCE.md \
  LICENSE-REVIEW.md \
  VERSION \
  .gitignore \
  capability.yaml \
  pyproject.toml \
  registry/registry.yaml \
  registry/identity.yaml \
  src/jcheng_devices/cli.py \
  src/jcheng_devices/registry.py \
  src/jcheng_devices/hashing.py \
  src/jcheng_devices/snapshot.py \
  src/jcheng_devices/compatibility.py \
  src/jcheng_devices/identity.py \
  src/jcheng_devices/schemas/device-profile.v1.schema.json \
  src/jcheng_devices/schemas/capability-profile.v1.schema.json \
  docs/ARCHITECTURE.md \
  docs/DEVICE_REGISTRY.md \
  docs/JCR_NAMING_STANDARD.md \
  docs/DEVICE_IDENTITY_MAPPING.md \
  docs/PROFILE_SCHEMA.md \
  docs/SOURCE_OF_TRUTH.md \
  docs/ASSET_LAYOUT.md \
  docs/INTEGRATION.md \
  docs/SAFETY_MODEL.md \
  docs/DEPENDENCY_REVIEW.md \
  docs/M1_PLAN.md \
  assets/README.md \
  tests/test_contract.py \
  tests/test_no_hardware.py \
  tests/test_registry.py \
  tests/test_profiles.py \
  tests/test_cli.py \
  tests/test_cli_source_of_truth.py \
  tests/test_hashing.py \
  tests/test_snapshot.py \
  tests/test_compatibility.py \
  tests/test_reference_devices.py \
  tests/test_identity.py \
  scripts/check_repo_gate.sh \
  evidence/20261127_scaffold/README.md \
  .github/CODEOWNERS \
  .github/workflows/ci.yml
do
  require_file "$f"
done

# The organization license review is open: no LICENSE file yet.
if [[ -e LICENSE ]]; then
  echo "ERROR: LICENSE must not exist before the license review is approved." >&2
  fail=1
fi

# No credentials. This script is excluded because it contains the pattern.
if grep -RIqE \
  --exclude-dir=.git \
  --exclude='check_repo_gate.sh' \
  'ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----' \
  . ; then
  echo "ERROR: possible secret material found." >&2
  fail=1
fi

# Files git would carry: tracked plus untracked-but-not-ignored. Local capture
# artifacts that .gitignore already excludes cannot enter history and are not
# scanned (a stray recording in the working tree is a workspace problem, not a
# repository one).
repo_files() {
  git -C "${ROOT}" ls-files -z --cached --others --exclude-standard
}

# No recordings, weights or binary meshes among the files git would carry.
if repo_files | tr '\0' '\n' \
    | grep -qE '\.(pt|onnx|engine|bag|mcap|db3|mp4|avi|mjpeg|mjpg|stl|STL|dae|glb)$'; then
  echo "ERROR: recordings, weights or binary meshes found; keep them outside the repository." >&2
  fail=1
fi

# No oversized files (catches accidental blobs before they enter history).
big="$(
  repo_files | while IFS= read -r -d '' f; do
    if [[ -f "$f" && "$(stat -c%s "$f")" -gt 5242880 ]]; then
      printf '%s\n' "$f"
    fi
  done
)"
if [[ -n "$big" ]]; then
  echo "ERROR: files larger than 5 MB:" >&2
  echo "$big" >&2
  fail=1
fi

# Relative Markdown links must resolve from the file that contains them.
while IFS= read -r f; do
  dir="$(dirname "$f")"
  while IFS= read -r link; do
    case "$link" in
      http://*|https://*|mailto:*|'#'*|'') continue ;;
    esac
    target="${link%%#*}"
    [[ -z "$target" ]] && continue
    if [[ ! -e "$dir/$target" ]]; then
      echo "BROKEN LINK in $f: $link" >&2
      fail=1
    fi
  done < <(grep -oE '\]\([^)]+\)' "$f" | sed -e 's/^](//' -e 's/)$//')
done < <(find . -path ./.git -prune -o -name '*.md' -print)

if [[ "$fail" -ne 0 ]]; then
  echo "Repository gate FAILED" >&2
  exit 1
fi

echo "== registry"
PYTHONPATH="$ROOT/src" python3 -m jcheng_devices validate
PYTHONPATH="$ROOT/src" python3 -m jcheng_devices digest
PYTHONPATH="$ROOT/src" python3 -m jcheng_devices identity check

echo "== tests"
python3 -m pytest -q tests

echo "Repository gate OK: document set, manifest, no LICENSE, no secrets, no artifacts, links resolve, registry valid, tests pass"
