import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ID = "lilfrogdev.pokespaces"
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
SHELL_CONFIG = CONFIG_HOME / "omarchy/shell.json"
DESTINATION = CONFIG_HOME / "omarchy/plugins" / PLUGIN_ID


def copy_changed(source, destination):
    source = Path(source)
    destination = Path(destination)
    if not destination.exists() or source.read_bytes() != destination.read_bytes():
        shutil.copy2(source, destination)
    return str(destination)


def replace_workspace(restoring=False, allow_missing=False):
    stock = "omarchy.workspaces"
    replacing, replacement = (PLUGIN_ID, stock) if restoring else (stock, PLUGIN_ID)
    config = json.loads(subprocess.check_output(["omarchy-shell", "shell", "listShellConfig"]))
    widgets = {
        item.get("id") if isinstance(item, dict) else item
        for section in config["bar"]["layout"].values()
        for item in section
    }
    if replacing not in widgets:
        if replacement in widgets or allow_missing:
            return
        raise SystemExit("No workspace widget found to replace. Add Pokéspaces with omarchy plugin enable " + PLUGIN_ID)
    if SHELL_CONFIG.exists():
        backup = SHELL_CONFIG.with_name("shell.json.before-pokespaces-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        shutil.copy2(SHELL_CONFIG, backup)
        print("Backed up shell settings to", backup)
    if replacement in widgets:
        subprocess.run(["omarchy", "plugin", "disable", replacement], check=True)
    subprocess.run(["omarchy", "bar", "set", replacing, "id", replacement], check=True)


def rescan_for_install():
    subprocess.run(["omarchy-shell", "shell", "rescanPlugins"], check=True)
    for _ in range(40):
        plugins = json.loads(subprocess.check_output(["omarchy-shell", "shell", "listPlugins"]))
        if any(plugin["id"] == PLUGIN_ID for plugin in plugins):
            return
        time.sleep(0.05)
    raise SystemExit("Omarchy did not discover " + PLUGIN_ID + " after rescanning.")


def uninstall():
    if DESTINATION.exists() and not DESTINATION.is_symlink():
        manifest = DESTINATION / "manifest.json"
        if not manifest.is_file() or json.loads(manifest.read_text()).get("id") != PLUGIN_ID:
            raise SystemExit("Refusing to remove a directory without the Pokéspaces manifest: " + str(DESTINATION))
    replace_workspace(restoring=True, allow_missing=True)
    launcher = Path.home() / ".local/bin/pokespaces"
    target = DESTINATION / "scripts/pokespaces.py"
    if launcher.is_symlink() and launcher.resolve() == target.resolve():
        launcher.unlink()
    if DESTINATION.is_symlink():
        DESTINATION.unlink()
    elif DESTINATION.exists():
        shutil.rmtree(DESTINATION)
    subprocess.run(["omarchy-shell", "shell", "rescanPlugins"], check=True)
    print("Removed Pokéspaces. Your saved team, cache, and shell backups were preserved.")


def main():
    parser = argparse.ArgumentParser(description="Install, restore, or remove Pokéspaces.")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--restore", action="store_true", help="Restore stock workspace indicators, keeping the plugin and CLI")
    actions.add_argument("--uninstall", action="store_true", help="Restore stock indicators and remove the installed plugin and CLI, keeping team and cache")
    args = parser.parse_args()
    if args.uninstall:
        uninstall()
        return
    if not args.restore:
        subprocess.run(["omarchy", "plugin", "validate", str(ROOT)], check=True)
        launcher = Path.home() / ".local/bin/pokespaces"
        target = DESTINATION / "scripts/pokespaces.py"
        if (launcher.exists() or launcher.is_symlink()) and not (launcher.is_symlink() and launcher.resolve() == target.resolve()):
            raise SystemExit("Cannot install CLI: " + str(launcher) + " already exists.")
        if ROOT != DESTINATION.resolve():
            shutil.copytree(ROOT, DESTINATION, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "docs", "__pycache__", "*.pyc"), copy_function=copy_changed)
        launcher.parent.mkdir(parents=True, exist_ok=True)
        if not launcher.is_symlink():
            launcher.symlink_to(target)
        rescan_for_install()

    replace_workspace(restoring=args.restore)
    print("Restored workspace numbers." if args.restore else "Installed Pokéspaces. Right-click a slot to edit your party.")


if __name__ == "__main__":
    main()
