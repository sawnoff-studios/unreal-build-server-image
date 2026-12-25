# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

CloudFormation templates and GitHub Actions workflows that build Windows Server 2025 AMIs for self-hosted Unreal Engine build servers using EC2 Image Builder, plus a small SAM Lambda that issues GitHub Actions runner registration tokens. Everything deploys to `ap-southeast-2` through GitHub Actions (OIDC role in the `IAM_ROLE` secret). There is no local build or test suite.

## Commands

There are no tests. Useful checks before committing:

```sh
sam validate --template-file deploy/infra-runner-token-lambda.yml   # SAM template
cfn-lint deploy/*.yml                                                # if installed (it isn't by default here)
```

Image builds are started manually, after the stacks exist:

```sh
gh workflow run run-image-pipeline.yml -f image=base
gh workflow run run-image-pipeline.yml -f image=5.7
```

**Pushing to `main` deploys.** The `deploy-*` workflows run on pushes that touch their templates, so don't push casually.

## Architecture

Stacks depend on each other through CloudFormation exports, so they must be deployed in this order:

1. **Log bucket** (`infra-log-bucket.yml`) exports `ImageBuilderLogBucketName`, imported by both pipeline templates. Logs expire after `LogRetentionDays` (90).
2. **Base image pipeline** (`infra-base-image-pipeline.yml`) runs the AWS-managed `update-windows` component first, then installs the AWS CLI, CloudWatch Agent, 7-Zip, Git (with its bundled Git LFS), the GitHub Actions runner and Visual Studio 2022. It exports `UnrealBuildServerBaseImage`, an Image Builder image ARN ending in `/x.x.x` so engine builds always use the latest base image. Image ARNs are lowercase, which is why the template has a small Lambda-backed `Custom::Lowercase` resource.
3. **Engine image pipelines** (`infra-image-pipeline.yml`): one stack per Unreal version from a single template, parameterised by `UnrealMajorVersion`/`UnrealMinorVersion`. Each downloads `UE_<major>.<minor>.zip` from the files bucket (`FilesBucketName`), extracts it with 7-Zip to `C:\Program Files\Epic Games\UE_<major>.<minor>`, and grants `NETWORK SERVICE` modify rights (the account the runner uses).

Both pipeline templates have an `AWS::ImageBuilder::LifecyclePolicy` that keeps the newest `ImageRetentionCount` (3) images of their recipe and deletes older images with their AMIs and snapshots. Its execution role is named `WindowsServer2025-Unreal-Engine-*` so the deploy role's existing IAM patterns cover it. Those patterns are `role/*WindowsServer2025-Unreal-Engine-*`, not `role/executionServiceEC2Role/...`, because CloudFormation calls `iam:GetRole` before a role exists and during rollback, when IAM checks the ARN without its path.

Image Builder components and recipes can't be changed once a version exists, so every one takes its `Version` from the `ImageBuilderVersion` parameter. `deploy-image-pipelines.yml` passes `1.0.<run number>`, so each deploy creates new, higher versions and CloudFormation replaces them during a normal stack update. The version must keep increasing: the base image export ends in `x.x.x`, which picks the highest version. Renaming or moving the workflow file resets `github.run_number`, which would break that (changing its `name:` is fine).

The **runner token Lambda** (`infra-runner-token-lambda.yml`, code in `runner-token/`) signs a GitHub App JWT, exchanges it for an installation token, and returns an org runner registration token. Its credentials are in the Secrets Manager secret `/github/actions/runner-app` as JSON (`app_id`, `installation_id`, `private_key` as a PEM or base64-encoded PEM). The deploy workflow writes that secret from the `LAMBDA_APP_*` GitHub secrets before `sam deploy`; the template only references it by name and must not create it.

To add an engine version, add it to two places: the `DeployEngineStack` matrix in `deploy-image-pipelines.yml`, and both the `image` input options and the `PROJECT_NAME` `fromJSON` map in `run-image-pipeline.yml`.

## Image Builder component conventions

- Component `Data` blocks use `!Sub`, so PowerShell `${...}` must be escaped as `${!...}` (e.g. `${!env:ProgramFiles(x86)}`).
- Download URLs are template parameters with defaults at the top of `infra-base-image-pipeline.yml`. Pinned downloads (7-Zip, Git, runner, Visual Studio) each have a matching `*Sha256` parameter that is checked after download. **Change the URL and the SHA together**, or the build fails.
  - For GitHub releases, verify a new hash against the published digest: `gh api repos/<owner>/<repo>/releases/tags/<tag> --jq '.assets[] | select(.name=="<file>") | .digest'`.
  - The Visual Studio URL is the versioned target that `https://aka.ms/vs/17/release/vs_community.exe` redirects to (`curl -sI` shows it). The SHA256 is also the last path segment of that URL.
- Each PowerShell step sets `$ErrorActionPreference = "Stop"` and checks the exit code (`Start-Process ... -Wait -PassThru` for installers, `$LASTEXITCODE` for native commands). MSI installers and Visual Studio also accept 3010 (reboot required).
- Machine-wide settings must reach the runner's service account, not the build user, so use `git config --system`, not `--global`.

## IAM

The deploy role is `UnrealBuildServerImageBuilderRole`. Its trust policy is limited to this repo. Its only permissions come from the customer-managed policy `UnrealBuildServerImage`, which is scoped to this project's resource names: stacks `Unreal*`, Image Builder `install-*`/`windowsserver2025-unreal-engine-*`, IAM roles and profiles named after the stacks, the two Lambda functions, and the two S3 buckets. `README.md` holds the same policy with placeholders. Renaming a resource, or adding a new AWS resource type to a template, needs a matching policy change, or the deploy fails with AccessDenied and rolls back. When that happens, update both the live policy and the README. The live policy is near IAM's 6,144-character limit for managed policies. The managed policy is at IAM's 5-version limit, so creating a version means deleting the oldest non-default one first. The role's `MaxSessionDuration` is 6 hours so `run-image-pipeline.yml` can wait for a build, which takes over an hour, with one set of credentials.

Required GitHub secrets: `IAM_ROLE`, `SNS_TOPIC_ARN`, `LAMBDA_APP_ID`, `LAMBDA_APP_INSTALLATION_ID`, `LAMBDA_APP_PRIVATE_KEY` (PEM, or base64-encoded PEM).
