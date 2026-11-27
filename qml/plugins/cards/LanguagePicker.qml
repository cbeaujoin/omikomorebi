pragma ComponentBehavior: Bound
import "Languages.js" as Languages
import QtQuick


// One language table, two vocabularies: the ears take the active voxtype
// engine's code, the mouth takes the reply language's display name. Both cards
// use this picker.
Column {
  id: host
  property var dialect: null
  // "reply" patches `language` with a display name; "hearing" patches
  // `listen.language` with the code of the engine voxtype is using.
  property string mode: "reply"
  // The shared Picker flips this when the list does not fit; callers should
  // not hard-code a side here, or the wizard's page can hang off the frame.
  property bool openDown: true
  width: parent.width
  spacing: host.dialect.rowGap

  readonly property string path: mode === "reply" ? "language" : "listen.language"
  readonly property string value: String(host.dialect.cfg(path, ""))
  readonly property var engineInfo: host.dialect.voxtypeLanguage || ({})

  function hearingOptions() {
    var info = host.engineInfo
    var codes = []
    var raw = info.choices || []
    for (let i = 0; i < raw.length; i++) {
      const code = String(raw[i] || "").trim()
      // Empty already means "voxtype's default", so the schema's explicit
      // `auto` would be a duplicate row.
      if (code && code.toLowerCase() !== "auto" && codes.indexOf(code) < 0)
        codes.push(code)
    }
    if (!codes.length) {
      // voxtype missing or a closed engine with no choices: keep the old
      // hand-curated list so the picker is still useful.
      var fallback = Languages.sorted()
      for (let i = 0; i < fallback.length; i++) codes.push(fallback[i].code)
    }
    var rows = Languages.sortedCodes(codes)
    var out = [{ id: "", text: "Auto (voxtype's default)", key: "auto default" }]
    for (let i = 0; i < rows.length; i++) {
      const lang = rows[i]
      out.push({ id: lang.code, text: lang.name + "  (" + lang.code + ")",
                 key: Languages.searchKey(lang), code: lang.code })
    }
    // An open schema may already hold a hint we do not list (e.g. `en,fr`).
    // Keep it selectable instead of silently showing Auto and losing it.
    if (info.open === true && value && value.toLowerCase() !== "auto") {
      var known = false
      for (let i = 0; i < out.length; i++)
        if (String(out[i].id) === value) known = true
      if (!known) {
        const custom = Languages.option(value)
        out.push({ id: value,
                   text: custom.name + "  (" + value + ")",
                   key: Languages.searchKey(custom), code: value })
      }
    }
    return out
  }

  function options() {
    if (mode === "hearing") return host.hearingOptions()
    var out = [{ id: "", text: "Match the user", key: "match user auto" }]
    var list = Languages.sorted()
    for (let i = 0; i < list.length; i++) {
      const lang = list[i]
      out.push({ id: lang.name, text: lang.name,
                 key: Languages.searchKey(lang), code: lang.code })
    }
    return out
  }

  function index() {
    var list = options()
    for (let i = 0; i < list.length; i++)
      if (String(list[i].id) === value) return i
    return 0
  }

  Picker {
    dialect: host.dialect
    width: parent.width
    options: host.options()
    currentIndex: host.index()
    openDown: host.openDown
    tip: host.mode === "hearing" && host.engineInfo.open === true
      ? "Click to open; type a letter to jump. A custom hint from voxtype stays listed."
      : "Click to open; type a letter to jump to a language."
    onActivated: function (i) {
      var list = host.options()
      if (i < 0 || i >= list.length) return
      host.dialect.patch(host.dialect.nested(host.path, String(list[i].id)))
    }
  }
}
