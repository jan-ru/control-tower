//! The current advisories of each latest release (docs/adr/0008-current-advisories.md), from its SBOM and OSV, with
//! the SBOM's own `not_affected` analyses (ADR-0013) and GitHub's stated ranges (ADR-0014).

use crate::api::{GitHub, Osv};
use crate::history::stored_at_tags;
use crate::par::par_map;
use crate::py::{self, truthy};
use crate::releases::newest_first;
use crate::time::{instant, stamp, utc};
use crate::{cvss, semver};
use anyhow::{Result, anyhow, bail};
use chrono::{DateTime, Utc};
use indexmap::{IndexMap, IndexSet};
use serde_json::{Map, Value, json};
use std::collections::{BTreeSet, HashMap, HashSet};
use std::path::Path;
use std::sync::Mutex;

pub const SBOM_ASSET: &str = "sbom.cdx.json";
/// The most queries OSV takes in one querybatch call.
pub const OSV_BATCH: usize = 1000;
pub const SEVERITIES: [&str; 5] = ["critical", "high", "medium", "low", "unscored"];
const RANK: [&str; 6] = ["critical", "high", "medium", "low", "none", "unscored"];
/// CycloneDX's `analysis.justification` values.
const JUSTIFICATIONS: [&str; 9] = [
    "code_not_present",
    "code_not_reachable",
    "requires_configuration",
    "requires_dependency",
    "requires_environment",
    "protected_by_compiler",
    "protected_at_runtime",
    "protected_at_perimeter",
    "protected_by_mitigating_control",
];

/// Each advisory fetched from OSV in this run, shared by the sources.
pub type VulnCache = Mutex<HashMap<String, Value>>;
/// (severity, score, why unscored).
pub type Severity = (&'static str, Option<f64>, Option<&'static str>);
/// The advisories counted against a release, and those GitHub's stated range excludes.
pub type Found = (Vec<Map<String, Value>>, Vec<Value>);

/// The purl as sent to OSV, without qualifiers or subpath; None when it is not a purl with a version.
pub fn checkable(purl: Option<&Value>) -> Option<String> {
    let purl = purl?.as_str()?;
    if !purl.starts_with("pkg:") {
        return None;
    }
    let bare = purl.split('#').next()?.split('?').next()?;
    // After the last `/`: an npm scope's `@` is no version.
    let last = bare.rsplit('/').next()?;
    let version = last.split_once('@').map_or("", |(_, v)| v);
    (!version.is_empty()).then(|| bare.to_string())
}

/// `bom.get("components") or []` popped depth first, as collect.py walks them.
fn walk_components(bom: &Value, mut visit: impl FnMut(&Value) -> Result<()>) -> Result<()> {
    let mut pending = py::items_or_empty(bom, "components")?;
    while let Some(component) = pending.pop() {
        if !component.is_object() {
            bail!("a component is not a JSON object");
        }
        visit(&component)?;
        pending.extend(py::items_or_empty(&component, "components")?);
    }
    Ok(())
}

/// What one SBOM holds: its components, the distinct purls to check, the components not checked, and its analyses.
pub struct Sbom {
    pub components: usize,
    pub purls: Vec<String>,
    pub not_checked: usize,
    pub analyses: Vec<Analysis>,
}

/// One `not_affected` entry of the SBOM's VEX: the advisory ids it names, the purls of the components it affects,
/// and what is stored beside the advisory, None when it lacks a listed justification or a detail.
pub struct Analysis {
    ids: HashSet<String>,
    purls: HashSet<String>,
    analysis: Option<Value>,
}

/// Reads a CycloneDX JSON SBOM; the error says why it could not be read.
pub fn read_sbom(content: &[u8]) -> Result<Sbom> {
    let content = content.strip_prefix(b"\xef\xbb\xbf").unwrap_or(content);
    let bom: Value = serde_json::from_slice(content).map_err(|e| anyhow!("not JSON: {e}"))?;
    if !bom.is_object() || bom.get("bomFormat").and_then(Value::as_str) != Some("CycloneDX") {
        bail!("not a CycloneDX SBOM (bomFormat is not CycloneDX)");
    }
    let (mut components, mut purls, mut not_checked) = (0, BTreeSet::new(), 0);
    let mut refs: HashMap<String, String> = HashMap::new();
    walk_components(&bom, |component| {
        components += 1;
        match checkable(component.get("purl")) {
            None => not_checked += 1,
            Some(purl) => {
                if let Some(Value::String(r)) = component.get("bom-ref") {
                    refs.insert(r.clone(), purl.clone());
                }
                purls.insert(purl);
            }
        }
        Ok(())
    })?;
    Ok(Sbom {
        components,
        purls: purls.into_iter().collect(),
        not_checked,
        analyses: analyses(&bom, &refs)?,
    })
}

