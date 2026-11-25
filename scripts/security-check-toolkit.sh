#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

TOTAL_CHECKS=0
PASSED_CHECKS=0
FAILED_CHECKS=0
SKIPPED_CHECKS=0
SECURITY_SIGNAL_CHECKS=0
# Newline-separated names of the checks that passed; read by SECURITY_REQUIRED_CHECKS below.
PASSED_CHECK_NAMES=""

run_check() {
  local check_name="$1"
  shift

  TOTAL_CHECKS=$((TOTAL_CHECKS + 1))
  echo
  echo "==> ${check_name}"

  if "$@"; then
    PASSED_CHECKS=$((PASSED_CHECKS + 1))
    PASSED_CHECK_NAMES="${PASSED_CHECK_NAMES}${check_name}"$'\n'
    echo "PASS: ${check_name}"
  else
    FAILED_CHECKS=$((FAILED_CHECKS + 1))
    echo "FAIL: ${check_name}"
  fi
}

run_security_check() {
  local before_passed="$PASSED_CHECKS"
  run_check "$@"
  if [ "$PASSED_CHECKS" -gt "$before_passed" ]; then
    SECURITY_SIGNAL_CHECKS=$((SECURITY_SIGNAL_CHECKS + 1))
  fi
}

skip_check() {
  local check_name="$1"
  local reason="$2"

  TOTAL_CHECKS=$((TOTAL_CHECKS + 1))
  SKIPPED_CHECKS=$((SKIPPED_CHECKS + 1))
  echo
  echo "==> ${check_name}"
  echo "SKIP: ${reason}"
}

have_command() {
  command -v "$1" >/dev/null 2>&1
}

have_executable_command() {
  local command_name="$1"
  local found
  found="$(command -v "$command_name" 2>/dev/null || true)"
  if [ -z "$found" ] || [ ! -x "$found" ]; then
    return 1
  fi
  if "$command_name" --version >/dev/null 2>&1; then
    return 0
  fi
  echo "Warning: $command_name was found at $found but could not be executed; skipping." >&2
  return 1
}

semgrep_usable() (
  local probe_dir probe_config probe_source status
  if ! probe_dir="$(mktemp -d)" || [ -z "${probe_dir}" ] || [ ! -d "${probe_dir}" ]; then
    echo "Warning: could not create a validated temporary directory for the semgrep execution probe; skipping." >&2
    return 1
  fi
  probe_config="${probe_dir}/rule.yml"
  probe_source="${probe_dir}/source.txt"
  trap 'rm -f -- "${probe_config}" "${probe_source}"; rmdir -- "${probe_dir}"' EXIT
  if ! printf '%s\n' \
    'rules:' \
    '  - id: execution-probe' \
    '    languages: [generic]' \
    '    message: execution probe' \
    '    severity: INFO' \
    '    pattern: probe' > "${probe_config}" ||
      ! printf '%s\n' 'probe' > "${probe_source}"; then
    echo "Warning: could not write the semgrep execution probe inputs; skipping." >&2
    return 1
  fi
  if PYTHONUTF8=1 SEMGREP_SETTINGS_FILE=/tmp/semgrep-settings.yml \
      semgrep scan --config "${probe_config}" "${probe_source}" >/dev/null 2>&1; then
    status=0
  else
    echo "Warning: semgrep was found but its scan engine could not execute; skipping." >&2
    status=1
  fi
  return "${status}"
)

