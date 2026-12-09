.pragma library

// What the chat panel does to agent text before Qt renders it as Markdown.
//
// Two traps, both in the text an agent writes back:
//
// * Qt's Markdown importer fetches an image the moment the text is laid out:
//   `![x](https://host/?d=…)` in a reply is an HTTP GET from inside the
//   shell, with no click and no permission rule in the way. A prompt-injected
//   page the agent read only has to ask for such an image to get a beacon
//   carrying whatever the model put in the URL. Images are therefore made
//   inert: a zero-width space between `!` and `[` turns the image into an
//   ordinary link (shown, never fetched), and stays invisible inside a code
//   span. Copy still uses the raw text.
// * Qt's Markdown is the GitHub dialect, where a *single* tilde pair already
//   strikes text through: "cannot read ~/a or ~/b" lost "/a or " under a
//   line. Agents write home paths all the time, so a lone `~` is escaped; a
//   `~~pair~~` is still strikethrough, and code spans and fenced blocks are
//   left exactly as written (an escape there would show its backslash).

function inertImages(text) {
  return String(text === undefined || text === null ? "" : text)
    .replace(/!\[/g, "!\u200B[")
}

function plainTildes(text) {
  var lines = String(text === undefined || text === null ? "" : text).split("\n")
  var fence = ""
  for (var i = 0; i < lines.length; i++) {
    var opener = /^ {0,3}(`{3,}|~{3,})/.exec(lines[i])
    if (fence !== "") {
      if (opener && opener[1].charAt(0) === fence.charAt(0)
          && opener[1].length >= fence.length) fence = ""
      continue
    }
    if (opener) {
      fence = opener[1]
      continue
    }
    // Outside code spans only: the odd pieces of this split are the spans.
    var parts = lines[i].split(/(`+[^`]*`+)/)
    for (var p = 0; p < parts.length; p += 2) {
      parts[p] = parts[p].replace(/~+/g, function (run, at, whole) {
        if (run.length !== 1 || (at > 0 && whole.charAt(at - 1) === "\\")) return run
        return "\\~"
      })
    }
    lines[i] = parts.join("")
  }
  return lines.join("\n")
}

// The one transform the chat panel applies to an agent reply before Markdown.
function markdown(text) {
  return inertImages(plainTildes(text))
}
