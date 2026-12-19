#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Tests for scripts/fetch-kernel.sh ich777 archive mode.
# Each test function exits 0 when the expected behavior is observed.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fetch_kernel="${repo_root}/scripts/fetch-kernel.sh"
tmp_root=""
failures=0

setup() {
  tmp_root="$(mktemp -d /tmp/arctic-fetch-kernel-tests.XXXXXX)"
  mkdir -p "${tmp_root}/bin" "${tmp_root}/build" "${tmp_root}/fixtures"

  cat > "${tmp_root}/bin/curl" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
out=""
url=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    -o) out="$2"; shift 2 ;;
    --*) shift ;;
    -*) shift ;;
    *) url="$1"; shift ;;
  esac
done
[ -n "${out}" ] && [ -n "${url}" ] || exit 2
[ -f "${url}" ] || exit 22
cp "${url}" "${out}"
EOF

  chmod 755 "${tmp_root}/bin/"*
}

teardown() {
  [ -z "${tmp_root}" ] || rm -rf "${tmp_root}"
}

make_malformed_archive() {
  # Mirrors the malformed ich777 6.18.68-Unraid asset: Unraid patch files
  # and a config, but no kernel tree.
  local dir="${tmp_root}/fixtures/malformed"
  mkdir -p "${dir}/drivers/md"
  printf '# Automatically generated file; DO NOT EDIT.\n' > "${dir}/.config"
  printf 'patch\n' > "${dir}/raid6_choose_xor.patch"
  printf 'source\n' > "${dir}/drivers/md/unraid.c"
  tar -cf "${tmp_root}/fixtures/linux-malformed.tar.xz" -C "${dir}" .
  printf '%s\n' "${tmp_root}/fixtures/linux-malformed.tar.xz"
}

make_valid_archive() {
  local dir="${tmp_root}/fixtures/valid"
  mkdir -p "${dir}"
  printf 'all:\n\t@echo kernel\n' > "${dir}/Makefile"
  printf '# Automatically generated file; DO NOT EDIT.\n' > "${dir}/.config"
  tar -cf "${tmp_root}/fixtures/linux-valid.tar.xz" -C "${dir}" .
  printf '%s\n' "${tmp_root}/fixtures/linux-valid.tar.xz"
}

run_fetch() {
  local archive="$1"
  local sha="${2:-}"
  if [ -z "${sha}" ]; then
    sha="$(sha256sum "${archive}" | awk '{print $1}')"
  fi
  env \
    PATH="${tmp_root}/bin:${PATH}" \
    BUILD_ROOT="${tmp_root}/build" \
    UNRAID_KERNEL_SOURCE_MODE=ich777 \
    EXPECTED_KERNELRELEASE=6.18.68-Unraid \
    ICH777_UNRAID_KERNEL_ARCHIVE_URL="${archive}" \
    ICH777_UNRAID_KERNEL_ARCHIVE_SHA256="${sha}" \
    REQUIRE_KERNEL_ARCHIVE_SHA256=true \
    "${fetch_kernel}" >"${tmp_root}/stdout.log" 2>"${tmp_root}/stderr.log"
}

assert_ok() {
  local case_name="$1"
  shift
  setup
  if "$@"; then
    printf 'ok - %s\n' "${case_name}"
  else
    printf 'not ok - %s\n' "${case_name}" >&2
    [ ! -f "${tmp_root}/stderr.log" ] || sed 's/^/# stderr: /' "${tmp_root}/stderr.log" >&2
    failures=$((failures + 1))
  fi
  teardown
}

test_malformed_archive_fails_fast() {
  local archive
  archive="$(make_malformed_archive)"
  ! run_fetch "${archive}" &&
    grep -Fq "full kernel tree" "${tmp_root}/stderr.log" &&
    [ ! -f "${tmp_root}/build/kernel-source.json" ]
}

test_sha_mismatch_still_fails() {
  local archive
  archive="$(make_valid_archive)"
  ! run_fetch "${archive}" "0000000000000000000000000000000000000000000000000000000000000000" &&
    grep -Fq "SHA256 mismatch" "${tmp_root}/stderr.log"
}

test_valid_archive_extracts() {
  local archive
  archive="$(make_valid_archive)"
  run_fetch "${archive}" &&
    [ -f "${tmp_root}/build/kernel-tree/Makefile" ] &&
    grep -Fq '"sha256_verified": true' "${tmp_root}/build/kernel-source.json"
}

assert_ok "malformed archive fails fast with clear error" test_malformed_archive_fails_fast
assert_ok "SHA256 mismatch fails" test_sha_mismatch_still_fails
assert_ok "valid archive extracts" test_valid_archive_extracts

[ "${failures}" -eq 0 ] || exit 1