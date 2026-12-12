---
name: gh-auth
description: "Authenticate the GitHub CLI (gh) on demand inside a headless sandbox using OAuth Device Flow. Use whenever gh commands fail with 'not logged into any GitHub hosts', 'GH_TOKEN' is missing, or before running gh pr/issue/repo/run commands when unauthenticated."
version: 1.0.0
user-invocable: true
platforms: [linux, macos, windows]
tags: [github, gh, auth, oauth, sandbox]
category: software-development
---

# GitHub CLI (`gh`) On-Demand Authentication

No static `GH_TOKEN` is pre-injected into the sandbox. Authenticate dynamically on demand using GitHub's OAuth Device Flow (no browser is needed inside the container).

## Workflow

1. **Check current status**:
   ```bash
   gh auth status
   ```
   If already authenticated, stop and proceed with the user's task.

2. **Start OAuth Device Flow in the background** (never block a foreground tool call, and pipe a newline so `gh` does not hang on the "Press Enter" prompt):
   ```bash
   rm -f /tmp/gh-auth.log
   printf '\n' | gh auth login -h github.com -p https -w > /tmp/gh-auth.log 2>&1 &
   sleep 2 && cat /tmp/gh-auth.log
   ```
   If `/tmp/gh-auth.log` does not yet show the one-time code, wait another 2 seconds and read it again.

3. **Prompt the user and STOP your turn**:
   - Print the exact one-time code (e.g. `XXXX-XXXX`) and `https://github.com/login/device` clearly in your reply.
   - **End your turn immediately** — do NOT keep polling, sleeping, or calling `Terminal Read` while waiting. Let the user approve in their host browser and reply when done.

4. **Verify and resume**:
   - Once the user replies, run `gh auth status` to verify login succeeded, then continue the original task.