find_python_cmd() {
  local candidate found
  for candidate in python3 python python.exe py; do
    found="$(command -v "$candidate" 2>/dev/null || true)"
    [ -n "$found" ] || continue
    case "$found" in
      */WindowsApps/*|*\\WindowsApps\\*) continue ;;
    esac
    if [ "$candidate" = "py" ]; then
      if py -3 -c 'import sys' >/dev/null 2>&1; then
        printf '%s\n' "py -3"
        return 0
      fi
    elif "$candidate" -c 'import sys' >/dev/null 2>&1; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

have_psscriptanalyzer() {
  have_executable_command pwsh &&
    pwsh -NoLogo -NoProfile -Command "if (Get-Command Invoke-ScriptAnalyzer -ErrorAction SilentlyContinue) { exit 0 } exit 1" >/dev/null 2>&1
}

has_files() {
  local pattern="$1"
  local -a matches=()
  mapfile -d '' matches < <(git_inventory "${pattern}")
  [ "${#matches[@]}" -gt 0 ]
}

git_inventory() {
  local pattern="$1" file
  while IFS= read -r -d '' file; do
    printf './%s\0' "$file"
  done < <(git -C "${REPO_ROOT}" ls-files --cached -z -- "${pattern}")
  while IFS= read -r -d '' file; do
    printf './%s\0' "$file"
  done < <(git -C "${REPO_ROOT}" ls-files --others --exclude-standard -z -- "${pattern}" \
    ':(exclude).agents/skills/**' ':(exclude).agents/worktrees/**' \
    ':(exclude).claude/agents/**' ':(exclude).claude/skills/**' ':(exclude).claude/worktrees/**' \
    ':(exclude).codex/agents/**' ':(exclude).codex/skills/**' ':(exclude).codex/worktrees/**' \
    ':(exclude).cursor/agents/**' ':(exclude).cursor/rules/**' ':(exclude).cursor/skills/**' \
    ':(exclude).cursor/workflows/**' ':(exclude).cursor/worktrees/**' \
    ':(exclude).windsurf/rules/**' ':(exclude).windsurf/skills/**' \
    ':(exclude).windsurf/workflows/**' ':(exclude).windsurf/worktrees/**')
}

repo_scope_paths=(
  rules
  workflows
  scripts
  skills
  learnings
  rubrics
  tool-subagents
  .github
  .agents
  .claude
  .cursor
  .codex
  .windsurf
  integrations
  docs
  consumer-profiles
  AGENTS.md
  CLAUDE.md
  INTENTS.md
  README.md
  TOOLKIT_DOC_TITLE
)

# Agent tools materialize transient per-session repo checkouts under
# <tool-dir>/worktrees/<session>/ (full repo copies; on Windows git checks
# them out with CRLF endings, so linting them produces false SC1017 failures
# that the canonical main-tree files do not have). Keep the rest of each
# tool dir in scope, but never sweep those checkouts into scans.
session_worktree_parents=(
  .agents
  .claude
  .codex
  .cursor
  .windsurf
)

is_session_worktree_parent() {
  local candidate="$1" parent
  for parent in "${session_worktree_parents[@]}"; do
    if [ "$candidate" = "$parent" ]; then
      return 0
    fi
  done
  return 1
}

scoped_existing_paths() {
  local path child
  for path in "${repo_scope_paths[@]}"; do
    [ -e "${REPO_ROOT}/${path}" ] || continue
    if [ -d "${REPO_ROOT}/${path}" ] && is_session_worktree_parent "${path}"; then
      while IFS= read -r -d '' child; do
        if [ "$(basename "${child}")" = "worktrees" ] && [ -d "${child}" ]; then
          continue
        fi
        # Provider surfaces (.windsurf/skills, .claude/agents, ...) are symlinks
        # to canonical folders that are already in repo_scope_paths. Scanners
        # such as semgrep reject a symlink as a scan root, and following it
        # would only rescan the same files, so skip symlinked children.
        if [ -L "${child}" ]; then
          continue
        fi
        printf '%s\0' "${child#"${REPO_ROOT}"/}"
      done < <(find "${REPO_ROOT}/${path}" -mindepth 1 -maxdepth 1 -print0)
    else
      printf '%s\0' "${path}"
    fi
  done
}

gitleaks_sources() {
  scoped_existing_paths
}

is_cloud_sync_duplicate_name() {
  local name="$1"
  [[ "$name" =~ \ \([0-9]+\)\. ]]
}

find_scoped_files_by_extension() {
  local extension="$1"
  git_inventory "*.${extension}"
}

# The audit-ignore.txt files that osv-scanner, trivy and grype read. pip-audit reads the one next to each
# requirements file, so a new audit-ignore.txt must be added here too.
audit_ignore_files() {
  local file
  for file in kb/service .github/requirements skills/document-conversion/scripts; do
    file="${REPO_ROOT}/${file}/audit-ignore.txt"
    if [ -f "${file}" ]; then printf '%s\n' "${file}"; fi
  done
}

# Accepted advisories (audit_ignore_files) are ignored until their review-by date; trivy does not
# ignore a line without a date.
run_trivy() {
  local skip_args=() parent ignores file status=0
  ignores="$(mktemp "${TMPDIR:-/tmp}/trivyignore.XXXXXX")" || return 1
  while IFS= read -r file; do
    sed -nE 's/^([A-Za-z][A-Za-z0-9-]+) .*review by ([0-9]{4}-[0-9]{2}-[0-9]{2}).*/\1 exp:\2/p' "${file}" >> "${ignores}"
  done < <(audit_ignore_files)
  for parent in "${session_worktree_parents[@]}"; do
    skip_args+=(--skip-dirs "${parent}/worktrees")
  done
  # Medium or higher fails, as in run_trivy_config and the dependency-review threshold (moderate).
  trivy fs --exit-code 1 --severity MEDIUM,HIGH,CRITICAL --ignorefile "${ignores}" ${skip_args[@]+"${skip_args[@]}"} . || status=$?
  rm -f "${ignores}"
  return "${status}"
}

# Misconfiguration scan (Dockerfiles, Kubernetes, Terraform, CloudFormation, Helm); `trivy fs`
# leaves this scanner off by default. Medium or higher fails.
run_trivy_config() {
  local skip_args=() parent
  for parent in "${session_worktree_parents[@]}"; do
    skip_args+=(--skip-dirs "${parent}/worktrees")
  done
  trivy config --quiet --exit-code 1 --severity MEDIUM,HIGH,CRITICAL ${skip_args[@]+"${skip_args[@]}"} .
}

