// Regenerates vendor/omi-kit/omi-kit.js from vendor/omi-kit/omi.json.
// The QML imports the generated module (the kit as a JS object).
//
//   node tools/build-kit.js
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const jsonPath = path.join(root, "vendor/omi-kit/omi.json");
const outPath = path.join(root, "vendor/omi-kit/omi-kit.js");

const kit = JSON.parse(fs.readFileSync(jsonPath, "utf8"));
if (kit.format !== "omi-kit" || kit.version !== 1) {
  console.error("not an omi-kit v1: " + jsonPath);
  process.exit(1);
}

const header = [
  "// Generated from vendor/omi-kit/omi.json (omi-kit v1) — do not edit.",
  "// Regenerate: node tools/build-kit.js",
  "var kit = ",
].join("\n");

fs.writeFileSync(outPath, header + JSON.stringify(kit) + ";\n");
console.log(outPath + " (" + fs.statSync(outPath).size + " bytes)");
