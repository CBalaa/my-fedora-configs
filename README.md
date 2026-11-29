# Fedora 桌面配置备份

本仓库使用 chezmoi 保存 Fedora 45 KDE 基础系统上的 **Niri + Noctalia** 桌面配置。`inventory/snapshot.json` 记录软件清单的采集时间、数量和错误。配置与软件清单可以独立刷新；仓库不会自动安装软件或执行恢复脚本。

## 已保存的内容

- Niri 布局、快捷键、启动项和 Noctalia 主题 include。
- Noctalia 桌面设置、初始化标记、自定义 Fcitx5 主题生成模板；保留显示器 `eDP-1` 的布局记录。
- Waybar、Fuzzel、Kitty、Alacritty、Starship 和 Bash 配置。
- Fcitx5 输入法偏好、当前 Noctalia 输入法主题、Fontconfig、GTK 3/4、KDE 通用外观和 XSettings。
- 中州韵（Rime）的 `default.custom.yaml`、`rime_ice.custom.yaml`、`double_pinyin_flypy.custom.yaml`，以及它们引用的 `rime.lua` 和 `lua/llm_translator.lua`。
- 默认应用关联、微信字体配置与启动包装脚本、VS Code 设置与快捷键。
- Noctalia 设置中当前引用的壁纸和头像，按原相对路径保存在 `Pictures/`；用户目录用 chezmoi 模板展开。
- `inventory/`：RPM/Flatpak 版本、软件源、硬件型号、开发环境和扩展清单，以及单独导出的 GTK/GNOME 外观设置。详见 [清单说明](inventory/README.md)。

`dot_` 表示目标路径中的点号，`private_` 表示文件或目录权限，`executable_` 表示执行权限，`.tmpl` 表示部署时展开的模板。`private_` **不是加密**。

## 当前电脑上更新备份

本机的 chezmoi source 目录是此 Git 仓库：

```bash
chezmoi source-path
```

改好桌面后，在仓库中运行：

```bash
python3 scripts/refresh-configs.py
python3 scripts/refresh-inventory.py
git status --short
git diff
```

第一个脚本按明确的文件列表更新配置、当前引用的图片和 dconf 外观导出，重新生成可迁移的用户路径模板；第二个脚本更新软件清单。它们不会执行 `chezmoi apply`，也不会提交或推送。Noctalia 运行时可能自动更换壁纸、主题或写入设置，这些后续变化需要再次刷新。

微信字体配置 `~/.config/wechat-fonts.conf` 和上述中州韵配置均已加入刷新列表，修改后运行 `python3 scripts/refresh-configs.py` 即可更新本地备份。`~/.config/fcitx5/conf/pinyin.conf` 是 Fcitx5 自带拼音配置，与中州韵的 YAML 配置分别备份。脚本只读取列表内的配置；新增加的配置文件需要先加入列表，不会自动发现。

添加新的配置可以用 `chezmoi add ~/.config/某软件/某配置`，但应先确认文件没有登录信息。若希望刷新脚本也持续备份它，应将路径加入 `scripts/refresh-configs.py` 的 `CONFIGS` 列表。不要对现有 `.bashrc`、Noctalia settings 和微信 desktop 文件直接批量 `re-add`：它们的用户路径需要保留模板。

检查变更后自行提交、推送：

```bash
git add .
git commit -m "Update desktop configuration backup"
git push -u origin main
```

若 Git 尚未配置身份，请先设置自己的 `user.name` 和 `user.email`。仓库包含个人头像等内容，推送前请确认仓库可见性符合自己的预期。

## 在新电脑上恢复

1. 安装合适的 Fedora 系统（原机为 Fedora 45 KDE）、chezmoi 和 Git。先按 `inventory/desktop-packages-review.txt` 选择需要的软件，再根据 `dnf-repositories.txt` 与 `dnf-repository-configs.json` 核对 Fedora、RPM Fusion、Copr 等来源。清单中的第三方软件和自定义版本可能需要单独安装。
2. 克隆并初始化 chezmoi，只准备配置，先不应用：

   ```bash
   git clone git@github.com:CBalaa/my-fedora-configs.git ~/Projects/my-fedora-configs
   chezmoi init --source ~/Projects/my-fedora-configs
   ```

   SSH 方式需要新机已经有 GitHub 访问权限；也可用 HTTPS 克隆地址。本仓库不包含 SSH 私钥。

