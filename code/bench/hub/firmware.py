"""Offline compile checks. Only known source files enter the temporary workspace."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

BENCH = Path(__file__).resolve().parent.parent
TARGETS = {
    "mega": ("Mega 2560", "mega_station1", "arduino:avr:mega:cpu=atmega2560"),
    "uno": ("Uno", "uno_station2/uno_grader", "arduino:avr:uno"),
    "c6": ("ESP32-C6", "pit_node_esp32c6", "esp32:esp32:esp32c6:CDCOnBoot=cdc"),
    "nodemcu": ("NodeMCU", "pit_node", "esp8266:esp8266:nodemcuv2"),
}


def sources(target):
    folder = Path(TARGETS[target][1])
    files = {folder.name + ".ino": BENCH / folder / (folder.name + ".ino")}
    if target in ("c6", "nodemcu"):
        files["pit_config.h"] = BENCH / "pit_node/pit_config.example.h"
        files["MineLoopPit/MineLoopPit.h"] = BENCH / "MineLoopPit/MineLoopPit.h"
    return {name: path.read_bytes() for name, path in files.items()}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compile_target(target, output):
    label, folder, fqbn = TARGETS[target]
    cli = shutil.which("arduino-cli") or Path(os.getenv("LOCALAPPDATA", ".")) / (
        "Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sketch = root / Path(folder).name
        files = sources(target)
        for name, data in files.items():
            path = (root if "/" in name else sketch) / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        cmd = [str(cli), "compile", "--jobs", "2", "--fqbn", fqbn,
               "--output-dir", str(root / "out")]
        if target in ("c6", "nodemcu"):
            cmd.extend(["--library", str(root / "MineLoopPit")])
        result = subprocess.run([*cmd, str(sketch)], capture_output=True, timeout=600)
        if result.returncode:
            # Keep compiler diagnostics local, never return source snippets via HTTP.
            raise RuntimeError(result.stderr.decode(errors="replace")[-2000:])
        binary = root / "out" / (sketch.name + ".ino." + ("hex" if target in ("mega", "uno") else "bin"))
        if not binary.stat().st_size:
            raise ValueError("Empty build")
        manifest = dict(board=label, fqbn=fqbn, at=time.time(),
                        files={k: digest(v) for k, v in files.items()},
                        binary=digest(binary.read_bytes()), check_only=True)
        output.mkdir(parents=True, exist_ok=True)
        package = output / (target + ".zip")
        with zipfile.ZipFile(package.with_suffix(".tmp"), "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
            for name, data in files.items():
                z.writestr(name if "/" in name else sketch.name + "/" + name, data)
            z.write(binary, "check-only/" + binary.name)
        package.with_suffix(".tmp").replace(package)
        return manifest


class Builds:
    def __init__(self, output):
        self.output = output
        self.lock = threading.Lock()
        self.jobs = {}

    def start(self, target):
        if target not in TARGETS or not self.lock.acquire(False):
            return False
        self.jobs[target] = {"status": "Compiling"}
        threading.Thread(target=self.run, args=(target,), daemon=True).start()
        return True

    def run(self, target):
        try:
            info = compile_target(target, self.output)
            self.jobs[target] = dict(status="Passed", **info)
        except Exception as exc:
            print("Firmware check:", target, exc, flush=True)
            self.jobs[target] = {"status": "Failed", "reason": type(exc).__name__}
        finally:
            self.lock.release()

    def status(self, target):
        job = self.jobs.get(target)
        if job and job["status"] != "Passed":
            return job
        package = self.output / (target + ".zip")
        if not package.exists():
            return {"status": "Unchecked"}
        label, folder, fqbn = TARGETS[target]
        sketch = Path(folder).name
        try:
            with zipfile.ZipFile(package) as z:
                info = json.loads(z.read("manifest.json"))
                if info["board"] != label or info["fqbn"] != fqbn or not info["check_only"]:
                    return {"status": "Target mismatch"}
                files = sources(target)
                if info["files"] != {k: digest(v) for k, v in files.items()}:
                    return {"status": "Source changed"}
                for name, data in files.items():
                    if z.read(name if "/" in name else sketch + "/" + name) != data:
                        return {"status": "Invalid source"}
                ext = "hex" if target in ("mega", "uno") else "bin"
                binary = z.read(f"check-only/{sketch}.ino.{ext}")
                if not binary or digest(binary) != info["binary"]:
                    return {"status": "Invalid binary"}
                return dict(info, status="Passed")
        except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile):
            return {"status": "Invalid package"}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=[*TARGETS, "all"])
    args = parser.parse_args()
    builds = Builds(BENCH / "hub/practice/builds")
    for name in TARGETS if args.target == "all" else [args.target]:
        builds.lock.acquire()
        builds.run(name)
        print(name, builds.status(name), flush=True)
    raise SystemExit(any(j["status"] != "Passed" for j in builds.jobs.values()))
