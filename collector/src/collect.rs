//! A whole run: stage 1 stores the metrics of every source, stage 2 rewrites each source's releases.json,
//! deliveries.json and advisories.json. One broken source never holds back the others.

use crate::advisories::{VulnCache, advisories_status};
use crate::api::{GitHub, Osv};
use crate::deliveries::deliveries_status;
use crate::metrics::{
    Candidate, Schema, fetch_artifact, fetch_releases, problems, target, write_latest,
};
use crate::par::par_map;
use crate::py;
use crate::pyjson::dumps;
use crate::releases::{Lookups, published_releases, release_status};
use crate::report::Report;
use anyhow::{Result, bail};
use chrono::{DateTime, Utc};
use indexmap::IndexMap;
use serde_json::Value;
use std::path::Path;
use std::time::{Duration, Instant};

pub struct Services<'a> {
    pub github: &'a dyn GitHub,
    pub osv: &'a dyn Osv,
    pub schema: &'a Schema,
    /// How many calls one source makes at a time; the sources themselves all run at once.
    pub jobs: usize,
}

pub fn collect(
    sources: &[Value],
    history: &Path,
    services: &Services,
    now: DateTime<Utc>,
) -> Result<Report> {
    let mut report = Report::default();
    store_metrics(sources, history, services, &mut report)?;
    std::fs::create_dir_all(history)?;
    write_latest(history)?;
    check_sources(sources, history, services, now, &mut report);
    Ok(report)
}

fn fetch(source: &Value, services: &Services) -> Result<Vec<Candidate>> {
    match py::str_at(source, "kind")? {
        "artifact" => fetch_artifact(source, services.github),
        "release" => fetch_releases(source, services.github, services.jobs),
        other => bail!("unknown kind {}", py::repr_str(other)),
    }
}

/// Stage 1. The sources are fetched side by side, then validated and stored in their order.
fn store_metrics(
    sources: &[Value],
    history: &Path,
    services: &Services,
    report: &mut Report,
) -> Result<()> {
    let fetched = par_map(sources, sources.len(), |s| {
        let started = Instant::now();
        (fetch(s, services), started.elapsed())
    });
    for (source, (fetched, fetching)) in sources.iter().zip(fetched) {
        let repo = py::str_at(source, "repo")?;
        let started = Instant::now();
        let stored = store_source(repo, fetched, history, services, report);
        // The fetches ran side by side, the storing runs in turn: a source's time is its own two together.
        report.time(repo, "metrics", fetching + started.elapsed());
        stored?;
    }
    Ok(())
}

/// Validates one source's fetched files and stores each new, valid one.
fn store_source(
    repo: &str,
    fetched: Result<Vec<Candidate>>,
    history: &Path,
    services: &Services,
    report: &mut Report,
) -> Result<()> {
    let candidates = match fetched {
        Ok(c) => c,
        Err(error) => {
            report
                .errors
                .push(format!("{repo}: could not fetch: {error}"));
            return Ok(());
        }
    };
    if candidates.is_empty() {
        report.empty.push(repo.into());
        return Ok(());
    }
    for candidate in candidates {
        let content = candidate
            .content
            .strip_prefix(b"\xef\xbb\xbf")
            .unwrap_or(&candidate.content);
        let data: Value = match serde_json::from_slice(content) {
            Ok(d) => d,
            Err(error) => {
                report
                    .invalid
                    .push(format!("{}: not JSON: {error}", candidate.origin));
                continue;
            }
        };
        let found = problems(&data, repo, services.schema);
        if !found.is_empty() {
            report
                .invalid
                .push(format!("{}: {}", candidate.origin, found.join("; ")));
            continue;
        }
        let path = target(history, &data)?;
        let label = path
            .strip_prefix(history)?
            .components()
            .map(|c| c.as_os_str().to_string_lossy())
            .collect::<Vec<_>>()
            .join("/");
        if path.exists() {
            report.already.push(label);
            continue;
        }
        std::fs::create_dir_all(path.parent().expect("a stored file has a directory"))?;
        std::fs::write(&path, dumps(&data))?;
        report.stored.push(label);
    }
    Ok(())
}

/// What stage 2 found for one source, merged into the report in the sources' order.
#[derive(Default)]
struct Outcome {
    errors: Vec<String>,
    releases: Option<Value>,
    deliveries: Option<Value>,
    advisories: Option<Value>,
}

