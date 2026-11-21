---
name: commit
description: "A rigorous workflow for staging changes, validating locally, proposing a high-quality commit message for user approval, and committing/pushing. Use whenever asked to 'commit', 'create a PR', or via '/commit' or '/commit-verified'."
version: 1.0.0
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [git, commit, pull-request, verification, ci]
    category: software-development
---

# Verified Commit Workflow

The goal of this skill is to ensure code is good enough to be merged according to best practices and standards. When asked to commit changes, NEVER just run `git commit` or bypass checks. Follow this exact sequence.

**CRITICAL INVARIANT**: If the user invokes `/commit` again at any point (even if you already proposed a commit message), you MUST NOT take shortcuts. You must restart the entire workflow from Step 0 from scratch. A second `/commit` is NEVER an approval to bypass staging or validation.

## Step 0: Identify the Target Repository Path
- Resolve the target repository path based on the user's input (e.g., `/commit-verified XXXXX` or `/commit XXXXX`).
  - If the target repository name, alias, or path is explicitly mentioned, resolve it to its accessible path inside the sandbox (usually under `/workspace` or the current working directory).
  - If the target repository is outside the mounted sandbox workspace (check `/home/sandbox/AVAILABLE_RESOURCES.md`), report immediately to the user that the requested host path is not mounted in this sandbox session.
  - If the target repository is ambiguous, unclear, or cannot be resolved, **stop and ask the user to clarify which repository they want to commit to.**
  - If no target is specified at all, default to the current active project workspace (`/workspace` or current working directory).
- **Print the resolved repository path to the user (e.g., "Committing in target repository: /path/to/repo") before performing any other work.**
- **All subsequent git and verification commands must be executed inside this target repository path.**

## Step 1: Verify Branch & Sync (Rebase)
- Check the current active branch (`git branch --show-current`).
- **CRITICAL SAFEGUARD**: If the active branch is `main` or `master`, STOP immediately and ask the user for explicit confirmation before committing directly to `main`/`master`. Suggest creating a feature branch instead.
- If on a feature branch and remote network access to the git host is permitted by the sandbox firewall:
  - Run `git fetch origin` to fetch the latest remote changes.
  - Run `git rebase origin/main` (or `origin/master`) to ensure your branch is up-to-date and prevent PR conflicts. Resolve any conflicts if they occur before proceeding.
  - *Note for dirty working trees*: If the rebase fails due to unstaged changes, use `git stash` to temporarily save changes, run the rebase, and then `git stash pop` to restore them.
- If outbound access to the remote git host is blocked by the sandbox firewall (hermetic mode), note that remote fetch/push must be run on the host or with the appropriate domain enabled, and proceed with local branch verification.

## Step 2: Identify and Stage ALL Relevant Files
- Use `git status -u` (or `git status --untracked-files=all`) and `git diff` to review all modified, untracked, and deleted files.
- Ensure no related untracked files or configuration changes are left behind.
- Stage the files using `git add`.
  - *Note for configuration/sensitive repositories*: Never force-stage (`git add -f`) ignored files, to avoid committing sensitive user credentials or tokens (e.g., credentials, OAuth tokens, personal keys).

## Step 3: Validate CI / Integrity Locally
- You must guarantee that the changes will pass validation BEFORE committing.
- Identify the relevant CI checks and test suites for the current project by explicitly reading the CI configuration files (e.g., `.github/workflows/*.yml`, `Makefile`, `package.json`, `pyproject.toml`).
- Execute the **exact commands** defined in the CI pipeline or project test scripts locally.
- If a check command fails due to missing dependencies that can be installed within the sandbox, install them or fix the local environment so the check runs. NEVER skip a CI check or assume `pre-commit` hooks are an acceptable substitute unless the CI pipeline itself explicitly uses `pre-commit`.
- **For configuration-only or script repositories (where standard CI pipelines are absent):**
  - Ensure all modified or new configuration files (e.g., JSON, YAML, TOML, shell/python scripts) are syntactically valid using parser checks (`jq`, `python3 -c "import json/yaml"`, `bash -n`, `py_compile`).
- If any checks fail, FIX the underlying errors and re-stage the files.
- **CRITICAL**: NEVER use `git commit --no-verify`. If third-party or auto-generated files fail linting, configure the linter to exclude them appropriately. **However, any such exclusions must be explicitly approved by the user before you make them.**

## Step 4: Propose Commit Message and Ask for Approval via clarify
- Write a commit message focusing on the idea, goal, and reasoning (the "why" and intent) behind the change. Avoid describing mechanical code actions or simply listing file movements (e.g., instead of "change model selection in settings.json to X", explain it as "sync settings to match active model configuration").
- Present the proposed commit message clearly in your response (and write it to a scratch file such as `/tmp/commit_msg.txt`).
- **You MUST use the `clarify` tool to request approval — do not end the turn with a plain-text "please approve" prompt.** Use multiple-choice mode with exactly these kinds of options (put each option ONLY in the `choices` array, never in the question text):
  - `Approve — commit with this message`
  - `Edit the message (I'll tell you what to change)`
  - `Skip commit — leave changes staged`
  Example: question = "Approve this commit message?", choices = the three options above.
- Treat only an explicit "approve" selection (or a typed answer clearly approving it via the Other option) as approval. An "Edit" selection means revise the message, show it, and ask again with `clarify` — never commit on an ambiguous response.
- Never run `git commit` until the user has approved via this `clarify` question.

## Step 5: Commit, Push, and PR Management
- Once approved, run `git commit -F /tmp/commit_msg.txt` (or `git commit -m "..."` matching the approved message).
- If requested to push or create/update a pull request (and remote git host access is permitted in the sandbox):
  - Push the branch to remote (`git push -u origin <branch>`).
  - **MANDATORY Cumulative Diff Audit Against Base**:
    - NEVER generate a PR title and body by relying solely on the latest commit or intermediate commit messages.
    - Inspect the full cumulative branch diff against target base:
      ```bash
      git diff origin/main...HEAD --stat
      ```
    - Check all configuration, infrastructure, and schema files touched on the branch (e.g., `params.yaml`, `infra.*.yaml`, Helm `values.yaml`, environment files):
      ```bash
      git diff origin/main...HEAD <config-file>
      ```
    - Explicitly catalog in the PR description all newly added keys, moved blocks, renamed parameters, and structural changes under **Key Changes** and **User Impact & Action Required -> Config Updates**. Stating `None` when configuration files have been added, modified, or restructured is strictly prohibited.
  - Create or update the PR using `gh pr create` or `gh pr edit` with the comprehensive cumulative description.
