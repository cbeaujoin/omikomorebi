// The qmllint gate: no new warning, measured against a committed baseline.
//
//   node tools/qml/lint.js OUT.json            compare (run by `mise run qml:lint`)
//   node tools/qml/lint.js OUT.json --update   rewrite the baseline
//
// Qt 6's qmllint exits 0 however many warnings it prints, so "a new qmllint
// warning is a regression" (AGENTS.md) was enforced by eye. Its text output
// also leaves some files out entirely on qmllint 6.12, while --json lists
// them, so the gate reads the JSON. A warning is keyed by file, id and
// message, never by line, so an edit above a known warning does not churn
// the baseline. block-scope-var-declaration (`var` inside a block) is style
// noise in plain JS helpers and is not tracked.
//
// The baseline is Omarchy 4.6's shell tree (what `qs.Commons` resolves to).
// An older tree reports different warnings for the same code, so its gate
// needs its own `--update` run, not a code fix.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const baselinePath = path.join(__dirname, "qmllint-baseline.json");
const IGNORED = new Set(["block-scope-var-declaration"]);
// A warning that means the document cannot load must never enter the
// baseline. "Could not find property" is one of our own components missing
// a property an instance assigns: QML fails the whole document at load, so
// the overlay never appears (that happened, and the baseline hid it). The
// "Member … not found on type QObject" warnings are different: they are the
// shell's types qmllint cannot resolve, so a baseline is the only option.
const FATAL = [/^Could not find property /];

function keyOf(entry) {
  return [entry.file, entry.id, entry.message].join("\t");
}

function collect(report) {
  const counts = new Map();
  const where = new Map();
  for (const file of report.files || []) {
    const name = path.relative(root, path.resolve(root, file.filename));
    for (const warning of file.warnings || []) {
      if (IGNORED.has(warning.id)) continue;
      const key = keyOf({ file: name, id: warning.id, message: warning.message });
      counts.set(key, (counts.get(key) || 0) + 1);
      if (!where.has(key)) where.set(key, []);
      where.get(key).push(`${name}:${warning.line}:${warning.column}`);
    }
  }
  return { counts, where };
}

function main(argv) {
  const out = argv[0];
  if (!out) {
    console.error("usage: node tools/qml/lint.js OUT.json [--update]");
    return 2;
  }
  const { counts, where } = collect(JSON.parse(fs.readFileSync(out, "utf8")));

  if (argv.includes("--update")) {
    const entries = [...counts]
      .map(([key, count]) => {
        const [file, id, message] = key.split("\t");
        return { file, id, message, count };
      })
      .sort((a, b) => keyOf(a).localeCompare(keyOf(b)));
    fs.writeFileSync(baselinePath, JSON.stringify(entries, null, 2) + "\n");
    const total = entries.reduce((sum, entry) => sum + entry.count, 0);
    console.log(`qmllint: baseline rewritten (${total} warning(s), ${entries.length} kinds)`);
    return 0;
  }

  const known = new Map();
  for (const entry of JSON.parse(fs.readFileSync(baselinePath, "utf8"))) {
    known.set(keyOf(entry), entry.count);
  }
  const fatal = [...counts.keys()].filter((key) =>
    FATAL.some((pattern) => pattern.test(key.split("\t")[2]))
  );
  const added = [];
  for (const [key, count] of counts) {
    if (fatal.includes(key)) continue;
    const extra = count - (known.get(key) || 0);
    if (extra > 0) added.push([key, extra]);
  }
  let fixed = 0;
  for (const [key, count] of known) fixed += Math.max(0, count - (counts.get(key) || 0));

  for (const [key, extra] of added) {
    const [, id, message] = key.split("\t");
    console.error(`new qmllint warning (${id}) x${extra}: ${message}`);
    console.error(`  at ${where.get(key).join(", ")}`);
  }
  for (const key of fatal) {
    const [, id, message] = key.split("\t");
    console.error(`fatal qmllint warning (${id}): ${message}`);
    console.error(`  at ${where.get(key).join(", ")}`);
    console.error(
      "  a binding to a property that does not exist fails the document at " +
        "load: fix the binding or add the property, never baseline it"
    );
  }
  if (fixed > 0) {
    console.log(
      `qmllint: ${fixed} known warning(s) gone; shrink the baseline with ` +
        "`mise run qml:lint:baseline`"
    );
  }
  if (added.length > 0 || fatal.length > 0) {
    console.error(
      "qmllint: fix the new warning(s); only a warning that cannot be fixed " +
        "belongs in tools/qml/qmllint-baseline.json (mise run qml:lint:baseline)"
    );
    return 1;
  }
  const total = [...counts.values()].reduce((a, b) => a + b, 0);
  console.log(`qmllint: ok, no new warning (${total} known)`);
  return 0;
}

process.exitCode = main(process.argv.slice(2));
