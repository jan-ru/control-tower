//! What a run did, and the summary collect.py prints and appends to the step summary.

use crate::advisories::{SBOM_ASSET, SEVERITIES};
use indexmap::IndexMap;
use serde_json::Value;

#[derive(Default, Debug)]
pub struct Report {
    pub stored: Vec<String>,
    pub already: Vec<String>,
    pub invalid: Vec<String>,
    pub errors: Vec<String>,
    pub empty: Vec<String>,
    /// repo -> what was stored in its releases.json
    pub releases: IndexMap<String, Value>,
    /// repo -> what was stored in its advisories.json
    pub advisories: IndexMap<String, Value>,
    /// repo -> what was stored in its deliveries.json
    pub deliveries: IndexMap<String, Value>,
    /// repo -> seconds spent on it, per phase (`metrics`, `status`), rounded to hundredths, for run.json
    pub timings: IndexMap<String, IndexMap<String, f64>>,
}

impl Report {
    pub fn failed(&self) -> bool {
        !self.invalid.is_empty() || !self.errors.is_empty()
    }

    pub fn time(&mut self, repo: &str, phase: &str, elapsed: std::time::Duration) {
        let seconds = crate::time::round_to(elapsed.as_secs_f64(), 2);
        self.timings
            .entry(repo.to_string())
            .or_default()
            .insert(phase.to_string(), seconds);
    }
}

/// run.json: when the collection ran, how long it took, per source and phase, and its Actions run, if any.
pub fn run_record(
    started: chrono::DateTime<chrono::Utc>,
    finished: chrono::DateTime<chrono::Utc>,
    timings: &IndexMap<String, IndexMap<String, f64>>,
    env: impl Fn(&str) -> Option<String>,
) -> Value {
    let seconds = (finished - started).num_microseconds().unwrap_or(i64::MAX) as f64 / 1e6;
    let sources: Vec<Value> = timings
        .iter()
        .map(|(repo, phases)| {
            let mut entry = serde_json::Map::new();
            entry.insert("repo".into(), Value::String(repo.clone()));
            entry.extend(
                phases
                    .iter()
                    .map(|(phase, s)| (phase.clone(), serde_json::json!(s))),
            );
            Value::Object(entry)
        })
        .collect();
    let mut record = serde_json::Map::new();
    record.insert("started".into(), Value::String(crate::time::stamp(started)));
    record.insert(
        "finished".into(),
        Value::String(crate::time::stamp(finished)),
    );
    record.insert(
        "seconds".into(),
        serde_json::json!(crate::time::round_to(seconds, 2)),
    );
    record.insert("sources".into(), Value::Array(sources));
    if let (Some(server), Some(repository), Some(run)) = (
        env("GITHUB_SERVER_URL"),
        env("GITHUB_REPOSITORY"),
        env("GITHUB_RUN_ID"),
    ) {
        record.insert(
            "url".into(),
            Value::String(format!("{server}/{repository}/actions/runs/{run}")),
        );
    }
    Value::Object(record)
}

fn name_of(repo: &str) -> &str {
    repo.split('/').nth(1).unwrap_or(repo)
}

fn label(name: &str, entry: &Value) -> String {
    match entry.get("artifact") {
        Some(artifact) => format!("{name} · {}", text(artifact)),
        None => name.to_string(),
    }
}

/// A value as Python's f-string writes it.
fn text(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Null => "None".into(),
        Value::Bool(b) => if *b { "True" } else { "False" }.into(),
        Value::Number(n) => n
            .as_f64()
            .filter(|_| n.is_f64())
            .map_or_else(|| n.to_string(), crate::pyjson::float_repr),
        other => other.to_string(),
    }
}

fn plural(n: usize, one: &str, many: &str) -> String {
    format!("{n} {}", if n == 1 { one } else { many })
}

