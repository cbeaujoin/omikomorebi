.pragma library

// The language table shared by Settings and the wizard. `key` is what a typed
// letter matches, so a Latin key can find a non-Latin row ("r" -> Русский via
// `ru`). English leads; the remaining Latin names are alphabetical; non-Latin
// scripts come last, also alphabetical by their Latin key.

var languages = [
  { code: "en", name: "English", key: "English", script: "latin" },
  { code: "da", name: "Dansk", key: "Danish", script: "latin" },
  { code: "de", name: "Deutsch", key: "German", script: "latin" },
  { code: "es", name: "Español", key: "Spanish", script: "latin" },
  { code: "fi", name: "Suomi", key: "Finnish", script: "latin" },
  { code: "fr", name: "Français", key: "French", script: "latin" },
  { code: "it", name: "Italiano", key: "Italian", script: "latin" },
  { code: "nl", name: "Nederlands", key: "Dutch", script: "latin" },
  { code: "no", name: "Norsk", key: "Norwegian", script: "latin" },
  { code: "pl", name: "Polski", key: "Polish", script: "latin" },
  { code: "pt", name: "Português", key: "Portuguese", script: "latin" },
  { code: "sv", name: "Svenska", key: "Swedish", script: "latin" },
  { code: "tr", name: "Türkçe", key: "Turkish", script: "latin" },
  { code: "ar", name: "العربية", key: "Arabic", script: "other" },
  { code: "zh", name: "中文", key: "Chinese", script: "other" },
  { code: "hi", name: "हिन्दी", key: "Hindi", script: "other" },
  { code: "ja", name: "日本語", key: "Japanese", script: "other" },
  { code: "ko", name: "한국어", key: "Korean", script: "other" },
  { code: "ru", name: "Русский", key: "Russian", script: "other" },
  { code: "uk", name: "Українська", key: "Ukrainian", script: "other" }
];

function compare(a, b) {
  if (a.code === "en") return -1
  if (b.code === "en") return 1
  if (a.script !== b.script) return a.script === "latin" ? -1 : 1
  var left = String(a.key || a.name).toLowerCase()
  var right = String(b.key || b.name).toLowerCase()
  return left < right ? -1 : (left > right ? 1 : 0)
}

function sorted() {
  return languages.slice().sort(compare)
}

function searchKey(lang) {
  return String(lang.key || "") + " " + String(lang.name) + " " + String(lang.code)
}

// voxtype's schema owns the codes: SenseVoice has `yue`, Cohere has `hi`, and
// an open enum can carry a custom hint. The display name still comes from this
// table when we know the code; unknown codes fall back to themselves.
function option(code) {
  var wanted = String(code || "").toLowerCase()
  for (var i = 0; i < languages.length; i++)
    if (languages[i].code.toLowerCase() === wanted) return languages[i]
  var name = String(code || "")
  return {
    code: name,
    name: name,
    key: name,
    script: /[^\x00-\x7F]/.test(name) ? "other" : "latin"
  }
}

function display(code) {
  return option(code).name
}

function sortedCodes(codes) {
  var out = []
  for (var i = 0; i < codes.length; i++) {
    var row = option(codes[i])
    if (out.indexOf(row) < 0) out.push(row)
  }
  return out.sort(compare)
}

if (typeof module !== "undefined")
  module.exports = {
    languages: languages,
    compare: compare,
    sorted: sorted,
    searchKey: searchKey,
    option: option,
    display: display,
    sortedCodes: sortedCodes
  };
