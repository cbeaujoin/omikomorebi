// Runs the QML conformance surface against the vendored bundle.
//
// The bundle only has to work in one engine — Qt's — so a Node test would prove
// the wrong thing: Node has the built-ins and the syntax Qt lacks. This spawns
// a real (offscreen) quickshell, lets shell.qml drive createSurface →
// updateComponents → binding → template → field write → action → rejection, and
// reads its verdict from the log.
//
//   node conformance.js            # pass/fail
//   node conformance.js --keep     # keep the temp config and print its path

import { spawn } from "node:child_process";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
// The runner may live in the build cache; the checkout is wherever --repo says.
const repoArg = process.argv.indexOf("--repo");
const ROOT = resolve(
  repoArg > 0 && process.argv[repoArg + 1] ? process.argv[repoArg + 1]
    : process.env.A2UI_REPO || join(HERE, "..", "..", ".."),
);
const KEEP = process.argv.includes("--keep");
const TIMEOUT = 60000;

const work = mkdtempSync(join(tmpdir(), "omikomorebi-a2ui-"));
const config = join(work, "shell.qml");

mkdirSync(join(work, "vendor", "a2ui"), { recursive: true });
mkdirSync(join(work, "qml", "plugins", "cards"), { recursive: true });

// The layout matters: A2uiEngine imports ../../../vendor/a2ui/a2ui.js, so the
// temp config mirrors the plugin root instead of copying paths around.
cpSync(join(ROOT, "vendor", "a2ui", "a2ui.js"), join(work, "vendor", "a2ui", "a2ui.js"));
for (const file of ["A2uiEngine.js", "A2uiSurface.qml", "A2uiNode.qml"]) {
  cpSync(join(ROOT, "qml", "plugins", "cards", file),
         join(work, "qml", "plugins", "cards", file));
}
cpSync(join(HERE, "conformance", "shell.qml"), config);

const shell = process.env.QUICKSHELL || "quickshell";
const child = spawn(shell, ["-p", config], {
  env: { ...process.env, QT_QPA_PLATFORM: "offscreen", QS_LOG: "warn" },
  stdio: ["ignore", "pipe", "pipe"],
});

let output = "";
let settled = false;

function collect(chunk) {
  output += chunk;
  // quickshell keeps running after the surface has decided (Qt.exit() has no
  // receiver in a ShellRoot), so the verdict ends the run, not the process.
  if (!settled && /CONFORMANCE (OK|FAIL)/.test(output)) settle();
}

child.stdout.on("data", collect);
child.stderr.on("data", collect);

const timer = setTimeout(() => child.kill("SIGKILL"), TIMEOUT);

function finish(code, message) {
  clearTimeout(timer);
  const clean = output.replace(/\x1b\[[0-9;]*m/g, "");
  if (code !== 0) {
    console.error(message);
    const lines = clean.trim().split("\n").slice(-25).join("\n");
    if (lines) console.error(lines);
  }
  if (KEEP) console.error("kept: " + work);
  else rmSync(work, { recursive: true, force: true });
  process.exit(code);
}

child.on("error", (error) => finish(1, `a2ui: cannot run ${shell}: ${error.message}`));

function settle() {
  if (settled) return;
  settled = true;
  child.kill("SIGKILL");
  const clean = output.replace(/\x1b\[[0-9;]*m/g, "");
  if (clean.includes("CONFORMANCE OK")) {
    console.log("a2ui: conformance ok (surface, binding, template, field, action, rejection)");
    finish(0, "");
    return;
  }
  const fail = /CONFORMANCE FAIL (.*)/.exec(clean);
  finish(1, "a2ui: conformance failed" + (fail ? ": " + fail[1] : " (no verdict)"));
}

child.on("exit", () => {
  if (!settled) {
    settled = true;
    finish(1, "a2ui: quickshell exited without a verdict");
  }
});
