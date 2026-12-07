//! Recorded answers, for the parity check (`collector/parity/parity.py`): both collectors read the same files, so
//! their outputs can be compared without the network.
//!
//! `index.json` in the directory maps each GitHub endpoint to `{"status": 200, "file": "github/0001"}` (for another
//! status the file holds the error message), each purl to the ids OSV lists for it, and each advisory id to its file.

use crate::api::{ApiError, GitHub, Osv};
use anyhow::{Context, Result, anyhow};
use serde::Deserialize;
use serde_json::{Value, json};
use std::collections::HashMap;
use std::path::{Path, PathBuf};

#[derive(Deserialize)]
struct Recorded {
    status: u16,
    file: String,
}

#[derive(Deserialize, Default)]
struct OsvIndex {
    #[serde(default)]
    ids: HashMap<String, Vec<String>>,
    #[serde(default)]
    vulns: HashMap<String, String>,
}

#[derive(Deserialize)]
struct Index {
    #[serde(default)]
    github: HashMap<String, Recorded>,
    #[serde(default)]
    osv: OsvIndex,
}

pub struct Fixtures {
    dir: PathBuf,
    index: Index,
}

impl Fixtures {
    pub fn open(dir: &Path) -> Result<Self> {
        let path = dir.join("index.json");
        let text = std::fs::read_to_string(&path)
            .with_context(|| format!("reading {}", path.display()))?;
        Ok(Self {
            dir: dir.to_path_buf(),
            index: serde_json::from_str(&text)?,
        })
    }

    fn file(&self, name: &str) -> std::io::Result<Vec<u8>> {
        std::fs::read(self.dir.join(name))
    }
}

impl GitHub for Fixtures {
    fn get(&self, endpoint: &str) -> Result<Vec<u8>, ApiError> {
        let error = |status, message: String| ApiError {
            endpoint: endpoint.into(),
            status,
            message,
        };
        let recorded = self
            .index
            .github
            .get(endpoint)
            .ok_or_else(|| error(None, "no recorded response".into()))?;
        let body = self
            .file(&recorded.file)
            .map_err(|e| error(None, e.to_string()))?;
        if recorded.status == 200 {
            Ok(body)
        } else {
            Err(error(
                Some(recorded.status),
                String::from_utf8_lossy(&body).into_owned(),
            ))
        }
    }

    fn download(&self, endpoint: &str) -> Result<Vec<u8>, ApiError> {
        self.get(endpoint)
    }
}

impl Osv for Fixtures {
    fn query_batch(&self, body: &Value) -> Result<Value> {
        let queries = body["queries"]
            .as_array()
            .ok_or_else(|| anyhow!("no queries"))?;
        let results: Vec<Value> = queries
            .iter()
            .map(|q| {
                let purl = q["package"]["purl"].as_str().unwrap_or_default();
                match self.index.osv.ids.get(purl) {
                    Some(ids) if !ids.is_empty() => {
                        json!({"vulns": ids.iter().map(|id| json!({"id": id})).collect::<Vec<_>>()})
                    }
                    _ => json!({}),
                }
            })
            .collect();
        Ok(json!({ "results": results }))
    }

    fn vuln(&self, id: &str) -> Result<Value> {
        let file = self
            .index
            .osv
            .vulns
            .get(id)
            .ok_or_else(|| anyhow!("no recorded advisory {id}"))?;
        Ok(serde_json::from_slice(&self.file(file)?)?)
    }
}
