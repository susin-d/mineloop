//! Offline compile checks with Arduino CLI. Only known source files enter the
//! temporary workspace. Supervised uploads rebuild separately from review ZIPs.
//! Port of the former `code/bench/hub/firmware.py`.

use std::collections::BTreeMap;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::{Arc, Mutex};

use serde_json::{Value, json};
use sha2::{Digest, Sha256};

use crate::center::epoch;

pub struct Target {
    pub key: &'static str,
    pub label: &'static str,
    /// Sketch folder relative to `code/`.
    pub folder: &'static str,
    pub fqbn: &'static str,
}

pub const TARGETS: [Target; 4] = [
    Target {
        key: "mega",
        label: "Mega 2560",
        folder: "station1/mega_station1",
        fqbn: "arduino:avr:mega:cpu=atmega2560",
    },
    Target {
        key: "uno",
        label: "Uno",
        folder: "station2/uno_grader",
        fqbn: "arduino:avr:uno",
    },
    Target {
        key: "nodemcu",
        label: "NodeMCU",
        folder: "station3/pit_node",
        fqbn: "esp8266:esp8266:nodemcuv2",
    },
    Target {
        key: "unopit",
        label: "Uno pit (backup)",
        folder: "station3/uno_pit",
        fqbn: "arduino:avr:uno",
    },
];

pub fn target(key: &str) -> Option<&'static Target> {
    TARGETS.iter().find(|t| t.key == key)
}

fn sketch_name(t: &Target) -> &'static str {
    t.folder.rsplit('/').next().unwrap_or(t.folder)
}

fn ext(t: &Target) -> &'static str {
    if t.key == "nodemcu" { "bin" } else { "hex" }
}

fn digest(data: &[u8]) -> String {
    hex::encode(Sha256::digest(data))
}

/// Source files packaged for a target: name in package -> bytes.
pub fn sources(code: &Path, t: &Target) -> std::io::Result<BTreeMap<String, Vec<u8>>> {
    let sketch = sketch_name(t);
    let mut files = BTreeMap::new();
    files.insert(
        format!("{sketch}.ino"),
        std::fs::read(code.join(t.folder).join(format!("{sketch}.ino")))?,
    );
    if t.key == "nodemcu" {
        files.insert(
            "pit_config.h".into(),
            std::fs::read(code.join("station3/pit_node/pit_config.example.h"))?,
        );
        files.insert(
            "MineLoopPit/MineLoopPit.h".into(),
            std::fs::read(code.join("station3/MineLoopPit/MineLoopPit.h"))?,
        );
    }
    Ok(files)
}

/// Arduino CLI on PATH, else the copy bundled with the Arduino IDE on Windows.
fn arduino_cli() -> PathBuf {
    let exe = if cfg!(windows) {
        "arduino-cli.exe"
    } else {
        "arduino-cli"
    };
    if let Some(path) = std::env::var_os("PATH")
        && let Some(found) = std::env::split_paths(&path)
            .map(|d| d.join(exe))
            .find(|p| p.is_file())
    {
        return found;
    }
    PathBuf::from(std::env::var_os("LOCALAPPDATA").unwrap_or_else(|| ".".into()))
        .join("Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe")
}

/// The command used to compile; replaceable in tests.
pub type Compiler = dyn Fn(&mut Command) -> std::io::Result<std::process::Output> + Send + Sync;

pub fn real_compiler(cmd: &mut Command) -> std::io::Result<std::process::Output> {
    cmd.output()
}

fn file_name_in_zip(name: &str, sketch: &str) -> String {
    if name.contains('/') {
        name.to_string()
    } else {
        format!("{sketch}/{name}")
    }
}

type Files = BTreeMap<String, Vec<u8>>;

