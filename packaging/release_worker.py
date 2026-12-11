"""Publish a requested main revision from the designated Windows build PC."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZipFile

REPO = "jaeheumra-prog/batangmaeul-unity"
API = "https://13.51.242.46/api/v1/admin/windows-release"
PROGRAMS = Path(os.environ["ProgramFiles"])
ROOT = Path(os.environ["LOCALAPPDATA"]) / "BatangMaeul" / "ReleaseWork"
GH = PROGRAMS / "GitHub CLI/gh.exe"
GIT = PROGRAMS / "Git/cmd/git.exe"
ISCC = Path(os.environ["LOCALAPPDATA"]) / "Programs/Inno Setup 6/ISCC.exe"


def run(*args, cwd=None, env=None, timeout=180):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exited {result.returncode}: {result.stderr[-1500:]}")
    return result.stdout.strip()


def gh_api(path):
    return json.loads(run(GH, "api", f"repos/{REPO}/{path}"))


def package(folder, sha, tag, log):
    run(GIT, "clone", "--branch", "main", "--single-branch", "--no-checkout",
        f"https://github.com/{REPO}.git", str(folder))
    run(GIT, "merge-base", "--is-ancestor", sha, "origin/main", cwd=folder)
    run(GIT, "checkout", "--detach", sha, cwd=folder)
    project_version = (folder / "ProjectSettings/ProjectVersion.txt").read_text()
    editor_version = re.search(r"^m_EditorVersion: ([0-9]+\.[0-9]+\.[0-9]+[abfp][0-9]+)$",
                               project_version, re.MULTILINE)
    if not editor_version:
        raise ValueError("Invalid Unity editor version")
    editor = PROGRAMS / "Unity/Hub/Editor" / editor_version[1] / "Editor/Unity.exe"
    run(editor, "-batchmode", "-nographics", "-quit", "-projectPath", folder, "-buildTarget", "Win64",
        "-executeMethod", "BatangMaeul.EditorTools.NetworkBuild.WindowsPackage", "-logFile", log,
        env=dict(os.environ, BATANGMAEUL_BUILD_VERSION=tag[1:]), timeout=3600)
    builds = folder / "Builds"
    player = builds / tag / "BatangMaeul"
    if not (player / "BatangMaeul.exe").is_file():
        raise FileNotFoundError("Windows player missing")
    run(ISCC, "/Qp", "/DAppVersion=" + tag[1:], folder / "Packaging/Windows/BatangMaeul.iss", timeout=900)
    installer = builds / f"BatangMaeul-Setup-x64-{tag}.exe"
    archive = builds / f"BatangMaeul-Windows-x64-{tag}.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as output:
        for path in player.rglob("*"):
            if path.is_file():
                output.write(path, path.relative_to(player.parent))
    return installer, archive


def publish(sha, tag, previous, files):
    notes = f"Windows build from main commit {sha}."
    drafts = gh_api("releases?per_page=100")
    existing = next((item for item in drafts if item["tag_name"] == tag), None)
    if existing:
        if not existing["draft"] or existing["target_commitish"] != sha or existing["body"] != notes:
            raise RuntimeError("Release version already in use")
    else:
        run(GH, "release", "create", tag, "--repo", REPO, "--target", sha, "--draft",
            "--title", f"바탕화면 마을 {tag}", "--notes", notes)
    run(GH, "release", "upload", tag, *files, "--repo", REPO, "--clobber", timeout=900)
    assets = json.loads(run(GH, "release", "view", tag, "--repo", REPO, "--json", "assets"))["assets"]
    for path in files:
        with path.open("rb") as stream:
            digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
        if not any(a["name"] == path.name and a["size"] == path.stat().st_size and a["digest"] == digest for a in assets):
            raise RuntimeError("Uploaded artifact verification failed")
    if gh_api("releases/latest")["tag_name"] != previous:
        raise RuntimeError("Latest release changed during build")
    run(GH, "release", "edit", tag, "--repo", REPO, "--draft=false", "--latest")
    if gh_api("releases/latest")["tag_name"] != tag:
        raise RuntimeError("Published release verification failed")


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    token = sys.stdin.readline().strip()

    def api(body=None):
        request = Request(API, data=json.dumps(body).encode() if body else None, method="PUT" if body else "GET",
                          headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        with urlopen(request, timeout=20) as response:
            return json.load(response)

    job = api()
    if job["status"] not in ("queued", "building"):
        return
    sha, tag = job["source_commit"], job["version"]
    log = ROOT / f"request-{job['request_id']}.log"

    def report(status, detail=""):
        api(dict(request_id=job["request_id"], status=status, source_commit=sha, version=tag, detail=detail))

    stage = "GitHub 커밋 확인"
    try:
        latest = gh_api("releases/latest")["tag_name"]
        match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", latest)
        if not match:
            raise ValueError("Latest tag is not a three-part version")
        sha = sha or gh_api("commits/main")["sha"]
        released_sha = gh_api("commits/" + latest)["sha"]
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Invalid source revision")
        if sha == released_sha:
            recovered = job["status"] == "building" and tag == latest
            tag = latest
            report("published" if recovered else "unchanged")
            return
        comparison = gh_api(f"compare/{released_sha}...{sha}")
        if comparison["status"] != "ahead":
            raise RuntimeError("Target is not ahead of the latest release")
        if not tag:
            releases = {r["tag_name"]: r for r in gh_api("releases?per_page=100")}
            patch = int(match[3]) + 1
            while True:
                tag = f"v{match[1]}.{match[2]}.{patch}"
                existing = releases.get(tag)
                if existing is None or (existing["draft"] and existing["target_commitish"] == sha
                                        and existing["body"] == f"Windows build from main commit {sha}."):
                    break
                patch += 1
        report("building")
        stage = "Unity 빌드 및 Windows 패키징"
        with tempfile.TemporaryDirectory(prefix="build-", dir=ROOT, ignore_cleanup_errors=True) as temporary:
            files = package(Path(temporary) / "source", sha, tag, log)
            stage = "GitHub 릴리스 게시"
            publish(sha, tag, latest, files)
    except Exception as exc:
        with log.open("a", encoding="utf-8") as stream:
            stream.write(f"\n{stage}: {type(exc).__name__}: {exc}\n")
        report("failed", stage + " 실패. 빌드 PC 로그를 확인해 주세요.")
        raise SystemExit(1)
    report("published")


if __name__ == "__main__":
    main()
