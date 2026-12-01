# uConsole signed APT repository

This repository is the public, immutable package-release channel for
[`blue-1ms/uconsole-ubuntu-lts`](https://github.com/blue-1ms/uconsole-ubuntu-lts).

The `main` branch contains policy and verification code. The `gh-pages` branch contains the
signed binary APT repository published at
`https://blue-1ms.github.io/uconsole-apt`. GitHub Releases also expose the exact `.deb` files and
offline repository bundles for auditing and manual recovery.

## First installation

On a bootable Ubuntu 26.04 arm64 uConsole CM4 Lite with a known-good A/B slot,
run this in a terminal. No existing uConsole APT source is required.

```bash
installer=$(mktemp) && wget --https-only -O "$installer" https://raw.githubusercontent.com/blue-1ms/uconsole-apt/main/install.sh && sudo bash "$installer"
```

This trusts the installer served by this repository over HTTPS. To review it
first, download it without the `sudo bash` step. The installer checks the
hardware and OS, verifies the pinned APT key fingerprint, and installs the
stable platform and kernel. It does not reboot or install the optional theme.

After a successful install, reboot when ready. Allow the automatic A/B trial
to finish without disconnecting power. This installer is not an SD image
writer; start with a supported uConsole image if the console has no working OS.
See [troubleshooting and recovery](docs/bootstrap.md).

## Updating an existing installation

The installed `uconsole-platform` owns the stable source, candidate opt-in, scoped keyring,
dynamic kernel receipt validator, and kernel policy. Each kernel meta-package declares only its
minimum compatible platform version. On a supported uConsole:

```bash
sudo apt update
sudo uconsole-apt-health
sudo uconsole-kernel-policy-validate
sudo apt install uconsole-kernel uconsole-platform uconsole-plymouth-theme
sudo reboot
```

The `candidate` suite is installed but disabled by default. Both suites use the package-owned
keyring and signed `InRelease` metadata. Kernel installation remains under initramfs,
`flash-kernel`, and `piboot-try` A/B control.

The platform package pins Ubuntu-origin `linux-*-raspi` kernel packages below installable
priority, so a normal Ubuntu `apt upgrade` cannot replace the uConsole boot kernel. Raspberry Pi
firmware packages remain eligible for updates. If a firmware, initramfs or platform update stages
new boot assets with the current kernel ABI, `piboot-try` uses the complete pre-update deployment
as its fallback. The candidate and fallback may intentionally have the same kernel ABI. Run
`sudo uconsole-kernel-policy-validate` after changing APT sources or preferences.

## Exact releases

- Kernel candidates use `<upstream>-candidate.<NN>`.
- A hardware-passed promotion uses `<upstream>-stable` and reuses the candidate bytes.
- Userspace releases use `platform-<version>-stable`.

The current stable kernel is
[`6.18.65-stable`](https://github.com/blue-1ms/uconsole-apt/releases/tag/6.18.65-stable),
promoted from the exact hardware-passed `6.18.65-candidate.02` transaction. Its individual
`.deb` assets install runtime `6.18.65-1003-uconsole` and are byte-identical to the signed stable
APT channel. The 6.18.65 closeout used `6.18.51-1002-uconsole` as its tested, sole N-1 kernel and
proved both fallback and recovery. The historical 7.1.4, 7.1.3 and `0.1.0-candidate.16`
releases remain immutable.

The same kernel stable transaction contains the exact tested `uconsole-platform 0.1.26` and
`uconsole-plymouth-theme 0.1.2` packages. The separately published
[`platform-0.1.20-stable`](https://github.com/blue-1ms/uconsole-apt/releases/tag/platform-0.1.20-stable)
is an immutable historical additional Release; normal kernel closeouts do not
require a second platform Release. A separate `platform-<semver>-stable` tag is used only when
the kernel is unchanged and the platform is released independently.

APT may retain or install a platform newer than the kernel's minimum compatible version. A
kernel transaction never requires an exact platform version and never downgrades a newer
compatible platform.

## Validation and closeout

- **Fast CI** validates source policy, metadata and documentation.
- **Artifact validation** deeply validates each immutable package payload once and reuses only a
  detached-signature-verified, content-addressed receipt for identical bytes.
- **Hardware stable gate** covers A/B try/promote, FAT diagnostics, CM4 hardware and the sole
  release-typed fallback. Kernel rollouts require the adjacent hardware-passed N-1 kernel;
  ordinary boot-asset updates require the previous known-good deployment and may reuse the
  current ABI.
- **Stable closeout** alone checks README updates, GitHub Releases, immutable tags, retention and
  the final publication receipt.

Kernel-only releases never run image compose, mounted-image, GNOME or first-boot validation.
Platform-only releases do not repeat unchanged kernel modules, headers or vermagic checks.

## Release status

The signed APT index is authoritative for the version installed by the
one-command installer. The current stable release is
[`6.18.65-1004-stable`](docs/releases/6.18.65-1004-stable.md):
`6.18.65-1004-uconsole` with platform `0.1.27`.
The older `7.1.4-stable` transaction
(`7.1.4-1001-uconsole`, platform `0.1.20`) remains in the
[release history](docs/releases/7.1.4-stable.md).

- `candidate`: signed immutable bytes awaiting the complete CM4 hardware checklist.
- `stable`: the exact candidate bytes after hardware, A/B promote, controlled fallback, and FAT
  diagnostic validation.
- Promotion never rebuilds, renames, or replaces an existing package.

See [the release policy](docs/release-policy.md) before publishing or installing packages.

## Security

Do not add the repository with `trusted=yes`, do not put its key in the global
`/etc/apt/trusted.gpg.d` trust store, and never pipe downloaded content into a shell. For offline
bundles, verify both `SHA256SUMS.asc` and the APT `InRelease` against the scoped keyring. Report
security issues using [SECURITY.md](SECURITY.md).
