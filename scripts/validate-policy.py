#!/usr/bin/env python3
"""Validate the static uConsole APT release policy."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def semver(value: object) -> tuple[int, int, int]:
    match = SEMVER_RE.fullmatch(str(value))
    if match is None:
        raise SystemExit(f"invalid platform SemVer: {value!r}")
    return tuple(int(match.group(index)) for index in (1, 2, 3))


def main() -> int:
    policy = json.loads((ROOT / "release-policy.json").read_text(encoding="utf-8"))
    if policy.get("schema") != "uconsole-apt-release-policy-v3":
        raise SystemExit("unsupported release policy schema")
    if policy.get("repository") != "blue-1ms/uconsole-apt":
        raise SystemExit("release policy repository mismatch")
    if policy.get("immutable") is not True:
        raise SystemExit("release immutability policy is disabled")
    if policy.get("resume_requires_exact_assets") is not True:
        raise SystemExit("draft resume must require the exact validated asset set")
    stable = policy.get("current_stable", {})
    required_stable = {
        "tag",
        "candidate",
        "runtime",
        "kernel_package_version",
        "tested_platform_version",
        "minimum_platform_version",
        "bundle_sha256",
        "package_sha256",
    }
    if not isinstance(stable, dict) or set(stable) != required_stable:
        raise SystemExit("current stable identity is incomplete or inconsistent")
    if not re.fullmatch(r"[0-9][0-9A-Za-z.+-]*-stable", stable["tag"]):
        raise SystemExit("current stable tag is invalid")
    if not re.fullmatch(r"[0-9][0-9A-Za-z.+-]*-candidate\.[0-9]+", stable["candidate"]):
        raise SystemExit("current candidate tag is invalid")
    if not re.fullmatch(r"[0-9][0-9A-Za-z.+-]*-uconsole", stable["runtime"]):
        raise SystemExit("current runtime is not a uConsole flavour")
    if semver(stable["tested_platform_version"]) < semver(stable["minimum_platform_version"]):
        raise SystemExit("tested platform is below the kernel minimum")
    if not SHA256_RE.fullmatch(stable["bundle_sha256"]):
        raise SystemExit("current stable bundle SHA-256 is invalid")
    package_sha = stable["package_sha256"]
    expected_roles = {
        "linux-image",
        "linux-modules",
        "linux-headers",
        "linux-buildinfo",
        "uconsole-kernel",
        "uconsole-platform",
        "uconsole-plymouth-theme",
    }
    if not isinstance(package_sha, dict) or set(package_sha) != expected_roles or any(
        not SHA256_RE.fullmatch(str(value)) for value in package_sha.values()
    ):
        raise SystemExit("kernel stable transaction package SHA set is incomplete")
    transaction = policy.get("release_transactions", {})
    expected_transaction = {
        "kernel_includes_exact_tested_platform": True,
        "kernel_includes_plymouth_when_applicable": True,
        "kernel_requires_separate_platform_release": False,
        "platform_only_release_allowed_when_kernel_unchanged": True,
        "platform_dependency": "greater-than-or-equal-no-downgrade",
    }
    if transaction != expected_transaction:
        raise SystemExit("kernel/platform stable transaction policy is incomplete")
    versioning = policy.get("platform_versioning", {})
    if versioning.get("scheme") != "semver" or versioning.get("derived_from_kernel") is not False:
        raise SystemExit("platform versioning must be independent SemVer")
    expected_layers = {
        "fast_ci": "source-policy-only",
        "artifact": "signed-content-addressed-receipt-reuse",
        "hardware": "ab-fat-cm4-and-release-typed-fallback",
        "stable_closeout": "readme-release-tag-retention-publication",
    }
    if policy.get("validation_layers") != expected_layers:
        raise SystemExit("validation layers are incomplete")
    expected_fallback = {
        "kernel_rollout": "adjacent-hardware-passed-n-minus-1-kernel",
        "ordinary_boot_asset_update": "previous-known-good-deployment",
        "ordinary_update_same_kernel_allowed": True,
    }
    if policy.get("fallback_policy") != expected_fallback:
        raise SystemExit("release-typed fallback policy is incomplete")
    direct = policy.get("direct_repository")
    if not isinstance(direct, dict):
        raise SystemExit("direct repository policy is missing")
    if direct.get("branch") != "gh-pages":
        raise SystemExit("direct repository branch mismatch")
    if direct.get("url") != "https://blue-1ms.github.io/uconsole-apt":
        raise SystemExit("direct repository URL mismatch")
    if direct.get("suites") != ["stable", "candidate"]:
        raise SystemExit("direct repository suites mismatch")
    if direct.get("candidate_enabled_by_default") is not False:
        raise SystemExit("candidate suite must be disabled by default")
    if direct.get("signed_inrelease_required") is not True:
        raise SystemExit("signed InRelease policy is disabled")
    bootstrap = policy.get("bootstrap")
    expected_bootstrap = {
        "assumes_existing_repository": False,
        "supported_system": "Ubuntu 26.04 arm64 uConsole CM4 Lite",
        "key_url": (
            "https://blue-1ms.github.io/uconsole-apt/"
            "uconsole-archive-keyring.asc"
        ),
        "key_fingerprint": "79C0DBFA56EDF5B9E0F807CE8E817BEBC6F4DA87",
        "keyring_path": "/usr/share/keyrings/uconsole-archive-keyring.asc",
        "source_path": "/etc/apt/sources.list.d/uconsole.sources",
        "quick_setup_allowed": True,
        "quick_setup_https_trust_disclosed": True,
        "verified_setup_required": True,
        "global_trust_forbidden": True,
        "downloaded_shell_forbidden": True,
        "platform_installed_before_kernel": True,
    }
    if bootstrap != expected_bootstrap:
        raise SystemExit("first-install bootstrap policy is incomplete")
    if policy.get("documentation_language") != "en":
        raise SystemExit("documentation language must be English")
    assets = policy.get("required_channel_assets")
    expected = {
        "CHANNEL-RECEIPT.json",
        "SHA256SUMS",
        "uconsole-archive-keyring.asc",
        "dists/stable/InRelease",
        "dists/candidate/InRelease",
    }
    if not isinstance(assets, list) or set(assets) != expected or len(assets) != len(expected):
        raise SystemExit("required channel asset set is incomplete or duplicated")
    if policy.get("release_tag_patterns") != [
        "<upstream>-candidate.<NN>",
        "<upstream>-stable",
        "platform-<semver>-stable",
    ]:
        raise SystemExit("release tag patterns are incomplete")
    if set(policy.get("forbidden_publish_options", [])) != {
        "--clobber",
        "floating-latest-tag",
    }:
        raise SystemExit("forbidden publish options are incomplete")
    required_docs = [
        ROOT / "README.md",
        ROOT / "docs/bootstrap.md",
        ROOT / "docs/release-policy.md",
        ROOT / "SECURITY.md",
        ROOT / "LICENSE",
        ROOT / "LICENSE-DOCS",
        ROOT / "NOTICE",
        ROOT / "docs/releases" / f"{stable['tag']}.md",
    ]
    platform_releases = policy.get("published_platform_releases", [])
    if not isinstance(platform_releases, list):
        raise SystemExit("published platform release data must be a list")
    for release in platform_releases:
        if not isinstance(release, dict):
            raise SystemExit("published platform release entry is invalid")
        version = release.get("version")
        if release.get("tag") != f"platform-{version}-stable" or not SHA256_RE.fullmatch(
            str(release.get("sha256", ""))
        ):
            raise SystemExit("published platform release identity is invalid")
        semver(version)
        required_docs.append(ROOT / "docs/releases" / f"{release['tag']}.md")
    for path in required_docs:
        if not path.is_file() or not path.read_text(encoding="utf-8").strip():
            raise SystemExit(f"required documentation is missing: {path.relative_to(ROOT)}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_identities = [stable["tag"], stable["runtime"], stable["tested_platform_version"]]
    readme_identities.extend(release["tag"] for release in platform_releases)
    for value in readme_identities:
        if value not in readme:
            raise SystemExit(f"README does not identify the current stable release: {value}")
    release_notes = sorted((ROOT / "docs/releases").glob("*.md"))
    if not release_notes:
        raise SystemExit("tracked GitHub Release notes are missing")
    cjk = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
    for path in sorted(ROOT.rglob("*.md")):
        if ".git" in path.parts:
            continue
        if cjk.search(path.read_text(encoding="utf-8")):
            raise SystemExit(
                f"user-facing documentation must be English: {path.relative_to(ROOT)}"
            )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "## First installation" not in readme or "/main/install.sh" not in readme:
        raise SystemExit("README must point users at the one-command installer")
    script = ROOT / "install.sh"
    installer = script.read_text(encoding="utf-8")
    for expected in (
        expected_bootstrap["key_fingerprint"],
        expected_bootstrap["keyring_path"],
        expected_bootstrap["source_path"],
        "apt-get install --yes --no-remove uconsole-platform",
        "apt-get install --yes --no-remove uconsole-kernel",
    ):
        if expected not in installer:
            raise SystemExit(f"installer is missing: {expected}")
    subprocess.run(["bash", "-n", str(script)], check=True)
    source_block = subprocess.check_output(
        ["bash", "-c", 'source "$1"; write_source', "bash", str(script)],
        text=True,
    ).strip()
    expected_source = """Types: deb