/// The `not_affected` entries of the SBOM's `vulnerabilities[]`. An entry in another state changes nothing and is
/// left out; one that is no JSON object counts as an analysis that applies to nothing.
fn analyses(bom: &Value, refs: &HashMap<String, String>) -> Result<Vec<Analysis>> {
    let entries = match bom.get("vulnerabilities") {
        Some(v) if truthy(v) => v
            .as_array()
            .ok_or_else(|| anyhow!("vulnerabilities is not a list"))?
            .clone(),
        _ => Vec::new(),
    };
    let mut found = Vec::new();
    for entry in &entries {
        if !entry.is_object() {
            found.push(Analysis {
                ids: HashSet::new(),
                purls: HashSet::new(),
                analysis: None,
            });
            continue;
        }
        let empty = Value::Object(Map::new());
        let analysis = entry
            .get("analysis")
            .filter(|a| a.is_object())
            .unwrap_or(&empty);
        if analysis.get("state").and_then(Value::as_str) != Some("not_affected") {
            continue;
        }
        let mut ids: HashSet<String> = entry
            .get("id")
            .and_then(Value::as_str)
            .map(str::to_owned)
            .into_iter()
            .collect();
        for r in py::items_or_empty(entry, "references")? {
            if let Some(id) = r
                .as_object()
                .and_then(|r| r.get("id"))
                .and_then(Value::as_str)
            {
                ids.insert(id.into());
            }
        }
        let mut purls = HashSet::new();
        for a in py::items_or_empty(entry, "affects")? {
            if let Some(purl) = a
                .as_object()
                .and_then(|a| a.get("ref"))
                .and_then(Value::as_str)
                .and_then(|r| refs.get(r))
            {
                purls.insert(purl.clone());
            }
        }
        let justification = analysis.get("justification");
        let detail = analysis
            .get("detail")
            .and_then(Value::as_str)
            .map(py::strip)
            .filter(|d| !d.is_empty());
        let listed = justification
            .and_then(Value::as_str)
            .is_some_and(|j| JUSTIFICATIONS.contains(&j));
        let analysis = match (listed, detail) {
            (true, Some(detail)) => Some(
                json!({"state": "not_affected", "justification": justification, "detail": detail}),
            ),
            _ => None,
        };
        found.push(Analysis {
            ids,
            purls,
            analysis,
        });
    }
    Ok(found)
}

