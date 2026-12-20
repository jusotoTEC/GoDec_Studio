"""GoDec Benchmark Studio v1.0 | Windows: open this file in Spyder and press F5."""
from pathlib import Path
import sys
import subprocess
import os
import shutil

ROOT = Path(__file__).resolve().parent
ENV = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GoDec_Benchmark_Studio" / "v1.0" / "venv"
PY = ENV / "Scripts" / "python.exe"
CHECK = "import tkinter,numpy,scipy,pandas,cv2,matplotlib,psutil,threadpoolctl,jinja2,openpyxl; print('OpenCV',cv2.__version__)"
BASE = "import sys,struct,tkinter,venv,ensurepip; sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,13) and struct.calcsize('P')==8 else 1)"
env = os.environ.copy()
# Keep Spyder's inline backend out of the GoDec child processes.
env.pop("MPLBACKEND", None)
for key in ("PYTHONHOME","PYTHONPATH","VIRTUAL_ENV","TCL_LIBRARY","TK_LIBRARY","PYTHONEXECUTABLE"):
    env.pop(key, None)
opts = dict(cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

def available(cmd, code):
    try:
        result = subprocess.run([*cmd, "-I", "-c", code], **opts, timeout=60,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False

def run(*cmd):
    with subprocess.Popen([str(x) for x in cmd], **opts, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                          errors="replace") as process:
        for line in process.stdout:
            print(line, end="", flush=True)
        return process.wait() == 0

def launch():
    print("GoDec Benchmark Studio v1.0 |", ROOT, flush=True)
    print("Spyder Python:", sys.executable, flush=True)
    for name in ("app.py","main.py","requirements.txt","motion.py","video.mp4"):
        if not (ROOT/name).is_file():
            raise FileNotFoundError(f"Missing {name}. Place RUN_IN_SPYDER.py next to main.py in the extracted project.")
    print("Checking the GoDec environment...", flush=True)
    if not available([PY], CHECK):
        base = None
        if not available([PY], BASE):
            candidates = [["py", "-3."+str(v)] for v in (13,12,11)]
            for v in (13,12,11):
                for home in (Path(os.environ.get("LOCALAPPDATA",""))/"Programs"/"Python",
                             Path(os.environ.get("ProgramFiles","C:/Program Files"))):
                    path = home/f"Python3{v}"/"python.exe"
                    if path.is_file():
                        candidates.append([str(path)])
            python = shutil.which("python")
            if python and "windowsapps" not in python.lower():
                candidates.append([python])
            candidates.append([sys.executable])
            base = next((cmd for cmd in candidates if available(cmd,BASE)),None)
            if not base:
                print("No compatible Python found. Install 64-bit Python 3.13 with Tcl/Tk and the Python launcher from https://www.python.org/downloads/windows/ and restart Spyder.")
                return
        print("Dedicated installation folder:", ENV)
        if input("Install required packages here? [Y/N] ").strip().lower() not in ("y","yes"):
            print("Setup cancelled.")
            return
        if base:
            print("Creating an isolated environment using",base,flush=True)
            if not run(*base,"-I","-X","utf8","-m","venv",ENV):
                raise RuntimeError("Environment creation failed. See the message above.")
        if not available([PY],"import pip") and not run(PY,"-I","-m","ensurepip","--upgrade"):
            raise RuntimeError("Could not prepare pip.")
        if not run(PY,"-I","-X","utf8","-u","-m","pip","--isolated","install","--only-binary=:all:","-r",ROOT/"requirements.txt","Jinja2>=3.1,<4"):
            raise RuntimeError("Package installation failed. See the pip output above.")
        if not run(PY,"-I","-X","utf8","-c",CHECK):
            raise RuntimeError("Dependency check failed. See the import error above.")
    print("Starting GoDec with",PY,flush=True)
    print("The Spyder console will remain busy until the application closes.",flush=True)
    if not run(PY,"-I","-X","utf8","-u","-c","import sys; sys.path.insert(0,sys.argv[1]); from app import main; main()",ROOT):
        raise RuntimeError("GoDec could not start. See the error above.")

if __name__ == "__main__":
    launch()
