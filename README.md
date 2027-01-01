# 🪐 星枢联盟 · 星际枢纽 🪐

> 联结人、数字生命与宇宙万物

- 线上站点：`https://astralwanderder.github.io/AstroUnion/`
- 本地唯一发布目录：`D:\Axon\Temenos\GitHubPages`
- 远端仓库：`https://github.com/AstralWanderder/AstroUnion`（`origin` 为 HTTPS，`main` 跟踪 `origin/main`）
- 部署方式：推送到 `main` 后由 GitHub Actions 工作流（`.github/workflows/deploy-portal.yml`，上传根目录 `.`）发布到 GitHub Pages。

## 快速导航

- [星枢联盟门户](https://astralwanderder.github.io/AstroUnion/) — 在线站点
- [星典阁](pages/codex.html) — 结构化知识库
- [星枢联盟](pages/index.html) — 联盟详情

## 状态

🔒 封闭开发阶段 — 聚焦基础设施建设，尚未开放招募。

📬 iastralwanderer@qq.com

---

## 一、发布模式（Temenos 持续更新 vs AstralResonance 一次性定稿）

两站「分两步走」，模式不要混用：

| 维度 | **Temenos / AstroUnion（本仓库）** | **AstralResonance** |
|---|---|---|
| 发布模式 | **远端发布 + 持续更新** | **单篇一次性定稿发布** |
| 有新内容或校订 | 直接更新本目录内对应页面，提交并推送到 `main`，线上始终保持最新修正版 | 已上线单篇正文不再回改；新内容新增 HTML 页面平铺并追加索引 |
| 源稿与边界 | `Thesmos` / `Mnema` 为圣域源稿目录（各自本地 `.git`），不放进本发布目录 | `.md` 源稿留在本地内容库，不进发布仓库 |
| 对应目录 | `D:\Axon\Temenos\GitHubPages` | `D:\Axon\Poiema\Media\AstralResonance\GitHubPages` |

### 本仓库的持续更新原则

1. 所有远端发布与更新**都在 `D:\Axon\Temenos\GitHubPages` 内完成**，只通过这里的 `origin` 对接 GitHub。
   - 历史教训：曾因另在 `Temenos\AstroUnion` 克隆目录从旧基线直接推送远端，顶掉了本地备份提交的 `92ba9c6` 造成分叉。该多余目录已合并回并删除，**禁止再在 `Temenos` 下另建克隆目录直接推远端**。
   - 若确需合并外部或远端提交，先在本目录 `git fetch origin` / 本地路径 `fetch` 后 `merge` 合并历史，保留双方历史、不强推覆盖。
2. **远端历史保持线性可溯的合并结果**：当前合并历史已包含备份扩版（「立法者」术语、SVG 资产）与远端修正（去赞助区/爱发电/ETH 地址、邮箱统一 `iastralwanderer@qq.com`、GitHub 链接指向 `AstralWanderder`）。改稿不要把这些已确认的修正改回去。
3. **页面链接口径**：联盟详情页统一为 `pages/index.html`，全站不引用也不保留 `pages/charter.html`；样式和脚本统一引用根目录 `portal.css`、`i18n.js`（`pages/` 下不要放重复过期的副本）。

---

## 二、页面与视觉规范

- **所有页面（含 `pages/` 下全部子页）右上角统一控制条（图2样式）**：`自动 / 浅色 / 深色` 三态图标胶囊（高 34px 外框 / 26px 按钮）紧挨 `中 / EN` 胶囊，由 `i18n.js` 驱动。HTML 中直接写好该结构（类名 `nav-tools` / `theme-switch` / `theme-btn[data-set-theme]` / `lang-pair` / `lang-opt[data-lang]`），不要依赖 JS 临时注入裸按钮。
- **主题**：统一存 `localStorage["ar-theme-pref"]`（`auto` / `light` / `dark`，首次默认 `dark`；`auto` 跟随系统实时切换），兼容读取旧 `astro_theme` 值；`<head>` 预绘脚本先写 `data-theme` 与 `data-theme-pref` 防闪烁。
- **语言**：默认按时区（中国时区/UTC+8 为 `zh`，其余为 `en`），手动点中/EN 写入 `localStorage["astro_lang"]` 并优先于时区；文案通过 `data-zh` / `data-en` 切换。
- **动态星空背景**：所有页面在 `i18n.js` 前引入 `starfield.js`（根目录用 `starfield.js`，`pages/` 子页用 `../starfield.js`）。底色挂在 `html`（`body` 背景透明），星空层 `.sf-cosmos` 固定于 `z-index: -1`，深色下含星芒闪烁、漂移、星云与流星，浅色自动变淡。旧的 `index.html` 内联 `<canvas id="stars">` 方案已废弃，不要恢复。

---

## 三、日常版本管理与发布流程

1. **改前确认工作区干净**：`git status` 无未提交改动；从备份拷入文件若带 Windows `ReadOnly` 属性导致 git 读写报 `Permission denied`，先递归清除只读属性（不改 ACL）。
2. **一件事一个 commit**：单次法则校订、单个页面更新、一次全局样式调整各自独立提交，commit message 写清改了什么（如 `update: roadmap milestone`），方便日后精确 `git revert`。
3. **推送并核验远端**（本机 GitHub HTTPS 偶发连接重置，失败先查 SHA 再重试）：
   ```bash
   git push origin main
   gh api repos/AstralWanderder/AstroUnion/commits/main --jq .sha
   ```
4. **确认 Actions 发布完成与线上生效**（本仓库走 Actions 部署，不要只看 legacy `pages/builds`）：
   ```bash
   gh api "repos/AstralWanderder/AstroUnion/actions/runs?per_page=1" --jq ".workflow_runs[0] | {status: .status, conclusion: .conclusion, sha: .head_sha}"
   ```
   `status=completed` 且 `conclusion=success`、`head_sha` 对应新提交后，实测线上 URL 200。
5. **打稳定锚点**：每次上线并实测正常后打附注标签 `rel-YYYYMMDD-N`（当天递增，先 `git tag --list "rel-*"` 查重）并建 GitHub Release 记录更新摘要：
   ```bash
   git tag -a rel-YYYYMMDD-N -m "release: <本次更新摘要>（线上实测通过）"
   git push origin rel-YYYYMMDD-N
   gh release create rel-YYYYMMDD-N --repo AstralWanderder/AstroUnion --title "rel-YYYYMMDD-N" --notes "<更新摘要与验证状态>"
   ```

---

## 四、回滚手册（三种粒度，全部不强推 `main`）

查看锚点与历史：`git tag --list "rel-*" --sort=-creatordate`、`gh release list --repo AstralWanderder/AstroUnion --limit 10`、`git log --oneline -15`。

### A. 只回滚某个文件/页面（最常用）

```bash
git checkout <稳定标签> -- pages/roadmap.html
git commit -m "rollback: restore pages/roadmap.html from <稳定标签>"
git push origin main
```

### B. 撤销某一笔错误提交（保留后续其他正确提交）

```bash
git revert <出错提交的SHA> --no-edit
git push origin main
```
（如有冲突先解决并 `git add` 后 `git commit --no-edit`；不要强推。）

### C. 整站回滚到某个已验证稳定标签

以下命令已实测：新提交的文件树与标签完全一致（自动处理新增/删除文件），`main` 历史保留且为快进合并，直接 push 即可：

```bash
# 前置：git status 必须干净
git checkout <稳定标签>
git merge --no-ff -s ours main -m "Rollback whole site to <稳定标签>"
git branch -f main HEAD
git checkout main
git push origin main
```

### 红线

- 禁止 `git push --force` / `-f` 强推 `main`；回滚后仍需确认 Actions `completed success` 且线上 URL 实际生效。
- 禁止在目录里复制 `xxx_old.html` 当历史备份；版本历史由 git 和 Release 管理，发布目录只放当前终版。
- `scripts/` 里的辅助脚本如参与生成页面，改动后需同步检查生成结果一致性（线上部署只使用仓库根目录静态文件，不在云端运行构建脚本）。
