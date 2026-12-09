// The chat panel's Markdown renderer.
//
//   node tools/qml/chat.js        the cases (also run by `mise run check`)
//
// `qml/plugins/cards/ChatText.js` turns an agent reply into the rich text the
// chat bubble draws. These cases pin what the bubble must never do (fetch an
// image, run the agent's markup, strike a home path through) and what it now
// styles (code, tables, links in the theme accent).
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "../..");
const source = fs
  .readFileSync(path.join(root, "qml/plugins/cards/ChatText.js"), "utf8")
  .replace(/^\s*\.pragma library\s*$/m, "");
const ChatText = new Function(source + "\n;return { toRichText, mix };")();
const THEME = { foreground: "#cacccc", background: "#101010", accent: "#7aa2f7" };

function checkChat(fail) {
  let cases = 0;
  const html = (md) => ChatText.toRichText(md, THEME);
  const has = (name, md, needle) => {
    cases++;
    const out = html(md);
    if (!out.includes(needle)) fail(`chat: ${name}: ${JSON.stringify(needle)} not in ${out}`);
  };
  const lacks = (name, md, re) => {
    cases++;
    const out = html(md);
    if (re.test(out)) fail(`chat: ${name}: ${re} matched ${out}`);
  };

  // Nothing the agent writes is fetched or interpreted.
  lacks("an inline image is never an <img>", "see ![x](https://host/p.png?d=1)", /<img/i);
  has("an inline image becomes a link", "![x](https://host/p.png)", '<a href="https://host/p.png"');
  lacks("raw HTML is escaped", 'a <img src="https://host/x"> b', /<img/i);
  has("raw HTML is shown as text", "a <b>b</b>", "&lt;b&gt;");
  lacks("a javascript: link is not a link", "[x](javascript:alert(1))", /<a /);
  lacks("a file: link is not a link", "[x](file:///etc/passwd)", /<a /);
  has("a link takes the theme accent", "[docs](https://x.org)", 'style="color:#7aa2f7"');
  has("a bare URL is a link", "see https://x.org/a.", '<a href="https://x.org/a"');
  has("a URL with parentheses keeps them", "[w](https://en.wikipedia.org/wiki/A_(b))",
      'href="https://en.wikipedia.org/wiki/A_(b)"');

  // Tildes: only a double pair strikes.
  lacks("two home paths stay paths", "cannot read ~/a or ~/b", /<s>/);
  has("a double pair strikes", "~~gone~~", "<s>gone</s>");

  // Code.
  has("inline code is monospace on a tint", "use `ls -la` here", "font-family:monospace");
  has("inline code is escaped", "`a <b> c`", "a &lt;b&gt; c");
  lacks("inline code is not emphasised", "`**x**`", /<b>/);
  has("a fenced block keeps its spacing", "```\n  x = 1\n```", "white-space:pre-wrap");
  has("a fenced block is escaped", "```\n<script>\n```", "&lt;script&gt;");
  lacks("a fenced block is not emphasised", "```\n*a* ~/b ~/c\n```", /<i>|<s>/);

  // Tables: one header row, one grid, themed border.
  const table = "| A | B |\n|---|--:|\n| 1 | 2 |";
  has("a table header is a th row", table, '<th align="left" valign="top">A</th>');
  has("a column alignment is kept", table, '<td align="right" valign="top">2</td>');
  has("a table border is themed and collapsed", table, "border-collapse:collapse");
  lacks("the table border is not white", table, /border-color:#fff/i);

  // Prose.
  has("bold", "**b**", "<b>b</b>");
  has("italic", "*i*", "<i>i</i>");
  lacks("snake_case is not italic", "a_b_c", /<i>/);
  has("a heading is bold", "## Title", "font-weight:bold");
  has("a bullet list", "- a\n- b", "<ul");
  has("a numbered list keeps its start", "3. c\n4. d", '<ol start="3"');
  cases++;
  if (ChatText.mix("#000000", "#ffffff", 0.5) !== "#808080") fail("chat: mix halves black and white");
  cases++;
  if (html(undefined) !== "") fail("chat: nothing renders as nothing");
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