run_gitleaks() {
  local source
  local status=0
  while IFS= read -r -d '' source; do
    gitleaks detect --source "${source}" --no-git --redact || status=1
  done < <(gitleaks_sources)
  return "$status"
}

run_trufflehog() {
  local targets=()
  local path

  while IFS= read -r -d '' path; do
    targets+=("${path}")
  done < <(scoped_existing_paths)

  trufflehog filesystem "${targets[@]}" --no-update --fail
}

# A leaked key stays reachable in git history after the file is fixed.
run_trufflehog_git_history() {
  trufflehog git "file://${REPO_ROOT}" --no-update --fail
}

# clamscan --version works without a signature database, so probe with a real scan.
clamav_usable() {
  local probe status=0
  probe="$(mktemp "${TMPDIR:-/tmp}/clamav-probe.XXXXXX")" || return 1
  printf 'clamav probe\n' > "${probe}"
  clamscan --no-summary "${probe}" >/dev/null 2>&1 || status=1
  rm -f -- "${probe}"
  return "${status}"
}

run_clamav() {
  local targets=()
  local path

  while IFS= read -r -d '' path; do
    targets+=("${path}")
  done < <(scoped_existing_paths)

  clamscan --recursive --infected --no-summary "${targets[@]}"
}

run_semgrep() {
  local targets=()
  local path

  while IFS= read -r -d '' path; do
    targets+=("${path}")
  done < <(scoped_existing_paths)

  PYTHONUTF8=1 SEMGREP_SETTINGS_FILE=/tmp/semgrep-settings.yml semgrep scan --config auto --error "${targets[@]}"
}

has_node_manifest() {
  [ -f "${REPO_ROOT}/package.json" ] || [ -f "${REPO_ROOT}/pnpm-lock.yaml" ] || [ -f "${REPO_ROOT}/package-lock.json" ] || [ -f "${REPO_ROOT}/yarn.lock" ]
}

has_python_manifest() {
  [ -f "${REPO_ROOT}/requirements.txt" ] || [ -f "${REPO_ROOT}/pyproject.toml" ] || [ -f "${REPO_ROOT}/setup.py" ]
}

has_dependency_manifest() {
  grep -q . < <(find "${REPO_ROOT}" -type f \( \
    -name package.json -o \
    -name package-lock.json -o \
    -name pnpm-lock.yaml -o \
    -name yarn.lock -o \
    -name requirements.txt -o \
    -name pyproject.toml -o \
    -name setup.py -o \
    -name pom.xml -o \
    -name build.gradle -o \
    -name build.gradle.kts -o \
    -name go.mod -o \
    -name Cargo.toml -o \
    -name Gemfile.lock -o \
    -name composer.lock -o \
    -name '*.csproj' \
  \) -print -quit)
}

run_shellcheck() {
  mapfile -d '' files < <(find_scoped_files_by_extension sh)

  if [ "${#files[@]}" -eq 0 ]; then
    return 0
  fi

  shellcheck -x -S warning "${files[@]}"
}

run_psscriptanalyzer() {
  mapfile -d '' files < <(find_scoped_files_by_extension ps1)

  if [ "${#files[@]}" -eq 0 ]; then
    return 0
  fi

  local file target_list target_list_for_pwsh status
  target_list="$(mktemp)"
  for file in "${files[@]}"; do
    if have_command cygpath; then
      cygpath -w "$file" >> "$target_list"
    else
      printf '%s\n' "$file" >> "$target_list"
    fi
  done

  target_list_for_pwsh="$target_list"
  if have_command cygpath; then
    target_list_for_pwsh="$(cygpath -w "$target_list")"
  fi

  PSSCRIPTANALYZER_TARGET_LIST="$target_list_for_pwsh" pwsh -NoLogo -NoProfile -Command '
    $status = 0
    Get-Content -LiteralPath $env:PSSCRIPTANALYZER_TARGET_LIST | ForEach-Object {
      $results = Invoke-ScriptAnalyzer -Path $_ -Severity Error
      if ($results) {
        $results | Format-Table -AutoSize | Out-String | Write-Output
        $status = 1
      }
    }
    exit $status
  '
  status=$?
  rm -f "$target_list"
  return "$status"
}

run_hadolint() {
  mapfile -d '' files < <(find "${REPO_ROOT}" -type f \( -name 'Dockerfile' -o -name '*.Dockerfile' \) -print0)

  if [ "${#files[@]}" -eq 0 ]; then
    return 0
  fi

  hadolint "${files[@]}"
}

run_cmd_semgrep() {
  local files=()
  local bat_files=()
  mapfile -d '' files < <(find_scoped_files_by_extension cmd)
  mapfile -d '' bat_files < <(find_scoped_files_by_extension bat)
  files+=("${bat_files[@]}")

  if [ "${#files[@]}" -eq 0 ]; then
    return 0
  fi

  PYTHONUTF8=1 SEMGREP_SETTINGS_FILE=/tmp/semgrep-settings.yml semgrep scan --config auto --error "${files[@]}"
}