/// Stores each valid analysis beside the advisories it names (by id or alias) on the components it affects; returns
/// how many applied to none.
pub fn apply_analyses(found: &mut [Map<String, Value>], analyses: &[Analysis]) -> usize {
    let mut used = HashSet::new();
    for adv in found.iter_mut() {
        let purl = adv["purl"].as_str().unwrap_or_default().to_string();
        let mut names: HashSet<&str> = adv["aliases"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .collect();
        names.insert(adv["id"].as_str().unwrap_or_default());
        let matching: Vec<usize> = analyses
            .iter()
            .enumerate()
            .filter(|(_, a)| {
                a.analysis.is_some()
                    && a.purls.contains(&purl)
                    && a.ids.iter().any(|i| names.contains(i.as_str()))
            })
            .map(|(i, _)| i)
            .collect();
        if let Some(first) = matching.first() {
            let analysis = analyses[*first]
                .analysis
                .clone()
                .expect("only analyses with a value match");
            adv.insert("analysis".into(), analysis);
            used.extend(matching);
        }
    }
    analyses.len() - used.len()
}

/// purl -> the ids of the advisories OSV lists for it, every page of every batch.
pub fn affecting(purls: &[String], osv: &dyn Osv) -> Result<HashMap<String, Vec<String>>> {
    let mut found: HashMap<String, Vec<String>> =
        purls.iter().map(|p| (p.clone(), Vec::new())).collect();
    let mut pending: Vec<(String, Option<Value>)> =
        purls.iter().map(|p| (p.clone(), None)).collect();
    while !pending.is_empty() {
        let rest = pending.split_off(pending.len().min(OSV_BATCH));
        let batch = std::mem::replace(&mut pending, rest);
        let queries: Vec<Value> = batch
            .iter()
            .map(|(p, token)| {
                let mut q = json!({"package": {"purl": p}});
                if let Some(t) = token.as_ref().filter(|t| truthy(t)) {
                    q["page_token"] = t.clone();
                }
                q
            })
            .collect();
        let answer = osv.query_batch(&json!({ "queries": queries }))?;
        let results = py::items_or_default(&answer, "results")?;
        if results.len() != batch.len() {
            bail!(
                "OSV answered {} results to {} queries",
                results.len(),
                batch.len()
            );
        }
        for ((purl, _), result) in batch.into_iter().zip(results) {
            for v in py::items_or_empty(&result, "vulns")? {
                found
                    .get_mut(&purl)
                    .expect("every purl has an entry")
                    .push(py::str_at(&v, "id")?.to_string());
            }
            if let Some(token) = result.get("next_page_token").filter(|t| truthy(t)) {
                pending.push((purl, Some(token.clone())));
            }
        }
    }
    Ok(found)
}

fn names_of(vuln: &Value) -> Result<HashSet<String>> {
    let mut names: HashSet<String> = py::items_or_empty(vuln, "aliases")?
        .iter()
        .filter_map(|a| a.as_str().map(str::to_owned))
        .collect();
    names.insert(py::str_at(vuln, "id")?.to_string());
    Ok(names)
}

/// The advisories of one package, grouped so that ids that are aliases of each other count once.
pub fn grouped<'a>(vulns: &[&'a Value]) -> Result<Vec<Vec<&'a Value>>> {
    let mut groups: Vec<(HashSet<String>, Vec<&'a Value>)> = Vec::new();
    for vuln in vulns {
        let names = names_of(vuln)?;
        let (joined, kept): (Vec<_>, Vec<_>) = groups
            .into_iter()
            .partition(|(g, _)| !g.is_disjoint(&names));
        groups = kept;
        let mut all = names;
        let mut members = Vec::new();
        for (g, m) in joined {
            all.extend(g);
            members.extend(m);
        }
        members.push(*vuln);
        groups.push((all, members));
    }
    Ok(groups.into_iter().map(|(_, m)| m).collect())
}

/// (severity, score, why unscored): the highest CVSS v3.x score among the advisory's severity entries.
pub fn severity_of(vuln: &Value) -> Result<Severity> {
    let mut entries = py::items_or_empty(vuln, "severity")?;
    for a in py::items_or_empty(vuln, "affected")? {
        entries.extend(py::items_or_empty(&a, "severity")?);
    }
    let kind = |e: &Value| e.get("type").and_then(Value::as_str).map(str::to_owned);
    let mut best: Option<f64> = None;
    for e in &entries {
        if kind(e).as_deref() == Some("CVSS_V3") {
            let vector = match e.get("score") {
                None => String::new(),
                Some(Value::String(s)) => s.clone(),
                Some(other) => other.to_string(),
            };
            if let Some(s) = cvss::score(&vector) {
                best = Some(best.map_or(s, |b: f64| b.max(s)));
            }
        }
    }
    Ok(match best {
        Some(score) => (cvss::band(score), Some(score), None),
        None if entries
            .iter()
            .any(|e| kind(e).as_deref() == Some("CVSS_V4")) =>
        {
            ("unscored", None, Some("cvss_v4_only"))
        }
        None => ("unscored", None, Some("no_cvss")),
    })
}

