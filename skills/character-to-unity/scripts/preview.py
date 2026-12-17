#!/usr/bin/env python3
"""Build and exercise a new, isolated Unity 6 macOS character viewer."""
import argparse, json, math, os, platform, re, shutil, subprocess, sys
from pathlib import Path

def editor(explicit):
    exe = Path("Unity.app/Contents/MacOS/Unity")
    if explicit:
        path = Path(explicit).expanduser()
        if path.name == "Unity.app":
            path = path.parent / exe
        if path.is_file():
            return path.resolve()
        raise SystemExit(f"Unity executable missing: {path}")
    for base in [Path("/Applications"), Path.home() / "Applications"]:
        root = base / "Unity/Hub/Editor"
        for release in ["6000.3.30f1", *sorted(root.glob("6000.*"), reverse=True)]:
            path = root / release / exe
            if path.is_file():
                return path
    raise SystemExit("Use --unity /path/to/Unity.app or set UNITY_EDITOR")

def run(cmd, log, timeout):
    try:
        subprocess.run(cmd, check=True, timeout=timeout, stdout=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError) as exc:
        raise SystemExit(f"{exc}\nInspect {log}") from exc

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fbx", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="New directory. Existing paths are refused.")
    ap.add_argument("--unity", default=os.environ.get("UNITY_EDITOR"))
    ap.add_argument("--launch", action="store_true")
    ap.add_argument("--yaw", type=float, default=0)
    for role in ["idle", "walk", "run", "jump"]:
        ap.add_argument("--"+role, default="", help="Override clip name")
    ap.add_argument("--walk-speed", type=float)
    ap.add_argument("--run-speed", type=float)
    ap.add_argument("--colors", choices=["auto", "vertex", "material"], default="auto")
    ap.add_argument("--texture", action="append", type=Path, default=[], help="Optional external PNG/JPG, repeat as needed")
    a = ap.parse_args()
    if platform.system() != "Darwin":
        ap.error("This standalone template targets macOS")
    if not a.fbx.is_file() or a.fbx.suffix.lower() != ".fbx":
        ap.error("--fbx must be an existing .fbx file")
    speeds = {}
    report_path = a.fbx.with_name("rig.json")
    if a.fbx.name == "character.fbx" and report_path.is_file() and (a.walk_speed is None or a.run_speed is None):
        speeds = json.loads(report_path.read_text()).get("normalized_preview_speeds", {})
    if a.walk_speed is None:
        a.walk_speed = float(speeds.get("walk", 1.5))
    if a.run_speed is None:
        a.run_speed = float(speeds.get("run", 4.4))
    if not (0 < a.walk_speed < a.run_speed < math.inf and math.isfinite(a.yaw)):
        ap.error("Expected 0 < walk-speed < run-speed and finite yaw")
    for f in a.texture:
        if not f.is_file() or f.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            ap.error(f"Expected individual PNG or JPG file: {f}")
    if len({p.name.casefold() for p in a.texture}) != len(a.texture):
        ap.error("Use textures with distinct filenames")
    unity = editor(a.unity)
    root = a.out.expanduser().absolute()
    if root.exists() or root.is_symlink():
        ap.error(f"Choose a new output directory, already exists: {root}")
    root.mkdir(parents=True)
    project = root / "Project"
    assets = project / "Assets"
    shutil.copytree(Path(__file__).resolve().parents[1] / "assets/unity", assets)
    (project / "Packages").mkdir()
    modules = ["animation","imageconversion","imgui","jsonserialize","physics","screencapture"]
    manifest = {"dependencies":{"com.unity.modules."+m:"1.0.0" for m in modules}}
    (project / "Packages/manifest.json").write_text(json.dumps(manifest, indent=2))
    (project / "ProjectSettings").mkdir()
    version = next((p for p in unity.parts if re.fullmatch(r"6000\.\d+\.\d+f\d+", p)), None)
    if version:
        (project / "ProjectSettings/ProjectVersion.txt").write_text(f"m_EditorVersion: {version}\n")
    resources = assets / "Resources"
    shutil.copy2(a.fbx, resources / "Actor.fbx")
    for f in a.texture:
        (assets / "Textures").mkdir(exist_ok=True)
        shutil.copy2(f, assets / "Textures" / f.name)
    config = {k:vars(a)[k] for k in ["walk_speed", "run_speed", "yaw", "colors", "idle", "walk", "run", "jump"]}
    (resources / "PreviewSettings.json").write_text(json.dumps(config, indent=2))
    log = root / "Editor.log"
    print("Building:", root, flush=True)
    run([unity, "-batchmode", "-quit", "-force-metal", "-buildTarget", "StandaloneOSX", "-projectPath", project,
         "-executeMethod", "PreviewBuild.Build", "-logFile", log], log, 1200)
    player = root / "Build/Character.app"
    binary = player / "Contents/MacOS/Character"
    if not binary.is_file():
        raise SystemExit(f"No player. Check {log}")
    launch = root / "Play.command"
    launch.write_text('#!/bin/bash\ncd "$(dirname "$0")" || exit 1\nopen -n Build/Character.app\n')
    launch.chmod(0o755)
    test = root / "Test"
    test.mkdir()
    log = test / "Player.log"
    print("Testing real player:", test, flush=True)
    run([binary, "-force-metal", "-screen-fullscreen","0", "-screen-width","1080", "-screen-height","720",
         "-previewQA", test, "-logFile", log], log, 240)
    report = json.loads((test / "report.json").read_text())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"] or any(not (test / (shot+".png")).is_file() for shot in ["idle","walk","run","jump","land"]):
        sys.exit("Player validation failed. Inspect Test/")
    if re.search(r"^(Shader error|[\w.]*Exception:)", log.read_text(errors="replace"), re.M):
        sys.exit(f"Player errors. Inspect {log}")
    if a.launch:
        subprocess.run([launch],check=True)
    print("Ready:", launch)

if __name__ == "__main__":
    main()
