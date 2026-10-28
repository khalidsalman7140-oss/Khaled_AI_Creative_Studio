"""Optional PyInstaller build helper. Run after installing requirements and pyinstaller."""
import subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parent
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
       "--name", "Khaled_AI_Creative_Studio",
       "--add-data", f"{root / 'assets'}{';' if sys.platform == 'win32' else ':'}assets",
       str(root / "main.py")]
raise SystemExit(subprocess.call(cmd, cwd=root))