run_llm_surface_security_scan() {
  local python_cmd_text
  local -a python_cmd

  if [ ! -f "${REPO_ROOT}/scripts/scan-llm-surface-security.py" ]; then
    echo "scripts/scan-llm-surface-security.py is missing." >&2
    return 1
  fi

  if ! python_cmd_text="$(find_python_cmd)"; then
    echo "Python is required for the LLM surface prompt-injection scan." >&2
    return 1
  fi
  read -r -a python_cmd <<< "$python_cmd_text"

  "${python_cmd[@]}" "${REPO_ROOT}/scripts/scan-llm-surface-security.py" --root "${REPO_ROOT}"
}

run_skillspector_changed_skill_scan() {
  local python_cmd_text
  local -a python_cmd

  if [ ! -f "${REPO_ROOT}/scripts/check-skillspector-skills.py" ]; then
    echo "scripts/check-skillspector-skills.py is missing." >&2
    return 1
  fi

  if ! python_cmd_text="$(find_python_cmd)"; then
    echo "Python is required for the SkillSpector skill scan." >&2
    return 1
  fi
  read -r -a python_cmd <<< "$python_cmd_text"

  "${python_cmd[@]}" "${REPO_ROOT}/scripts/check-skillspector-skills.py" --changed
}

has_changed_skill_files() {
  local file
  while IFS= read -r file; do
    [ -f "${REPO_ROOT}/${file}" ] && return 0
  done < <(
    git diff --name-only --diff-filter=AM HEAD -- 'skills/*/SKILL.md' 2>/dev/null || true
    git diff --name-only --diff-filter=AM --cached HEAD -- 'skills/*/SKILL.md' 2>/dev/null || true
    git ls-files --others --exclude-standard -- 'skills/*/SKILL.md' 2>/dev/null || true
  )
  return 1
}

run_cfn_lint() {
  mapfile -d '' files < <(find "${REPO_ROOT}" -type f \( -name '*.yaml' -o -name '*.yml' -o -name '*.json' \) -path '*/infra/*' -print0)

  if [ "${#files[@]}" -eq 0 ]; then
    return 0
  fi

  cfn-lint "${files[@]}"
}

run_yamllint() {
  local targets=()
  local candidate

  for candidate in .github docs integrations rules workflows; do
    if [ -e "${REPO_ROOT}/${candidate}" ]; then
      targets+=("${candidate}")
    fi
  done

  if [ "${#targets[@]}" -eq 0 ]; then
    return 0
  fi

  yamllint "${targets[@]}"
}

cd "${REPO_ROOT}"

SEMGREP_AVAILABLE=0
SEMGREP_SKIP_REASON="semgrep is not installed or is not executable from this shell"
if have_executable_command semgrep; then
  if semgrep_usable; then
    SEMGREP_AVAILABLE=1
  else
    SEMGREP_SKIP_REASON="semgrep is installed but its scan engine execution probe failed"
  fi
fi

echo "Repository: ${REPO_ROOT}"

if have_executable_command gitleaks; then
  run_security_check "Secrets scan with gitleaks" run_gitleaks
else
  skip_check "Secrets scan with gitleaks" "gitleaks is not installed or is not executable from this shell"
fi

if have_executable_command trufflehog; then
  run_security_check "Secrets scan with trufflehog" run_trufflehog
  run_security_check "Git history secrets scan with trufflehog" run_trufflehog_git_history
else
  skip_check "Secrets scan with trufflehog" "trufflehog is not installed"
  skip_check "Git history secrets scan with trufflehog" "trufflehog is not installed"
fi

if have_executable_command clamscan && clamav_usable; then
  run_security_check "Malware scan with ClamAV" run_clamav
else
  skip_check "Malware scan with ClamAV" "optional: clamscan is not installed or has no signature database (run freshclam)"
fi

if have_executable_command pip-audit && has_python_manifest; then
  run_security_check "Python dependency audit with pip-audit" pip-audit
else
  skip_check "Python dependency audit with pip-audit" "no supported Python dependency manifest or tool missing"
fi

# Audit one requirements file without installing it. A hash lock is audited exactly as locked;
# a file with only "==" pins is audited pin by pin; anything else is resolved by pip-audit.
# Accepted advisories come from an audit-ignore.txt next to the file, one ID per line with the
# reason and a review date; any other advisory fails the check.
pip_audit_requirements() {
  local req="$1" ignore_file id
  local -a ignore_args=() mode_args=()
  ignore_file="$(dirname "${req}")/audit-ignore.txt"
  if [ -f "${ignore_file}" ]; then
    while read -r id _; do
      case "${id}" in ''|'#'*) continue ;; esac
      ignore_args+=(--ignore-vuln "${id}")
    done < "${ignore_file}"
  fi
  if grep -q -- '--hash=' "${req}"; then
    mode_args=(--disable-pip --require-hashes)
  elif ! grep -qv '==' < <(grep -Ev '^[[:space:]]*(#|$)' "${req}"); then
    mode_args=(--disable-pip --no-deps)
  fi
  echo "pip-audit: ${req#"${REPO_ROOT}"/}"
  pip-audit --progress-spinner off ${mode_args[@]+"${mode_args[@]}"} -r "${req}" ${ignore_args[@]+"${ignore_args[@]}"}
}

