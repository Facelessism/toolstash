// Show the lines added and removed between two text files.
"use strict";

const fs = require("node:fs");

const MAX_CELLS = 25e6;
const USAGE = `Usage: node text_diff.js <old-file> <new-file>

Print removed lines with "-" and added lines with "+".
Exit code: 0 no line differences, 1 differences found, 2 error.`;

function readLines(file) {
  const lines = fs.readFileSync(file, "utf8").split(/\r?\n/);
  if (lines[lines.length - 1] === "") lines.pop();
  return lines;
}

// Longest common subsequence of lines, after trimming the shared start and end.
function diff(a, b) {
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start += 1;
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA -= 1;
    endB -= 1;
  }
  const x = a.slice(start, endA);
  const y = b.slice(start, endB);
  const width = y.length + 1;
  const cells = (x.length + 1) * width;
  if (cells > MAX_CELLS) throw new Error("the changed region is too large for this simple diff.");

  const table = new Uint32Array(cells);
  for (let i = x.length - 1; i >= 0; i -= 1) {
    for (let j = y.length - 1; j >= 0; j -= 1) {
      table[i * width + j] = x[i] === y[j]
        ? table[(i + 1) * width + j + 1] + 1
        : Math.max(table[(i + 1) * width + j], table[i * width + j + 1]);
    }
  }

  const changes = [];
  let i = 0;
  let j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) {
      i += 1;
      j += 1;
    } else if (i < x.length && (j === y.length || table[(i + 1) * width + j] >= table[i * width + j + 1])) {
      changes.push(`- ${x[i++]}`);
    } else {
      changes.push(`+ ${y[j++]}`);
    }
  }
  return changes;
}

function run(args) {
  if (args.length === 1 && (args[0] === "-h" || args[0] === "--help")) {
    console.log(USAGE);
    return 0;
  }
  if (args.length !== 2) {
    console.error(USAGE);
    return 2;
  }
  try {
    const changes = diff(readLines(args[0]), readLines(args[1]));
    console.log(changes.length ? changes.join("\n") : "No line differences.");
    return changes.length ? 1 : 0;
  } catch (error) {
    console.error(`Error: ${error.message}`);
    return 2;
  }
}

process.exitCode = run(process.argv.slice(2));