fn compile_files(
    t: &Target,
    files: &Files,
    compiler: &Compiler,
) -> Result<(tempfile::TempDir, PathBuf), String> {
    let tmp = tempfile::tempdir().map_err(|e| e.to_string())?;
    let root = tmp.path();
    let sketch = sketch_name(t);

    for (name, data) in files {
        let path = if name.contains('/') {
            root.join(name)
        } else {
            root.join(sketch).join(name)
        };
        if let Some(parent) = path.parent() {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        std::fs::write(&path, data).map_err(|e| e.to_string())?;
    }
    let out = root.join("out");
    let mut cmd = Command::new(arduino_cli());
    cmd.args(["compile", "--jobs", "2", "--fqbn", t.fqbn, "--output-dir"])
        .arg(&out);
    if t.key == "nodemcu" {
        cmd.arg("--library").arg(root.join("MineLoopPit"));
    }
    cmd.arg(root.join(sketch));
    let result = compiler(&mut cmd).map_err(|e| e.to_string())?;
    if !result.status.success() {
        // Keep diagnostics local; never return source snippets over HTTP.
        let err = String::from_utf8_lossy(&result.stderr);
        let tail: String = err
            .chars()
            .rev()
            .take(2000)
            .collect::<Vec<_>>()
            .into_iter()
            .rev()
            .collect();
        return Err(format!("CompileError: {tail}"));
    }
    let binary_name = format!("{sketch}.ino.{}", ext(t));
    let path = out.join(binary_name);
    if std::fs::metadata(&path).map_err(|e| e.to_string())?.len() == 0 {
        return Err("Empty build".into());
    }
    Ok((tmp, path))
}

/// The private pit header never enters a preview, package or HTTP response.
pub fn preview(code: &Path, t: &Target) -> Option<Value> {
    let files = sources(code, t).ok()?;
    let mut shown = BTreeMap::new();
    for (name, data) in &files {
        let label = if name == "pit_config.h" {
            "pit_config.example.h"
        } else {
            name
        };
        shown.insert(label, std::str::from_utf8(data).ok()?);
    }
    let configured = t.key != "nodemcu" || code.join(t.folder).join("pit_config.h").is_file();
    Some(json!({"files": shown, "configured": configured, "revision": revision(&files)}))
}

fn revision(files: &Files) -> String {
    let mut hash = Sha256::new();
    for (name, data) in files {
        hash.update(name.as_bytes());
        hash.update(Sha256::digest(data));
    }
    hex::encode(hash.finalize())
}

fn upload_files(code: &Path, t: &Target, reviewed: &str) -> Option<Files> {
    let mut files = sources(code, t).ok()?;
    if revision(&files) != reviewed {
        return None;
    }
    if t.key == "nodemcu" {
        let config = std::fs::read(code.join(t.folder).join("pit_config.h")).ok()?;
        if config.is_empty() || files.get("pit_config.h") == Some(&config) {
            return None;
        }
        files.insert("pit_config.h".into(), config);
    }
    Some(files)
}

pub fn compile_target(
    code: &Path,
    t: &Target,
    output: &Path,
    compiler: &Compiler,
) -> Result<Value, String> {
    let sketch = sketch_name(t);
    let files = sources(code, t).map_err(|e| e.to_string())?;
    let (_tmp, path) = compile_files(t, &files, compiler)?;
    let binary_name = format!("{sketch}.ino.{}", ext(t));
    let binary = std::fs::read(path).map_err(|e| e.to_string())?;
    let manifest = json!({
        "board": t.label,
        "fqbn": t.fqbn,
        "at": epoch(),
        "files": files.iter().map(|(k, v)| (k.clone(), json!(digest(v)))).collect::<serde_json::Map<_, _>>(),
        "binary": digest(&binary),
        "check_only": true,
    });
    std::fs::create_dir_all(output).map_err(|e| e.to_string())?;
    let package = output.join(format!("{}.zip", t.key));
    let partial = output.join(format!("{}.tmp", t.key));
    {
        let file = std::fs::File::create(&partial).map_err(|e| e.to_string())?;
        let mut z = zip::ZipWriter::new(file);
        let opts = zip::write::SimpleFileOptions::default();
        let mut put = |name: &str, data: &[u8]| -> zip::result::ZipResult<()> {
            z.start_file(name, opts)?;
            z.write_all(data)?;
            Ok(())
        };
        let pretty = serde_json::to_string_pretty(&manifest).map_err(|e| e.to_string())?;
        put("manifest.json", pretty.as_bytes()).map_err(|e| e.to_string())?;
        for (name, data) in &files {
            put(&file_name_in_zip(name, sketch), data).map_err(|e| e.to_string())?;
        }
        put(&format!("check-only/{binary_name}"), &binary).map_err(|e| e.to_string())?;
        z.finish().map_err(|e| e.to_string())?;
    }
    std::fs::rename(&partial, &package).map_err(|e| e.to_string())?;
    Ok(manifest)
}

/// Compile jobs and the packages they leave behind.
pub struct Builds {
    pub code: Option<PathBuf>,
    pub output: PathBuf,
    busy: Arc<Mutex<bool>>,
    jobs: Arc<Mutex<BTreeMap<String, Value>>>,
    compiler: Arc<Compiler>,
}

impl Builds {
    pub fn new(code: Option<PathBuf>, output: PathBuf, compiler: Arc<Compiler>) -> Self {
        Builds {
            code,
            output,
            busy: Arc::new(Mutex::new(false)),
            jobs: Arc::default(),
            compiler,
        }
    }

    /// Start a background compile. False if another compile is running.
    pub fn start(&self, key: &str) -> bool {
        let (Some(t), Some(code)) = (target(key), self.code.clone()) else {
            return false;
        };
        {
            let Ok(mut busy) = self.busy.lock() else {
                return false;
            };
            if *busy {
                return false;
            }
            *busy = true;
        }
        if let Ok(mut jobs) = self.jobs.lock() {
            jobs.insert(key.into(), json!({"status": "Compiling"}));
        }
        let (busy, jobs, output, compiler) = (
            self.busy.clone(),
            self.jobs.clone(),
            self.output.clone(),
            self.compiler.clone(),
        );
        std::thread::spawn(move || {
            let result = compile_target(&code, t, &output, compiler.as_ref());
            let job = match result {
                Ok(mut info) => {
                    info["status"] = json!("Passed");
                    info
                }
                Err(e) => {
                    eprintln!("Firmware check: {} {e}", t.key);
                    let reason = e.split(':').next().unwrap_or("Error").to_string();
                    json!({"status": "Failed", "reason": reason})
                }
            };
            if let Ok(mut jobs) = jobs.lock() {
                jobs.insert(t.key.into(), job);
            }
            if let Ok(mut b) = busy.lock() {
                *b = false;
            }
        });
        true
    }

    pub fn uploading(&self) -> bool {
        self.jobs
            .lock()
            .map(|jobs| jobs.values().any(|j| j["status"] == "Uploading"))
            .unwrap_or(true)
    }

    pub fn start_upload(
        &self,
        t: &'static Target,
        reviewed: &str,
        port: crate::usb::PortInfo,
        still_released: impl Fn() -> bool + Send + 'static,
    ) -> Result<(), &'static str> {
        let code = self.code.clone().ok_or("Sketch folder unavailable")?;
        let files = upload_files(&code, t, reviewed)
            .ok_or("Review the current source and check the local pit configuration.")?;
        let mut busy = self.busy.lock().map_err(|_| "Build service unavailable")?;
        if *busy {
            return Err("Another firmware job is running");
        }
        self.jobs
            .lock()
            .map_err(|_| "Build service unavailable")?
            .insert(
                t.key.into(),
                json!({"status":"Uploading","reason":"Building for upload"}),
            );
        *busy = true;
        let (flag, jobs, run) = (self.busy.clone(), self.jobs.clone(), self.compiler.clone());
        let reviewed = reviewed.to_owned();
        std::thread::spawn(move || {
            let result = (|| -> Result<(), &'static str> {
                let (_tmp, path) = compile_files(t, &files, run.as_ref()).map_err(
                    |_| "Compile failed. Check board cores, libraries and configuration.",
                )?;
                if upload_files(&code, t, &reviewed).as_ref() != Some(&files) {
                    return Err("Source changed. Review again.");
                }
                if !crate::usb::list_ports().is_ok_and(|ports| ports.contains(&port))
                    || !still_released()
                {
                    return Err("USB device changed or port no longer released.");
                }
                let mut cmd = Command::new(arduino_cli());
                cmd.args([
                    "upload",
                    "--verify",
                    "--fqbn",
                    t.fqbn,
                    "--port",
                    &port.device,
                    "--input-file",
                ])
                .arg(path);
                if !run(&mut cmd).is_ok_and(|o| o.status.success()) {
                    return Err(
                        "Upload or verification failed. Keep equipment isolated and inspect the board.",
                    );
                }
                Ok(())
            })();
            let job = match result {
                Ok(()) => {
                    json!({"status":"Uploaded","reason":format!("{} - CLI verification passed. Check board operation before reconnecting equipment.",port.device)})
                }
                Err(msg) => json!({"status":"Failed","reason":msg}),
            };
            if let Ok(mut jobs) = jobs.lock() {
                jobs.insert(t.key.into(), job);
            }
            if let Ok(mut busy) = flag.lock() {
                *busy = false;
            }
        });
        Ok(())
    }

    /// Run one compile now (command line use).
    pub fn run_now(&self, key: &str) -> Value {
        let (Some(t), Some(code)) = (target(key), self.code.as_ref()) else {
            return json!({"status": "Unavailable"});
        };
        match compile_target(code, t, &self.output, self.compiler.as_ref()) {
            Ok(_) => self.status(key),
            Err(e) => {
                eprintln!("Firmware check: {key} {e}");
                json!({"status": "Failed"})
            }
        }
    }

    pub fn status(&self, key: &str) -> Value {
        let Some(t) = target(key) else {
            return json!({"status": "Unknown target"});
        };
        let Some(code) = self.code.as_ref() else {
            return json!({"status": "Unavailable", "reason": "Sketch sources not found"});
        };
        if let Some(job) = self.jobs.lock().ok().and_then(|j| j.get(key).cloned())
            && job["status"] != "Passed"
        {
            return job;
        }
        let package = self.output.join(format!("{key}.zip"));
        if !package.exists() {
            return json!({"status": "Unchecked"});
        }
        verify(code, t, &package).unwrap_or_else(|| json!({"status": "Invalid package"}))
    }
}

