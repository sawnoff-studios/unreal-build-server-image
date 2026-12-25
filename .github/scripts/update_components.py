"""
Updates the pinned component versions in the base image pipeline template.

Each pinned component is downloaded from a GitHub release. This script looks up the latest
release for each one, and rewrites the download URL (and checksum, where one is used) in the
template. A summary of the changes is written to the file given by $GITHUB_OUTPUT so it can be
used in a pull request body.

Components that install from a "latest" URL (AWS CLI, CloudWatch Agent, Visual Studio) are
always current at build time and are not handled here.
"""

import json
import os
import re
import sys
import urllib.request

TEMPLATE_PATH = "deploy/infra-base-image-pipeline.yml"

COMPONENTS = [
    {
        "name": "7-Zip",
        "repo": "ip7z/7zip",
        "url_pattern": r"https://github\.com/ip7z/7zip/releases/download/[^/\s]+/7z\d+-x64\.exe",
        "asset_pattern": r"^7z\d+-x64\.exe$",
    },
    {
        "name": "Git",
        "repo": "git-for-windows/git",
        "url_pattern": r"https://github\.com/git-for-windows/git/releases/download/[^/\s]+/Git-[\d.]+-64-bit\.exe",
        "asset_pattern": r"^Git-[\d.]+-64-bit\.exe$",
    },
    {
        "name": "Git LFS",
        "repo": "git-lfs/git-lfs",
        "url_pattern": r"https://github\.com/git-lfs/git-lfs/releases/download/[^/\s]+/git-lfs-windows-v[\d.]+\.exe",
        "asset_pattern": r"^git-lfs-windows-v[\d.]+\.exe$",
    },
    {
        "name": "GitHub Actions Runner",
        "repo": "actions/runner",
        "url_pattern": r"https://github\.com/actions/runner/releases/download/[^/\s]+/actions-runner-win-x64-[\d.]+\.zip",
        "asset_pattern": r"^actions-runner-win-x64-[\d.]+\.zip$",
        # The runner release notes publish the SHA256 of each package between these markers
        "sha_marker": "win-x64",
    },
]


def get_latest_release(repo):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"Accept": "application/vnd.github+json"},
    )

    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")

    with urllib.request.urlopen(request) as response:
        return json.load(response)


def get_release_sha(release, marker):
    match = re.search(
        rf"<!-- BEGIN SHA {re.escape(marker)} -->\s*([0-9a-fA-F]{{64}})\s*<!-- END SHA {re.escape(marker)} -->",
        release.get("body") or "",
    )
    if not match:
        raise RuntimeError(f"SHA256 for {marker} not found in release notes for {release['tag_name']}")
    return match.group(1).upper()


def main():
    # Preserve the template's existing line endings
    with open(TEMPLATE_PATH, encoding="utf-8", newline="") as file:
        template = file.read()

    changes = []

    for component in COMPONENTS:
        current_match = re.search(component["url_pattern"], template)
        if not current_match:
            raise RuntimeError(f"Download URL for {component['name']} not found in {TEMPLATE_PATH}")
        current_url = current_match.group(0)

        release = get_latest_release(component["repo"])
        asset = next(
            (a for a in release["assets"] if re.match(component["asset_pattern"], a["name"])),
            None,
        )
        if not asset:
            raise RuntimeError(f"No matching asset for {component['name']} in release {release['tag_name']}")
        latest_url = asset["browser_download_url"]

        if latest_url == current_url:
            print(f"{component['name']}: up to date ({release['tag_name']})")
            continue

        current_version = current_url.split("/")[-2]
        print(f"{component['name']}: {current_version} -> {release['tag_name']}")
        template = template.replace(current_url, latest_url)

        if "sha_marker" in component:
            # Replace the checksum that follows the download URL
            sha = get_release_sha(release, component["sha_marker"])
            url_index = template.index(latest_url)
            sha_match = re.compile(r"'[0-9A-Fa-f]{64}'").search(template, url_index)
            if not sha_match:
                raise RuntimeError(f"Checksum for {component['name']} not found in {TEMPLATE_PATH}")
            template = template[: sha_match.start()] + f"'{sha}'" + template[sha_match.end():]

        changes.append(f"| {component['name']} | `{current_version}` | `{release['tag_name']}` | {release['html_url']} |")

    if not changes:
        print("All components are up to date")
        return

    with open(TEMPLATE_PATH, "w", encoding="utf-8", newline="") as file:
        file.write(template)

    summary = "\n".join(["| Component | Current | Latest | Release notes |", "| --- | --- | --- | --- |", *changes])

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"summary<<EOF\n{summary}\nEOF\n")
    else:
        print(summary)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
