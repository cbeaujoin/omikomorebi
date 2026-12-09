// The chat panel's text shaping.
//
//   node tools/qml/chat.js        the cases (also run by `mise run check`)
//
// `qml/plugins/cards/ChatText.js` is what ChatCard runs on an agent reply
// before Qt's Markdown importer sees it. Two traps are checked here: an image
// there is a network fetch with no click, so every image form must come out as
// something Qt only draws; and Qt's GitHub dialect strikes through a single
// tilde pair, so a lone `~` (a home path) must come out escaped while code
// and a real `~~pair~~` stay as written.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/cards/ChatText.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const ChatText = new Function(source + "\n;return { inertImages, plainTildes, markdown };")();

function checkChat(fail) {
  let cases = 0;
  const noImage = (name, input) => {
    cases++;
    const out = ChatText.inertImages(input);
    if (/!\[/.test(out)) fail(`chat: ${name}: an image survived: ${JSON.stringify(out)}`);
  };
  const eq = (name, got, want) => {
    cases++;
    if (got !== want) fail(`chat: ${name}: expected ${JSON.stringify(want)}, got ${JSON.stringify(got)}`);
  };

  noImage("an inline image", "see ![x](https://host/p.png?d=secret)");
  noImage("a reference image", "![x][r]\n\n[r]: https://host/p.png");
  noImage("an image inside a link", "[![x](https://host/p.png)](https://host)");
  noImage("two images on one line", "![a](u) ![b](v)");
  eq("a plain link is untouched", ChatText.inertImages("[docs](https://x)"), "[docs](https://x)");
  eq("plain text is untouched", ChatText.inertImages("Wow! [sic]"), "Wow! [sic]");
  eq("nothing becomes empty", ChatText.inertImages(undefined), "");

  const t = ChatText.plainTildes;

  eq("two home paths stay paths", t("cannot read ~/a or ~/b"), "cannot read \\~/a or \\~/b");
  eq("a double-tilde pair still strikes", t("~~gone~~ but ~/x"), "~~gone~~ but \\~/x");
  eq("a code span is left alone", t("`~/a` and ~/b"), "`~/a` and \\~/b");
  eq("a fenced block is left alone", t("```\n~/a ~/b\n```\nafter ~/c"),
     "```\n~/a ~/b\n```\nafter \\~/c");
  eq("a tilde fence is a fence", t("~~~\n~/a\n~~~"), "~~~\n~/a\n~~~");
  eq("an escaped tilde is not escaped twice", t("already \\~ here"), "already \\~ here");
  eq("nothing becomes empty", t(undefined), "");

  // The transform ChatCard actually runs applies both.
  noImage("an image after a home path", ChatText.markdown("~/a ![x](https://h/p.png)"));
  eq("a home path survives the transform", ChatText.markdown("~/a"),
     "\\~/a");
  return cases;
}

if (require.main === module) {
  let failed = 0;
  const cases = checkChat((message) => {
    failed++;
    console.log(`FAIL ${message}`);
  });
  if (failed) process.exit(1);
  console.log(`ok: ${cases} chat case(s)`);
}

module.exports = { checkChat, ChatText };
