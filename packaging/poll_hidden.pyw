"""Run the release poll without attaching a console to the interactive desktop."""
import os
from pathlib import Path
import subprocess


powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
script = Path(__file__).with_name("poll-release.ps1")
result = subprocess.run(
    [powershell, "-NoProfile", "-NonInteractive", "-File", script],
    creationflags=subprocess.CREATE_NO_WINDOW,
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
raise SystemExit(result.returncode)
