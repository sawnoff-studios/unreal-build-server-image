"""
Updates the pinned component versions in the base image pipeline template.

Each pinned component has a URL parameter and a SHA256 parameter in the template. This script
looks up the latest release of each one, and rewrites the defaults of those parameters. A summary
of the changes is written to the file given by $GITHUB_OUTPUT so it can be used in a pull request
body.

Components that install from a "latest" URL (AWS CLI, CloudWatch Agent) are always current at
build time and are not handled here.
"""

import hashlib
import json
import os
import re
import sys
import urllib.request

TEMPLATE_PATH = "deploy/infra-base-image-pipeline.yml"

# Components downloaded from a GitHub release
GITHUB_COMPONENTS = [
    {
        "name": "7-Zip",
        "repo": "ip7z/7zip",
        "asset_pattern": r"^7z\d+-x64\.exe$",
        "url_parameter": "SevenZipInstallerUrl",
        "sha_parameter": "SevenZipInstallerSha256",
    },
    {
        "name": "Git",
        "repo": "git-for-windows/git",
        "asset_pattern": r"^Git-[\d.]+-64-bit\.exe$",
        "url_parameter": "GitInstallerUrl",
        "sha_parameter": "GitInstallerSha256",
    },
    {
        "name": "GitHub Actions Runner",
        "repo": "actions/runner",
        "asset_pattern": r"^actions-runner-win-x64-[\d.]+\.zip$",
        "url_parameter": "GitHubActionsRunnerUrl",
        "sha_parameter": "GitHubActionsRunnerSha256",
    },
]

# The Visual Studio 2022 Community bootstrapper for the current release
VISUAL_STUDIO_URL = "https://aka.ms/vs/17/release/vs_community.exe"


def open_url(url, github=False):
    request = urllib.request.Request(url)

    if github:
        request.add_header("Accept", "application/vnd.github+json")
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            request.add_header("Authorization", f"Bearer {token}")

    return urllib.request.urlopen(request)


def get_parameter_default(template, parameter):
    match = re.search(rf"^  {parameter}:\r?\n(?:    .*\r?\n)*?    Default: (\S+)", template, re.MULTILINE)
    if not match:
        raise RuntimeError(f"Default for parameter {parameter} not found in {TEMPLATE_PATH}")
    return match


def set_parameter_default(template, parameter, value):
    match = get_parameter_default(template, parameter)
    return template[: match.start(1)] + value + template[match.end(1):]


def get_latest_github_component(component):
    with open_url(f"https://api.github.com/repos/{component['repo']}/releases/latest", github=True) as response:
        release = json.load(response)

    asset = next((a for a in release["assets"] if re.match(component["asset_pattern"], a["name"])), None)
    if not asset:
        raise RuntimeError(f"No matching asset for {component['name']} in release {release['tag_name']}")

    digest = asset.get("digest") or ""
    if not digest.startswith("sha256:"):
        raise RuntimeError(f"No SHA256 digest for {asset['name']} in release {release['tag_name']}")

    return asset["browser_download_url"], digest.removeprefix("sha256:").upper(), release["tag_name"], release["html_url"]


def get_latest_visual_studio():
    with open_url(VISUAL_STUDIO_URL) as response:
        url = response.url
        sha = hashlib.sha256(response.read()).hexdigest().upper()

    # The redirected download URL contains the installer's SHA256, so confirm it matches
    if f"/{sha.lower()}/" not in url.lower():
        raise RuntimeError(f"Visual Studio installer checksum {sha} does not match its download URL {url}")

    return url, sha, sha[:12].lower(), "https://learn.microsoft.com/visualstudio/releases/2022/release-notes"


def main():
    # Preserve the template's existing line endings
    with open(TEMPLATE_PATH, encoding="utf-8", newline="") as file:
        template = file.read()

    components = [(c, lambda c=c: get_latest_github_component(c)) for c in GITHUB_COMPONENTS]
    components.append(
        (
            {
                "name": "Visual Studio 2022 Community",
                "url_parameter": "VisualStudioInstallerUrl",
                "sha_parameter": "VisualStudioInstallerSha256",
            },
            get_latest_visual_studio,
        )
    )

    changes = []

    for component, get_latest in components:
        current_url = get_parameter_default(template, component["url_parameter"]).group(1)
        current_sha = get_parameter_default(template, component["sha_parameter"]).group(1)
        latest_url, latest_sha, latest_version, release_notes = get_latest()

        if latest_url == current_url and latest_sha == current_sha:
            print(f"{component['name']}: up to date ({latest_version})")
            continue

        if component in GITHUB_COMPONENTS:
            current_version = current_url.split("/")[-2]
        else:
            current_version = current_sha[:12].lower()

        print(f"{component['name']}: {current_version} -> {latest_version}")
        template = set_parameter_default(template, component["url_parameter"], latest_url)
        template = set_parameter_default(template, component["sha_parameter"], latest_sha)
        changes.append(f"| {component['name']} | `{current_version}` | `{latest_version}` | {release_notes} |")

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
