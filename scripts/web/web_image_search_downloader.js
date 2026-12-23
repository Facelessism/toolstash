// Download openly licensed images matching a search query, using Openverse.
"use strict";

const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");

const LIMIT = 10;
const MAX_BYTES = 15 * 1024 * 1024;
const TYPES = { "image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp" };
const HEADERS = { "User-Agent": "images-script/1.0" };

const USAGE = `Usage: node images.js <search query>

Download up to ${LIMIT} openly licensed images from Openverse into
./output/images/<query>/. Check each image's license before reusing it.`;

const clean = (text) => String(text).replace(/[\u0000-\u001f\u007f-\u009f]/g, "");
const hash = (data) => crypto.createHash("sha256").update(data).digest("hex");

async function search(query) {
  const url = new URL("https://api.openverse.org/v1/images/");
  url.searchParams.set("q", query);
  url.searchParams.set("page_size", "20"); // anonymous maximum; spares allow for dead links
  const response = await fetch(url, { headers: HEADERS, signal: AbortSignal.timeout(30000) });
  if (response.status === 429) throw new Error("Openverse rate limit reached. Try again later.");
  if (!response.ok) throw new Error(`Openverse returned HTTP ${response.status}.`);
  const body = await response.json();
  if (!Array.isArray(body.results)) throw new Error("unexpected response from Openverse.");
  return body.results;
}

async function download(url) {
  const response = await fetch(url, { headers: HEADERS, signal: AbortSignal.timeout(30000) });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const type = (response.headers.get("content-type") || "").split(";")[0].trim().toLowerCase();
  if (!TYPES[type]) throw new Error(`unsupported content type '${type}'`);
  const chunks = [];
  let size = 0;
  for await (const chunk of response.body) {
    size += chunk.length;
    if (size > MAX_BYTES) throw new Error("file is too large");
    chunks.push(chunk);
  }
  return { data: Buffer.concat(chunks), extension: TYPES[type] };
}

async function run(args) {
  if (args.length === 1 && (args[0] === "-h" || args[0] === "--help")) {
    console.log(USAGE);
    return 0;
  }
  const query = args.join(" ").trim();
  if (!query) {
    console.error(USAGE);
    return 2;
  }

  const results = await search(query);
  if (results.length === 0) {
    console.error(`No images found for "${query}".`);
    return 1;
  }

  const slug = query.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 60);
  const directory = path.join("output", "images", slug || "query");
  fs.mkdirSync(directory, { recursive: true });

  // Hash files already present so that reruns do not save them again.
  const seen = new Set();
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.isFile()) seen.add(hash(fs.readFileSync(path.join(directory, entry.name))));
  }

  let saved = 0;
  let skipped = 0;
  for (const result of results) {
    if (saved >= LIMIT) break;
    try {
      if (!/^https?:\/\//i.test(result.url)) throw new Error("not a web address");
      const { data, extension } = await download(result.url);
      const digest = hash(data);
      if (seen.has(digest)) {
        skipped += 1;
        continue;
      }
      seen.add(digest);
      const file = path.join(directory, `${digest.slice(0, 16)}.${extension}`);
      fs.writeFileSync(file, data, { flag: "wx" });
      saved += 1;
      console.log(`${file}\n    license: ${clean(result.license || "unknown")}  source: ${clean(result.foreign_landing_url || result.url)}`);
    } catch (error) {
      console.error(`Skipped ${clean(result.url)}: ${error.message}`);
    }
  }

  console.log(`\nSaved ${saved} new image(s) to ${directory}; skipped ${skipped} duplicate(s).`);
  return saved > 0 || skipped > 0 ? 0 : 1;
}

run(process.argv.slice(2)).then(
  (code) => { process.exitCode = code; },
  (error) => {
    console.error(`Error: ${error.message}`);
    process.exitCode = 1;
  },
);
