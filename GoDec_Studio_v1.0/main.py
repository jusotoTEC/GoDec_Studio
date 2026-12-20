"""GoDec Benchmark Studio 1.0. Safe to run from Spyder or the desktop."""
from pathlib import Path
import os
import sys
import subprocess
import importlib

ROOT = Path(__file__).resolve().parent
DEPS = "tkinter numpy scipy pandas cv2 matplotlib psutil threadpoolctl jinja2 openpyxl".split()


def missing():
    errors = []
    for package in DEPS:
        try:
            importlib.import_module(package)
        except Exception as exc:
            errors.append(f"{package}: {exc}")
    return errors


def main():
    errors = missing()
    if errors:
        print("GoDec Benchmark Studio 1.0 — " + sys.executable)
        print("\n".join(errors))
        if sys.platform == "win32" and "--prepared" not in sys.argv:
            print("Opening the Windows launcher in a separate window.")
            env = os.environ.copy()
            for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "TCL_LIBRARY", "TK_LIBRARY"):
                env.pop(key, None)
            subprocess.Popen([env.get("COMSPEC", "cmd.exe"), "/d", "/c", "run_app.bat"],
                             cwd=ROOT, env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
            return
        raise SystemExit("Check the packages in requirements.txt and your Tcl/Tk installation.")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from app import main as launch
    launch()


if __name__ == "__main__":
    main()
