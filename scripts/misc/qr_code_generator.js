// Generate a QR code PNG. Requires the "qrcode" package.
"use strict";

const fs = require("node:fs");
const path = require("node:path");

const USAGE = `Usage: node qr.js <text or URL>

Save a QR code PNG to ./output/qr/qr.png (qr-2.png, qr-3.png, ... if taken).`;

async function run(args) {
  if (args.length === 1 && (args[0] === "-h" || args[0] === "--help")) {
    console.log(USAGE);
    return 0;
  }
  if (args.length !== 1 || !args[0]) {
    console.error(`${USAGE}\n\nPut text containing spaces in quotes.`);
    return 2;
  }

  let QRCode;
  try {
    QRCode = require("qrcode");
  } catch {
    console.error('Error: the "qrcode" package is not installed. See README.md.');
    return 1;
  }

  const png = await QRCode.toBuffer(args[0], { type: "png", width: 512 });
  const directory = path.join("output", "qr");
  fs.mkdirSync(directory, { recursive: true });
  for (let number = 1; ; number += 1) {
    const file = path.join(directory, number === 1 ? "qr.png" : `qr-${number}.png`);
    try {
      fs.writeFileSync(file, png, { flag: "wx" }); // never overwrite
      console.log(`Saved ${file}`);
      return 0;
    } catch (error) {
      if (error.code !== "EEXIST") throw error;
    }
  }
}

run(process.argv.slice(2)).then(
  (code) => { process.exitCode = code; },
  (error) => {
    console.error(`Error: ${error.message}`);
    process.exitCode = 1;
  },
);
