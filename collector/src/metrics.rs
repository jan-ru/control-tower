//! Stage 1: fetch each source's metrics.json, validate it and store it (ADR-0002, ADR-0003, ADR-0004).

use crate::api::GitHub;
use crate::history::{glob_json, read_json};
use crate::par::par_map;
use crate::time::instant;
use crate::{py, pyjson};
use anyhow::{Context, Result, anyhow, bail};
use serde_json::{Map, Value};
use std::io::{Cursor, Read};
use std::path::{Path, PathBuf};

pub const WHOLE_REPOSITORY: &str = "_repository"; // `_` is not allowed in an artifact name, so it cannot collide

/// One metrics.json as fetched, before it is trusted.
pub struct Candidate {
    /// Where it came from, for the report: an artifact run or release asset URL.
    pub origin: String,
    pub content: Vec<u8>,
}

/// The newest unexpired workflow artifact `name` from a run on `branch`, holding metrics.json.
pub fn fetch_artifact(source: &Value, gh: &dyn GitHub) -> Result<Vec<Candidate>> {
    let (repo, name, branch) = (
        py::str_at(source, "repo")?,
        py::str_at(source, "name")?,
        py::str_at(source, "branch")?,
    );
    let listing = gh.json(&format!(
        "repos/{repo}/actions/artifacts?name={name}&per_page=50"
    ))?;
    let mut newest: Option<&Value> = None;
    let artifacts = py::get(&listing, "artifacts")?
        .and_then(Value::as_array)
        .map(Vec::as_slice)
        .unwrap_or_default();
    for a in artifacts {
        let run_branch = a
            .get("workflow_run")
            .filter(|r| py::truthy(r))
            .and_then(|r| r.get("head_branch"));
        if a.get("expired").is_some_and(py::truthy)
            || run_branch.and_then(Value::as_str) != Some(branch)
        {
            continue;
        }
        // max() keeps the first of equal keys.
        if newest
            .is_none_or(|n| py::str_at(a, "created_at").ok() > py::str_at(n, "created_at").ok())
        {
            newest = Some(a);
        }
    }
    let Some(newest) = newest else {
        return Ok(Vec::new());
    };
    let id = py::at(newest, "id")?;
    let bytes = gh.get(&format!("repos/{repo}/actions/artifacts/{id}/zip"))?;
    let mut archive = zip::ZipArchive::new(Cursor::new(bytes)).context("artifact archive")?;
    if archive.index_for_name("metrics.json").is_none() {
        let names: Vec<String> = archive
            .file_names()
            .filter_map(Result::ok)
            .map(|n| py::repr_str(&n))
            .collect();
        bail!(
            "artifact {id} of {repo} has no metrics.json (it holds [{}])",
            names.join(", ")
        );
    }
    let mut content = Vec::new();
    archive.by_name("metrics.json")?.read_to_end(&mut content)?;
    let run = py::at(py::at(newest, "workflow_run")?, "id")?;
    Ok(vec![Candidate {
        origin: format!("https://github.com/{repo}/actions/runs/{run}"),
        content,
    }])
}

/// The asset metrics.json of each of the `releases` newest releases, downloaded `jobs` at a time.
pub fn fetch_releases(source: &Value, gh: &dyn GitHub, jobs: usize) -> Result<Vec<Candidate>> {
    let repo = py::str_at(source, "repo")?;
    let count = match py::get(source, "releases")? {
        None => 10,
        Some(Value::Number(n)) => n
            .as_i64()
            .or_else(|| n.as_f64().map(|f| f.trunc() as i64))
            .unwrap_or(10),
        Some(Value::String(s)) => py::strip(s)
            .parse()
            .map_err(|_| anyhow!("invalid literal for int(): {}", py::repr_str(s)))?,
        Some(other) => bail!(
            "int() argument must be a string or a number, not '{}'",
            py::type_name(other)
        ),
    };
    let releases = gh.json(&format!("repos/{repo}/releases?per_page={count}"))?;
    let mut assets = Vec::new();
    for release in py::iterate(&releases)? {
        for asset in py::items_or_default(&release, "assets")? {
            if py::str_at(&asset, "name")? == "metrics.json" {
                let id = py::at(&asset, "id")?.to_string();
                assets.push((id, py::str_at(&asset, "browser_download_url")?.to_string()));
            }
        }
    }
    par_map(&assets, jobs, |(id, url)| -> Result<Candidate> {
        let content = gh.download(&format!("repos/{repo}/releases/assets/{id}"))?;
        Ok(Candidate {
            origin: url.clone(),
            content,
        })
    })
    .into_iter()
    .collect()
}

