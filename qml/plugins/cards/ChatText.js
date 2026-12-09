.pragma library

// The chat panel's Markdown, rendered to the rich-text subset Qt's Text draws.
//
// Text.MarkdownText left code, tables and links unstyled and could not be
// themed: inline `code` and fenced blocks got no background, a table's
// header row sat on two baselines inside white borders, a single ~tilde~ pair
// struck home paths through, links were pure #0000ff (the importer ignores
// linkColor and the item palette), and an image in a reply was fetched as
// soon as it was drawn. This file turns the reply into Text.RichText itself,
// so every one of those is ours to draw:
//
// - everything the agent wrote is HTML-escaped first: no tag it writes is
//   ever interpreted, so no <img> exists for Qt to fetch;
// - an image becomes a link to it (shown, never loaded);
// - only http(s) and mailto links are links; anything else stays text;
// - strikethrough is the `~~pair~~` only.
//
// It covers what agents write in a chat bubble (paragraphs, headings, lists,
// quotes, code, tables, rules, emphasis, links). Anything else is shown as
// the escaped text it is, which is still readable.

// Colours come in as "#rrggbb" strings from the card's theme properties.
function hex(c) {
  var s = String(c)
  if (/^#[0-9a-fA-F]{8}$/.test(s)) return "#" + s.slice(3) // Qt's #aarrggbb
  return /^#[0-9a-fA-F]{6}$/.test(s) ? s : "#808080"
}

// `amount` of `over` laid on `base`, as #rrggbb: Qt's rich text has no alpha
// for backgrounds and borders, so the tints are mixed here.
function mix(base, over, amount) {
  var a = hex(base), b = hex(over), out = "#"
  for (var i = 1; i < 7; i += 2) {
    var v = Math.round(parseInt(a.substr(i, 2), 16) * (1 - amount)
                       + parseInt(b.substr(i, 2), 16) * amount)
    out += (v < 16 ? "0" : "") + v.toString(16)
  }
  return out
}

function escapeHtml(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
                  .replace(/>/g, "&gt;").replace(/"/g, "&quot;")
}

function safeUrl(url) {
  var u = String(url).trim()
  return /^(https?:\/\/|mailto:)/i.test(u) ? u : ""
}

// Inline spans: code first (its content is literal), then links and images,
// then emphasis on what is left. Code and finished links are parked behind
// placeholders so the later passes cannot reach inside them.
function inline(text, theme) {
  var parked = []
  var open = String.fromCharCode(1), close = String.fromCharCode(2)
  function park(html) {
    parked.push(html)
    return open + (parked.length - 1) + close
  }
  var s = String(text)

  // Backslash escapes: the character is shown as itself.
  s = s.replace(/\\([\\`*_~\[\]()#+\-.!|>{}])/g, function (m, ch) {
    return park(escapeHtml(ch))
  })
  s = s.replace(/(`+)([^`]|[^`][\s\S]*?[^`])\1(?!`)/g, function (m, ticks, body) {
    var code = body.replace(/^ (.*) $/, "$1")
    return park('<span style="font-family:monospace; background-color:' + theme.codeBg
                + '; color:' + theme.codeFg + '">&nbsp;' + escapeHtml(code) + '&nbsp;</span>')
  })
  // An image is a link to the picture, never the picture: Qt would fetch it.
  s = s.replace(/!\[([^\]]*)\]\(\s*<?((?:[^()\s<>]|\([^()\s]*\))+)>?(?:\s+"[^"]*")?\s*\)/g, function (m, alt, url) {
    var href = safeUrl(url)
    var label = escapeHtml(alt !== "" ? alt : "image")
    return href === "" ? park(label) : park('<a href="' + escapeHtml(href) + '"' + theme.linkStyle + '>' + label + '</a>')
  })
  s = s.replace(/\[([^\]]+)\]\(\s*<?((?:[^()\s<>]|\([^()\s]*\))+)>?(?:\s+"[^"]*")?\s*\)/g, function (m, label, url) {
    var href = safeUrl(url)
    var shown = inlineEmphasis(escapeHtml(label))
    return href === "" ? park(shown) : park('<a href="' + escapeHtml(href) + '"' + theme.linkStyle + '>' + shown + '</a>')
  })
  s = s.replace(/<((?:https?:\/\/|mailto:)[^\s<>]+)>/gi, function (m, url) {
    return park('<a href="' + escapeHtml(url) + '"' + theme.linkStyle + '>' + escapeHtml(url) + '</a>')
  })
  s = s.replace(/(^|[\s(])(https?:\/\/[^\s<>()]*[^\s<>().,;:!?'"])/g, function (m, lead, url) {
    return lead + park('<a href="' + escapeHtml(url) + '"' + theme.linkStyle + '>' + escapeHtml(url) + '</a>')
  })

  s = inlineEmphasis(escapeHtml(s))
  var restore = new RegExp(open + "(\\d+)" + close, "g")
  for (var guard = 0; guard < 4 && restore.test(s); guard++) {
    restore.lastIndex = 0
    s = s.replace(restore, function (m, n) { return parked[Number(n)] })
  }
  return s
}

function inlineEmphasis(s) {
  return s
    .replace(/\*\*(?=\S)([\s\S]*?\S)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^\w])__(?=\S)([\s\S]*?\S)__(?!\w)/g, "$1<b>$2</b>")
    .replace(/\*(?=[^\s*])([^*]*?[^\s*])\*/g, "<i>$1</i>")
    .replace(/(^|[^\w])_(?=[^\s_])([^_]*?[^\s_])_(?!\w)/g, "$1<i>$2</i>")
    .replace(/~~(?=\S)([\s\S]*?\S)~~/g, "<s>$1</s>")
}

function splitRow(line) {
  var s = line.trim()
  if (s.charAt(0) === "|") s = s.slice(1)
  if (s.charAt(s.length - 1) === "|" && s.charAt(s.length - 2) !== "\\") s = s.slice(0, -1)
  var cells = [], cell = ""
  for (var i = 0; i < s.length; i++) {
    var ch = s.charAt(i)
    if (ch === "\\" && s.charAt(i + 1) === "|") { cell += "|"; i++; continue }
    if (ch === "|") { cells.push(cell.trim()); cell = ""; continue }
    cell += ch
  }
  cells.push(cell.trim())
  return cells
}

function isTableRule(line) {
  return /^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$/.test(line) && line.indexOf("-") >= 0
}

function table(head, rule, rows, theme) {
  var aligns = splitRow(rule).map(function (c) {
    var l = c.charAt(0) === ":", r = c.charAt(c.length - 1) === ":"
    return l && r ? "center" : (r ? "right" : "left")
  })
  // cellspacing 0 + a border colour keeps one thin themed grid; th and td
  // share valign, so the header row sits on one baseline.
  var html = '<table cellspacing="0" cellpadding="4" border="1" style="border-color:'
             + theme.rule + '; border-style:solid; border-collapse:collapse; margin-top:2px; margin-bottom:2px">'
  function row(cells, tag) {
    var out = "<tr>"
    for (var i = 0; i < aligns.length; i++) {
      out += "<" + tag + ' align="' + aligns[i] + '" valign="top">'
             + inline(cells[i] !== undefined ? cells[i] : "", theme) + "</" + tag + ">"
    }
    return out + "</tr>"
  }
  html += row(splitRow(head), "th")
  for (var r = 0; r < rows.length; r++) html += row(splitRow(rows[r]), "td")
  return html + "</table>"
}

function codeBlock(lines, theme) {
  // One-cell table: the only block in Qt's rich text that takes a padded
  // background. pre-wrap keeps the agent's spacing but wraps a long line
  // inside the bubble instead of drawing past it.
  return '<table width="100%" cellspacing="0" cellpadding="6" bgcolor="' + theme.codeBg
       + '" style="margin-top:2px; margin-bottom:2px"><tr><td>'
       + '<p style="font-family:monospace; white-space:pre-wrap; color:' + theme.codeFg + '">'
       + escapeHtml(lines.join("\n")) + "</p></td></tr></table>"
}

// theme: { foreground, background, accent } as "#rrggbb" strings (a QML
// colour's toString()).
function toRichText(markdown, theme) {
  var fg = hex(theme && theme.foreground), bg = hex(theme && theme.background)
  var t = {
    // Qt draws an anchor in the application palette's link colour (pure
    // #0000ff here) whatever Text.linkColor says, unless the tag has its own.
    linkStyle: ' style="color:' + hex(theme && theme.accent) + '"',
    codeBg: mix(bg, fg, 0.10),
    codeFg: fg,
    rule: mix(bg, fg, 0.28),
    muted: mix(bg, fg, 0.65)
  }
  var lines = String(markdown === undefined || markdown === null ? "" : markdown)
    .replace(/\r\n?/g, "\n").split("\n")
  var out = [], para = [], lists = []

  function flushPara() {
    if (para.length === 0) return
    var html = para.map(function (l, i) {
      // Two trailing spaces or a backslash is a hard break, as in Markdown.
      var hard = i < para.length - 1 && /( {2,}|\\)$/.test(l)
      return inline(l.replace(/( {2,}|\\)$/, "").trim(), t) + (hard ? "<br>" : "")
    }).join(" ")
    out.push("<p>" + html + "</p>")
    para = []
  }
  function closeLists(depth) {
    while (lists.length > depth) out.push("</li></" + lists.pop().tag + ">")
  }

  for (var i = 0; i < lines.length; i++) {
    var line = lines[i]
    var fence = /^ {0,3}(`{3,}|~{3,})/.exec(line)
    if (fence) {
      flushPara(); closeLists(0)
      var body = []
      for (i++; i < lines.length; i++) {
        var end = /^ {0,3}(`{3,}|~{3,})\s*$/.exec(lines[i])
        if (end && end[1].charAt(0) === fence[1].charAt(0) && end[1].length >= fence[1].length) break
        body.push(lines[i])
      }
      out.push(codeBlock(body, t))
      continue
    }
    if (/^\s*$/.test(line)) { flushPara(); continue }
    if (line.indexOf("|") >= 0 && i + 1 < lines.length && isTableRule(lines[i + 1])
        && splitRow(line).length === splitRow(lines[i + 1]).length) {
      flushPara(); closeLists(0)
      var rule = lines[i + 1], rows = []
      for (i += 2; i < lines.length && lines[i].indexOf("|") >= 0 && !/^\s*$/.test(lines[i]); i++)
        rows.push(lines[i])
      i--
      out.push(table(line, rule, rows, t))
      continue
    }
    var heading = /^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$/.exec(line)
    if (heading) {
      flushPara(); closeLists(0)
      var size = [15, 14, 13, 12, 12, 12][heading[1].length - 1]
      out.push('<p style="font-size:' + size + 'px; font-weight:bold">' + inline(heading[2], t) + "</p>")
      continue
    }
    if (/^ {0,3}([-*_])(\s*\1){2,}\s*$/.test(line)) {
      flushPara(); closeLists(0)
      out.push("<hr>")
      continue
    }
    var quote = /^ {0,3}>\s?(.*)$/.exec(line)
    if (quote) {
      flushPara(); closeLists(0)
      var quoted = [quote[1]]
      while (i + 1 < lines.length && /^ {0,3}>/.test(lines[i + 1]))
        quoted.push(lines[++i].replace(/^ {0,3}>\s?/, ""))
      out.push('<p style="margin-left:10px; color:' + t.muted + '"><i>'
               + quoted.map(function (q) { return inline(q, t) }).join("<br>") + "</i></p>")
      continue
    }
    var item = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/.exec(line)
    if (item) {
      flushPara()
      var depth = Math.floor(item[1].replace(/\t/g, "    ").length / 2) + 1
      var tag = /\d/.test(item[2]) ? "ol" : "ul"
      if (depth > lists.length + 1) depth = lists.length + 1
      closeLists(depth)
      if (lists.length === depth && lists[depth - 1].tag !== tag) closeLists(depth - 1)
      if (lists.length < depth) {
        var start = tag === "ol" ? ' start="' + parseInt(item[2], 10) + '"' : ""
        out.push("<" + tag + start + ' style="margin-top:0px; margin-bottom:0px">')
        lists.push({ tag: tag })
      } else {
        out.push("</li>")
      }
      out.push("<li>" + inline(item[3], t))
      continue
    }
    // A plain line right under a list item continues that item.
    if (lists.length > 0 && para.length === 0 && /^\s+\S/.test(line)) {
      out.push(" " + inline(line.trim(), t))
      continue
    }
    closeLists(0)
    para.push(line)
  }
  flushPara()
  closeLists(0)
  return out.join("")
}
