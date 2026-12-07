//! Each artifact's delivery history (docs/adr/0010-delivery-performance.md): per release, the commits since the
//! artifact's previous release and each one's lead time.

use crate::history::{AtTag, read_json, stored_at_tags};
use crate::py;
use crate::releases::{Lookups, compare, sha_of};
use crate::time::{hours_between, instant, stamp};
use anyhow::Result;
use chrono::{DateTime, Utc};
use indexmap::IndexMap;
use serde_json::{Map, Value, json};
use std::collections::HashMap;
use std::path::Path;

/// What an entry keeps from its compare, so a stored entry can be reused.
type Attributed<'a> = (&'a Value, Option<&'a Vec<String>>);

const DELIVERED: [&str; 4] = ["previous", "commits", "counted", "lead_time_hours"];

/// deliveries.json: one entry per release attributed to an artifact, oldest first per artifact. A release's
/// commits never change, so an entry already stored with the same previous release is reused, and only new releases
/// cost a compare.
pub fn deliveries_status(
    repo: &str,
    history: &Path,
    releases: &[Value],
    lookups: &mut Lookups,
    now: DateTime<Utc>,
) -> Result<Value> {
    let gh = lookups.github();
    let at_tags = stored_at_tags(history, repo)?;
    let path = history.join(repo).join("deliveries.json");
    let stored = if path.exists() {
        py::iterate(py::at(&read_json(&path)?, "releases")?)?
    } else {
        Vec::new()
    };
    let mut known: HashMap<(Option<String>, String), Value> = HashMap::new();
    for e in stored {
        let artifact = py::get(&e, "artifact")?
            .and_then(Value::as_str)
            .map(str::to_owned);
        known.insert((artifact, py::str_at(&e, "tag")?.to_string()), e);
    }
    // artifact -> its releases, with the package names that count its commits
    let mut by_artifact: IndexMap<Option<String>, Vec<Attributed>> = IndexMap::new();
    for release in releases {
        for AtTag { artifact, names } in at_tags
            .get(py::str_at(release, "tag_name")?)
            .map(Vec::as_slice)
            .unwrap_or_default()
        {
            let names = if artifact.is_some() {
                names.as_ref()
            } else {
                None
            };
            by_artifact
                .entry(artifact.clone())
                .or_default()
                .push((release, names));
        }
    }
    by_artifact.sort_by(|a, _, b, _| (a.is_some(), a).cmp(&(b.is_some(), b)));

    let mut entries = Vec::new();
    for (artifact, list) in &by_artifact {
        let mut ordered = Vec::new();
        for (release, names) in list {
            ordered.push((
                instant(py::str_at(release, "published_at")?)?,
                *release,
                *names,
            ));
        }
        ordered.sort_by_key(|(published, _, _)| *published);
        for (i, (published, release, names)) in ordered.iter().enumerate() {
            let tag = py::str_at(release, "tag_name")?;
            let mut entry = Map::new();
            if let Some(artifact) = artifact {
                entry.insert("artifact".into(), json!(artifact));
            }
            entry.insert("tag".into(), json!(tag));
            entry.insert(
                "published_at".into(),
                py::at(release, "published_at")?.clone(),
            );
            let Some(previous) = i.checked_sub(1).map(|p| ordered[p].1) else {
                entries.push(Value::Object(entry)); // an artifact's first counted release has nothing to compare with
                continue;
            };
            let previous = py::str_at(previous, "tag_name")?;
            if let Some(reused) = known.get(&(artifact.clone(), tag.to_string())) {
                let same = py::get(reused, "previous")?.and_then(Value::as_str) == Some(previous);
                if same && DELIVERED.iter().all(|k| reused.get(k).is_some()) {
                    for k in DELIVERED {
                        entry.insert(k.into(), reused[k].clone());
                    }
                    entries.push(Value::Object(entry));
                    continue;
                }
            }
            let (ahead, mut commits) = compare(gh, repo, previous, tag, true)?;
            let (mut counted, mut count) = ("repository", ahead);
            // As ADR-0007: only the commits in the artifact's packages, unless a name is no path or the list fell short.
            if let Some(names) = names.filter(|_| commits.len() as i64 == ahead) {
                if all_paths(lookups, names)? {
                    let shas: Vec<String> = commits.iter().map(sha_of).collect::<Result<_>>()?;
                    lookups.prefetch(&shas)?;
                    let keep: Vec<bool> = shas.iter().map(|s| lookups.touches(s, names)).collect();
                    commits = commits
                        .into_iter()
                        .zip(keep)
                        .filter_map(|(c, k)| k.then_some(c))
                        .collect();
                    (counted, count) = ("paths", commits.len() as i64);
                }
            }
            let mut lead = Vec::new();
            for c in &commits {
                let date = py::str_at(py::at(py::at(c, "commit")?, "committer")?, "date")?;
                lead.push(json!(hours_between(instant(date)?, *published)));
            }
            entry.insert("previous".into(), json!(previous));
            entry.insert("commits".into(), json!(count));
            entry.insert("counted".into(), json!(counted));
            entry.insert("lead_time_hours".into(), Value::Array(lead));
            entries.push(Value::Object(entry));
        }
    }
    Ok(json!({"repo": repo, "checked_at": stamp(now), "releases": entries}))
}

/// `all(lookups.is_path(n) for n in names)`, which stops at the first name that is no path.
fn all_paths(lookups: &mut Lookups, names: &[String]) -> Result<bool> {
    for n in names {
        if !lookups.is_path(n)? {
            return Ok(false);
        }
    }
    Ok(true)
}