pub fn summary(report: &Report) -> String {
    let mut lines: Vec<String> = vec!["## Metrics collected".into(), String::new()];
    for (title, items) in [
        ("Stored", &report.stored),
        ("Invalid, not stored", &report.invalid),
        ("Could not fetch", &report.errors),
        ("Nothing published yet", &report.empty),
        ("Already stored", &report.already),
    ] {
        if !items.is_empty() {
            lines.push(format!("**{title}** ({})", items.len()));
            lines.push(String::new());
            lines.extend(items.iter().map(|i| format!("- {i}")));
            lines.push(String::new());
        }
    }
    let releases_of = |doc: &Value| doc["releases"].as_array().cloned().unwrap_or_default();
    if !report.releases.is_empty() {
        lines.extend(["**Release status**".into(), String::new()]);
        for (repo, status) in &report.releases {
            let name = name_of(repo);
            let entries = releases_of(status);
            if entries.is_empty() {
                lines.push(format!("- {name}: no release"));
            }
            for e in &entries {
                let since = e["commits_since"].as_i64().unwrap_or_default();
                let commits = if since == 1 { "commit" } else { "commits" };
                lines.push(format!(
                    "- {}: {}, {since} {commits} since ({})",
                    label(name, e),
                    text(&e["tag"]),
                    text(&e["counted"])
                ));
            }
        }
        lines.push(String::new());
    }
    if !report.advisories.is_empty() {
        lines.extend(["**Advisories** (OSV)".into(), String::new()]);
        for (repo, doc) in &report.advisories {
            let name = name_of(repo);
            for e in &releases_of(doc) {
                if let Some(error) = e.get("error") {
                    lines.push(format!(
                        "- {}: {}: {}",
                        label(name, e),
                        text(&e["tag"]),
                        text(error)
                    ));
                    continue;
                }
                let counts: Vec<String> = SEVERITIES
                    .iter()
                    .chain(&["not_affected"])
                    .map(|s| format!("{} {s}", text(&e["counts"][*s])))
                    .collect();
                lines.push(format!(
                    "- {}: {}, {} components: {}",
                    label(name, e),
                    text(&e["tag"]),
                    text(&e["components"]),
                    counts.join(", ")
                ));
            }
            for m in doc
                .get("missing_sbom")
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
            {
                lines.push(format!("- {name}: {} has no {SBOM_ASSET}", text(&m["tag"])));
            }
        }
        lines.push(String::new());
    }
    if !report.deliveries.is_empty() {
        lines.extend(["**Deliveries**".into(), String::new()]);
        for (repo, doc) in &report.deliveries {
            let name = name_of(repo);
            let mut counts: IndexMap<Option<String>, Vec<usize>> = IndexMap::new();
            for e in &releases_of(doc) {
                let leads = e
                    .get("lead_time_hours")
                    .and_then(Value::as_array)
                    .map_or(0, Vec::len);
                counts
                    .entry(e.get("artifact").and_then(Value::as_str).map(str::to_owned))
                    .or_default()
                    .push(leads);
            }
            for (artifact, leads) in counts {
                let label = artifact.map_or_else(|| name.to_string(), |a| format!("{name} · {a}"));
                let total: usize = leads.iter().sum();
                lines.push(format!(
                    "- {label}: {}, lead times of {total} commits",
                    plural(leads.len(), "release", "releases")
                ));
            }
        }
        lines.push(String::new());
    }
    lines.join("\n")
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::TimeZone;

    #[test]
    fn run_record_is_shaped_as_collect_py_writes_it() {
        let mut report = Report::default();
        report.time("o/a", "metrics", std::time::Duration::from_millis(1234));
        report.time("o/a", "status", std::time::Duration::from_millis(5));
        let start = chrono::Utc.with_ymd_and_hms(2026, 12, 7, 6, 30, 0).unwrap();
        let env = |k: &str| {
            let v = match k {
                "GITHUB_SERVER_URL" => "https://github.com",
                "GITHUB_REPOSITORY" => "o/ct",
                "GITHUB_RUN_ID" => "9",
                _ => return None,
            };
            Some(v.to_string())
        };
        let finish = start + chrono::Duration::milliseconds(41_005);
        let record = run_record(start, finish, &report.timings, env);
        let want = serde_json::json!({"started": "2026-12-07T06:30:00Z", "finished": "2026-12-07T06:30:41Z", "seconds": 41.01,
            "sources": [{"repo": "o/a", "metrics": 1.23, "status": 0.01}], "url": "https://github.com/o/ct/actions/runs/9"});
        assert_eq!(record, want);
        assert!(
            run_record(start, finish, &report.timings, |_| None)
                .get("url")
                .is_none()
        );
    }
}
