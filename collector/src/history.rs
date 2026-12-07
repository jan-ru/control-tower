//! Reading what history/ already holds: the stored measurements, found as collect.py's `Path.glob` finds them.

use crate::py;
use crate::time::instant;
use anyhow::{Context, Result};
use chrono::{DateTime, FixedOffset};
use indexmap::IndexMap;
use serde_json::Value;
use std::path::{Path, PathBuf};

/// `sorted(root.glob("*/…/*.json"))` with `depth` path parts: every match, hidden names included, in the order
/// Python sorts paths, which compares part by part (`a/b` before `a-c`), not as whole strings.
pub fn glob_json(root: &Path, depth: usize) -> Result<Vec<PathBuf>> {
    let mut found: Vec<Vec<String>> = Vec::new();
    walk(root, depth, &mut Vec::new(), &mut found)?;
    found.sort();
    Ok(found
        .into_iter()
        .map(|parts| {
            parts
                .iter()
                .fold(root.to_path_buf(), |p, part| p.join(part))
        })
        .collect())
}

fn walk(
    dir: &Path,
    left: usize,
    prefix: &mut Vec<String>,
    found: &mut Vec<Vec<String>>,
) -> Result<()> {
    let Ok(entries) = std::fs::read_dir(dir) else {
        return Ok(());
    };
    for entry in entries {
        let entry = entry?;
        let name = entry.file_name().to_string_lossy().into_owned();
        let path = entry.path();
        prefix.push(name.clone());
        if left == 1 {
            if name.ends_with(".json") && path.is_file() {
                found.push(prefix.clone());
            }
        } else if path.is_dir() {
            walk(&path, left - 1, prefix, found)?;
        }
        prefix.pop();
    }
    Ok(())
}

pub fn read_json(path: &Path) -> Result<Value> {
    let text =
        std::fs::read_to_string(path).with_context(|| format!("reading {}", path.display()))?;
    serde_json::from_str(&text).with_context(|| format!("parsing {}", path.display()))
}

/// What a stored file at a tag says: its artifact (None for the repository) and its package names, None when it
/// lists none.
#[derive(Debug, Clone, PartialEq)]
pub struct AtTag {
    pub artifact: Option<String>,
    pub names: Option<Vec<String>>,
}

/// The newest file of an artifact at a tag: when it was measured, and its package names.
type Newest = (DateTime<FixedOffset>, Option<Vec<String>>);

/// tag -> the (artifact, package names) of each stored file whose ref is that tag, the newest file by `measured_at`
/// per artifact. Artifacts keep the order in which their first file sorts.
pub fn stored_at_tags(history: &Path, repo: &str) -> Result<IndexMap<String, Vec<AtTag>>> {
    let mut found: IndexMap<String, IndexMap<Option<String>, Newest>> = IndexMap::new();
    for path in glob_json(&history.join(repo), 2)? {
        let data = read_json(&path)?;
        let Some(tag) = py::str_at(&data, "ref")?.strip_prefix("refs/tags/") else {
            continue;
        };
        let names: Vec<String> = py::items_or_default(&data, "packages")?
            .iter()
            .map(|p| py::str_at(p, "name").map(str::to_owned))
            .collect::<Result<_>>()?;
        let measured = instant(py::str_at(&data, "measured_at")?)?;
        let artifact = py::get(&data, "artifact")?
            .and_then(Value::as_str)
            .map(str::to_owned);
        let by_artifact = found.entry(tag.to_string()).or_default();
        if by_artifact
            .get(&artifact)
            .is_none_or(|(seen, _)| measured > *seen)
        {
            let names = (!names.is_empty()).then_some(names);
            // Python reassigns an existing key in place, so the artifact keeps its position.
            by_artifact.insert(artifact, (measured, names));
        }
    }
    Ok(found
        .into_iter()
        .map(|(tag, by)| {
            (
                tag,
                by.into_iter()
                    .map(|(artifact, (_, names))| AtTag { artifact, names })
                    .collect(),
            )
        })
        .collect())
}