/// Stage 2. Sources of different repositories run side by side; sources of one repository run in their order, since
/// a later one reads what an earlier one wrote, as in collect.py's single loop.
fn check_sources(
    sources: &[Value],
    history: &Path,
    services: &Services,
    now: DateTime<Utc>,
    report: &mut Report,
) {
    let vulns = VulnCache::default();
    let mut groups: IndexMap<String, Vec<usize>> = IndexMap::new();
    for (i, source) in sources.iter().enumerate() {
        let repo = source
            .get("repo")
            .and_then(Value::as_str)
            .unwrap_or_default()
            .to_string();
        groups.entry(repo).or_default().push(i);
    }
    let groups: Vec<(String, Vec<usize>)> = groups.into_iter().collect();
    let outcomes = par_map(&groups, groups.len(), |(repo, members)| {
        members
            .iter()
            .map(|i| {
                let started = Instant::now();
                let outcome = check_source(repo, history, services, &vulns, now);
                (*i, outcome, started.elapsed())
            })
            .collect::<Vec<_>>()
    });
    let mut ordered: Vec<(usize, &str, Outcome, Duration)> = groups
        .iter()
        .zip(outcomes)
        .flat_map(|((repo, _), o)| o.into_iter().map(move |(i, o, d)| (i, repo.as_str(), o, d)))
        .collect();
    ordered.sort_by_key(|(i, ..)| *i);
    for (_, repo, outcome, took) in ordered {
        report.time(repo, "status", took);
        report.errors.extend(outcome.errors);
        // A repository listed twice keeps its first position with the last value, as a Python dict does.
        for (map, value) in [
            (&mut report.releases, outcome.releases),
            (&mut report.deliveries, outcome.deliveries),
            (&mut report.advisories, outcome.advisories),
        ] {
            if let Some(value) = value {
                map.insert(repo.to_string(), value);
            }
        }
    }
}

/// The release status, written; with the releases and the lookups it made, which the delivery history reuses.
fn read_releases<'a>(
    repo: &str,
    history: &Path,
    services: &Services<'a>,
    now: DateTime<Utc>,
) -> Result<(Vec<Value>, Value, Lookups<'a>)> {
    let releases = published_releases(services.github, repo)?;
    let branch = py::str_at(
        &services.github.json(&format!("repos/{repo}"))?,
        "default_branch",
    )?
    .to_string();
    let mut lookups = Lookups::new(services.github, repo, &branch, services.jobs);
    let status = release_status(repo, &branch, history, &releases, &mut lookups, now)?;
    let dir = history.join(repo);
    std::fs::create_dir_all(&dir)?;
    std::fs::write(dir.join("releases.json"), dumps(&status))?;
    Ok((releases, status, lookups))
}

fn check_source(
    repo: &str,
    history: &Path,
    services: &Services,
    vulns: &VulnCache,
    now: DateTime<Utc>,
) -> Outcome {
    let mut outcome = Outcome::default();
    let dir = history.join(repo);
    let (releases, status, mut lookups) = match read_releases(repo, history, services, now) {
        Ok(found) => found,
        Err(error) => {
            // The old releases.json stays, and the other sources go on.
            outcome
                .errors
                .push(format!("{repo}: could not read releases: {error}"));
            return outcome;
        }
    };
    outcome.releases = Some(status.clone());

    match deliveries_status(repo, history, &releases, &mut lookups, now).and_then(|d| {
        std::fs::write(dir.join("deliveries.json"), dumps(&d))?;
        Ok(d)
    }) {
        Ok(delivered) => outcome.deliveries = Some(delivered),
        // The old deliveries.json stays, and the page shows how old it is.
        Err(error) => outcome.errors.push(format!(
            "{repo}: could not read its delivery history: {error}"
        )),
    }

    let checked = advisories_status(
        repo,
        history,
        &status,
        &releases,
        services.github,
        services.osv,
        vulns,
        now,
        services.jobs,
    );
    match checked {
        Err(error) => outcome
            .errors
            .push(format!("{repo}: could not check advisories: {error}")),
        Ok(checked) => {
            outcome.errors.extend(checked.unreadable);
            let path = dir.join("advisories.json");
            match checked.doc {
                // No release carries an SBOM (any more): the page shows metrics.json's count.
                None => {
                    if let Err(error) = std::fs::remove_file(&path).or_else(|e| {
                        if e.kind() == std::io::ErrorKind::NotFound {
                            Ok(())
                        } else {
                            Err(e)
                        }
                    }) {
                        outcome.errors.push(format!(
                            "{repo}: could not remove {}: {error}",
                            path.display()
                        ));
                    }
                }
                Some(doc) => match std::fs::write(&path, dumps(&doc)) {
                    Ok(()) => outcome.advisories = Some(doc),
                    Err(error) => outcome.errors.push(format!(
                        "{repo}: could not write {}: {error}",
                        path.display()
                    )),
                },
            }
        }
    }
    outcome
}
