#!/usr/bin/env python3
"""Keep the container images and release binaries an app pins in sync with upstream.

Apps use upstream images, release binaries or checksummed source archives, so "updating the app" means bumping a tag/version (and checksums)
wherever it is written down — `<addon>/Dockerfile`, the README/DOCS — plus the
add-on version in `<addon>/config.yaml`.

Dependabot cannot do that here: its Docker ecosystem only reads literal `FROM`
lines, and these Dockerfiles resolve every image/version through `ARG`. Hence this
script, which rewrites the pins in each file that carries them.

    pins.py check              verify every pin in the repo is self-consistent
    pins.py bump --addon NAME  pull the newest tags/releases and rewrite the pins
    pins.py list               apps found in the repo, for the workflow matrices

No third-party dependencies: it runs on a stock `ubuntu-latest` python3.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# The add-on base images. The Alpine base pins libcrypto3/libssl3 to an exact version,
# so letting it fall behind the Alpine index breaks `apk add` for any package that needs
# the newer libraries — which is how the garage build broke at 1.3.6.
BASE_IMAGES = ("hassio-addons/base", "hassio-addons/debian-base")

# Apps are discovered, not listed: every top-level folder with a config.yaml is an
# app (folders starting with "." are disabled). Adding or removing an app is just
# adding or removing its folder — no list to update here or in the workflows.
#
# A tracked app is either:
# 0. Bluadio pins the upstream source version and archive digest for its app patch.
# 1. One whose Dockerfile pins GHCR images other than the add-on base image. Those
#    `images` must all publish the same tag and drive the add-on version.
# 2. One whose Dockerfile pins a GitHub Release binary using:
#    ARG <PREFIX>_VERSION=<semver>
#    ARG <PREFIX>_SHA256_ARM64=<64-hex>
#    ARG <PREFIX>_SHA256_X86_64=<64-hex>
#    (where <PREFIX> is addon.name.upper()).
# Base images, when pinned, are followed too and only bump the packaging revision.
IMAGE_PIN = re.compile(r"ghcr\.io/([\w./-]+):\S+")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
TEXT_SUFFIXES = {".yaml", ".yml", ".md", ".sh", ".conf", ".json", ".template", ""}
# The changelog records the tags of past releases. Those are history, not pins: reading
# them makes an app look like it pins two versions, and rewriting them would falsify what
# an earlier release actually shipped.
HISTORY_FILES = {"CHANGELOG.md"}


def read_release_pin(addon: Path, prefix: str) -> tuple[str, str, str] | None:
    dockerfile = addon / "Dockerfile"
    if not dockerfile.is_file():
        return None
    text = dockerfile.read_text(encoding="utf-8")
    ver = re.search(rf"^ARG\s+{re.escape(prefix)}_VERSION=(\S+)\s*$", text, re.MULTILINE)
    arm = re.search(rf"^ARG\s+{re.escape(prefix)}_SHA256_ARM64=(\S+)\s*$", text, re.MULTILINE)
    amd = re.search(rf"^ARG\s+{re.escape(prefix)}_SHA256_X86_64=(\S+)\s*$", text, re.MULTILINE)
    if not (ver and arm and amd):
        return None
    return ver.group(1).strip(), arm.group(1).strip(), amd.group(1).strip()


def tracked_config(addon: Path) -> dict:
    dockerfile = addon / "Dockerfile"
    if not dockerfile.is_file():
        return {}
    text = dockerfile.read_text(encoding="utf-8")
    pinned = IMAGE_PIN.findall(text)
    base_images = [b for b in BASE_IMAGES if b in pinned]
    # The uv build stage has its own version, independent of the app.
    prefix = addon.name.upper()
    if addon.name == "bluadio":
        args = dict(re.findall(r"^ARG (\w+)=(\S+)$", text, re.MULTILINE))
        return {
            "source": args.get(f"{prefix}_VERSION", ""),
            "checksum": args.get(f"{prefix}_SOURCE_SHA256", ""),
            "base_images": base_images,
        }
    images = sorted({i for i in pinned if i not in BASE_IMAGES})
    if images:
        return {
            "images": images,
            "release_url": f"https://github.com/eigger/{addon.name}/releases/tag/v{{version}}",
            "base_images": base_images,
        }
    if read_release_pin(addon, prefix) is not None:
        return {
            "github_release": {
                "repo": f"eigger/{addon.name}",
                "prefix": prefix,
            },
            "release_url": f"https://github.com/eigger/{addon.name}/releases/tag/v{{version}}",
            "base_images": base_images,
        }
    return {}


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


# --------------------------------------------------------------------------- ghcr


def _ghcr_token(image: str) -> str:
    url = f"https://ghcr.io/token?scope=repository:{image}:pull&service=ghcr.io"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)["token"]


def ghcr_tags(image: str) -> list[str]:
    """Every tag of a public GHCR image. The registry paginates at 100 by default
    and signals more pages through a Link header, so a naive single GET silently
    reports a months-old tag as the newest one."""
    token = _ghcr_token(image)
    tags: list[str] = []
    path = f"/v2/{image}/tags/list?n=1000"
    while path:
        req = urllib.request.Request(
            f"https://ghcr.io{path}", headers={"Authorization": f"Bearer {token}"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            tags.extend(json.load(resp).get("tags") or [])
            link = resp.headers.get("Link", "")
        match = re.search(r'<([^>]+)>;\s*rel="next"', link)
        path = match.group(1) if match else ""
    return tags


def latest_version(image: str) -> str:
    versions = [t for t in ghcr_tags(image) if SEMVER.match(t)]
    if not versions:
        raise SystemExit(f"{image} publishes no semver tag")
    return max(versions, key=version_key)


def latest_common_version(images: list[str]) -> str:
    shared: set[str] | None = None
    for image in images:
        semver = {t for t in ghcr_tags(image) if SEMVER.match(t)}
        shared = semver if shared is None else (shared & semver)
    if not shared:
        raise SystemExit(f"no semver tag published by all of {', '.join(images)}")
    return max(shared, key=version_key)


# ----------------------------------------------------------------- github release


def _github_get(url: str) -> bytes:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "hassio-apps-pins",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def github_latest_release(repo: str) -> str:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    data = json.loads(_github_get(url).decode("utf-8"))
    tag = str(data.get("tag_name") or "").strip()
    version = tag.removeprefix("v")
    if not SEMVER.match(version):
        raise SystemExit(f"{repo}: latest release tag {tag!r} is not semver")
    return version


def github_release_checksums(repo: str, version: str, app_name: str) -> tuple[str, str]:
    url = f"https://github.com/{repo}/releases/download/v{version}/SHA256SUMS"
    raw = _github_get(url).decode("utf-8")
    checksums: dict[str, str] = {}
    for line in raw.splitlines():
        parts = line.strip().split()
        if len(parts) == 2:
            checksums[parts[1].lstrip("*")] = parts[0].lower()
    arm_name = f"{app_name}-{version}-linux-arm64.tar.gz"
    amd_name = f"{app_name}-{version}-linux-x86_64.tar.gz"
    arm_sha = checksums.get(arm_name, "")
    amd_sha = checksums.get(amd_name, "")
    if not SHA256.match(arm_sha):
        raise SystemExit(f"{repo} v{version}: invalid or missing SHA256 for {arm_name}")
    if not SHA256.match(amd_sha):
        raise SystemExit(f"{repo} v{version}: invalid or missing SHA256 for {amd_name}")
    return arm_sha, amd_sha


def repin_release(
    addon: Path,
    prefix: str,
    new_ver: str,
    sha_arm64: str,
    sha_x86_64: str,
) -> None:
    dockerfile = addon / "Dockerfile"
    text = dockerfile.read_text(encoding="utf-8")
    text = re.sub(
        rf"^(ARG\s+{re.escape(prefix)}_VERSION=)\S+\s*$",
        rf"\g<1>{new_ver}",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    text = re.sub(
        rf"^(ARG\s+{re.escape(prefix)}_SHA256_ARM64=)\S+\s*$",
        rf"\g<1>{sha_arm64}",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    text = re.sub(
        rf"^(ARG\s+{re.escape(prefix)}_SHA256_X86_64=)\S+\s*$",
        rf"\g<1>{sha_x86_64}",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    dockerfile.write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------- files


def addon_dirs() -> list[Path]:
    return sorted(
        p.parent
        for p in REPO_ROOT.glob("*/config.yaml")
        if not p.parent.name.startswith(".")
    )


def text_files(addon: Path) -> list[Path]:
    """Every readable text file of an app — icons and other binaries are skipped."""
    files = []
    for path in sorted(addon.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.name in HISTORY_FILES:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        files.append(path)
    return files


def pinned_tags(addon: Path, image: str) -> dict[Path, set[str]]:
    pattern = re.compile(rf"ghcr\.io/{re.escape(image)}:(\S+?)(?=[\s`'\"]|$)")
    found: dict[Path, set[str]] = {}
    for path in text_files(addon):
        tags = set(pattern.findall(path.read_text(encoding="utf-8")))
        if tags:
            found[path] = tags
    return found


def single_pin(addon: Path, images: list[str]) -> str:
    tags = {
        tag
        for image in images
        for tagset in pinned_tags(addon, image).values()
        for tag in tagset
    }
    if len(tags) != 1:
        raise SystemExit(f"{addon.name}: {images} disagree on a tag {sorted(tags)}")
    return tags.pop()


def repin(addon: Path, image: str, old: str, new: str) -> None:
    for path in pinned_tags(addon, image):
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace(f"ghcr.io/{image}:{old}", f"ghcr.io/{image}:{new}"),
            encoding="utf-8",
        )


def addon_version(addon: Path) -> str:
    text = (addon / "config.yaml").read_text(encoding="utf-8")
    match = re.search(r'^version:\s*"?([^"\n]+)"?\s*$', text, re.MULTILINE)
    if not match:
        raise SystemExit(f"{addon.name}/config.yaml has no version")
    return match.group(1).strip()


def set_addon_version(addon: Path, version: str) -> None:
    config = addon / "config.yaml"
    config.write_text(
        re.sub(
            r'^version:\s*"?[^"\n]+"?\s*$',
            f'version: "{version}"',
            config.read_text(encoding="utf-8"),
            count=1,
            flags=re.MULTILINE,
        ),
        encoding="utf-8",
    )


def next_revision(version: str) -> str:
    """An app's version is the upstream tag plus an optional packaging revision,
    so a base-image-only change goes 1.3.6 -> 1.3.6.1 -> 1.3.6.2."""
    parts = version.split(".")
    if len(parts) > 3:
        return ".".join(parts[:-1] + [str(int(parts[-1]) + 1)])
    return f"{version}.1"


# --------------------------------------------------------------------------- check


def cmd_check() -> int:
    problems: list[str] = []
    for addon in addon_dirs():
        tracked = tracked_config(addon)
        for image in list(tracked.get("images", [])) + list(BASE_IMAGES):
            per_file = pinned_tags(addon, image)
            tags = {tag for tagset in per_file.values() for tag in tagset}
            if len(tags) > 1:
                where = ", ".join(
                    f"{p.relative_to(REPO_ROOT)}={'/'.join(sorted(t))}"
                    for p, t in per_file.items()
                )
                problems.append(f"{addon.name}: {image} pinned to {sorted(tags)} ({where})")

        if not tracked:
            continue

        if "images" in tracked:
            upstream = {
                tag
                for image in tracked["images"]
                for tagset in pinned_tags(addon, image).values()
                for tag in tagset
            }
            if len(upstream) != 1:
                problems.append(
                    f"{addon.name}: images disagree on the upstream tag {sorted(upstream)}"
                )
                continue
            pin = upstream.pop()
        elif "source" in tracked:
            pin = tracked["source"]
            if not SEMVER.fullmatch(pin) or not SHA256.fullmatch(tracked["checksum"]):
                problems.append(f"{addon.name}: invalid source version or SHA256")
                continue
        else:
            gh = tracked["github_release"]
            release_pin = read_release_pin(addon, gh["prefix"])
            if release_pin is None:
                problems.append(f"{addon.name}: missing GitHub Release pin ARGs")
                continue
            pin, sha_arm64, sha_x86_64 = release_pin
            if not SEMVER.match(pin):
                problems.append(f"{addon.name}: {gh['prefix']}_VERSION {pin!r} is not semver")
                continue
            if not SHA256.match(sha_arm64):
                problems.append(
                    f"{addon.name}: {gh['prefix']}_SHA256_ARM64 {sha_arm64!r} is not 64-char hex"
                )
                continue
            if not SHA256.match(sha_x86_64):
                problems.append(
                    f"{addon.name}: {gh['prefix']}_SHA256_X86_64 {sha_x86_64!r} is not 64-char hex"
                )
                continue

        version = addon_version(addon)
        if version != pin and not version.startswith(f"{pin}."):
            problems.append(
                f"{addon.name}: config.yaml version {version!r} does not track upstream {pin!r}"
            )
        changelog = (addon / "CHANGELOG.md").read_text(encoding="utf-8")
        if f"## {version}" not in changelog:
            problems.append(f"{addon.name}: CHANGELOG.md has no '## {version}' section")

    for problem in problems:
        print(f"::error::{problem}")
    print("pins are consistent" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


# ---------------------------------------------------------------------------- bump


def cmd_list() -> int:
    apps = [a.name for a in addon_dirs()]
    tracked = [a.name for a in addon_dirs() if tracked_config(a)]
    print(json.dumps({"apps": apps, "tracked": tracked}))
    return _emit(apps=json.dumps(apps), tracked=json.dumps(tracked))


def cmd_bump(name: str) -> int:
    addon = REPO_ROOT / name
    if not addon.is_dir():
        raise SystemExit(f"{addon} does not exist")
    tracked = tracked_config(addon)
    if not tracked:
        raise SystemExit(f"{name} pins no upstream image or release, nothing to track")

    notes: list[str] = []
    title = ""
    old_upstream = ""
    new_upstream = ""
    upstream_moved = False

    if "images" in tracked:
        old_upstream = single_pin(addon, tracked["images"])
        new_upstream = latest_common_version(tracked["images"])
        upstream_moved = bool(
            SEMVER.match(old_upstream) and version_key(new_upstream) > version_key(old_upstream)
        )
        if upstream_moved:
            for image in tracked["images"]:
                repin(addon, image, old_upstream, new_upstream)
            images = "/".join(f"`{i.split('/')[-1]}`" for i in tracked["images"])
            note = f"Follow upstream to {images} **{new_upstream}**"
            release = tracked.get("release_url")
            if release:
                note += f" ([release notes]({release.format(version=new_upstream)}))"
            notes.append(note)
            title = f"chore({name}): follow upstream to {new_upstream}"
    elif "source" in tracked:
        old_upstream = tracked["source"]
        repo = f"eigger/{name}"
        new_upstream = github_latest_release(repo)
        upstream_moved = version_key(new_upstream) > version_key(old_upstream)
        if upstream_moved:
            url = f"https://codeload.github.com/{repo}/tar.gz/refs/tags/v{new_upstream}"
            with urllib.request.urlopen(url, timeout=60) as response:
                checksum = hashlib.file_digest(response, "sha256").hexdigest()
            dockerfile = addon / "Dockerfile"
            text = dockerfile.read_text(encoding="utf-8")
            prefix = name.upper()
            for key, old, new in (
                ("VERSION", old_upstream, new_upstream),
                ("SOURCE_SHA256", tracked["checksum"], checksum),
            ):
                text = text.replace(f"ARG {prefix}_{key}={old}", f"ARG {prefix}_{key}={new}")
            dockerfile.write_text(text, encoding="utf-8")
            notes.append(f"Follow upstream to `{name}` **{new_upstream}**")
            title = f"chore({name}): follow upstream to {new_upstream}"
    else:
        gh = tracked["github_release"]
        release_pin = read_release_pin(addon, gh["prefix"])
        if release_pin is None:
            raise SystemExit(f"{name}: missing GitHub Release pin ARGs")
        old_upstream, _old_arm64, _old_x86_64 = release_pin
        new_upstream = github_latest_release(gh["repo"])
        upstream_moved = bool(
            SEMVER.match(old_upstream) and version_key(new_upstream) > version_key(old_upstream)
        )
        if upstream_moved:
            arm_sha, amd_sha = github_release_checksums(gh["repo"], new_upstream, name)
            repin_release(addon, gh["prefix"], new_upstream, arm_sha, amd_sha)
            note = f"Follow upstream to `{name}` **{new_upstream}**"
            release = tracked.get("release_url")
            if release:
                note += f" ([release notes]({release.format(version=new_upstream)}))"
            notes.append(note)
            title = f"chore({name}): follow upstream to {new_upstream}"

    for base_image in tracked.get("base_images", []):
        old_base = single_pin(addon, [base_image])
        new_base = latest_version(base_image)
        if version_key(new_base) > version_key(old_base):
            repin(addon, base_image, old_base, new_base)
            notes.append(f"Base image `{old_base}` → **`{new_base}`**")
            if not title:
                title = f"chore({name}): update the base image to {new_base}"

    if not notes:
        print(f"{name}: nothing to update (upstream {old_upstream})")
        return _emit(updated=False, addon=name, version=addon_version(addon))

    version = new_upstream if upstream_moved else next_revision(addon_version(addon))
    set_addon_version(addon, version)

    entry = f"## {version}\n\n" + "\n".join(f"- {note}" for note in notes)
    changelog = addon / "CHANGELOG.md"
    text = changelog.read_text(encoding="utf-8")
    head, sep, rest = text.partition("\n\n")
    changelog.write_text(f"{head}{sep}{entry}\n\n{rest}", encoding="utf-8")

    print(f"{name}: {version}\n" + "\n".join(f"  - {note}" for note in notes))
    return _emit(
        updated=True,
        addon=name,
        version=version,
        title=title,
        notes="\n".join(f"- {note}" for note in notes),
    )


def _emit(**outputs) -> int:
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return 0
    with open(path, "a", encoding="utf-8") as fh:
        for key, value in outputs.items():
            value = str(value).lower() if isinstance(value, bool) else str(value)
            if "\n" in value:
                fh.write(f"{key}<<PINS_EOF\n{value}\nPINS_EOF\n")
            else:
                fh.write(f"{key}={value}\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="verify the pins in the repo are consistent")
    sub.add_parser("list", help="print the apps as JSON (all, and the tracked ones)")
    bump = sub.add_parser("bump", help="rewrite an app's pins to the newest tags")
    bump.add_argument("--addon", required=True)
    args = parser.parse_args()
    if args.command == "list":
        return cmd_list()
    return cmd_check() if args.command == "check" else cmd_bump(args.addon)


if __name__ == "__main__":
    sys.exit(main())
