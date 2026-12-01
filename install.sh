#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

repo=https://blue-1ms.github.io/uconsole-apt
keyring=/usr/share/keyrings/uconsole-archive-keyring.asc
sources=/etc/apt/sources.list.d/uconsole.sources
fingerprint=79C0DBFA56EDF5B9E0F807CE8E817BEBC6F4DA87

die() { printf 'uConsole installer: %s\n' "$*" >&2; exit 1; }

check_target() {
  [[ "$1" == ubuntu && "$2" == 26.04 && "$3" == arm64 ]] ||
    die "requires Ubuntu 26.04 arm64"
  [[ "$4" == clockworkpi,uconsole-cm4 ]] || die "requires a ClockworkPi uConsole CM4"
  [[ "$5" == good ]] || die "requires a known-good uConsole A/B current slot"
}

check_existing() {
  if [[ -e "$2" || -L "$2" ]]; then
    [[ ! -L "$2" && -f "$2" ]] && cmp -s "$1" "$2" ||
      die "existing configuration differs: $2 (left untouched)"
  fi
}

write_source() {
  printf '%s\n' \
    'Types: deb' "URIs: $repo" 'Suites: stable' 'Components: main' \
    'Architectures: arm64' "Signed-By: $keyring" 'Enabled: yes' '' \
    'Types: deb' "URIs: $repo" 'Suites: candidate' 'Components: main' \
    'Architectures: arm64' "Signed-By: $keyring" 'Enabled: no'
}

verify_key() {
  local actual listing
  listing=$(gpg --batch --homedir "$2" --show-keys --with-colons "$1") ||
    die "cannot parse the repository signing key"
  actual=$(awk -F: '$1 == "pub" {n++; primary=1} $1 == "fpr" && primary {f=$10; primary=0} END {if (n==1) print f}' <<<"$listing")
  [[ "$actual" == "$fingerprint" ]] || die "signing-key fingerprint mismatch"
}

main() {
  [[ $# -eq 0 ]] || die "usage: bash install.sh (no options; never reboots)"
  [[ $EUID -eq 0 ]] || die "run with sudo"
  local tool compatible state tmp duplicates
  for tool in apt-get dpkg wget gpg flock pgrep; do
    command -v "$tool" >/dev/null || die "required command missing: $tool"
  done
  # shellcheck source=/dev/null
  . /etc/os-release
  compatible=$(tr '\0' '\n' </proc/device-tree/compatible | grep -Fx clockworkpi,uconsole-cm4 || :)
  state=$(< /boot/firmware/current/state) || die "cannot read current boot slot"
  check_target "${ID:-}" "${VERSION_ID:-}" "$(dpkg --print-architecture)" "$compatible" "$state"
  for tool in vmlinuz initrd.img bcm2711-rpi-cm4.dtb; do
    [[ -s "/boot/firmware/current/$tool" ]] || die "current slot is missing $tool"
  done
  [[ ! -e /boot/firmware/new ]] || die "a trial slot is already staged; finish or recover it first"
  exec 9>/run/lock/uconsole-install.lock
  flock -n 9 || die "another uConsole installer is running"
  if pgrep -x 'apt|apt-get|dpkg|flash-kernel|dracut' >/dev/null; then
    die "another package transaction is running"
  fi
  [[ -z "$(dpkg --audit)" ]] || die "dpkg audit is not clean"

  tmp=$(mktemp -d)
  trap "rm -rf -- $(printf '%q' "$tmp")" EXIT
  install -d -m 0700 "$tmp/gnupg"
  wget --https-only -qO "$tmp/key.asc" "$repo/uconsole-archive-keyring.asc"
  verify_key "$tmp/key.asc" "$tmp/gnupg"
  write_source >"$tmp/uconsole.sources"
  check_existing "$tmp/key.asc" "$keyring"
  check_existing "$tmp/uconsole.sources" "$sources"
  shopt -s nullglob
  for duplicates in /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; do
    [[ "$duplicates" != "$sources" && -f "$duplicates" ]] || continue
    if grep -Fq "$repo" "$duplicates"; then die "duplicate repository configuration: $duplicates"; fi
  done
  [[ -e "$keyring" ]] || install -o root -g root -m 0644 "$tmp/key.asc" "$keyring"
  [[ -e "$sources" ]] || install -o root -g root -m 0644 "$tmp/uconsole.sources" "$sources"
  apt-get update
  apt-get install --yes --no-remove uconsole-platform
  uconsole-kernel-policy-validate
  apt-get install --yes --no-remove uconsole-kernel
  uconsole-kernel-policy-validate
  printf '%s\n' 'Installation finished. Review uconsole-apt-health, then reboot when convenient.' \
    'Do not power off during an A/B trial; the first restart may reboot twice.'
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