/// The metrics schema, compiled once (collect.py starts check-jsonschema per file).
pub struct Schema(jsonschema::Validator);

impl Schema {
    pub fn load(path: &Path) -> Result<Self> {
        let schema = read_json(path)?;
        let validator = jsonschema::options()
            .should_validate_formats(true)
            .build(&schema)
            .map_err(|e| anyhow!("{}: {e}", path.display()))?;
        Ok(Self(validator))
    }

    /// None when the file passes, else every error, one per line, each with where it is.
    pub fn check(&self, data: &Value) -> Option<String> {
        let errors: Vec<String> = self
            .0
            .iter_errors(data)
            .map(|e| format!("{}: {e}", e.instance_path()))
            .collect();
        (!errors.is_empty()).then(|| errors.join("\n"))
    }
}

/// What makes a fetched file invalid: the schema, a `repo` other than the one it came from, repeated package names.
pub fn problems(data: &Value, repo: &str, schema: &Schema) -> Vec<String> {
    let Value::Object(object) = data else {
        return vec!["not a JSON object".into()];
    };
    let mut found = Vec::new();
    if let Some(message) = schema.check(data) {
        found.push(format!("schema: {message}"));
    }
    if object.get("repo").and_then(Value::as_str) != Some(repo) {
        found.push(format!(
            "repo is {}, but the file was fetched from {repo}",
            py::repr(object.get("repo"))
        ));
    }
    let names: Vec<&Value> = match object.get("packages") {
        Some(Value::Array(packages)) => packages
            .iter()
            .filter_map(|p| p.as_object()?.get("name").or(Some(&Value::Null)))
            .collect(),
        _ => Vec::new(),
    };
    let mut duplicates: Vec<String> = names
        .iter()
        .filter(|n| names.iter().filter(|m| m == n).count() > 1)
        .map(|n| {
            n.as_str().map_or_else(
                || py::repr(Some(n)).trim_matches('\'').to_string(),
                str::to_owned,
            )
        })
        .collect();
    duplicates.sort();
    duplicates.dedup();
    if !duplicates.is_empty() {
        found.push(format!(
            "package names are not unique: {}",
            duplicates.join(", ")
        ));
    }
    found
}

/// history/<owner>/<name>/<artifact>/<commit>.json. Only validated fields go into the path: the schema checks the
/// pattern of each.
pub fn target(history: &Path, data: &Value) -> Result<PathBuf> {
    let repo = py::str_at(data, "repo")?;
    let (owner, name) = repo
        .split_once('/')
        .filter(|(_, n)| !n.contains('/'))
        .ok_or_else(|| anyhow!("repo {repo} is not owner/name"))?;
    let artifact = py::get(data, "artifact")?
        .and_then(Value::as_str)
        .unwrap_or(WHOLE_REPOSITORY);
    Ok(history
        .join(owner)
        .join(name)
        .join(artifact)
        .join(format!("{}.json", py::str_at(data, "commit")?)))
}

/// history/latest.json: the newest measurement per repository and artifact, by `measured_at` as an instant.
pub fn write_latest(history: &Path) -> Result<()> {
    let mut latest: indexmap::IndexMap<String, (chrono::DateTime<chrono::FixedOffset>, Value)> =
        indexmap::IndexMap::new();
    for path in glob_json(history, 4)? {
        let data = read_json(&path)?;
        let repo = py::str_at(&data, "repo")?;
        let artifact = py::get(&data, "artifact")?;
        let key = format!(
            "{repo}/{}",
            artifact.and_then(Value::as_str).unwrap_or(WHOLE_REPOSITORY)
        );
        let measured = instant(py::str_at(&data, "measured_at")?)?;
        if latest.get(&key).is_none_or(|(seen, _)| measured > *seen) {
            let mut entry = Map::new();
            entry.insert("repo".into(), py::at(&data, "repo")?.clone());
            if let Some(artifact) = artifact {
                entry.insert("artifact".into(), artifact.clone());
            }
            for k in ["commit", "ref", "measured_at"] {
                entry.insert(k.into(), py::at(&data, k)?.clone());
            }
            let file = path
                .strip_prefix(history)?
                .components()
                .map(|c| c.as_os_str().to_string_lossy())
                .collect::<Vec<_>>()
                .join("/");
            entry.insert("file".into(), Value::String(file));
            latest.insert(key, (measured, Value::Object(entry)));
        }
    }
    let mut entries: Vec<Value> = latest.into_values().map(|(_, e)| e).collect();
    entries.sort_by(|a, b| a["file"].as_str().cmp(&b["file"].as_str()));
    std::fs::write(
        history.join("latest.json"),
        pyjson::dumps(&Value::Array(entries)),
    )?;
    Ok(())
}
