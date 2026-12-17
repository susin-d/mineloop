//! Append-only activity history (`history.jsonl`): one `[at, mode, action, detail]`
//! array per line. Read-only USB monitoring keeps it in memory only.

use std::fs::{File, OpenOptions};
use std::io::{self, BufRead, BufReader, Write};
use std::path::PathBuf;

pub type Row = (f64, String, String, String);

pub enum History {
    Memory(Vec<Row>),
    File(PathBuf),
}

impl History {
    pub fn append(&mut self, row: Row) -> io::Result<()> {
        match self {
            History::Memory(rows) => {
                rows.push(row);
                if rows.len() > 20_000 {
                    rows.drain(..10_000);
                }
                Ok(())
            }
            History::File(path) => {
                let mut f = OpenOptions::new().create(true).append(true).open(path)?;
                let line = serde_json::to_string(&row).map_err(io::Error::other)?;
                writeln!(f, "{line}")?;
                f.flush()
            }
        }
    }

    /// All rows, oldest first. Lines that do not parse are skipped.
    pub fn rows(&self) -> io::Result<Vec<Row>> {
        match self {
            History::Memory(rows) => Ok(rows.clone()),
            History::File(path) => match File::open(path) {
                Ok(f) => Ok(BufReader::new(f)
                    .lines()
                    .map_while(Result::ok)
                    .filter_map(|l| serde_json::from_str(&l).ok())
                    .collect()),
                Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(vec![]),
                Err(e) => Err(e),
            },
        }
    }

    /// Newest `limit` rows, newest first.
    pub fn latest(&self, limit: usize) -> io::Result<Vec<Row>> {
        let mut rows = self.rows()?;
        rows.reverse();
        rows.truncate(limit);
        Ok(rows)
    }
}

/// One CSV field, quoted when needed (same rules as Python's csv module).
pub fn csv_field(value: &str) -> String {
    if value.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", value.replace('"', "\"\""))
    } else {
        value.to_string()
    }
}

pub fn csv_line<S: AsRef<str>>(fields: &[S]) -> String {
    let mut line = fields
        .iter()
        .map(|f| csv_field(f.as_ref()))
        .collect::<Vec<_>>()
        .join(",");
    line.push_str("\r\n");
    line
}
