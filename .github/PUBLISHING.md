# AstroUnion（Temenos 门户）发布维护手册（唯一版本）

> 本文件位于 `.github/PUBLISHING.md`：GitHub 仓库网页可读，**GitHub Pages 不发布 `.github/` 点目录**（线上返回 404）。根 `README.md` 为公开简介。改规则只改本文件。

## 一、发布模式：远端持续发布 + 更新（区别于 AstralResonance）

| 维度 | **Temenos / AstroUnion（本站）** | **AstralResonance** |
|---|---|---|
| 模式 | **远端发布 + 持续更新** | **单篇一次性定稿发布** |
| 新内容/校订 | 有新内容或校订就更新本目录对应页面并推送，线上始终保持最新修正版 | `.md` 定稿转 HTML 后单篇不追版本改稿，新内容追加新页 |
| 源稿位置 | `Thesmos` / `Mnema`（各自本地 `.git` 的源稿库），**`.md` 原稿与 `.pdf` 都不进本发布目录**（PDF 仅为此前准备对外发送的副本，由作者本地手动清理；`.gitignore` 已加 `*.pdf` 硬拦截） | 外层本地内容库 |
| 本地唯一发布目录 | `D:\Axon\Temenos\GitHubPages`（仅此目录对接远端 `main`） | `D:\Axon\Poiema\Media\AstralResonance\GitHubPages` |

### 历史边界与禁止另建克隆

- 曾因另建 `Temenos\AstroUnion` 克隆目录从旧基线推送远端顶掉 `92ba9c6` 造成分叉；已合并回并删除该多余目录。**所有发布改动只在本目录做**，不另建克隆直推远端。如需合入外部提交，先在本目录 fetch 后 merge 合并历史。
- 当前历史已合入并需保持的成果：「立法者」术语（不出现「独角兽」）、SVG 资产、去赞助区/爱发电/ETH 地址、邮箱 `iastralwanderer@qq.com`、GitHub 链接指向 `AstralWanderder`。
- `robots.txt` 只写 `User-agent: *` / `Allow: /`（原先指向首页 HTML 的 `Sitemap:` 是无效写法，已删；除非真的生成并维护 `sitemap.xml` 否则不加 Sitemap 行）。
- 本站同样是子路径项目站（线上前缀 `/AstroUnion/`）：所有资源引用用相对路径（根页 `portal.css`/`starfield.js`，子页 `../portal.css`/`../starfield.js`），禁止 `/assets/...` 根相对路径；详情页统一 `pages/index.html`，不恢复 `pages/charter.html`；样式脚本统一引用根目录 `../portal.css` / `../i18n.js`（根页用 `portal.css` / `i18n.js`），不在 `pages/` 放重复副本。
- 根目录现有 `.nojekyll`（随代码树保留，对 Actions 上传无影响）。发布走 GitHub Actions（`deploy-portal.yml`）上传根目录 `.`，但非点文件依然会被原样部署到公网（实测根 `README.md` 线上返回 200），因此**仓库维护文档统一放 `.github/` 下**（`.github/` 实测线上 404）。

## 二、历史脚本与残留清理说明

早期仓库自带的旧生成脚本 `build-portal.py` 内含写死的旧数据且会把 `portal.css`/`i18n.js` 复制进 `pages/` 覆盖现网结构，已从当前代码树删除（只在 git 历史和早期标签 `rel-20270102-1` 中留档）。**不要从历史恢复它来生成首页**；日常持续更新一律直接编辑对应的 HTML/CSS/JS 文件。原 `.github/scripts/` 目录随之取消，`.github/` 下只保留本手册与现有 CI 工作流（`.github/workflows/deploy-portal.yml`）。

SVG 说明：`assets/` 下 3 个 SVG（`five-domains.svg`、`five-layers.svg`、`hybrid-spectrum.svg`）当前刻意保留作后续页面嵌入的正本，暂未在 HTML 引用属**预期状态**，清理未引用资源时不要误删；`pages/` 下旧的 3 个重复副本已删除，不要恢复。

