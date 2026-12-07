//! The release status of each source (docs/adr/0007-release-status.md): its newest release per artifact and the
//! commits on the default branch since it.

use crate::api::GitHub;
use crate::history::{AtTag, stored_at_tags};
use crate::metrics::WHOLE_REPOSITORY;
use crate::par::par_map;
use crate::py::{self, quote, quote_path};
use crate::time::{instant, stamp};
use anyhow::Result;
use chrono::{DateTime, Utc};
use indexmap::IndexMap;
use serde_json::{Map, Value, json};
use std::collections::HashMap;
use std::path::Path;

/// GitHub's largest page; a lower value only lets a test page a short list.
pub const RELEASES_PER_PAGE: usize = 100;

/// Every release, newest first, page by page until a page is short: an artifact's newest one may be far back.
pub fn all_releases(gh: &dyn GitHub, repo: &str) -> Result<Vec<Value>> {
    let mut found = Vec::new();
    for page in 1.. {
        let listed = py::iterate(&gh.json(&format!(
            "repos/{repo}/releases?per_page={RELEASES_PER_PAGE}&page={page}"
        ))?)?;
        let short = listed.len() < RELEASES_PER_PAGE;
        found.extend(listed);
        if short {
            break;
        }
    }
    Ok(found)
}

pub fn published_releases(gh: &dyn GitHub, repo: &str) -> Result<Vec<Value>> {
    let mut published = Vec::new();
    for release in all_releases(gh, repo)? {
        if !py::get(&release, "draft")?.is_some_and(py::truthy) {
            published.push(release);
        }
    }
    Ok(published)
}

/// (ahead_by, the commits after `base` up to `head`), page by page; each commit as its JSON. Only the first page is
/// read when `listing` is false: a count needs one call. The list can fall short of ahead_by when a page lists
/// nothing new, and the caller must not count it then.
pub fn compare(
    gh: &dyn GitHub,
    repo: &str,
    base: &str,
    head: &str,
    listing: bool,
) -> Result<(i64, Vec<Value>)> {
    let spec = format!("{}...{}", quote(base), quote(head));
    let mut commits = Vec::new();
    for page in 1.. {
        let compared = gh.json(&format!(
            "repos/{repo}/compare/{spec}?per_page=100&page={page}"
        ))?;
        let ahead = py::at(&compared, "ahead_by")?
            .as_i64()
            .ok_or_else(|| anyhow::anyhow!("ahead_by is not an integer"))?;
        let listed = py::items_or_default(&compared, "commits")?;
        let empty = listed.is_empty();
        commits.extend(listed);
        if !listing || empty || commits.len() as i64 >= ahead {
            return Ok((ahead, commits));
        }
    }
    unreachable!("the loop returns")
}

/// Which package names are paths on the branch, and which files a commit touches: each asked once per source.
pub struct Lookups<'a> {
    gh: &'a dyn GitHub,
    repo: String,
    branch: String,
    jobs: usize,
    exists: HashMap<String, bool>,
    touched: HashMap<String, Vec<String>>,
}

impl<'a> Lookups<'a> {
    pub fn new(gh: &'a dyn GitHub, repo: &str, branch: &str, jobs: usize) -> Self {
        Self {
            gh,
            repo: repo.into(),
            branch: branch.into(),
            jobs,
            exists: HashMap::new(),
            touched: HashMap::new(),
        }
    }

    pub fn github(&self) -> &'a dyn GitHub {
        self.gh
    }

    pub fn is_path(&mut self, name: &str) -> Result<bool> {
        if let Some(known) = self.exists.get(name) {
            return Ok(*known);
        }
        let endpoint = format!(
            "repos/{}/contents/{}?ref={}",
            self.repo,
            quote_path(name),
            quote(&self.branch)
        );
        let exists = match self.gh.get(&endpoint) {
            Ok(_) => true,
            Err(e) if e.is_not_found() => false,
            Err(e) => return Err(e.into()),
        };
        self.exists.insert(name.into(), exists);
        Ok(exists)
    }

    /// Reads the files of every commit not read yet, `jobs` at a time. Counting by paths reads every commit's files,
    /// so fetching them together asks GitHub nothing more than one by one.
    pub fn prefetch(&mut self, shas: &[String]) -> Result<()> {
        let mut seen = std::collections::HashSet::new();
        let missing: Vec<&String> = shas
            .iter()
            .filter(|s| !self.touched.contains_key(*s) && seen.insert(*s))
            .collect();
        let (gh, repo) = (self.gh, &self.repo);
        let fetched = par_map(&missing, self.jobs, |sha| -> Result<Vec<String>> {
            let commit = gh.json(&format!("repos/{repo}/commits/{sha}"))?;
            py::items_or_default(&commit, "files")?
                .iter()
                .map(|f| py::str_at(f, "filename").map(str::to_owned))
                .collect()
        });
        for (sha, files) in missing.into_iter().zip(fetched) {
            self.touched.insert(sha.clone(), files?);
        }
        Ok(())
    }

    pub fn touches(&self, sha: &str, names: &[String]) -> bool {
        self.touched[sha].iter().any(|f| {
            names.iter().any(|n| {
                f == n
                    || f.strip_prefix(n.as_str())
                        .is_some_and(|r| r.starts_with('/'))
            })
        })
    }
}

pub fn sha_of(commit: &Value) -> Result<String> {
    Ok(py::str_at(commit, "sha")?.to_string())
}

