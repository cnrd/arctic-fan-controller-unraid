#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail

die() { printf 'error: %s\n' "$*" >&2; exit 1; }

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
build_root="${BUILD_ROOT:-${repo_root}/build}"
dist_dir="${DIST_DIR:-${repo_root}/dist}"
kernel_tree="${UNRAID_KERNEL_TREE:-}"
module_source_dir="${build_root}/module-source"

if [ -z "${kernel_tree}" ] && [ -f "${build_root}/kernel-tree.path" ]; then
  kernel_tree="$(cat "${build_root}/kernel-tree.path")"
fi

[ -n "${kernel_tree}" ] || die "kernel tree path is unknown"
[ -d "${kernel_tree}" ] || die "kernel tree does not exist: ${kernel_tree}"
[ -f "${kernel_tree}/.config" ] || die "missing .config in ${kernel_tree}"

mkdir -p "${dist_dir}" "${build_root}/logs"

rm -rf -- "${module_source_dir}"
mkdir -p "${module_source_dir}"
cp "${repo_root}/driver/Makefile" "${repo_root}/driver/compat.h" \
  "${repo_root}/driver/arctic_fan_controller.c" "${module_source_dir}/"
# Keep the existing release manifest and ZIP format for unpatched builds.
printf '[]\n' > "${build_root}/applied-patches.json"

make -C "${kernel_tree}" M="${module_source_dir}" modules 2>&1 | tee "${build_root}/logs/build-module.log"

[ -f "${module_source_dir}/arctic_fan_controller.ko" ] || die "module was not produced"
cp "${module_source_dir}/arctic_fan_controller.ko" "${dist_dir}/"

printf 'Built %s\n' "${dist_dir}/arctic_fan_controller.ko"