**仓库卫生与清理闭环**：收工前跑 `git status --ignored --short` 确保本地无未跟踪或忽略的残留（如 `__pycache__`、`.pyc`、临时包）；`.gitignore` 凭据规则只用精确文件名（`API_Key.md`、`id_ed25519*`、`*.pem`、`.env` 等），不要用 `*password*`/`*secret*` 等宽子串通配（会静默忽略同名关键词文章）；废弃页面/重复文件直接 `git rm` 不建备份目录；删文件或改路径后全仓搜索文件名，同步清理 `README.md` 与本手册中的失效引用。

## 三、页面与视觉统一规范

- **所有页面（含 `pages/` 子页）右上角控制条**：HTML 中直接写完整 `.nav-tools`（`.theme-switch` 三个 `.theme-btn[data-set-theme]`：自动/浅色/深色，SVG 图标 + 34px 外框/26px 按钮；紧邻 `.lang-pair` 两个 `.lang-opt[data-lang]`：中/EN），不依赖 JS 注入裸按钮。类名不要用旧 `.theme-toggle` / `.lang-toggle`。
- **主题**：`i18n.js` 与 `<head>` 预绘脚本共用 `localStorage["ar-theme-pref"]`（`auto`/`light`/`dark`，默认 `dark`，`auto` 跟随系统实时变化；未设置 `ar-theme-pref` 时兼容回退读旧 `astro_theme` 的 `light`/`dark`）。
- **语言**：`i18n.js` 按时区默认（中国时区/UTC+8 → `zh`，其他 → `en`），手动点中/EN 写 `astro_lang` 并优先；文案一律通过 `innerHTML` 应用 `data-zh` / `data-en`（允许属性值含 `<span>`/`<br>`）。
- **动态星空**：所有页面在 `i18n.js` 前引入 `starfield.js`（根页 `starfield.js`，子页 `../starfield.js`）。底色在 `html`、`body` 透明、`.sf-cosmos` 为 `z-index: -1`；不恢复旧的内联 `<canvas id="stars">` 和重复 `<head>` 标签。

## 四、日常提交、版本锚点与推送核验

1. 改前 `git status` 干净；备份拷入文件若带 `ReadOnly` 导致 git 报 `Permission denied`，递归清只读属性（不改 ACL）。仓库 `.gitattributes` 配置 `* text=auto`（仓库内 LF，Windows 工作区检出可能是 CRLF），提交时提示 LF/CRLF 转换警告属正常，不要为了消警告去改 `.gitattributes`。`*.orig`/`*.rej`/`*.bak` 已被 `.gitignore` 忽略，冲突残留文件不要提交。
2. 一事一 commit（单次法则校订、单页更新、一次全局样式调整分开），message 写明内容。
3. 推送与核验（日常主用 SSH）：
   - `git push origin main`：`origin` 已切为 **SSH 地址** `git@github.com:AstralWanderder/AstroUnion.git`，git 推拉走 SSH 密钥 `~/.ssh/id_ed25519_github`，查状态/部署走 `gh api`（HTTPS `api.github.com`）。推送后用 `gh api repos/AstralWanderder/AstroUnion/commits/main --jq .sha` 核对远端 SHA 与本地 HEAD 一致；
   - 本仓库走 Actions 发布，查 `gh api "repos/AstralWanderder/AstroUnion/actions/runs?per_page=1"` 最新 run 为 `completed success` 且 `head_sha` 匹配当前 `main` 后，实测线上 URL 200。
4. 锚点分层：
   - commit 历史随时可回滚（`git log --oneline -- <路径>` 查文件历史）；
   - `rel-YYYYMMDD-N` 附注标签在阶段性稳定点打并 `git push origin refs/tags/rel-YYYYMMDD-N`；
   - **GitHub Release 只给重要基线或作者点名节点建**（如首个基线 `rel-20270102-1`），日常小改不逐次建 Release。
