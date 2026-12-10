pragma ComponentBehavior: Bound
import QtQuick


// Skills and Mocchi rows from Settings → Agent.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap
  // Following the terminal this row opens: Omarchy's trust and enable questions
  // can only be answered there, so the row asks the daemon for the rows again
  // until the pack's checkout lands and links it without a second click.
  property bool waiting: false
  property int ticks: 0
  readonly property int waitTicks: 90

  function mocchiRow() {
    const rows = host.dialect.skills || []
    for (let i = 0; i < rows.length; i++) {
      if (String(rows[i].id) === "mocchi") return rows[i]
    }
    return null
  }
  function startWait() {
    host.ticks = 0
    host.waiting = true
    host.dialect.skillsBusy = true
  }
  function stopWait() {
    host.waiting = false
    host.dialect.skillsBusy = false
  }
  // Installed ends the wait, linked or not: a failing link is reported once by
  // the row's own button instead of being retried every two seconds.
  function follow() {
    if (!host.waiting) return
    const row = host.mocchiRow()
    if (!row || row.installed !== true) return
    if (row.linked !== true) host.dialect.skillsLinkRequested("mocchi")
    host.stopWait()
  }

  Connections {
    target: host.dialect
    function onSkillsChanged() { host.follow() }
  }

  Timer {
    interval: 2000
    repeat: true
    running: host.waiting
    onTriggered: {
      if (host.ticks >= host.waitTicks) {
        host.stopWait()
        return
      }
      host.ticks += 1
      host.dialect.skillsRequested()
    }
  }
        Flow {
          width: parent.width
          spacing: 6
          ChoiceBtn { dialect: host.dialect; 
            label: "auto"
            active: host.dialect.cfg("skills", "off") !== "off"
            onClicked: host.dialect.patch(host.dialect.nested("skills", "auto"))
          }
          ChoiceBtn { dialect: host.dialect; 
            label: "off"
            active: host.dialect.cfg("skills", "off") === "off"
            onClicked: host.dialect.patch(host.dialect.nested("skills", "off"))
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Auto links the plugin\u2019s own skill and any installed pack into ~/.agents/skills, where OpenCode and other agents look. Nothing is copied; a removed plugin\u2019s link heals on the next start. Off leaves that directory alone."
        }
        Repeater {
          model: host.dialect.skills
          delegate: Column {
            id: skillRow
            required property var modelData
            width: parent.width
            spacing: 2

            Row {
              spacing: 6
              Text {
                anchors.verticalCenter: parent.verticalCenter
                text: String(skillRow.modelData.label || skillRow.modelData.id)
                color: host.dialect.foreground
                font.family: host.dialect.fontFamily
                font.pixelSize: host.dialect.fontPx(11)
                font.bold: true
              }
              Text {
                anchors.verticalCenter: parent.verticalCenter
                text: host.dialect.skillState(skillRow.modelData)
                color: skillRow.modelData.linked
                  ? host.dialect.accent
                  : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
                font.family: host.dialect.fontFamily
                font.pixelSize: host.dialect.fontPx(10)
              }
              ChoiceBtn { dialect: host.dialect; 
                label: "link"
                visible: skillRow.modelData.managed === true
                         && skillRow.modelData.installed === true
                         && skillRow.modelData.linked !== true
                         && !host.waiting
                enabled: !host.dialect.skillsBusy
                tip: host.dialect.skillsBusy
                  ? "A skill install or link change is in progress; wait for it to finish."
                  : ""
                onClicked: host.dialect.skillsLinkRequested(String(skillRow.modelData.id))
              }
              ChoiceBtn { dialect: host.dialect; 
                label: "unlink"
                visible: skillRow.modelData.managed === true
                         && skillRow.modelData.linked === true
                enabled: !host.dialect.skillsBusy
                tip: host.dialect.skillsBusy
                  ? "A skill install or link change is in progress; wait for it to finish."
                  : ""
                onClicked: host.dialect.skillsUnlinkRequested(String(skillRow.modelData.id))
              }
              ChoiceBtn { dialect: host.dialect; 
                label: "install"
                visible: String(skillRow.modelData.id) === "mocchi"
                         && skillRow.modelData.installed !== true
                         && !host.waiting
                enabled: !host.dialect.skillsBusy
                tip: host.dialect.skillsBusy
                  ? "A skill install or link change is in progress; wait for it to finish."
                  : ""
                onClicked: {
                  host.startWait()
                  host.dialect.skillsInstallRequested()
                }
              }
            }
            Text {
              width: parent.width
              wrapMode: Text.WordWrap
              color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
              font.family: host.dialect.fontFamily
              font.pixelSize: host.dialect.fontPx(10)
              text: String(skillRow.modelData.note || "")
            }
            Text {
              width: parent.width
              wrapMode: Text.WordWrap
              color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
              font.family: host.dialect.fontFamily
              font.pixelSize: host.dialect.fontPx(10)
              visible: host.waiting && String(skillRow.modelData.id) === "mocchi"
              text: "Waiting for the terminal: Omarchy asks there whether to trust "
                    + "the repository and whether to enable the bar icon. The skill "
                    + "links here as soon as the files land."
            }
          }
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          visible: host.dialect.skillsBusy
          text: "working\u2026"
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: host.dialect.skillsFailed
            ? host.dialect.urgent
            : Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          visible: host.dialect.skillsNotice !== "" && !host.dialect.skillsBusy
          text: host.dialect.skillsNotice
        }
        Text {
          width: parent.width
          wrapMode: Text.WordWrap
          color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
          font.family: host.dialect.fontFamily
          font.pixelSize: host.dialect.fontPx(10)
          text: "Mocchi\u2019s triage skill is an optional pack: a \"my computer is doing X\" workflow from the Omarchy community. Install downloads the plugin without adding its bar icon (\u201cfiles only\u201d); omarchy plugin update keeps it current, and unlink removes only the skill link."
        }}