/// One advisory entry for a group of aliases: the id of the highest score (then the lowest id), every other id as
/// an alias, and the earliest publication.
pub fn advisory(purl: &str, members: &[&Value]) -> Result<Map<String, Value>> {
    let mut scored = Vec::new();
    for v in members {
        scored.push((severity_of(v)?, *v));
    }
    let mut ranked: Vec<&(Severity, &Value)> = scored.iter().collect();
    ranked.sort_by(|a, b| {
        let key = |s: Option<f64>| (s.is_none(), -s.unwrap_or(0.0));
        let (ka, kb) = (key(a.0.1), key(b.0.1));
        ka.0.cmp(&kb.0)
            .then(ka.1.total_cmp(&kb.1))
            .then_with(|| a.1["id"].as_str().cmp(&b.1["id"].as_str()))
    });
    let ((severity, score, mut why), first) = *ranked[0];
    if why == Some("no_cvss") && scored.iter().any(|(s, _)| s.2 == Some("cvss_v4_only")) {
        why = Some("cvss_v4_only");
    }
    let first_id = py::str_at(first, "id")?;
    let mut aliases = BTreeSet::new();
    for v in members {
        aliases.extend(names_of(v)?);
    }
    aliases.remove(first_id);
    let mut published: Option<(DateTime<Utc>, &Value)> = None;
    for v in members {
        if let Some(p) = v.get("published").filter(|p| truthy(p)) {
            let t = utc(p
                .as_str()
                .ok_or_else(|| anyhow!("published is not a string"))?)?;
            if published.is_none_or(|(seen, _)| t < seen) {
                published = Some((t, p));
            }
        }
    }
    let mut entry = Map::new();
    entry.insert("id".into(), json!(first_id));
    entry.insert("aliases".into(), json!(aliases));
    entry.insert("purl".into(), json!(purl));
    entry.insert("severity".into(), json!(severity));
    entry.insert("score".into(), json!(score));
    entry.insert(
        "published".into(),
        published.map_or(Value::Null, |(_, p)| p.clone()),
    );
    if let Some(why) = why {
        entry.insert("unscored".into(), json!(why));
    }
    Ok(entry)
}

/// (OSV ecosystem name for the purl type, package name, version): `pkg:npm/%40s/x@1.0` as `npm`, `@s/x`, `1.0`.
pub fn purl_package(purl: &str) -> (String, String, String) {
    let rest = purl.strip_prefix("pkg:").unwrap_or(purl);
    let (path, version) = rest.rsplit_once('@').unwrap_or(("", rest));
    let (kind, name) = path.split_once('/').unwrap_or((path, ""));
    (kind.into(), py::unquote(name), py::unquote(version))
}

/// Python's `str()` of a JSON value, for a field that should be a string.
fn py_str(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Null => "None".into(),
        Value::Bool(b) => if *b { "True" } else { "False" }.into(),
        other => other.to_string(),
    }
}

/// GitHub's stated range when it shows that this npm version is not affected although OSV lists it; else None.
///
/// GitHub publishes an advisory whose fix is not on the registry (SheetJS's xlsx ships from its own CDN) with an open
/// OSV range, `introduced: 0` and nothing after it, and states the real range in
/// `database_specific.last_known_affected_version_range`. This returns that range only when every entry of the
/// advisory for the package is such an open range whose version list does not name this version, and the version
/// lies outside it; any other shape keeps OSV's answer.
pub fn stated_range(purl: &str, vuln: &Value) -> Result<Option<String>> {
    let (kind, name, version) = purl_package(purl);
    if kind != "npm" {
        return Ok(None); // the ranges are compared as SemVer, which is npm's ordering
    }
    let mut entries = Vec::new();
    for a in py::items_or_empty(vuln, "affected")? {
        let package = a.get("package").filter(|p| truthy(p));
        let field = |k: &str| package.and_then(|p| p.get(k)).and_then(Value::as_str);
        if field("ecosystem") == Some("npm") && field("name") == Some(name.as_str()) {
            entries.push(a);
        }
    }
    let mut stated = Vec::new();
    let mut open_only = true;
    for a in &entries {
        let range = a
            .get("database_specific")
            .filter(|d| truthy(d))
            .and_then(|d| d.get("last_known_affected_version_range"));
        stated.push(range.filter(|r| truthy(r)).map(py_str).unwrap_or_default());
        let listed = py::items_or_empty(a, "versions")?
            .iter()
            .any(|v| v.as_str() == Some(version.as_str()));
        let ranges = a.get("ranges").filter(|r| truthy(r));
        let introduced_only = match ranges {
            None => false,
            Some(r) => {
                let mut only = true;
                for range in py::iterate(r)? {
                    for event in py::items_or_empty(&range, "events")? {
                        only &= py::iterate(&event)?
                            .iter()
                            .all(|k| k.as_str() == Some("introduced"));
                    }
                }
                only
            }
        };
        open_only &= !listed && introduced_only;
    }
    if !entries.is_empty()
        && open_only
        && stated
            .iter()
            .all(|s| !s.is_empty() && semver::outside_stated_range(&version, s))
    {
        let distinct: IndexSet<&String> = stated.iter().collect();
        return Ok(Some(
            distinct
                .into_iter()
                .map(String::as_str)
                .collect::<Vec<_>>()
                .join("; "),
        ));
    }
    Ok(None)
}