5. 改 `deploy-portal.yml` 注意：修改或新增 `.github/workflows/` 文件要求 token 带 `workflow` scope（当前 `gh` token 无此权限，API 会返回 404），非必要不要改 workflow 文件；如确需改，先向作者说明需补授权。
6. **极端网络兜底（仅当 SSH 22 端口也不通、Git Data API 走 HTTPS `api.github.com` 仍通时才用）**：先用 `gh api repos/AstralWanderder/AstroUnion/commits/main --jq .sha` 确认远端 `main` SHA 等于本地 HEAD 的父提交（纯快进，不符即停），再用 Git Data API（`POST git/blobs` → `POST git/trees` 带 `base_tree` → `POST git/commits` → `PATCH git/refs/heads/main` 且 `force:false`）推送普通提交（不碰 `.github/workflows/`）。**同步本地 ref 前必须先核对 SHA**：GitHub API 日期会转 UTC 时区、尾换行也可能差异，直接用普通参数重建 commit 会得到不同 SHA。必须取本地原始字节与远端对象对齐，用 `git hash-object -t commit` 或 `hash-object -w` 重算的 commit SHA 与 GitHub API 返回的新 commit SHA **完全一致后**，才允许 `git update-ref` 同步 `refs/heads/main` 和 `refs/remotes/origin/main`；**SHA 不一致绝不 `update-ref`**（否则本地指向假 SHA，后续 push 非快进被拦），保留工作区原样等 SSH 恢复后直接 `git push` 对齐，**绝不可因此强推**。
7. 核验脚本注意：PowerShell 先存 `$gitExit = $LASTEXITCODE` 再调 `gh api`；`gh api` 404 时 stdout 也含 JSON，校验 SHA 需过滤 `^[0-9a-f]{40}$`；判断 tag 是否存在用 `git show-ref --verify --quiet refs/tags/<tag>` 看退出码。

## 五、回滚手册（三档，不强推 `main`）

### A. 只回滚单个页面/文件（首选）

```bash
git checkout <稳定标签或SHA> -- pages/roadmap.html
git commit -m "rollback: restore pages/roadmap.html from <标签或SHA>"
git push origin main
```

### B. 撤销某一笔错误提交

```bash
git revert <出错提交SHA> --no-edit
git push origin main
```
（merge 提交加 `-m 1`；有冲突先解决 `git add` 后 `git commit --no-edit`，不强推。）

### C. 整站回滚到旧标签（慎用）

> 会把目标标签之后的合法校订和其他页面更新一并退回旧状态。用前先执行 `git log --oneline <目标标签>..HEAD` 检查将受影响的提交，优先用 A/B 替代。已实测以下序列文件树精确等于目标标签且为快进合并：

```bash
# 前置：git status 干净，git fetch origin 同步最新 main
git checkout <稳定标签>
git merge --no-ff -s ours origin/main -m "Rollback whole site to <稳定标签>"
git branch -f main HEAD
git checkout main
git push origin main
```

使用前提与中断恢复（务必先看）：

- 执行前必须 `git status` 干净且已 `git fetch origin` 取到最新远端 `main`；若远端在操作期间又进了新提交，最后 `push` 会被非快进保护拒绝（安全，不会覆盖远端），此时禁止强推，先执行 `git checkout main` 回到分支再重查方案。
- `git checkout <标签>` 会进入 detached HEAD 并替换工作区已跟踪文件；若因工作区有未提交改动导致 checkout 中止，`main` 尚未被改动，直接 `git checkout main` 恢复原分支即可。
- `git branch -f main HEAD` 只改本地分支指针、不动远端（若 `main` 在另一个 git worktree 被占用会拒绝执行）。整条序列已在临时仓库经两次独立实测（含 Hermes 评审复测）：结果文件树精确等于目标标签，对远端为快进推送。

回滚推送后同样要确认 Actions `completed success` 且线上 URL 已变。

### 红线与服务器保护

