#!/usr/bin/env python3
"""Back up an explicit selection of settings. Never apply or push changes."""
from pathlib import Path
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
CHEZMOI = ["chezmoi", "--source", str(ROOT)]

# Keep this allowlist narrow: no whole app profiles, sessions, caches or secrets.
CONFIGS = [
    ".bash_profile", ".config/starship.toml",
    ".config/niri/config.kdl", ".config/niri/noctalia.kdl",
    ".config/waybar/floating.css", ".config/waybar/floating.jsonc",
    ".config/fuzzel/fuzzel.ini", ".config/kitty/kitty.conf",
    ".config/kitty/themes/noctalia.conf", ".config/alacritty/alacritty.toml",
    ".config/fcitx5/config", ".config/fcitx5/profile",
    ".config/fcitx5/conf/classicui.conf", ".config/fcitx5/conf/pinyin.conf",
    ".config/fcitx5/conf/punctuation.conf", ".config/fcitx5/conf/notifications.conf",
    # Rime uses its own configuration; fcitx5/conf/pinyin.conf is a separate IME.
    ".local/share/fcitx5/rime/default.custom.yaml",
    ".local/share/fcitx5/rime/rime_ice.custom.yaml",
    ".local/share/fcitx5/rime/double_pinyin_flypy.custom.yaml",
    ".local/share/fcitx5/rime/rime.lua",
    ".local/share/fcitx5/rime/lua/llm_translator.lua",
    ".config/fontconfig/fonts.conf", ".config/kdeglobals",
    ".config/xsettingsd/xsettingsd.conf", ".config/mimeapps.list",
    ".config/wechat-fonts.conf", ".local/bin/wechat-custom",
    ".config/Code/User/settings.json", ".config/Code/User/keybindings.json",
    ".config/mark-shot/config.toml", ".local/share/fcitx5/themes/noctalia",
    ".local/state/noctalia/.setup-complete",
    ".local/state/noctalia/community-templates/fcitx5/template.toml",
    ".local/state/noctalia/community-templates/fcitx5/apply.sh",
    ".local/state/noctalia/community-templates/fcitx5/theme.conf",
]
for version in ("3.0", "4.0"):
    CONFIGS.extend(f".config/gtk-{version}/{name}" for name in (
        "colors.css", "gtk.css", "noctalia.css", "noctalia-extensions.css",
        "settings.ini", "window_decorations.css", "assets",
    ))


def add(paths, template=False):
    existing = [str(HOME / p) for p in paths if (HOME / p).exists()]
    if not existing:
        return
    args = [*CHEZMOI, "add", "--force", "--secrets=error"]
    if template:
        args.append("--template")
    subprocess.run([*args, *existing], check=True)


def source_path(relative):
    return Path(subprocess.check_output(
        [*CHEZMOI, "source-path", str(HOME / relative)], text=True
    ).strip())


def main():
    add(CONFIGS)
    templates = [".bashrc", ".local/state/noctalia/settings.toml",
                 ".local/share/applications/wechat.desktop"]
    add(templates, template=True)
    for relative in templates:
        if not (HOME / relative).exists():
            continue
        target = source_path(relative)
        # Use destination home when restoring with a different account name.
        target.write_text(target.read_text().replace(
            str(HOME) + "/", "{{ .chezmoi.homeDir }}/"))

    settings_path = HOME / ".local/state/noctalia/settings.toml"
    assets = []
    if settings_path.exists():
        # Read the captured snapshot so settings and referenced assets agree.
        settings = tomllib.loads(source_path(
            ".local/state/noctalia/settings.toml").read_text().replace(
                "{{ .chezmoi.homeDir }}", str(HOME)))
        avatar = settings.get("shell", {}).get("avatar_path")
        if avatar:
            assets.append(avatar)
        wallpaper = settings.get("wallpaper", {})
        for key in ("default", "last"):
            value = wallpaper.get(key, {}).get("path")
            if value:
                assets.append(value)
        for monitor in wallpaper.get("monitors", {}).values():
            if monitor.get("path"):
                assets.append(monitor["path"])
    for value in sorted(set(assets)):
        path = Path(value).expanduser()
        # Only explicitly referenced, regular images within Pictures are copied.
        try:
            relative = path.relative_to(HOME)
            path.resolve().relative_to((HOME / "Pictures").resolve())
        except ValueError:
            print(f"Skipped image outside ~/Pictures: {path}")
            continue
        if path.is_file() and path.suffix.lower() in {
            ".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".gif"
        }:
            add([str(relative)])
        else:
            print(f"Missing or unsupported image: {path}")

    destination = ROOT / "inventory" / "desktop-interface.dconf"
    result = subprocess.run(
        ["dconf", "dump", "/org/gnome/desktop/interface/"],
        check=True, capture_output=True, text=True,
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(result.stdout)
    print("Configuration snapshot refreshed. Review with git diff and chezmoi diff.")


if __name__ == "__main__":
    main()
