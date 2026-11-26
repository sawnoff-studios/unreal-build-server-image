# Remaining work

Outstanding follow-ups from the November 2026 review of this repository. Remove each item once it's done.

## 1. Test the scoped IAM policy

The deploy role's AWS managed `*FullAccess` policies were replaced with the scoped `UnrealBuildServerImage` policy (now v60; the policy in `README.md` matches it). The new policy was checked with Access Analyzer and the IAM policy simulator, but no deploy has run with it yet.

- [ ] Run each deploy workflow and confirm it succeeds:
  ```
  gh workflow run deploy-log-bucket.yml
  gh workflow run deploy-runner-token-lambda.yml
  gh workflow run deploy-image-pipelines.yml
  ```
- [ ] If a deploy fails with `AccessDenied`, the stack rolls back. Add the missing action to both the live policy and `README.md`.
- [ ] To undo the change entirely, set policy version v59 as the default and re-attach `AmazonS3FullAccess`, `AWSCloudFormationFullAccess` and `AWSLambda_FullAccess` to `UnrealBuildServerImageBuilderRole`.

A normal deploy won't exercise two parts of the policy: creating the log bucket, and reading AWS's Windows parent image for the base recipe. They're only used if a stack is recreated or the base recipe is rebuilt.

## 2. Build the images

None of the review's changes to the image build have run on an instance yet: installer exit-code checks, SHA256 checks, the pinned Visual Studio installer, `git config --system` and the hidden progress bars. The run workflow waiting for the build hasn't been tested either.

- [ ] `gh workflow run run-image-pipeline.yml -f image=base` and confirm the run fails or succeeds with the build
- [ ] Once the base image is `AVAILABLE`, run each engine version (`-f image=5.4` to `-f image=5.8`)

## 3. Visual Studio toolchain (branch `fix/visual-studio-toolchain`)

Each engine's `Engine/Config/Windows/Windows_SDK.json` bans MSVC 14.39. 5.4 to 5.6 prefer 14.38, and 5.7 and 5.8 prefer 14.44 (35211 or later). The branch drops 14.39, adds 14.44 with the ATL libraries, Windows 11 SDK 22621 and the .NET 4.6.2 targeting pack, and fails the build if 14.38 or 14.44 is missing.

- [ ] Review and merge the branch. Merging redeploys the base stack
- [ ] Rebuild the base image, then check the build log's `MSVC toolsets:` line. If 14.44 is below 35211, 5.7 and 5.8 will fall back to 14.38, which still works
- [ ] Later: 5.8 also prefers MSVC 14.50, which comes with Visual Studio 2026. Consider moving to it once Visual Studio 2022 is no longer needed for 5.4 to 5.6

## 4. GitHub App key

- [ ] Revoke the old GitHub App private key if it hasn't been already. The rotated key is in use and the runner token Lambda has been tested with it