- 禁止 `git push --force` / `-f`。远端已启用 GitHub Ruleset 禁止 `main` 强推和删除（`bypass_actors` 为空，本机账号 token 也推不动强推）。**作者不手动操作 GitHub 网页，一切由 Agent 托管**：日常不给管理员加 bypass、不改规则集；只有在作者明确下达强推救急指令时，才由 Agent 用 `gh api` 临时调整规则集执行后立即恢复原配置（`enforcement=active`、`bypass_actors` 为空）并回读验证报告。
- 不在发布目录里留 `xxx_old.html` 副本。

## 附：重装系统 / 更换电脑快速恢复（Axon 随身备份制）

### 既定备份事实（2027-01-02 起）

- 作者换电脑 / 重装 / 换操作系统时，`Axon` 目录会**整体带走**（含本地 git 历史、`.md` 源稿、规则文档）。
- SSH 相关 4 个文件**统一集中放在一个独立目录**：`<Axon>/Profane/Assets/github-ssh/`（本机即 `D:\Axon\Profane\Assets\github-ssh\`），方便人与 Agent 直接定位。该目录不在任何 git 仓库内，且两仓 `.gitignore` 已硬拦截 `id_ed25519*` 防止误提交：
  - `id_ed25519_github`：私钥备份（敏感，绝不复制进任何 `.git` 仓库或公开网盘；ACL 仅当前 Windows 用户 `(F)`——注意不能用只给 `(R,W)` 而不给 Delete/F，否则 Windows 下移动该文件会报「拒绝访问」）；
  - `id_ed25519_github.pub`：公钥（若单独缺失可由脚本用 `ssh-keygen -y` 自动重算）；
  - `restore-github-ssh.ps1`：Windows 一键恢复脚本；
  - `restore-github-ssh.sh`：macOS / Linux 一键恢复脚本（LF 行尾）。
- 恢复脚本按**脚本自身所在目录**定位私钥，因此 `Axon` 拷到新系统后即使盘符/挂载点变化也能直接运行；不会覆盖无关的 SSH 配置（如已有同名 `Host github.com` 块会先备份 `config.bak` 再前置新块）。
- 上一级 `<Axon>/Profane/Assets/` 根目录另有 `github-recovery-codes.md`（GitHub 账号两步验证恢复码，用于找回登录，与 SSH 用途不同互不替代）和 `API_Key.md`，均不要外传或移入仓库。

### 换机/重装恢复步骤（5 分钟）

1. 把整个 `Axon` 目录拷回新电脑（建议仍放原路径如 `D:\Axon`，非必须）。
2. **恢复 SSH（一条脚本自动完成）**：
   - Windows PowerShell：`powershell -ExecutionPolicy Bypass -File "<Axon路径>\Profane\Assets\github-ssh\restore-github-ssh.ps1"`
   - macOS / Linux：`bash "<Axon路径>/Profane/Assets/github-ssh/restore-github-ssh.sh"`
   - 脚本自动完成：拷私钥到 `~/.ssh/` 并用 `ssh-keygen -y` 从私钥重算公钥（保证严格匹配）→ 修权限（Windows `icacls` 仅当前用户 `(F)` / Unix `chmod 600`）→ 写 `~/.ssh/config`（遇旧同名 GitHub 块先备份为带时间戳的 `config.bak-时间戳`，不覆盖旧备份）→ 实测 `ssh -T git@github.com` 看到 `Hi AstralWanderder!` 才报成功。**必须用上面的 `-File` / `bash` 命令运行，不要整段粘贴进交互控制台**（粘贴方式下 `$PSScriptRoot` 为空会找不到私钥）。
3. **登录 `gh`**：运行 `gh auth login` 登录一次（供 `gh api` 查 Pages 构建 / Actions / Ruleset 用；git 推拉不依赖它）。
4. **确认发布目录**：若 `Axon` 是整目录拷回的，两个 `GitHubPages` 连同各自 `.git` 与 SSH `origin` 已原样就位，执行 `git fetch` 确认即可；若需重新克隆：

```powershell
git clone git@github.com:AstralWanderder/AstralResonance.git "D:\Axon\Poiema\Media\AstralResonance\GitHubPages"
git clone git@github.com:AstralWanderder/AstroUnion.git "D:\Axon\Temenos\GitHubPages"
```
