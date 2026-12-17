//! Local laboratory observations. These do not enter the grade or command queues.
use std::collections::VecDeque;
use std::fs::{File, OpenOptions};
use std::io::{self, BufRead, BufReader, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize)]
pub struct Sample {
    pub at: f64,
    pub ntu: f64,
    pub batch: String,
}

pub struct ManualLog {
    path: PathBuf,
    pub recent: VecDeque<Sample>,
}

impl ManualLog {
    fn remember(&mut self, sample: Sample) {
        self.recent.push_back(sample);
        if self.recent.len() > 60 {
            self.recent.pop_front();
        }
    }

    pub fn load(root: &Path) -> io::Result<Self> {
        let mut log = Self {
            path: root.join("manual_ntu.jsonl"),
            recent: VecDeque::new(),
        };
        let file = match File::open(&log.path) {
            Ok(file) => file,
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(log),
            Err(e) => return Err(e),
        };
        for line in BufReader::new(file).lines() {
            if let Ok(sample) = serde_json::from_str::<Sample>(&line?)
                && sample.at > 0.0
                && sample.ntu >= 0.0
            {
                log.remember(sample);
            }
        }
        Ok(log)
    }

    pub fn save(&mut self, ntu: f64, batch: &str) -> io::Result<()> {
        let sample = Sample {
            at: crate::center::epoch(),
            ntu,
            batch: batch.into(),
        };
        let mut file = OpenOptions::new()
            .create(true)
            .read(true)
            .append(true)
            .open(&self.path)?;
        // Keep a truncated last record separate from the next valid sample.
        if file.metadata()?.len() > 0 {
            file.seek(SeekFrom::End(-1))?;
            let mut last = [0];
            file.read_exact(&mut last)?;
            if last[0] != b'\n' {
                file.write_all(b"\n")?;
            }
        }
        let mut line = serde_json::to_vec(&sample)?;
        line.push(b'\n');
        file.write_all(&line)?;
        file.sync_data()?;
        self.remember(sample);
        Ok(())
    }

    /// Replace (`Some`) or remove (`None`) the sample saved at `at`, keeping its timestamp.
    /// Returns false when no stored sample has that time.
    pub fn rewrite(&mut self, at: f64, change: Option<(f64, &str)>) -> io::Result<bool> {
        let text = match std::fs::read_to_string(&self.path) {
            Ok(text) => text,
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(false),
            Err(e) => return Err(e),
        };
        let mut found = false;
        let mut out = Vec::with_capacity(text.len());
        for line in text.lines() {
            match serde_json::from_str::<Sample>(line) {
                Ok(sample) if !found && sample.at == at => {
                    found = true;
                    if let Some((ntu, batch)) = change {
                        let edited = Sample { at, ntu, batch: batch.into() };
                        out.extend(serde_json::to_vec(&edited)?);
                        out.push(b'\n');
                    }
                }
                _ if line.trim().is_empty() => {}
                _ => {
                    out.extend_from_slice(line.as_bytes());
                    out.push(b'\n');
                }
            }
        }
        if !found {
            return Ok(false);
        }
        let tmp = self.path.with_extension("jsonl.tmp");
        {
            let mut file = File::create(&tmp)?;
            file.write_all(&out)?;
            file.sync_data()?;
        }
        std::fs::rename(&tmp, &self.path)?;
        let root = self.path.parent().map(Path::to_path_buf).unwrap_or_default();
        *self = Self::load(&root)?;
        Ok(true)
    }
}