fn verify(code: &Path, t: &Target, package: &Path) -> Option<Value> {
    let mut z = zip::ZipArchive::new(std::fs::File::open(package).ok()?).ok()?;
    let mut read = |name: &str| -> Option<Vec<u8>> {
        let mut f = z.by_name(name).ok()?;
        let mut data = vec![];
        f.read_to_end(&mut data).ok()?;
        Some(data)
    };
    let mut info: Value = serde_json::from_slice(&read("manifest.json")?).ok()?;
    if info["board"] != t.label || info["fqbn"] != t.fqbn || info["check_only"] != true {
        return Some(json!({"status": "Target mismatch"}));
    }
    let files = sources(code, t).ok()?;
    let digests: serde_json::Map<String, Value> = files
        .iter()
        .map(|(k, v)| (k.clone(), json!(digest(v))))
        .collect();
    if info["files"] != Value::Object(digests) {
        return Some(json!({"status": "Source changed"}));
    }
    let sketch = sketch_name(t);
    for (name, data) in &files {
        if read(&file_name_in_zip(name, sketch)).as_ref() != Some(data) {
            return Some(json!({"status": "Invalid source"}));
        }
    }
    let binary = read(&format!("check-only/{sketch}.ino.{}", ext(t)))?;
    if binary.is_empty() || info["binary"] != json!(digest(&binary)) {
        return Some(json!({"status": "Invalid binary"}));
    }
    info["status"] = json!("Passed");
    Some(info)
}
