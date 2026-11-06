// Regenerates vendor/omi-kit/omi-kit.js — the runtime data the QML imports —
// from the authoring file vendor/omi-kit/omi.json.
//
//   node tools/build-kit.js
const fs = require("fs");
const path = require("path");
const { runtime } = require("./kit-runtime.js");

const root = path.resolve(__dirname, "..");
const jsonPath = path.join(root, "vendor/omi-kit/omi.json");
const outPath = path.join(root, "vendor/omi-kit/omi-kit.js");

const kit = runtime(JSON.parse(fs.readFileSync(jsonPath, "utf8")));

const header = [
  "// Generated from vendor/omi-kit/omi.json — do not edit.",
  "// Regenerate: node tools/build-kit.js",
  "var kit = ",
].join("\n");

fs.writeFileSync(outPath, header + JSON.stringify(kit) + ";\n");
console.log(outPath + " (" + fs.statSync(outPath).size + " bytes)");