/// (the advisories that affect the purls, ranked; those OSV lists that GitHub's stated range excludes).
pub fn release_advisories(
    purls: &[String],
    ids: &HashMap<String, Vec<String>>,
    vulns: &HashMap<String, Value>,
) -> Result<Found> {
    let (mut found, mut excluded) = (Vec::new(), Vec::new());
    for purl in purls {
        let distinct: IndexSet<&String> = ids[purl].iter().collect();
        let live: Vec<&Value> = distinct
            .iter()
            .map(|i| &vulns[*i])
            .filter(|v| !v.get("withdrawn").is_some_and(truthy))
            .collect();
        let mut outside: IndexMap<String, String> = IndexMap::new();
        for v in &live {
            if let Some(range) = stated_range(purl, v)? {
                outside.insert(py::str_at(v, "id")?.to_string(), range);
            }
        }
        excluded.extend(
            outside
                .iter()
                .map(|(id, range)| json!({"id": id, "purl": purl, "range": range})),
        );
        let counted: Vec<&Value> = live
            .into_iter()
            .filter(|v| !outside.contains_key(v["id"].as_str().unwrap_or_default()))
            .collect();
        for members in grouped(&counted)? {
            found.push(advisory(purl, &members)?);
        }
    }
    let rank = |a: &Map<String, Value>| {
        RANK.iter()
            .position(|s| Some(*s) == a["severity"].as_str())
            .unwrap_or(RANK.len())
    };
    let text = |a: &Map<String, Value>, k: &str| a[k].as_str().unwrap_or_default().to_string();
    found.sort_by(|a, b| {
        rank(a)
            .cmp(&rank(b))
            .then(
                (-a["score"].as_f64().unwrap_or(0.0))
                    .total_cmp(&-b["score"].as_f64().unwrap_or(0.0)),
            )
            .then_with(|| text(a, "id").cmp(&text(b, "id")))
            .then_with(|| text(a, "purl").cmp(&text(b, "purl")))
    });
    excluded.sort_by(|a, b| {
        (a["purl"].as_str(), a["id"].as_str()).cmp(&(b["purl"].as_str(), b["id"].as_str()))
    });
    Ok((found, excluded))
}

pub fn sbom_asset(release: &Value) -> Option<&Value> {
    release
        .get("assets")?
        .as_array()?
        .iter()
        .find(|a| a.get("name").and_then(Value::as_str) == Some(SBOM_ASSET))
}

/// Ensures `vulns` holds every id, fetching the missing ones `jobs` at a time.
fn fetch_vulns(
    ids: &HashMap<String, Vec<String>>,
    osv: &dyn Osv,
    vulns: &VulnCache,
    jobs: usize,
) -> Result<HashMap<String, Value>> {
    let wanted: BTreeSet<&String> = ids.values().flatten().collect();
    let missing: Vec<&String> = {
        let cache = vulns.lock().expect("the cache lock is never poisoned");
        wanted
            .iter()
            .filter(|i| !cache.contains_key(**i))
            .copied()
            .collect()
    };
    let fetched = par_map(&missing, jobs, |id| osv.vuln(id));
    let mut cache = vulns.lock().expect("the cache lock is never poisoned");
    for (id, vuln) in missing.into_iter().zip(fetched) {
        cache.insert(id.clone(), vuln?);
    }
    Ok(wanted
        .into_iter()
        .map(|i| (i.clone(), cache[i].clone()))
        .collect())
}

/// advisories.json for the source, or None when none of its releases carries an SBOM; and the SBOMs it could not
/// read. The latest release per artifact is the one in `status` (releases.json). An error from GitHub or OSV is
/// returned, so the caller keeps the old file.
pub struct Checked {
    pub doc: Option<Value>,
    pub unreadable: Vec<String>,
}