3. 若以后直接使用默认 `chezmoi` 命令，在新机的 `~/.config/chezmoi/chezmoi.toml` 写入自己的实际目录（保留已有的其他设置）：

   ```toml
   sourceDir = "/home/新用户名/Projects/my-fedora-configs"
   ```

   或始终在命令中加 `--source ~/Projects/my-fedora-configs`。

4. 审查差异，然后部署：

   ```bash
   chezmoi diff
   chezmoi apply --dry-run --verbose
   chezmoi apply
   ```

   新机器上已有的重要设置应先另外备份。`README.md`、`inventory/` 和 `scripts/` 已被 `.chezmoiignore` 排除，不会写到用户目录或自动运行。

5. 在图形会话内可选择恢复 GTK/GNOME 的外观数据库设置：

   ```bash
   dconf load /org/gnome/desktop/interface/ < inventory/desktop-interface.dconf
   ```

   只导出和加载此子树，不包含整个 dconf 数据库。软件安装完成后，注销并选择 Niri 会话，检查输入法、字体、终端、截图、音量和亮度快捷键。

## 换机需要核对

- **自定义 Niri：** 原机 RPM 为 `26.04-3.mouse.navigation.shm.overviewzoom.fc45`。源码地址、分支和完整 commit 在 `inventory/custom-software.json`；普通发行版 Niri 可能不支持配置中的 blur/overview 等扩展。恢复前应使用相应源码版本构建或取得可信的原 RPM，不能只安装同名软件就假定功能相同。
- **硬件：** Noctalia 小组件和壁纸使用显示器名 `eDP-1`；用 `niri msg outputs` 核对新机输出名称、尺寸、缩放和坐标。GPU 驱动、NVIDIA 内核模块及 `gpu-wine` 的 GPU 编号按新硬件重新选择。
- **软件：** 部分配置对应的软件当前未通过 RPM 安装，或者只是预留的配置；软件清单是对照记录，不会自动补齐。Niri 快捷键还用到 `playerctl`、`mark-shot` 等程序；启动项包含 Fcitx5、Noctalia、`ksecretd`、`wl-gammactl`，需要检查命令可用性。
- **开发环境：** Bash 中的 Miniconda 用户路径已模板化，但 Miniconda 和 NVM 本体需要另行安装。环境包/全局包版本在 `inventory/development-runtimes.json`，它不是完整 lockfile，也不含 pip 独立安装包。
- **中州韵：** 用户配置依赖雾凇拼音的原始方案、词典和 Lua 模块；上游版本见 `inventory/custom-software.json`。新机先安装 `fcitx5-rime`、`librime-lua` 和对应版本的雾凇拼音，再用 chezmoi 恢复用户配置，最后通过 Fcitx5 中州韵菜单执行“重新部署”。仅有用户 YAML 无法替代完整方案。AI 翻译插件代码已保存，独立的 `~/.config/rime-llm-translator/config.lua` 可能包含服务地址和密钥，需要单独恢复；学习词库、`build/` 编译缓存、`sync/` 同步副本均未加入仓库。
- **图片：** 仅备份采集时 Noctalia 正在引用的图片，未复制整个 `~/Pictures/Wallpapers/`（约 248 MB）。如需保留全部自动轮换图片，请用移动硬盘或其他文件备份单独保存该目录，再恢复至新用户的相应目录。
- **版本：** RPM NEVRA 和 Flatpak commit 能记录精确版本，但软件源不承诺永久保留旧包。本仓库没有离线安装包；必须严格回到相同版本时，应额外保存对应安装包及构建产物。

## 范围之外

未备份 SSH/GPG 密钥、钱包、密码、浏览器资料、聊天记录、Clash 订阅与凭据、API 配置、剪贴板/通知历史、桌面便笺正文、输入法学习词库和应用缓存。Noctalia 小组件布局会保留，但对应便笺正文需要通过独立的数据备份恢复。

也未复制整套 Plasma 会话布局、当前用户挂载点书签、系统 `/etc` 设置、内核和显卡驱动配置。手动程序的哈希记录见 `inventory/custom-software.json`；`horizon-launcher` 等二进制本体及程序数据需要另行备份。微信的包装脚本和字体修复已经随配置保存。

这份仓库用于恢复软件偏好和桌面外观，个人文档、完整应用数据和安装包应另有一份独立备份。
