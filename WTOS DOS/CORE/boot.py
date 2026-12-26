import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
MAIN_PATH = Path(__file__).resolve().with_name("main.py")
BOOT_ART = r"""
+--------------------------------------------------------------+
|                                                              |
|  #   #  #####  /  ###   ####       WT/OS SYSTEM              |
|  #   #    #   /  #   # #                                     |
|  # # #    #  /   #   #  ###      INDUSTRIAL COMMAND CORE     |
|  ## ##    # /    #   #     #                                 |
|  #   #    #/      ###  ####                                  |
|                                                              |
+--------------------------------------------------------------+
"""


class BootError(Exception):
    pass


def load_config():
    try:
        with CONFIG_PATH.open(encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, json.JSONDecodeError) as error:
        raise BootError(f"Cannot load {CONFIG_PATH}: {error}") from error

    if not isinstance(config, dict):
        raise BootError("config.json must contain a JSON object.")

    required_types = {
        "system_name": str,
        "version": str,
        "startup_directory": str,
        "show_banner": bool,
    }
    for key, expected_type in required_types.items():
        if key not in config or not isinstance(config[key], expected_type):
            raise BootError(f"config.json field '{key}' must be {expected_type.__name__}.")

    if not config["system_name"].strip() or not config["version"].strip():
        raise BootError("config.json system_name and version cannot be empty.")

    return config


def load_main():
    if not MAIN_PATH.is_file():
        raise BootError(f"System shell not found: {MAIN_PATH}")

    spec = importlib.util.spec_from_file_location("wtos_main", MAIN_PATH)
    if spec is None or spec.loader is None:
        raise BootError(f"Cannot create a loader for {MAIN_PATH}")

    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except (ImportError, OSError, SyntaxError) as error:
        raise BootError(f"Cannot load system shell: {error}") from error

    if not callable(getattr(module, "main", None)):
        raise BootError("System shell does not provide a main() entry point.")
    return module


def boot():
    print("[BOOT] Initializing WT/OS...")
    try:
        config = load_config()
        if config["show_banner"]:
            print(BOOT_ART)
        print("[ OK ] Configuration loaded")
        system = load_main()
        print("[ OK ] System shell loaded")
    except BootError as error:
        print(f"[FAIL] {error}")
        return 1

    system.main(config)
    return 0


if __name__ == "__main__":
    raise SystemExit(boot())