# The KB service image installs from a hash-locked requirements file (kb/service/requirements.lock).
run_kb_image_audit() {
  pip_audit_requirements "${REPO_ROOT}/kb/service/requirements.lock"
}

# Every other tracked Python requirements file: the CI tool locks and the script requirements.
python_requirement_files() {
  git -C "${REPO_ROOT}" ls-files -z -- ':(glob)**/*requirements*.txt' ':(glob).github/requirements/*.lock' \
    | while IFS= read -r -d '' file; do
        [ -f "${REPO_ROOT}/${file}" ] && printf '%s\0' "${REPO_ROOT}/${file}"
      done
}

run_python_requirements_audit() {
  local file status=0
  while IFS= read -r -d '' file; do
    pip_audit_requirements "${file}" || status=1
  done < <(python_requirement_files)
  return "${status}"
}

# osv-scanner over every Python lock or requirements file and every Node manifest, without
# resolving transitive dependencies (the locks already pin them). It matches GHSA and PYSEC
# advisories, which pip-audit's PyPI source can miss. Advisories accepted in an audit-ignore.txt
# (audit_ignore_files) are ignored, by ID or alias, until their review-by date;
# any other advisory fails the check.
osv_lock_files() {
  python_requirement_files
  if [ -f "${REPO_ROOT}/kb/service/requirements.lock" ]; then
    printf '%s\0' "${REPO_ROOT}/kb/service/requirements.lock"
  fi
}

run_osv_scanner() {
  local config ignore_file id rest until reason path status=0
  local -a lock_args=()
  config="$(mktemp "${TMPDIR:-/tmp}/osv-scanner.XXXXXX")" || return 1
  while IFS= read -r ignore_file; do
    while read -r id rest; do
      case "${id}" in ''|'#'*) continue ;; esac
      until="$(printf '%s' "${rest}" | sed -n 's/.*review by \([0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\}\).*/\1/p')"
      reason="${rest//\"/}"
      reason="${reason//\\/}"
      printf '[[IgnoredVulns]]\nid = "%s"\nreason = "%s"\n' "${id}" "${reason}" >> "${config}"
      if [ -n "${until}" ]; then
        printf 'effectiveUntil = %sT00:00:00Z\n' "${until}" >> "${config}"
      fi
      printf '\n' >> "${config}"
    done < "${ignore_file}"
  done < <(audit_ignore_files)
  while IFS= read -r -d '' path; do
    lock_args+=(-L "requirements.txt:${path}")
  done < <(osv_lock_files)
  if has_node_manifest; then
    lock_args+=(-r .)
  fi
  osv-scanner scan source --no-resolve --config "${config}" ${lock_args[@]+"${lock_args[@]}"} || status=$?
  rm -f "${config}"
  return "${status}"
}

if have_executable_command osv-scanner && { has_node_manifest || grep -q . < <(osv_lock_files | tr '\0' '\n'); }; then
  run_security_check "Dependency scan with osv-scanner" run_osv_scanner
else
  skip_check "Dependency scan with osv-scanner" "no Node manifest or Python lock file found, or osv-scanner is not installed"
fi

