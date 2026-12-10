pragma ComponentBehavior: Bound
import QtQuick


// Where Omi sits: the placement modes, roaming (clock or cursor-steered),
// window follows — one row set in both cards. The follow block sits below the
// roaming block; the section labels anchor the Settings search index.

Column {
  id: host
  // A pure row set: the host card supplies the config dialect and the theme.
  property var dialect: null
  width: parent.width
  spacing: host.dialect.rowGap

  Flow {
    width: parent.width
    spacing: 6
    ChoiceBtn { dialect: host.dialect;
      label: "smart follow"
      active: host.dialect.placementMode === "smart_follow"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "smart_follow"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "window corners"
      active: host.dialect.placementMode === "window_corners"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "window_corners"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "window perimeter"
      active: host.dialect.placementMode === "window_perimeter"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "window_perimeter"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "screen corners"
      active: host.dialect.placementMode === "screen_corners"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "screen_corners"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "screen perimeter"
      active: host.dialect.placementMode === "screen_perimeter"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "screen_perimeter"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "whitespace"
      active: host.dialect.placementMode === "whitespace"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "whitespace"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "manual"
      active: host.dialect.placementMode === "free_placement"
      onClicked: host.dialect.patch(host.dialect.nested("position_mode", "free_placement"))
    }
  }
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: host.dialect.positionHelp
  }

  SectionLabel { dialect: host.dialect; text: "Roaming"; objectName: "sec-roaming" }
  Flow {
    visible: host.dialect.placementMode !== "smart_follow"
    width: parent.width
    spacing: 6
    ChoiceBtn { dialect: host.dialect;
      label: "off"
      active: String(host.dialect.cfg("motion_profile", "normal")) === "off"
      enabled: host.dialect.placementRoams(host.dialect.placementMode)
      tip: host.dialect.placementMode === "free_placement"
        ? "Manual: only you move him; there is no roaming clock."
        : "Smart follow is cursor-steered; see “Where it sits”."
      onClicked: host.dialect.patch(host.dialect.nested("motion_profile", "off"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "calm 60 s"
      active: String(host.dialect.cfg("motion_profile", "normal")) === "calm"
      enabled: host.dialect.placementRoams(host.dialect.placementMode)
      tip: host.dialect.placementMode === "free_placement"
        ? "Manual: only you move him; there is no roaming clock."
        : "Smart follow is cursor-steered; see “Where it sits”."
      onClicked: host.dialect.patch(host.dialect.nested("motion_profile", "calm"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "normal 20 s"
      active: String(host.dialect.cfg("motion_profile", "normal")) === "normal"
      enabled: host.dialect.placementRoams(host.dialect.placementMode)
      tip: host.dialect.placementMode === "free_placement"
        ? "Manual: only you move him; there is no roaming clock."
        : "Smart follow is cursor-steered; see “Where it sits”."
      onClicked: host.dialect.patch(host.dialect.nested("motion_profile", "normal"))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "energetic 8 s"
      active: String(host.dialect.cfg("motion_profile", "normal")) === "energetic"
      enabled: host.dialect.placementRoams(host.dialect.placementMode)
      tip: host.dialect.placementMode === "free_placement"
        ? "Manual: only you move him; there is no roaming clock."
        : "Smart follow is cursor-steered; see “Where it sits”."
      onClicked: host.dialect.patch(host.dialect.nested("motion_profile", "energetic"))
    }
  }
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    visible: host.dialect.placementRoams(host.dialect.placementMode)
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: host.dialect.moveHelp
  }
  // Smart follow has no clock and no roaming choice; its full rule is already
  // in "Where it sits" above, so this section only points back to it. Manual
  // gets its own one-liner. One note for both: a second copy above the
  // buttons printed the smart-follow line twice.
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    visible: !host.dialect.placementRoams(host.dialect.placementMode)
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.55)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: host.dialect.placementMode === "smart_follow"
      ? "Cursor-steered — see “Where it sits” above. There is no clock."
      : "Manual: only you move him; there is no second spot."
  }

  // Screen-based and manual placements never react to a window switch; the
  // whole block disappears instead of showing a dead pair of buttons.
  SectionLabel { dialect: host.dialect;
    text: "Follow window switches"
    objectName: "sec-follow"
    visible: host.dialect.placementFollowsWindows(host.dialect.placementMode)
  }
  Flow {
    width: parent.width
    spacing: 6
    visible: host.dialect.placementFollowsWindows(host.dialect.placementMode)
    ChoiceBtn { dialect: host.dialect;
      label: "on"
      active: host.dialect.cfg("follow_active", true) === true
      onClicked: host.dialect.patch(host.dialect.nested("follow_active", true))
    }
    ChoiceBtn { dialect: host.dialect;
      label: "off"
      active: host.dialect.cfg("follow_active", true) === false
      onClicked: host.dialect.patch(host.dialect.nested("follow_active", false))
    }
  }
  Text {
    width: parent.width
    wrapMode: Text.WordWrap
    visible: host.dialect.placementFollowsWindows(host.dialect.placementMode)
    color: Qt.rgba(host.dialect.foreground.r, host.dialect.foreground.g, host.dialect.foreground.b, 0.45)
    font.family: host.dialect.fontFamily
    font.pixelSize: host.dialect.fontPx(10)
    text: host.dialect.followHelp
  }
}
