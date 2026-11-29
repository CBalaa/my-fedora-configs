# 软件与系统快照

执行 `python3 scripts/refresh-inventory.py` 刷新本目录中的清单。脚本只读取已安装的本地信息；DNF 使用现有缓存，不安装、更新软件，也不修改系统设置。采集时间、数量和采集错误见 `snapshot.json`。

| 文件 | 用途 |
| --- | --- |
| `rpm-packages.tsv` / `rpm-nevra.txt` | 全部 RPM 的名称、epoch、版本、release 和架构，供版本对照 |
| `rpm-userinstalled-names.txt` / `rpm-userinstalled-nevra.txt` | DNF 标记为主动安装的软件，包含系统预装软件及硬件相关包，需要先筛选 |
| `rpm-origins.tsv` | 已安装 RPM 的来源；`@commandline` 表示通过本地文件或 URL 安装，部分来源只保留内部 ID |
| `desktop-packages-review.txt` | 当前已安装的主要桌面及常用应用，供恢复时人工选择 |
| `dnf-repositories.txt` / `dnf-repository-configs.json` | 启用的软件源和软件源配置参考；URL 的认证信息、查询参数、片段被剔除 |
| `flatpak-apps.tsv` / `flatpak-remotes.tsv` | Flatpak 应用 ID、来源、分支、版本、架构、安装范围及完整 commit |
| `system.json` | Fedora 版本、内核、CPU、GPU/音频/网卡型号；不记录主机名、序列号、UUID、MAC |
| `development-runtimes.json` | NVM 各 Node 环境的全局包、Conda 各环境包版本、VS Code 扩展；不含 npm/Conda 登录信息及 pip 独立安装的包 |
| `custom-software.json` | Niri 和雾凇拼音源码仓库、commit、分支，以及手动安装程序的 SHA-256 和大小 |

## 当前机器的特殊软件

- Niri 使用自行构建的 `26.04-3.mouse.navigation.shm.overviewzoom.fc45` RPM；Fedora 官方同名软件不一定具有这里的补丁。对应源码 commit、分支和工作树状态见 `custom-software.json`。本次工作树干净，因此没有额外的未提交 patch；更换机器前应确保该 commit 和构建方式仍可取得，或另外保存原 RPM。
- 中州韵使用 `iDvel/rime-ice`（雾凇拼音）；上游版本随清单刷新记录在 `custom-software.json`。三个用户 YAML 和自定义 Lua 插件由 `refresh-configs.py` 单独备份；原始方案、词典和其余 Lua 模块从对应版本上游恢复，再执行中州韵“重新部署”。`dirty` 包含未跟踪的插件或备份副本，并不表示这些文件全部归档；凭据配置、编译缓存和学习词库继续排除。
- 微信、飞书、思源、ONLYOFFICE、Clash Verge、VS Code 等 RPM 的完整版本已记录；名称和版本记录不等于已备份安装包。若版本已下架，需要另行归档可信安装包。
- `~/.local/bin/horizon-launcher`、`rime-llm-config`、`wechat-custom` 的大小与 SHA-256 已记录，未自动执行它们来查询版本，也未把二进制、密钥或内部状态纳入 Git。需要时另行保存原程序或其公开下载/构建来源。
- Flatpak commit 可用于对照或回退，但远程未承诺永久保留每个旧 commit。这里没有包含 Flatpak 应用数据或离线安装包。
- 软件清单不会被 chezmoi 自动执行。新机器先按需配置软件源并安装软件，再审查并部署 dotfiles；不要把全量 RPM 清单或 userinstalled 清单不加筛选地用于自动安装。

## 版本复现的范围

这些文件记录“当前装了什么”，可辅助恢复桌面和比较版本。精确复现所有旧版本还依赖软件源、原安装包、CPU 架构和驱动兼容性。NVIDIA/AMD 驱动、内核模块及显示器相关设置应按新电脑硬件重新选择。Conda 包清单也不是包含软件源的可直接导入 lockfile。

软件源 JSON 是核对来源的参考，不可直接作为 `.repo` 文件使用；重新启用 Fedora/RPM Fusion/Copr 时应采用相应项目的官方安装方式。
