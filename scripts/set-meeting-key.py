"""Set one meeting provider credential from an interactive Lightsail SSH terminal."""
import argparse
import fcntl
import getpass
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=("gemini", "openai"))
    provider = parser.parse_args().provider
    if not sys.stdin.isatty():
        parser.exit(1, "Open an interactive SSH terminal first.\n")
    folder = Path.home() / "elf-server"
    target = folder / ".env"
    name = provider.upper() + "_API_KEY"
    key = getpass.getpass(f"Paste {name} here (hidden), then press Enter: ").strip()
    if not key:
        parser.exit(1, "Empty input. Existing settings kept.\n")
    if not re.fullmatch(r"[A-Za-z0-9_.=/-]+", key):
        parser.exit(1, "Paste only the key value. Existing settings kept.\n")
    with (folder / ".deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        original = target.read_text(encoding="utf-8").splitlines()
        assignment = re.compile(rf"^\s*(?:export\s+)?{name}\s*=")
        lines = [line for line in original if not assignment.match(line)]
        lines.append(f"{name}={key}")
        with NamedTemporaryFile(dir=folder, mode="w", encoding="utf-8", delete=False) as output:
            temporary = Path(output.name)
            try:
                output.write("\n".join(lines) + "\n")
                output.flush()
                os.fsync(output.fileno())
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)
    print(f"{name} saved. The next API deployment will load it.")


if __name__ == "__main__":
    main()
