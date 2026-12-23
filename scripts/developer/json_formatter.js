// Validate a JSON file, then pretty-print or minify it.
"use strict";

const fs = require("node:fs");

const USAGE = `Usage: node json.js <file> [--minify]

Validate a JSON file and print it formatted (2-space indent).
  --minify   print without whitespace`;

// Re-space already validated JSON without re-serialising its values, so large
// numbers and duplicate keys come out exactly as written.
function format(text, minify) {
  const tokens = text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,"]+/g);
  if (minify) return tokens.join("");
  let out = "";
  let depth = 0;
  const newline = () => `\n${"  ".repeat(depth)}`;
  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i];
    if (token === "{" || token === "[") {
      const close = token === "{" ? "}" : "]";
      if (tokens[i + 1] === close) {
        out += token + close;
        i += 1;
      } else {
        depth += 1;
        out += token + newline();
      }
    } else if (token === "}" || token === "]") {
      depth -= 1;
      out += newline() + token;
    } else if (token === ",") out += token + newline();
    else if (token === ":") out += ": ";
    else out += token;
  }
  return out;
}

function describe(error, text) {
  const match = /position (\d+)/.exec(error.message);
  if (!match || /line \d+/.test(error.message)) return error.message;
  const before = text.slice(0, Number(match[1])).split("\n");
  return `${error.message} (line ${before.length}, column ${before[before.length - 1].length + 1})`;
}

function run(args) {
  if (args.includes("-h") || args.includes("--help")) {
    console.log(USAGE);
    return 0;
  }
  const minify = args.includes("--minify");
  const files = args.filter((arg) => arg !== "--minify");
  if (files.length !== 1 || files[0].startsWith("--")) {
    console.error(USAGE);
    return 2;
  }

  let text;
  try {
    text = fs.readFileSync(files[0], "utf8").replace(/^\uFEFF/, "");
  } catch (error) {
    console.error(`Error: cannot read ${files[0]}: ${error.message}`);
    return 1;
  }
  try {
    JSON.parse(text);
  } catch (error) {
    console.error(`Invalid JSON in ${files[0]}: ${describe(error, text)}`);
    return 1;
  }
  process.stdout.write(`${format(text, minify)}\n`);
  return 0;
}

process.exitCode = run(process.argv.slice(2));
