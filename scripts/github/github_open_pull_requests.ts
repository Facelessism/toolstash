// List the open pull requests of a public GitHub repository.
export {};

interface PullRequest {
  number: number;
  title: string;
  html_url: string;
  user: { login: string } | null;
}

const USAGE = `Usage: tsx prs.ts <owner/repository>

List all open pull requests. No authentication needed.`;

const clean = (text: string): string => text.replace(/[\u0000-\u001f\u007f-\u009f]/g, "");

async function run(args: string[]): Promise<number> {
  if (args.length === 1 && (args[0] === "-h" || args[0] === "--help")) {
    console.log(USAGE);
    return 0;
  }
  if (args.length !== 1 || !/^[A-Za-z0-9-]+\/(?!\.\.?$)[A-Za-z0-9._-]+$/.test(args[0])) {
    console.error(USAGE);
    return 2;
  }

  let url: string | undefined = `https://api.github.com/repos/${args[0]}/pulls?state=open&per_page=100`;
  let count = 0;
  while (url) {
    const response: Response = await fetch(url, {
      headers: { Accept: "application/vnd.github+json", "User-Agent": "prs-script" },
      signal: AbortSignal.timeout(20_000),
    });
    if (!response.ok) {
      if (response.status === 404) throw new Error("repository not found (or it is private).");
      if (response.headers.get("x-ratelimit-remaining") === "0") {
        throw new Error("GitHub rate limit reached (60 requests/hour). Try again later.");
      }
      throw new Error(`GitHub returned HTTP ${response.status} ${response.statusText}.`);
    }
    for (const pr of (await response.json()) as PullRequest[]) {
      count += 1;
      console.log(`#${pr.number}  ${clean(pr.title)}`);
      console.log(`    ${pr.html_url}`);
      console.log(`    by ${pr.user?.login ?? "unknown"}`);
    }
    url = response.headers.get("link")?.match(/<([^>]+)>;\s*rel="next"/)?.[1];
  }
  console.log(count ? `\n${count} open pull request(s).` : "No open pull requests.");
  return 0;
}

run(process.argv.slice(2)).then(
  (code) => { process.exitCode = code; },
  (error: Error) => {
    console.error(`Error: ${error.message}`);
    process.exitCode = 1;
  },
);