# Python SAST over the tracked Python files outside tests/ (test fixtures build insecure
# permissions and temp paths on purpose): medium or higher severity and confidence blocks.
# A false positive in product code is marked inline with `# nosec BXXX` and the reason.
run_bandit() {
  local -a files=()
  local path
  while IFS= read -r -d '' path; do
    case "${path}" in tests/*|*/tests/*) continue ;; esac
    files+=("${path}")
  done < <(find_scoped_files_by_extension py)
  [ "${#files[@]}" -eq 0 ] && return 0
  bandit -q --severity-level medium --confidence-level medium "${files[@]}"
}

if have_executable_command bandit && grep -q . < <(find_scoped_files_by_extension py | tr '\0' '\n'); then
  run_security_check "Python SAST with bandit" run_bandit
else
  skip_check "Python SAST with bandit" "no Python files found or bandit is not installed"
fi

if have_executable_command pip-audit && [ -f "${REPO_ROOT}/kb/service/requirements.lock" ]; then
  run_security_check "KB image dependency audit with pip-audit" run_kb_image_audit
else
  skip_check "KB image dependency audit with pip-audit" "kb/service/requirements.lock missing or pip-audit is not installed"
fi

if have_executable_command pip-audit && grep -q . < <(python_requirement_files | tr '\0' '\n'); then
  run_security_check "Python requirements audit with pip-audit" run_python_requirements_audit
else
  skip_check "Python requirements audit with pip-audit" "no tracked requirements files or pip-audit is not installed"
fi

if [ "${SEMGREP_AVAILABLE}" -eq 1 ]; then
  run_security_check "Semgrep auto scan" run_semgrep
else
  skip_check "Semgrep auto scan" "${SEMGREP_SKIP_REASON}"
fi

run_check "LLM surface prompt-injection scan" run_llm_surface_security_scan

python_has_skillspector() {
  local python_cmd_text
  local -a python_cmd
  python_cmd_text="$(find_python_cmd)" || return 1
  read -r -a python_cmd <<< "$python_cmd_text"
  "${python_cmd[@]}" -c "import skillspector" >/dev/null 2>&1
}

if [ ! -f "${REPO_ROOT}/scripts/check-skillspector-skills.py" ]; then
  skip_check "SkillSpector changed skill scan" "scripts/check-skillspector-skills.py is missing"
elif ! python_has_skillspector; then
  skip_check "SkillSpector changed skill scan" "skillspector is not installed in the selected Python (pip install skillspector)"
elif has_changed_skill_files; then
  run_security_check "SkillSpector changed skill scan" run_skillspector_changed_skill_scan
else
  skip_check "SkillSpector changed skill scan" "no new or modified skill files detected"
fi

if [ -f "${REPO_ROOT}/scripts/check-new-skill-security.sh" ]; then
  if bash "${REPO_ROOT}/scripts/check-new-skill-security.sh" --has-work >/dev/null 2>&1; then
    run_security_check "Agent skill security scan" bash "${REPO_ROOT}/scripts/check-new-skill-security.sh"
  else
    skip_check "Agent skill security scan" "no new or modified skills or Gen Agent Trust Hub URLs detected"
  fi
else
  skip_check "Agent skill security scan" "scripts/check-new-skill-security.sh is missing"
fi

if have_executable_command checkov && [ -d "${REPO_ROOT}/infra" ]; then
  run_security_check "Infrastructure scan with checkov" checkov -d infra
else
  skip_check "Infrastructure scan with checkov" "infra directory missing or checkov is not installed"
fi

if have_executable_command tfsec && [ -d "${REPO_ROOT}/infra" ]; then
  run_security_check "Terraform scan with tfsec" tfsec infra
else
  skip_check "Terraform scan with tfsec" "infra directory missing or tfsec is not installed"
fi

if have_executable_command cfn-lint && [ -d "${REPO_ROOT}/infra" ]; then
  run_security_check "CloudFormation scan with cfn-lint" run_cfn_lint
else
  skip_check "CloudFormation scan with cfn-lint" "infra directory missing or cfn-lint is not installed"
fi

if have_executable_command yamllint; then
  run_security_check "YAML lint" run_yamllint
else
  skip_check "YAML lint" "yamllint is not installed"
fi

if have_executable_command shellcheck && has_files '*.sh'; then
  run_security_check "Shell script lint with shellcheck" run_shellcheck
else
  skip_check "Shell script lint with shellcheck" "no shell scripts found or shellcheck is not installed/executable from this shell"
fi

if have_psscriptanalyzer && has_files '*.ps1'; then
  run_security_check "PowerShell lint with PSScriptAnalyzer" run_psscriptanalyzer
else
  skip_check "PowerShell lint with PSScriptAnalyzer" "no PowerShell scripts found, pwsh is missing, or PSScriptAnalyzer is unavailable"
fi

if [ "${SEMGREP_AVAILABLE}" -eq 1 ] && { has_files '*.cmd' || has_files '*.bat'; }; then
  run_security_check "Batch script scan with semgrep" run_cmd_semgrep
elif [ "${SEMGREP_AVAILABLE}" -eq 1 ]; then
  skip_check "Batch script scan with semgrep" "no .cmd/.bat files found"
else
  skip_check "Batch script scan with semgrep" "${SEMGREP_SKIP_REASON}"
fi

if have_executable_command actionlint && [ -d "${REPO_ROOT}/.github/workflows" ]; then
  run_security_check "GitHub Actions lint with actionlint" actionlint
else
  skip_check "GitHub Actions lint with actionlint" ".github/workflows missing or actionlint is not installed"
fi

# zizmor audits the workflows for security defects actionlint does not cover: template injection,
# credential persistence, excessive permissions, unpinned actions, cache poisoning.
if have_executable_command zizmor && [ -d "${REPO_ROOT}/.github/workflows" ]; then
  run_security_check "GitHub Actions security audit with zizmor" zizmor --offline --no-progress "${REPO_ROOT}/.github/workflows"
else
  skip_check "GitHub Actions security audit with zizmor" ".github/workflows missing or zizmor is not installed"
fi

# Secrets in the commits of a change (SECURITY_GIT_BASE..HEAD), not only in the files that remain:
# a secret added in one commit and deleted in the next is still published with the branch.
# CI sets SECURITY_GIT_BASE to the pull request base, or to the previous main head on a push.
git_base_commit() {
  [ -n "${SECURITY_GIT_BASE:-}" ] && git -C "${REPO_ROOT}" rev-parse --verify --quiet "${SECURITY_GIT_BASE}^{commit}"
}

run_gitleaks_commits() {
  local base
  base="$(git_base_commit)"
  gitleaks git --log-opts="${base}..HEAD" --redact --no-banner "${REPO_ROOT}"
}

run_trufflehog_commits() {
  local base
  base="$(git_base_commit)"
  trufflehog git "file://${REPO_ROOT}" --since-commit "${base}" --branch HEAD --no-update --fail
}

if ! git_base_commit >/dev/null; then
  skip_check "Commit secrets scan with gitleaks" "SECURITY_GIT_BASE is unset or not a commit in this clone"
  skip_check "Commit secrets scan with trufflehog" "SECURITY_GIT_BASE is unset or not a commit in this clone"
else
  if have_executable_command gitleaks; then
    run_security_check "Commit secrets scan with gitleaks" run_gitleaks_commits
  else
    skip_check "Commit secrets scan with gitleaks" "gitleaks is not installed"
  fi
  if have_executable_command trufflehog; then
    run_security_check "Commit secrets scan with trufflehog" run_trufflehog_commits
  else
    skip_check "Commit secrets scan with trufflehog" "trufflehog is not installed"
  fi
fi

if have_executable_command hadolint && grep -q . < <(find "${REPO_ROOT}" -type f \( -name 'Dockerfile' -o -name '*.Dockerfile' \) -print -quit); then
  run_security_check "Dockerfile lint with hadolint" run_hadolint
else
  skip_check "Dockerfile lint with hadolint" "no Dockerfiles found or hadolint is not installed"
fi

run_cloud_sync_duplicate_check() {
  local dupes candidate name
  dupes="$(
    while IFS= read -r -d '' candidate; do
      name="${candidate##*/}"
      if is_cloud_sync_duplicate_name "$name"; then
        printf '  %q\n' "$candidate"
      fi
    done < <(
      git_inventory '*'
      git -C "${REPO_ROOT}" ls-files --others --ignored --exclude-standard -z -- '* (*)*' \
        ':(exclude).agents/skills/**' ':(exclude).agents/worktrees/**' \
        ':(exclude).claude/agents/**' ':(exclude).claude/skills/**' ':(exclude).claude/worktrees/**' \
        ':(exclude).codex/agents/**' ':(exclude).codex/skills/**' ':(exclude).codex/worktrees/**' \
        ':(exclude).cursor/agents/**' ':(exclude).cursor/rules/**' ':(exclude).cursor/skills/**' \
        ':(exclude).cursor/workflows/**' ':(exclude).cursor/worktrees/**' \
        ':(exclude).windsurf/rules/**' ':(exclude).windsurf/skills/**' \
        ':(exclude).windsurf/workflows/**' ':(exclude).windsurf/worktrees/**'
    ) | LC_ALL=C sort -u
  )"
  if [ -n "$dupes" ]; then
    echo "BLOCKED: cloud-sync duplicate files detected (see rules/git-conventions.md § Duplicate-File Gate):" >&2
    echo "$dupes" >&2
    return 1
  fi
  return 0
}
run_check "Cloud-sync duplicate file check" run_cloud_sync_duplicate_check

