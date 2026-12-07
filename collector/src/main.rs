use anyhow::{Context, Result};
use chrono::{DateTime, Utc};
use clap::Parser;
use collector::api::{GitHub, Osv};
use collector::collect::{Services, collect};
use collector::fixtures::Fixtures;
use collector::http::{HttpGitHub, HttpOsv, agent};
use collector::metrics::Schema;
use collector::py;
use collector::report::summary;
use serde_json::Value;
use std::io::Write;
use std::path::PathBuf;
use std::process::ExitCode;

/// Collect each repository's metrics.json, release status, delivery history and advisories into HISTORY.
///
/// The same run as `python3 scripts/collect.py [HISTORY]`, writing the same files. Needs GH_TOKEN (or gh signed in).
/// Exits 1 when a file was invalid or a source could not be read or checked, after storing everything else.
#[derive(Parser)]
#[command(version)]
struct Args {
    /// Where the history is kept; default: history/ in the repository root.
    history: Option<PathBuf>,
    /// The repository root, holding sources.toml and schema/.
    #[arg(long, default_value = ".")]
    root: PathBuf,
    /// Calls one source makes at a time.
    #[arg(long, default_value_t = 8)]
    jobs: usize,
    /// The time the run records as checked_at (RFC 3339), for comparing runs; default: now.
    #[arg(long)]
    now: Option<DateTime<Utc>>,
    /// Answer GitHub and OSV from recorded files instead of the network (collector/parity/).
    #[arg(long)]
    fixtures: Option<PathBuf>,
}

fn main() -> ExitCode {
    match run(Args::parse()) {
        Ok(code) => code,
        Err(error) => {
            eprintln!("collector: {error:#}");
            ExitCode::from(2)
        }
    }
}

fn run(args: Args) -> Result<ExitCode> {
    let sources_path = args.root.join("sources.toml");
    let text = std::fs::read_to_string(&sources_path)
        .with_context(|| format!("reading {}", sources_path.display()))?;
    let config: Value =
        toml::from_str(&text).with_context(|| format!("parsing {}", sources_path.display()))?;
    let sources = config
        .get("source")
        .and_then(Value::as_array)
        .context("sources.toml lists no [[source]]")?;
    for source in sources {
        let kind = source.get("kind");
        if !matches!(kind.and_then(Value::as_str), Some("artifact" | "release")) {
            eprintln!(
                "sources.toml: {}: unknown kind {}",
                source.get("repo").map_or("None".into(), |r| r
                    .as_str()
                    .map_or(r.to_string(), str::to_owned)),
                py::repr(kind)
            );
            return Ok(ExitCode::from(2));
        }
    }
    let history = match args.history {
        Some(h) => std::path::absolute(h)?,
        None => args.root.join("history"),
    };
    let schema = Schema::load(&args.root.join("schema").join("metrics.v1.schema.json"))?;

    let (fixtures, github, osv);
    let (github, osv): (&dyn GitHub, &dyn Osv) = match &args.fixtures {
        Some(dir) => {
            fixtures = Fixtures::open(dir)?;
            (&fixtures, &fixtures)
        }
        None => {
            let agent = agent();
            github = HttpGitHub::from_env(agent.clone());
            osv = HttpOsv::new(agent);
            (&github, &osv)
        }
    };
    let services = Services {
        github,
        osv,
        schema: &schema,
        jobs: args.jobs.max(1),
    };
    let report = collect(
        sources,
        &history,
        &services,
        args.now.unwrap_or_else(Utc::now),
    )?;

    let text = summary(&report);
    println!("{text}");
    if let Some(path) = std::env::var_os("GITHUB_STEP_SUMMARY").filter(|p| !p.is_empty()) {
        let mut file = std::fs::OpenOptions::new()
            .append(true)
            .create(true)
            .open(path)?;
        writeln!(file, "{text}")?;
    }
    Ok(if report.failed() {
        ExitCode::from(1)
    } else {
        ExitCode::SUCCESS
    })
}
