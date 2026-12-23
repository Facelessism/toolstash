// Show basic statistics for a public GitHub repository.
"use strict";

const USAGE = `Usage: node repo_stats.js <owner/repository>

Show name, description, stars, forks, open issues, default branch and URL.
No authentication needed.`;

const clean = (text) => String(text).replace(/[\u0000-\u001f\u007f-\u009f]/g, "");

async function get(path) {
  const response = await fetch(`https://api.github.com/${path}`, {
    headers: { Accept: "application/vnd.github+json", "User-Agent": "repo-stats-script" },
    signal: AbortSignal.timeout(20000),
  });
  if (!response.ok) {
    if (response.status === 404) throw new Error("repository not found (or it is private).");
    if (response.headers.get("x-ratelimit-remaining") === "0") {
      throw new Error("GitHub rate limit reached. Try again later.");
    }
    throw new Error(`GitHub returned HTTP ${response.status} ${response.statusText}.`);
  }
  return response.json();
}

async function run(args) {
  if (args.length === 1 && (args[0] === "-h" || args[0] === "--help")) {
    console.log(USAGE);
    return 0;
  }
  if (args.length !== 1 || !/^[A-Za-z0-9-]+\/(?!\.\.?$)[A-Za-z0-9._-]+$/.test(args[0])) {
    console.error(USAGE);
    return 2;
  }

  const repo = await get(`repos/${args[0]}`);

  // The repository's open_issues_count includes pull requests, so ask search
  // for issues only and fall back to the combined figure if that fails.
  let label = "Open issues";
  let issues;
  try {
    const query = encodeURIComponent(`repo:${repo.full_name} is:issue is:open`);
    issues = (await get(`search/issues?q=${query}&per_page=1`)).total_count;
  } catch {
    label = "Open issues + PRs";
    issues = repo.open_issues_count;
  }

  const rows = [
    ["Repository", repo.full_name],
    ["Description", repo.description || "(none)"],
    ["Stars", repo.stargazers_count],
    ["Forks", repo.forks_count],
    [label, issues],
    ["Default branch", repo.default_branch],
    ["URL", repo.html_url],
  ];
  for (const [key, value] of rows) console.log(`${`${key}:`.padEnd(20)}${clean(value)}`);
  return 0;
}

run(process.argv.slice(2)).then(
  (code) => { process.exitCode = code; },
  (error) => {
    console.error(`Error: ${error.message}`);
    process.exitCode = 1;
  },
);
