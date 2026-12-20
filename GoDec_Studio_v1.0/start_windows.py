"""Prepare a dedicated environment outside the shared project folder."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GoDec_Benchmark_Studio" / "v1.0"
ENV = HOME / "venv"
PY = ENV / "Scripts" / "python.exe"
CHECK = "import tkinter,numpy,scipy,pandas,cv2,matplotlib,psutil,threadpoolctl,jinja2,openpyxl; print('OpenCV', cv2.__version__)"
BASE = "import sys,struct,tkinter,venv,ensurepip; sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8 else 1)"


def works(command, code):
    try:
        return subprocess.run([*command, "-I", "-c", code], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def run(*args):
    subprocess.run([str(x) for x in args], cwd=ROOT, check=True)


def start():
    install_only = "--install" in sys.argv
    if install_only or not works([PY], CHECK):
        if not works([PY], BASE):
            candidates = [["py", "-3.13"], ["py", "-3.12"], ["py", "-3.11"], [sys.executable], ["python"]]
            base = next((cmd for cmd in candidates if works(cmd, BASE)), None)
            if not base:
                raise RuntimeError("Install 64-bit Python 3.13 with Tcl/Tk and the Python launcher from https://www.python.org/downloads/windows/")
        else:
            base = None
        print("The packages listed in requirements.txt will be installed in:", ENV)
        if not install_only and input("Download and install the required packages? [Y/N] ").strip().lower() not in ("y","yes"):
            return
        if base:
            run(*base, "-I", "-m", "venv", ENV)
        if not works([PY], "import pip"):
            run(PY, "-I", "-m", "ensurepip", "--upgrade")
        run(PY, "-I", "-m", "pip", "--isolated", "install", "--only-binary=:all:", "-r", ROOT / "requirements.txt")
        run(PY, "-I", "-c", CHECK)
    print("Python:", PY, flush=True)
    if not install_only:
        run(PY, "-I", ROOT / "main.py", "--prepared")


if __name__ == "__main__":
    try:
        start()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("GoDec could not start:", exc)
        print("Check the error above. If a package is missing, run install.bat.")
        sys.exit(1)
