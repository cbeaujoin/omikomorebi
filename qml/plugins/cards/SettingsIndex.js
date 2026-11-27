.pragma library

// The searchable index behind the settings search box.
//
// Each entry points at a Section heading in SettingsCard.qml by `objectName`.
// The card switches to `section`, then scrolls to that heading. Keep the
// anchors in step with the card: `tools/qml/settings.js` fails if an anchor no
// longer exists, and a new heading should get an entry here.
//
// `keywords` is what the user might type rather than the label: the layer
// names, the provider names, the colloquial words ("sleep", "mouse").

var entries = [
  { section: "look", anchor: "sec-character", label: "Character (Ghostmi or Omi)",
    keywords: "avatar mascot character ghostmi omi skin choose" },
  { section: "look", anchor: "sec-ink", label: "Ink and colours",
    keywords: "ink color colour theme accent custom picker palette" },
  { section: "look", anchor: "sec-size", label: "Size",
    keywords: "size big small bigger smaller pixels 160 210 260 320" },
  { section: "look", anchor: "sec-eyes", label: "Eyes follow the pointer",
    keywords: "eyes cursor pointer gaze look mouse follow" },
  { section: "movement", anchor: "sec-where", label: "Where it sits",
    keywords: "position placement where sit follow window corners window perimeter screen corners screen perimeter whitespace manual free placement cursor" },
  { section: "movement", anchor: "sec-follow", label: "Follow window switches",
    keywords: "follow window switch active re-anchor reactive" },
  { section: "movement", anchor: "sec-roaming", label: "Roaming",
    keywords: "roam roaming move dwell calm normal energetic often autonomous" },
  { section: "movement", anchor: "sec-transit", label: "How it moves",
    keywords: "motion style transit calm bouncy jelly rolling teleport matrix particles instant animated demo" },
  { section: "behavior", anchor: "sec-idle-mood", label: "Idle mood",
    keywords: "idle mood rotation activity calm balanced lively faces" },
  { section: "behavior", anchor: "sec-rest", label: "Fall asleep after",
    keywords: "sleep asleep rest quiet timer minutes doze wake" },
  { section: "behavior", anchor: "sec-startup", label: "At startup",
    keywords: "startup start visible hidden boot show hide" },
  { section: "behavior", anchor: "sec-service", label: "Daemon service",
    keywords: "service systemd daemon unit enable disable autostart login start stop wiring" },

  { section: "voice", anchor: "sec-mutes", label: "Mutes",
    keywords: "mute muting listening voice ears mouth silence" },
  { section: "voice", anchor: "sec-hearing", label: "Hearing (voxtype)",
    keywords: "hearing listen voxtype seconds language stt microphone transcription dictate" },
  { section: "voice", anchor: "sec-listening", label: "Hands-free listening",
    keywords: "always listen microphone continuous wake word hands free ghostmi alexa openwakeword armed threshold silence model ear push to talk ptt hold hotkey" },
  { section: "voice", anchor: "sec-ptt-key", label: "Push-to-talk key",
    keywords: "push to talk ptt key hotkey shortcut bind hold F8 ALT SUPER chord rebind mouse button side click capture" },
  { section: "voice", anchor: "sec-agent-replies", label: "Agent replies",
    keywords: "agent reply replies speak replies bubble only spoken voice" },
  { section: "voice", anchor: "sec-voice", label: "Voice output",
    keywords: "voice output tts speak out loud piper kokoro pocket model onnx engine" },
  { section: "voice", anchor: "sec-kokoro", label: "Kokoro voice and speed",
    keywords: "kokoro voice speed worker onnx synthesis engine af_heart" },
  { section: "voice", anchor: "sec-pocket", label: "Pocket voice and weights",
    keywords: "pocket kyutai voice quantize int8 weights worker synthesis engine marius javert" },

  { section: "media", anchor: "sec-music", label: "Music",
    keywords: "music mpris player party animation mute while playing" },
  { section: "media", anchor: "sec-video", label: "Fullscreen and video",
    keywords: "video fullscreen hide vanish step aside" },

  { section: "agent", anchor: "sec-chat-agent", label: "Chat agent",
    keywords: "agent chat opencode claude codex gemini model default" },
  { section: "agent", anchor: "sec-reply-language", label: "Reply language",
    keywords: "reply language answer agent contract translation french english" },
  { section: "agent", anchor: "sec-workspace", label: "Workspace and new session",
    keywords: "workspace folder directory session new conversation reset" },
  { section: "agent", anchor: "sec-acting", label: "Ask before acting",
    keywords: "permission permissions approve allow deny acting shell edit ask safety" },
  { section: "agent", anchor: "sec-controls", label: "Draw agent controls (A2UI)",
    keywords: "controls ui a2ui surface card form picker buttons interactive generative markdown text only" },
  { section: "agent", anchor: "sec-skills", label: "Skills (Mocchi triage)",
    keywords: "skills mocchi triage omarchy agents.md install link opencode diagnose crash" },

  { section: "animations", anchor: "sec-animation-library", label: "Animation library",
    keywords: "animation gallery play preview modes faces" },

  { section: "about", anchor: "sec-about", label: "About Omikomorebi",
    keywords: "about version credits license" },
  { section: "about", anchor: "sec-about-character", label: "Character and kit",
    keywords: "character kit license credits ghostmi omi design" },
  { section: "about", anchor: "sec-about-credits", label: "Credits",
    keywords: "credits thanks omarchy pawmpt mocchi dragosol inspiration source" },
];

function text(value) {
  return String(value === undefined || value === null ? "" : value).toLowerCase();
}

// Every word must appear somewhere in the label, keywords or section name,
// so "agent ask" narrows, and "sleep" finds the rest timer.
function search(query) {
  var q = text(query).trim();
  if (q === "") return [];
  var words = q.split(/\s+/);
  return entries.filter(function (entry) {
    var hay = text(entry.label) + " " + text(entry.keywords) + " " + text(entry.section);
    for (var i = 0; i < words.length; i++) {
      if (hay.indexOf(words[i]) < 0) return false;
    }
    return true;
  });
}

if (typeof module !== "undefined") module.exports = { entries: entries, search: search };
