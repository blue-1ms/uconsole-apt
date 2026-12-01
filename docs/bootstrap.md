# Installation troubleshooting

Start with the [one-command installer](../README.md#first-installation).
Supported target: a bootable Ubuntu 26.04 arm64 ClockworkPi uConsole CM4 Lite
with a known-good A/B current slot. It is not an image writer.

- **Missing command:** install the named Ubuntu tool (for example `wget` or
  `gpg`), then rerun the installer.
- **Existing configuration differs:** the installer leaves it untouched.
  Check for a stale key, duplicate APT entry, or intentionally enabled
  candidate source before making changes. Do not disable signature checking.
- **Key verification fails:** stop. The expected primary fingerprint is
  `79C0DBFA56EDF5B9E0F807CE8E817BEBC6F4DA87`. Verify a key change through the
  project's release policy before trusting it.
- **APT or dpkg is busy:** wait for it to finish. If interrupted, use the
  package manager's normal recovery and check `sudo dpkg --audit`.
- **A trial is already staged:** complete or recover that trial before
  installing again. Check `sudo uconsole-apt-health`; do not edit boot files.

The installer never reboots. After a successful run, reboot when convenient
and allow the A/B trial to complete. If it fails, boot the known-good slot and
keep the `uconsole-debug*.txt` files from the SD boot partition for diagnosis.

To inspect the installer before running it, download the script from the
README but omit the `sudo bash` step. The installer verifies the repository key
and APT verifies signed indexes and package hashes. HTTPS delivery of the
installer itself is a separate trust decision.
