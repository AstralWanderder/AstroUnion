# Operations: machine recovery, SSH, and emergency rollback

This file is for humans and authorized operators only. It is stored in `.github/OPS.md`, which is not part of `dist/` and must never be served by GitHub Pages (`ship`/`verify-live` assert HTTP 404 for it).

## 1. Repositories and local paths (baseline)
- AR remote: `git@github.com:AstralWanderder/AstralResonance.git` (GitHub repo name `AstralWanderder/AstralResonance`), local canonical inner repo: `D:\Axon\Poiema\Media\AstralResonance\GitHubPages`. Public base URL: `https://astralwanderder.github.io/AstralResonance/`.
- TG remote: `git@github.com:AstralWanderder/AstroUnion.git` (GitHub repo name `AstroUnion` intentionally kept; do not rename or create a parallel local `D:\Axon\Temenos\AstroUnion` working tree), local canonical inner repo: `D:\Axon\Temenos\GitHubPages`. Public base URL: `https://astralwanderder.github.io/AstroUnion/`.
- Outer `D:\Axon\Poiema\Media\AstralResonance\.git`: local offline version safety net only (protects local source `.md` drafts from accidental edits/deletion). It must have **zero** git remotes and zero branch upstreams so `push/pull/fetch` fail at configuration level. Local `git add/commit` and `git checkout -- <file>` recovery work normally inside it. Never merge its `main` into an inner repo's `main`.
- `Temenos` itself has no `.git` at root; its source content subdirectories (`Thesmos`, `Mnema`) keep their own local `.git` repositories.

## 2. SSH configuration on a fresh OS / new machine
Secrets and recovery material travel with `D:\Axon` on the portable drive folder. Keep private key backups and recovery codes restricted to the user's own ACL and never paste them into chats, model prompts, public repos, or tickets.