#[allow(clippy::too_many_arguments)]
pub fn advisories_status(
    repo: &str,
    history: &Path,
    status: &Value,
    releases: &[Value],
    gh: &dyn GitHub,
    osv: &dyn Osv,
    vulns: &VulnCache,
    now: DateTime<Utc>,
    jobs: usize,
) -> Result<Checked> {
    let at_tags = stored_at_tags(history, repo)?;
    let has_file = |r: &Value| -> Result<bool> {
        Ok(at_tags
            .get(py::str_at(r, "tag_name")?)
            .is_some_and(|f| !f.is_empty()))
    };
    let mut split_at = None;
    for r in releases {
        if has_file(r)? && sbom_asset(r).is_some() {
            let t = instant(py::str_at(r, "published_at")?)?;
            split_at = Some(split_at.map_or(t, |s: DateTime<chrono::FixedOffset>| s.min(t)));
        }
    }
    let Some(split_at) = split_at else {
        return Ok(Checked {
            doc: None,
            unreadable: Vec::new(),
        });
    };
    let mut without_sbom = Vec::new();
    for r in releases {
        if has_file(r)?
            && sbom_asset(r).is_none()
            && instant(py::str_at(r, "published_at")?)? >= split_at
        {
            without_sbom.push(json!({"tag": py::at(r, "tag_name")?, "published_at": py::at(r, "published_at")?, "url": py::at(r, "html_url")?}));
        }
    }
    let by_tag: HashMap<&str, &Value> = releases
        .iter()
        .filter_map(|r| Some((r.get("tag_name")?.as_str()?, r)))
        .collect();
    let latest = py::iterate(py::at(status, "releases")?)?;

    // tag -> the SBOM's asset id, in the order of releases.json, each tag once.
    let mut assets: IndexMap<String, String> = IndexMap::new();
    for entry in &latest {
        let tag = py::str_at(entry, "tag")?;
        if let Some(asset) = by_tag.get(tag).and_then(|r| sbom_asset(r)) {
            assets
                .entry(tag.into())
                .or_insert(py::at(asset, "id")?.to_string());
        }
    }
    let downloads: Vec<(&String, &String)> = assets.iter().collect();
    let contents = par_map(&downloads, jobs, |(_, id)| {
        gh.download(&format!("repos/{repo}/releases/assets/{id}"))
    });
    // tag -> what its SBOM holds, or why it could not be read
    let mut read: HashMap<&str, std::result::Result<Sbom, String>> = HashMap::new();
    for ((tag, _), content) in downloads.into_iter().zip(contents) {
        read.insert(
            tag.as_str(),
            read_sbom(&content?).map_err(|e| e.to_string()),
        );
    }
    let purls: Vec<String> = read
        .values()
        .flatten()
        .flat_map(|s| s.purls.iter().cloned())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect();
    let ids = affecting(&purls, osv)?;
    let vulns = fetch_vulns(&ids, osv, vulns, jobs)?;

    let (mut entries, mut unreadable) = (Vec::new(), Vec::new());
    for entry in &latest {
        let tag = py::str_at(entry, "tag")?;
        let Some(held) = read.get(tag) else { continue };
        let mut head = Map::new();
        if let Some(artifact) = py::get(entry, "artifact")? {
            head.insert("artifact".into(), artifact.clone());
        }
        head.insert("tag".into(), json!(tag));
        let sbom = match held {
            Err(why) => {
                head.insert(
                    "error".into(),
                    json!(format!("{SBOM_ASSET} could not be read: {why}")),
                );
                entries.push(Value::Object(head));
                unreadable.push(format!("{repo}: {SBOM_ASSET} of {tag}: {why}"));
                continue;
            }
            Ok(sbom) => sbom,
        };
        let (mut found, excluded) = release_advisories(&sbom.purls, &ids, &vulns)?;
        let ignored = apply_analyses(&mut found, &sbom.analyses);
        let mut counts = Map::new();
        for s in SEVERITIES {
            let n = found
                .iter()
                .filter(|a| a["severity"] == s && !a.contains_key("analysis"))
                .count();
            counts.insert(s.into(), json!(n));
        }
        counts.insert(
            "not_affected".into(),
            json!(found.iter().filter(|a| a.contains_key("analysis")).count()),
        );
        head.insert("components".into(), json!(sbom.components));
        head.insert("not_checked".into(), json!(sbom.not_checked));
        head.insert("counts".into(), Value::Object(counts));
        head.insert("ignored_analyses".into(), json!(ignored));
        head.insert(
            "advisories".into(),
            Value::Array(found.into_iter().map(Value::Object).collect()),
        );
        if !excluded.is_empty() {
            head.insert("outside_stated_range".into(), Value::Array(excluded));
        }
        entries.push(Value::Object(head));
    }
    let mut doc = Map::new();
    doc.insert("repo".into(), json!(repo));
    doc.insert("checked_at".into(), json!(stamp(now)));
    doc.insert("source".into(), json!("osv"));
    doc.insert("releases".into(), Value::Array(entries));
    if !without_sbom.is_empty() {
        doc.insert(
            "missing_sbom".into(),
            Value::Array(newest_first(without_sbom)?),
        );
    }
    Ok(Checked {
        doc: Some(Value::Object(doc)),
        unreadable,
    })
}
