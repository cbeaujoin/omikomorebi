pragma ComponentBehavior: Bound
import QtQuick


// One language table, two vocabularies: the ears take voxtype's code, the
// mouth takes the reply language's display name. Both cards use this picker.
Column {
  id: host
  property var dialect: null
  // "reply" patches `language` with a display name; "hearing" patches
  // `listen.language` with a two-letter code.
  property string mode: "reply"
  property bool openDown: false
  width: parent.width
  spacing: host.dialect.rowGap

  readonly property var languages: [
    { code: "en", name: "English" },
    { code: "fr", name: "Français" },
    { code: "de", name: "Deutsch" },
    { code: "es", name: "Español" },
    { code: "it", name: "Italiano" },
    { code: "pt", name: "Português" },
    { code: "nl", name: "Nederlands" },
    { code: "pl", name: "Polski" },
    { code: "sv", name: "Svenska" },
    { code: "da", name: "Dansk" },
    { code: "fi", name: "Suomi" },
    { code: "no", name: "Norsk" },
    { code: "tr", name: "Türkçe" },
    { code: "ru", name: "Русский" },
    { code: "uk", name: "Українська" },
    { code: "ar", name: "العربية" },
    { code: "hi", name: "हिन्दी" },
    { code: "zh", name: "中文" },
    { code: "ja", name: "日本語" },
    { code: "ko", name: "한국어" }
  ]

  readonly property string path: mode === "reply" ? "language" : "listen.language"
  readonly property string value: String(host.dialect.cfg(path, ""))

  function options() {
    var out = mode === "reply"
      ? [{ id: "", text: "Match the user" }]
      : [{ id: "", text: "Auto (voxtype's default)" }]
    for (let i = 0; i < languages.length; i++) {
      const lang = languages[i]
      out.push(mode === "reply"
        ? { id: lang.name, text: lang.name }
        : { id: lang.code, text: lang.name + "  (" + lang.code + ")" })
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
    onActivated: function (i) {
      var list = host.options()
      if (i < 0 || i >= list.length) return
      host.dialect.patch(host.dialect.nested(host.path, String(list[i].id)))
    }
  }
}
