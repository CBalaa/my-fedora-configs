#!/usr/bin/env python3
"""Refresh a local, credential-free software inventory; never install anything."""

from __future__ import annotations

import configparser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "inventory"
HOME = Path.home()
ERRORS: list[str] = []
ENV = {**os.environ, "LC_ALL": "C", "LANG": "C", "TZ": "UTC", "NO_COLOR": "1"}


def command(label: str, args: list[str]) -> str:
    if not shutil.which(args[0]):
        ERRORS.append(f"{label}: command unavailable")
        return ""
    try:
        result = subprocess.run(args, text=True, capture_output=True, env=ENV, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        ERRORS.append(f"{label}: failed or timed out")
        return ""
    if result.returncode:
        # Do not copy arbitrary diagnostics: they may contain paths or credentials.
        ERRORS.append(f"{label}: exit status {result.returncode}")
        return ""
    return result.stdout


def save(name: str, value: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=OUT, delete=False) as f:
        path = Path(f.name)
        try:
            f.write(value.rstrip("\n") + "\n")
            f.flush()
            os.fchmod(f.fileno(), 0o644)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
    path.replace(OUT / name)


def save_json(name: str, value: object) -> None:
    save(name, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def safe_url(value: str) -> str:
    """Keep source URLs useful while omitting auth, query strings, and fragments."""
    def clean(match: re.Match[str]) -> str:
        original = match.group(0)
        try:
            parsed = urlsplit(original)
            if parsed.scheme == "file":
                return original if original.startswith("file:///usr/share/") else "file://[local-path]"
            host = parsed.hostname or ""
            if parsed.port:
                host += f":{parsed.port}"
            # Token-like path components should never be published.
            path = re.sub(r"(?i)/(token|key|password|secret)/[^/]+", r"/\1/[redacted]", parsed.path)
            return urlunsplit((parsed.scheme, host, path, "", ""))
        except ValueError:
            return "[redacted-url]"
    return re.sub(r"(?:https?|ftp|file)://[^\s]+", clean, value)


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def rpm_inventory() -> dict:
    raw = command("RPM packages", ["rpm", "-qa", "--qf", "%{NAME}\t%{EPOCHNUM}\t%{VERSION}\t%{RELEASE}\t%{ARCH}\n"])
    if not raw.strip():
        raise SystemExit("RPM package inventory is empty; existing inventory was not overwritten.")
    rows = sorted(line for line in raw.splitlines() if len(line.split("\t")) == 5)
    save("rpm-packages.tsv", "name\tepoch\tversion\trelease\tarch\n" + "\n".join(rows))
    save("rpm-nevra.txt", "\n".join(f"{n}-{e}:{v}-{r}.{a}" for n, e, v, r, a in (line.split("\t") for line in rows)))
    packages = {line.split("\t")[0]: line.split("\t") for line in rows}
    user = command("DNF user-installed packages", ["dnf", "--cacheonly", "repoquery", "--userinstalled"])
    if user.strip():
        nevras = sorted(set(user.splitlines()))
        save("rpm-userinstalled-nevra.txt", "\n".join(nevras))
        # Full NEVRA ends in -epoch:version-release.arch, while names may contain '-'.
        names = sorted({line.rsplit("-", 2)[0] for line in nevras})
        save("rpm-userinstalled-names.txt", "\n".join(names))
    else:
        names = []
    origins = command("DNF installed origins", ["dnf", "--cacheonly", "repoquery", "--installed", "--qf", "%{name}\t%{evr}\t%{arch}\t%{from_repo}\n"])
    if origins.strip():
        save("rpm-origins.tsv", "name\tevr\tarch\tfrom_repo\n" + "\n".join(sorted(origins.splitlines())))
    candidates = """niri noctalia waybar fuzzel kitty alacritty starship eza fcitx5 fcitx5-chinese-addons
    fcitx5-configtool fcitx5-gtk fcitx5-qt fcitx5-rime librime-lua fontconfig adw-gtk3-theme
    jetbrains-mono-fonts adobe-source-han-sans-cn-fonts xsettingsd nautilus firefox code
    xdg-desktop-portal xdg-desktop-portal-gnome xdg-desktop-portal-gtk plasma-workspace
    polkit-kde wl-gammactl wechat bytedance-feishu-stable SiYuan onlyoffice-desktopeditors
    clash-verge wine chezmoi git flatpak""".split()
    selected = sorted(name for name in candidates if name in packages)
    save("desktop-packages-review.txt", "\n".join(selected))
    return {"rpm_count": len(rows), "userinstalled_name_count": len(names), "desktop_review_count": len(selected)}


def repositories() -> None:
    repos = command("DNF enabled repositories", ["dnf", "--cacheonly", "repolist", "--enabled"])
    if repos.strip():
        save("dnf-repositories.txt", safe_url(repos))
    selected = []
    allowed = ("name", "baseurl", "metalink", "mirrorlist", "gpgkey", "enabled", "gpgcheck", "repo_gpgcheck")
    for directory in (Path("/usr/share/dnf5/repos.d"), Path("/etc/yum.repos.d")):
        for path in sorted(directory.glob("*.repo")):
            config = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                config.read(path)
            except (OSError, configparser.Error):
                ERRORS.append(f"DNF repository file {path.name}: could not parse")
                continue
            for section in config.sections():
                values = {key: safe_url(config[section][key]) for key in allowed if key in config[section]}
                selected.append({"id": section, "file": str(path), **values})
    save_json("dnf-repository-configs.json", selected)


def flatpaks() -> int:
    raw = command("Flatpak apps", ["flatpak", "list", "--app", "--columns=application,origin,branch,version,arch,installation"])
    entries = []
    for line in raw.splitlines():
        fields = line.split("\t")
        if len(fields) != 6:
            continue
        app, origin, branch, version, arch, installation = fields
        scope = ["--user"] if installation == "user" else ["--system"] if installation == "system" else [f"--installation={installation}"]
        commit = command(f"Flatpak commit {app}", ["flatpak", "info", *scope, "--show-commit", f"{app}/{arch}/{branch}"]).strip()
        entries.append("\t".join((app, origin, branch, version, arch, installation, commit)))
    save("flatpak-apps.tsv", "application\torigin\tbranch\tversion\tarch\tinstallation\tcommit\n" + "\n".join(sorted(entries)))
    remotes = command("Flatpak remotes", ["flatpak", "remotes", "--columns=name,url,options"])
    save("flatpak-remotes.tsv", "name\turl\toptions\n" + safe_url(remotes))
    return len(entries)


def system() -> None:
    release = {}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                if key in {"NAME", "ID", "VERSION", "VERSION_ID", "VARIANT", "VARIANT_ID", "PRETTY_NAME"}:
                    release[key] = shlex.split(value)[0]
    except (OSError, ValueError):
        ERRORS.append("OS release: could not parse")
    cpus = []
    try:
        cpus = sorted({line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")})
    except OSError:
        pass
    pci = command("PCI hardware", ["lspci"])
    hardware = [line for line in pci.splitlines() if re.search(r"VGA|3D controller|Display controller|Network controller|Audio device", line)]
    save_json("system.json", {"os": release, "kernel": platform.release(), "architecture": platform.machine(), "cpu_models": cpus, "desktop": os.environ.get("XDG_CURRENT_DESKTOP", ""), "session_type": os.environ.get("XDG_SESSION_TYPE", ""), "pci_display_network_audio": hardware})


def runtimes() -> dict:
    nodes = []
    for version_path in sorted((HOME / ".nvm/versions/node").glob("*")):
        packages = []
        for package_json in sorted((version_path / "lib/node_modules").glob("*/package.json")) + sorted((version_path / "lib/node_modules").glob("@*/*/package.json")):
            item = read_json(package_json)
            if "name" in item and "version" in item:
                packages.append({"name": item["name"], "version": item["version"]})
        nodes.append({"node_version": version_path.name.lstrip("v"), "global_packages": sorted(packages, key=lambda p: p["name"])})
    conda_envs = []
    base = HOME / "miniconda3"
    for path in [base, *sorted((base / "envs").glob("*"))]:
        if not (path / "conda-meta").is_dir():
            continue
        packages = []
        for metadata in sorted((path / "conda-meta").glob("*.json")):
            item = read_json(metadata)
            if "name" in item and "version" in item:
                packages.append({key: item[key] for key in ("name", "version", "build") if key in item})
        conda_envs.append({"name": "base" if path == base else path.name, "packages": sorted(packages, key=lambda p: p["name"])})
    extensions = []
    for metadata in sorted((HOME / ".vscode/extensions").glob("*/package.json")):
        item = read_json(metadata)
        if all(key in item for key in ("publisher", "name", "version")):
            extensions.append({"id": f"{item['publisher']}.{item['name']}", "version": item["version"]})
    save_json("development-runtimes.json", {"nvm": nodes, "conda": conda_envs, "vscode_extensions": sorted(extensions, key=lambda p: p["id"]), "note": "Only package names and versions/builds are recorded; credentials, private source URLs, pip-only packages, and environment variables are excluded."})
    return {"nvm_environments": len(nodes), "conda_environments": len(conda_envs), "vscode_extensions": len(extensions)}


def custom_sources() -> None:
    sources = []
    for project, path in (
        ("niri", HOME / "gitprojects/niri"),
        ("rime-ice", HOME / ".local/share/fcitx5/rime"),
    ):
        if not (path / ".git").exists():
            continue
        git = ["git", "-C", str(path)]
        status = command(f"{project} source worktree", [*git, "status", "--porcelain"])
        remote = command(f"{project} source origin", [*git, "remote", "get-url", "origin"]).strip()
        # Only preserve a credential-free GitHub URL, never arbitrary remote auth.
        match = re.fullmatch(r"(?:git@github\.com:|https://github\.com/)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?", remote)
        note = "Local changes are not archived. If dirty, review and preserve a patch separately."
        if project == "rime-ice":
            note = ("User overrides and the custom Lua plugin are backed up by refresh-configs.py. "
                    "Other local changes, backup files, build caches, sync data, user dictionaries "
                    "and API credentials are excluded.")
        sources.append({"project": project, "remote": f"https://github.com/{match[1]}.git" if match else "[remote omitted]", "commit": command(f"{project} source commit", [*git, "rev-parse", "HEAD"]).strip(), "branch": command(f"{project} source branch", [*git, "branch", "--show-current"]).strip(), "dirty": bool(status), "note": note})
    manual = []
    for name in ("horizon-launcher", "rime-llm-config", "wechat-custom"):
        path = HOME / ".local/bin" / name
        if path.is_file():
            h = hashlib.sha256()
            with path.open("rb") as f:
                for block in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(block)
            manual.append({"name": name, "size": path.stat().st_size, "sha256": h.hexdigest(), "version": "unknown; not executed", "binary_archived": False})
    save_json("custom-software.json", {"source_projects": sources, "local_programs": manual, "opt_directories": sorted(path.name for path in Path("/opt").iterdir() if path.is_dir()) if Path("/opt").is_dir() else []})


def main() -> None:
    counts = rpm_inventory()
    repositories()
    counts["flatpak_apps"] = flatpaks()
    system()
    counts.update(runtimes())
    custom_sources()
    save_json("snapshot.json", {"captured_at_utc": datetime.now(timezone.utc).isoformat(), "counts": counts, "collection_errors": ERRORS, "scope": "Read-only local inventories; package archives and personal application data are not included."})
    print(json.dumps({"inventory": str(OUT), **counts, "collection_errors": ERRORS}, ensure_ascii=False, indent=2))
    if ERRORS:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