URIs: https://blue-1ms.github.io/uconsole-apt
Suites: stable
Components: main
Architectures: arm64
Signed-By: /usr/share/keyrings/uconsole-archive-keyring.asc
Enabled: yes

Types: deb
URIs: https://blue-1ms.github.io/uconsole-apt
Suites: candidate
Components: main
Architectures: arm64
Signed-By: /usr/share/keyrings/uconsole-archive-keyring.asc
Enabled: no"""
    if source_block != expected_source:
        raise SystemExit("Installer Deb822 source differs from the package-owned source")
    def probe(command: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", "-c", 'source "$1"; shift; ' + command, "bash", str(script), *args],
            text=True, capture_output=True,
        )

    for os_id, version, arch, hardware, state in (
        ("debian", "26.04", "arm64", "clockworkpi,uconsole-cm4", "good"),
        ("ubuntu", "24.04", "arm64", "clockworkpi,uconsole-cm4", "good"),
        ("ubuntu", "26.04", "amd64", "clockworkpi,uconsole-cm4", "good"),
        ("ubuntu", "26.04", "arm64", "raspberrypi,4-compute-module", "good"),
        ("ubuntu", "26.04", "arm64", "clockworkpi,uconsole-cm4", "trying"),
    ):
        if probe('check_target "$@"', os_id, version, arch, hardware, state).returncode != 1:
            raise SystemExit("installer accepted an unsupported target")
    if probe('check_target "$@"', "ubuntu", "26.04", "arm64",
             "clockworkpi,uconsole-cm4", "good").returncode:
        raise SystemExit("installer rejected a supported target")
    with tempfile.TemporaryDirectory() as directory:
        fixture = Path(directory)
        requested, existing = fixture / "requested", fixture / "existing"
        requested.write_text("stable")
        existing.write_text("candidate")
        if probe('check_existing "$@"', str(requested), str(existing)).returncode != 1:
            raise SystemExit("installer accepted conflicting configuration")
        if existing.read_text() != "candidate":
            raise SystemExit("installer rewrote conflicting configuration")
        fake_gpg = 'gpg() { printf "%s\\n" "pub:::::::::" "fpr:::::::::$KEY:"; };'
        for key, expected_rc in ((expected_bootstrap["key_fingerprint"], 0), ("wrong", 1)):
            command = fake_gpg + ' KEY=$1 verify_key dummy dummy'
            if probe(command, key).returncode != expected_rc:
                raise SystemExit("installer did not enforce its signing-key fingerprint")
    print("uConsole APT release policy validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
