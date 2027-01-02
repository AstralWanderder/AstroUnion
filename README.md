# AstroUnion 星枢联盟（AU）

公开门户：<https://astralwanderder.github.io/AstroUnion/>（封闭开发中，页脚带「封闭开发中」标识）

## 站点定位
- 星枢联盟章程/理念的公开门户：星典阁（codex）、星之诗（verses）、开源技能（skills）、路标（roadmap）等入口，导航见 `site.json` 的 `nav`。
- 远程站持续发布与更新；对外只发布作者确认的内容，内部开发笔记/待转制/未确认内容不公开。
- 条款、品牌与联系方式以 `site.json` 与作者确认的基线为准（legislator 术语；禁用「独角兽」说法；禁爱发电/ETH/sponsor 区块）。

## 术语（本站使用）
- **基座**：两站共用的母本库（`Tools/site-kit`），本站不改；由母本 `sync` 下发。
- **构建链**：`tools/site.py` + 布局模板 + 门禁 + 发布管道；本站不新增，按母本固定。
- **作业规程**：`build → check → ship → verify-live → revert` 的固定步骤；发版与回滚都走这份规程。
- **站点档案**：母本 `targets/<ID>.json`（站点登记）+ 本站 `site.json`（页面、导航、色板、资源白名单）；本站的一份档案。
- **标识层**：本站色板、文章专属 css/js、保留 SVG、站点名与文案；只在本站装载（AR 的文章资源与 AU 的 3 个保留 SVG 分别见上文）。

## 内容在哪改
- `content/<key>.zh.html` / `content/<key>.en.html`：main 内部 HTML（无 html/head/body/script/link/meta/title/style 标签，无 data-zh/data-en 属性；id 集合须中英一致）。`content/` 共 13 个文件：6 个双语页 + 404（单语，noindex）。
- `site.json`：7 个页（404 + portal-home + alliance + codex + verses + skills + roadmap，均 `layout-portal`）、nav、footer（含 `iastralwanderer@qq.com`、GitHub Issues 链接、`封闭开发中` 徽章）、reserved_assets、forbidden 规则。
- 保留 SVG（勿删）：`assets/five-domains.svg`、`assets/five-layers.svg`、`assets/hybrid-spectrum.svg` — 列在 `site.json` 的 `reserved_assets`，未被引用是设计如此。
- 站内规则/图片：`assets/css/site.css`（色板桥 `--kit-ctl-*` + 站内规则）与其它图片/SVG（孤儿会被门禁红，除非 reserved）。

## 共用件（勿手改）
`tools/site.py`、`assets/js/site.js`、`assets/js/starfield.js`、`assets/css/kit.css`、`templates/*.html`（含 `layout-portal`）、`.github/workflows/pages.yml`、`.github/OPS.md`、`.gitignore`、`.gitattributes`、`AGENTS.md`、`README.md` 均由母本下发：母本 `D:\Axon\Profane\Agent\Tools\site-kit`。手改会被 `kit.lock.json` 门禁判红，或被下次 sync 覆盖。站内只允许改 `site.json`、`content/`、`assets/css/site.css`、图片/SVG、`README.md`。

## 同步与常用命令
母本改完后（任意目录执行）：
`python D:\Axon\Profane\Agent\Tools\site-kit\site_kit.py sync --site AU --profile full`
`python D:\Axon\Profane\Agent\Tools\site-kit\site_kit.py verify --site AU`
站内：
`python tools/site.py build && python tools/site.py check`
`python tools/site.py verify-live --timeout 600`
`python tools/site.py ship <paths...> --message "..." --yes --timeout 600`
`python tools/site.py revert <commit> --yes --timeout 600`
（ship/revert 默认 dry-run，需 `--yes`；ship 只接受显式路径，避免误推无关文件。）

## 维护与分工
- 维护者：astrallearner（Hermes 子 Agent）。
- 豆包/主 Agent 只负责任务拆解、下发验收标准与结果验收，不直接改站；改站/发版走 astrallearner。
- 封闭开发：对外只发作者确认的内容；未确认/内部材料不要进仓或公开页。
- 发版：`build && check` → `ship`（显式路径 + 信息 + 等 Actions 绿与线上）；回滚 → `revert <commit>`（forward revert + 全门禁后 push）。

## 红线
- 禁用/不得恢复：旧 `pages/charter.html`（已退役）与旧 `build-portal.py`；不要把旧 charter 内容或旧构建脚本带回。
- 禁用词/区块：「独角兽」说法；爱发电/ETH/sponsor 捐赠区块（除作者明确提供）。
- 联系方式：邮箱 `iastralwanderer@qq.com`；GitHub 链接指向 `AstralWanderder`。
- 禁止 `.md`/`.pdf`/密钥/token/`.env`/缓存 入仓；禁止内部生产笔记、待转制、附 PDF、版本号类标记。
- 保留 3 个 SVG，不因未引用而删除（reserved_assets 豁免）。
- 不改 GitHub 仓库名/不 force-push `main`；不碰外层 `.git`（离线备份：不 push/pull/merge/建平行克隆）。
- 不提交 `__pycache__`/备份/快照/旧版目录/嵌套 `.git`；子目录禁止 `git init`。
- 两站公共件禁止手改，只能由母本 sync 下发；本说明书不改 `kit/` 与 `site_kit.py` 逻辑，F3/F4 待批准，不在本次范围。