fn missing_entry(release: &Value) -> Result<Value> {
    Ok(
        json!({"tag": py::at(release, "tag_name")?, "published_at": py::at(release, "published_at")?, "url": py::at(release, "html_url")?}),
    )
}

/// `sorted(entries, key=published_at as an instant, reverse=True)`: newest first, equal ones in their order.
pub fn newest_first(mut entries: Vec<Value>) -> Result<Vec<Value>> {
    let mut keyed = Vec::new();
    for e in entries.drain(..) {
        keyed.push((instant(py::str_at(&e, "published_at")?)?, e));
    }
    keyed.sort_by_key(|(t, _)| std::cmp::Reverse(*t));
    Ok(keyed.into_iter().map(|(_, e)| e).collect())
}

/// releases.json for the source. `releases` are its published releases, newest first.
pub fn release_status(
    repo: &str,
    branch: &str,
    history: &Path,
    releases: &[Value],
    lookups: &mut Lookups,
    now: DateTime<Utc>,
) -> Result<Value> {
    let gh = lookups.github();
    let at_tags = stored_at_tags(history, repo)?;
    // From the first release that carried a metrics.json onwards, every release must carry one. Before it there is
    // no artifact to attribute a release to, and the newest release is the repository's single entry.
    let mut split_at = None;
    for r in releases {
        if at_tags
            .get(py::str_at(r, "tag_name")?)
            .is_some_and(|f| !f.is_empty())
        {
            let t = instant(py::str_at(r, "published_at")?)?;
            split_at =
                Some(split_at.map_or(t, |s: chrono::DateTime<chrono::FixedOffset>| s.min(t)));
        }
    }
    let mut without_metrics = Vec::new();
    let mut newest: IndexMap<String, (&Value, Option<Vec<String>>)> = IndexMap::new();
    let repository = [AtTag {
        artifact: None,
        names: None,
    }];
    for release in releases {
        let published = instant(py::str_at(release, "published_at")?)?;
        let found = at_tags
            .get(py::str_at(release, "tag_name")?)
            .filter(|f| !f.is_empty());
        let found = match (found, split_at) {
            (Some(found), _) => found.as_slice(),
            (None, None) => &repository,
            (None, Some(split)) => {
                if published >= split {
                    without_metrics.push(missing_entry(release)?);
                }
                continue; // older than the split: pre-metrics history
            }
        };
        for AtTag { artifact, names } in found {
            let key = artifact.clone().unwrap_or_else(|| WHOLE_REPOSITORY.into());
            let newer = match newest.get(&key) {
                None => true,
                Some((seen, _)) => published > instant(py::str_at(seen, "published_at")?)?,
            };
            if newer {
                // A repository-level status counts every commit.
                newest.insert(
                    key,
                    (
                        release,
                        if artifact.is_some() {
                            names.clone()
                        } else {
                            None
                        },
                    ),
                );
            }
        }
    }
    newest.sort_by(|a, _, b, _| (a != WHOLE_REPOSITORY, a).cmp(&(b != WHOLE_REPOSITORY, b)));

    // tag -> (ahead_by, SHAs, were they listed), shared by the artifacts released at that tag.
    let mut compared: HashMap<String, (i64, Vec<String>, bool)> = HashMap::new();
    let mut entries = Vec::new();
    for (key, (release, names)) in &newest {
        let tag = py::str_at(release, "tag_name")?;
        let listing = names.is_some();
        if compared.get(tag).is_none_or(|c| listing && !c.2) {
            let (ahead, commits) = compare(gh, repo, tag, branch, listing)?;
            let shas = commits.iter().map(sha_of).collect::<Result<_>>()?;
            compared.insert(tag.into(), (ahead, shas, listing));
        }
        let (ahead, shas, _) = &compared[tag];
        let mut entry = Map::new();
        if key != WHOLE_REPOSITORY {
            entry.insert("artifact".into(), json!(key));
        }
        entry.insert("tag".into(), json!(tag));
        entry.insert(
            "published_at".into(),
            py::at(release, "published_at")?.clone(),
        );
        entry.insert("url".into(), py::at(release, "html_url")?.clone());
        entry.insert("commits_since".into(), json!(ahead));
        entry.insert("counted".into(), json!("repository"));
        let mut missing = Vec::new();
        for n in names.iter().flatten() {
            if !lookups.is_path(n)? {
                missing.push(n.clone());
            }
        }
        missing.sort();
        if !missing.is_empty() {
            entry.insert("unmatched".into(), json!(missing));
        } else if let Some(names) = names.as_deref().filter(|_| shas.len() as i64 == *ahead) {
            // Fewer SHAs than ahead_by would undercount: then the repository count stays.
            lookups.prefetch(shas)?;
            let count = shas.iter().filter(|c| lookups.touches(c, names)).count();
            entry.insert("counted".into(), json!("paths"));
            entry.insert("commits_since".into(), json!(count));
        }
        entries.push(Value::Object(entry));
    }
    let mut status = Map::new();
    status.insert("repo".into(), json!(repo));
    status.insert("branch".into(), json!(branch));
    status.insert("checked_at".into(), json!(stamp(now)));
    status.insert("releases".into(), Value::Array(entries));
    if !without_metrics.is_empty() {
        status.insert(
            "missing_metrics".into(),
            Value::Array(newest_first(without_metrics)?),
        );
    }
    Ok(Value::Object(status))
}