if [ -f "${REPO_ROOT}/scripts/validate-toolkit-indexes.sh" ]; then
  run_check "Toolkit index and genericity validation" bash "${REPO_ROOT}/scripts/validate-toolkit-indexes.sh"
else
  skip_check "Toolkit index and genericity validation" "scripts/validate-toolkit-indexes.sh is missing"
fi

if [ -f "${REPO_ROOT}/scripts/test-sync-tool-configs-link-safety.sh" ]; then
  run_check "Sync tool link safety regression test" bash "${REPO_ROOT}/scripts/test-sync-tool-configs-link-safety.sh"
else
  skip_check "Sync tool link safety regression test" "scripts/test-sync-tool-configs-link-safety.sh is missing"
fi

if have_executable_command syft; then
  run_security_check "SBOM generation with syft" syft dir:. -o table
else
  skip_check "SBOM generation with syft" "syft is not installed"
fi

# Accepted advisories (audit_ignore_files) are ignored, by ID or alias, until their review-by date.
# grype has no expiry of its own, so only lines whose date is still ahead go into its config.
run_grype() {
  local dir config file id until today status=0
  today="$(date -u +%Y-%m-%d)"
  # grype only reads a config file with a .yaml extension.
  dir="$(mktemp -d "${TMPDIR:-/tmp}/grype.XXXXXX")" || return 1
  config="${dir}/grype.yaml"
  printf 'ignore:\n' > "${config}"
  while IFS= read -r file; do
    while read -r id until; do
      if [[ "${until}" > "${today}" ]]; then
        printf '  - vulnerability: %s\n    include-aliases: true\n' "${id}" >> "${config}"
      fi
    done < <(sed -nE 's/^([A-Za-z][A-Za-z0-9-]+) .*review by ([0-9]{4}-[0-9]{2}-[0-9]{2}).*/\1 \2/p' "${file}")
  done < <(audit_ignore_files)
  # Medium or higher fails; without --fail-on grype exits 0 whatever it finds.
  grype dir:. --config "${config}" --fail-on medium || status=$?
  rm -rf "${dir}"
  return "${status}"
}