1. What is stored in `D:\Axon\Profane\Assets\`:
   - `github-ssh\` (private key backup `id_ed25519_github`, public key `.pub`, `restore-github-ssh.ps1`, `restore-github-ssh.sh`) — active key backup.
   - `github-recovery-codes.md` — GitHub 2FA recovery codes (kept offline in Axon; do not open unless 2FA recovery is actually needed; regenerate after use).
   - `API_Key.md` — API credentials store (never commit, never read into prompts).
2. Restore GitHub SSH on Windows: run PowerShell as the target Windows user:
   - `& "D:\Axon\Profane\Assets\github-ssh\restore-github-ssh.ps1"`
   - Script behavior: copies the private key to `~\.ssh\id_ed25519_github` and `.pub`, tightens private key ACL to current user only, backs up any existing `~\.ssh\config` with timestamp (`config.bak-yyyyMMdd-HHmmss`), ensures `Host github.com` uses `IdentityFile ~/.ssh/id_ed25519_github` and `IdentitiesOnly yes`, and refuses to overwrite an invalid private key (verifies with `ssh-keygen -y -f`). Reinstalling Git for Windows alone does not overwrite `~\.ssh`.
3. Restore on macOS/Linux: run `bash /path/to/Axon/Profane/Assets/github-ssh/restore-github-ssh.sh` (sets `chmod 600` on private key and `700` on `~/.ssh`, backs up `config.bak.YYYYmmdd-HHMMSS`, writes `Host github.com` block).
4. Verify SSH identity: `ssh -T git@github.com` — exit code is **1 even on success**; treat output containing `Hi AstralWanderder!` as success, and confirm fingerprint matches the currently registered GitHub key before pushing. Do not confuse an old replaced key fingerprint (`SHA256:fsBICA2D9vxOAa2PFsdFo8V2sKVtu73pDWbycMJvom4`, deleted) with the active key (`SHA256:qv7Cd9Oi0SKVebcHQW+HUDRJED6yaOZgwIltmrTpjP0` at last record; always verify actual key via `ssh-keygen -lf ~/.ssh/id_ed25519_github`).
5. Install prerequisites on fresh OS: Git, Python 3.10+, and optional GitHub CLI (`gh`). `gh` is used by `tools/site.py` for querying GitHub Actions runs/deployments and falls back to unauthenticated public GitHub REST API reads. Pushing and publishing only need git over SSH and `python` — no `gh` token with `workflow` scope is required because `.github/workflows/pages.yml` is pushed via SSH git, not via `gh api`.
6. After restoring a machine: either work in the canonical inner repo folder carried inside Axon, or fresh-clone `git clone git@github.com:AstralWanderder/<Repo>.git` into that exact canonical path. Before any `ship`, run `git status`, `git remote -v`, `git rev-parse --show-toplevel`, and `python tools/site.py check`.

## 3. Safe outer `.git` isolation (author-approved, completed 2027-01-02)
Outer `D:\Axon\Poiema\Media\AstralResonance\.git` is now offline-only: all its remotes were removed (author-approved) after backing up tracked history and untracked working files outside the repo. It keeps the `.git` folder name so local `git status/add/commit/checkout -- <file>` recovery keeps working; `git fetch/push` fail at configuration level (no remote). Re-verify with `git remote -v` (empty) and `git config --get-regexp "^(remote|branch)\."` (empty). The steps below are the record of how it was done / how to redo it on a fresh machine:


1. Back up tracked history: `git bundle create <outside-backup-dir>\outer-safety.bundle --all` (put `<outside-backup-dir>` outside the repo working tree, e.g. under `D:\Axon\Poiema\Media\`).
2. Also copy untracked/ignored working files (bundle does not include untracked files such as `.workbuddy/`, `模型调研/`, `_staging/`, untracked `.md` drafts) into `<outside-backup-dir>\untracked-copy\`. Do not delete or move `_staging/` content — `_staging/astr-weekly-handover-plan.md` belongs to another task and is preserved.
3. Enumerate remotes with `git remote` and remove **every** remote via `git remote remove <name>` (not only `origin`). Verify both commands return empty output:
   - `git remote -v`
   - `git config --get-regexp "^(remote|branch)\."`
   (Git automatically removes `branch.<name>.remote` and `branch.<name>.merge` for removed remotes; verify no leftover `remote.*`/`branch.*` upstream config.)
4. Keep folder named `.git` (do **not** rename to `.disabled` — renaming breaks daily `git checkout -- <file>` recovery). Verify local `git status`, `git add`, `git commit`, and `git checkout --` still work and network `git fetch` fails with `No configured push destination` / no remote. Do not add client-side pre-push hooks as the security boundary (hooks are bypassable with `--no-verify` or config change and do not stop fetch/pull).

## 4. Emergency old-SHA deployment bridge (GitHub Pages / Actions outage only)
- Daily rollback never uses detached HEAD or deploying an old SHA with `main` left broken — use `python tools/site.py revert <commit> --yes` (forward revert on `main`).
- If a bad commit is pushed to `main` but its `pages.yml` run fails `build`/`check`, the live site still serves the last successfully deployed green version. Do not touch Pages source settings; fix with a forward commit (`ship`) or `revert`.
- Manual `workflow_dispatch` on an old tag/commit is an emergency bridge only for an explicitly approved Pages incident, knowing it leaves online SHA != `main HEAD` until a normal `main` deployment runs again. Immediately follow it with a forward `revert` or fix on `main` and verify a successful standard deployment of that `main` commit.
- Never switch Pages back to `legacy` (`main /`) as a rollback: legacy mode publishes the repository root and re-exposes non-site files. If `build_type` ever reverts to `legacy` by accident, restore `workflow` via `gh api -X PUT repos/<owner>/<repo>/pages -f build_type=workflow` and run the standard `pages.yml` workflow on `main`.

## 5. Reading deployment truth
- Source of truth for what is online = GitHub Pages deployment record (for `build_type=workflow`) and Actions runs for `pages.yml` with matching `head_sha` and `conclusion == "success"` (and `status == "completed"`). Do not judge by "latest workflow run succeeded" without matching `head_sha` (runs for other commits or cancelled runs can mislead).
- Legacy `repos/<owner>/<repo>/pages/builds/latest` reflects legacy builds and is not the deployment record under Actions mode.
- Public verification: `python tools/site.py verify-live` checks manifest URLs 200, nonexistent path 404, and non-site repository files (README/AGENTS/site.json/tools/kit.lock.json/legacy.json/.github) 404.
- Shared kit discipline: common parts live only in `D:\Axon\Profane\Agent\Tools\site-kit\kit\`; after editing the master run `python site_kit.py sync` (one command updates both repos and rewrites `kit.lock.json`), then `python tools/site.py ship ...` in each repo. Never hand-edit shared files inside a repo; `check` rejects kit drift.