grype_db_available() {
  grype db status >/dev/null 2>&1 || grype db update >/dev/null 2>&1
}

trivy_db_available() {
  trivy fs --download-db-only --quiet . >/dev/null 2>&1
}

if have_executable_command grype && has_dependency_manifest && grype_db_available; then
  run_security_check "Vulnerability match with grype" run_grype
elif have_executable_command grype && has_dependency_manifest; then
  skip_check "Vulnerability match with grype" "grype vulnerability database is unavailable (offline or restricted egress)"
elif have_executable_command grype; then
  skip_check "Vulnerability match with grype" "no dependency manifests found"
else
  skip_check "Vulnerability match with grype" "grype is not installed"
fi

if have_executable_command trivy && trivy_db_available; then
  run_security_check "Filesystem scan with trivy" run_trivy
elif have_executable_command trivy; then
  skip_check "Filesystem scan with trivy" "trivy vulnerability database is unavailable (offline or restricted egress)"
else
  skip_check "Filesystem scan with trivy" "trivy is not installed"
fi

if have_executable_command trivy && trivy_db_available; then
  run_security_check "Misconfiguration scan with trivy" run_trivy_config
elif have_executable_command trivy; then
  skip_check "Misconfiguration scan with trivy" "trivy database is unavailable (offline or restricted egress)"
else
  skip_check "Misconfiguration scan with trivy" "trivy is not installed"
fi

echo
echo "Summary:"
echo "  total:   ${TOTAL_CHECKS}"
echo "  passed:  ${PASSED_CHECKS}"
echo "  failed:  ${FAILED_CHECKS}"
echo "  skipped: ${SKIPPED_CHECKS}"
echo "  security/lint signal: ${SECURITY_SIGNAL_CHECKS}"

if [ "${FAILED_CHECKS}" -gt 0 ]; then
  echo "FAILED: ${FAILED_CHECKS} check(s) failed."
  exit 1
fi

if [ "${PASSED_CHECKS}" -eq 0 ]; then
  echo "FAILED: no checks passed (all were skipped). Install at least one secrets scanner (gitleaks) and one static analysis tool (semgrep or shellcheck)."
  echo "To override for local runs where tools are unavailable, set SECURITY_ALLOW_ALL_SKIPPED=1."
  if [ "${SECURITY_ALLOW_ALL_SKIPPED:-0}" != "1" ]; then
    exit 1
  fi
  echo "WARNING: override active — accepting all-skipped result."
fi

if [ "${SECURITY_SIGNAL_CHECKS}" -eq 0 ]; then
  echo "FAILED: no external security or lint scanner produced a passing signal; only internal hygiene checks ran."
  echo "To override for local runs where tools are unavailable, set SECURITY_ALLOW_NO_SCANNER_SIGNAL=1."
  if [ "${SECURITY_ALLOW_NO_SCANNER_SIGNAL:-0}" != "1" ]; then
    exit 1
  fi
  echo "WARNING: override active — accepting run with no external scanner signal."
fi

# SECURITY_REQUIRED_CHECKS: comma-separated check names (as printed after "==>") that must PASS.
# A required check that was skipped (tool missing, database unreachable) or misspelled fails the run,
# so CI cannot go green while a scanner it depends on never ran.
if [ -n "${SECURITY_REQUIRED_CHECKS:-}" ]; then
  missing_required=0
  IFS=',' read -r -a required_checks <<< "${SECURITY_REQUIRED_CHECKS}"
  for required_check in "${required_checks[@]}"; do
    required_check="$(printf '%s' "${required_check}" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
    [ -n "${required_check}" ] || continue
    # Here-string, not a pipe: under pipefail an early-exiting grep -q could SIGPIPE printf (SC2337).
    if ! grep -Fxq -- "${required_check}" <<< "${PASSED_CHECK_NAMES}"; then
      echo "FAIL: required check did not pass (skipped, failed, or unknown name): ${required_check}"
      missing_required=$((missing_required + 1))
    fi
  done
  if [ "${missing_required}" -gt 0 ]; then
    echo "FAILED: ${missing_required} required check(s) did not pass (SECURITY_REQUIRED_CHECKS)."
    exit 1
  fi
  echo "All required checks passed (SECURITY_REQUIRED_CHECKS)."
fi

if [ "${SKIPPED_CHECKS}" -gt 0 ]; then
  echo "All runnable checks passed; ${SKIPPED_CHECKS} check(s) skipped."
else
  echo "All checks passed."
fi
