"""The target vocabulary and the voices used to synthesize it.

The phrase list is the training contract: every spelling here is a positive,
every adversarial near-miss is a negative. Keep the phonetic family in mind —
French voices say the English word with an accent, and that is on purpose.
"""

from __future__ import annotations

# "Ghostmi", said (and mis-said) a few ways. The first entry is the canonical
# spelling; the others are the ways a person actually types it in a phrase.
POSITIVES = (
    "ghostmi",
    "ghost me",
    "ghost mee",
    "ghost mii",
    "goast me",
    "ghost mi",
)

# Phonetically close words and other assistant names: the hard negatives that
# dominate the error budget. A wake word that accepts "toast me" is broken.
NEGATIVES = (
    "ghost",
    "ghostly",
    "ghosty",
    "goast",
    "toast me",
    "mostly",
    "roast me",
    "coast me",
    "post me",
    "host me",
    "homie",
    "on me",
    "oh my",
    "ommy",
    "omi",
)

# Ordinary speech, as negatives: the commonest false positive for a wake word
# is another sentence, not a near-homophone. These are rendered with the same
# voices so the head learns "any speech" from realistic audio too.
DISTRACTORS = (
    "hello there",
    "good morning",
    "how are you",
    "thank you very much",
    "what is the weather",
    "what time is it",
    "turn on the lights",
    "turn off the music",
    "play some music",
    "open the browser",
    "set a timer for ten minutes",
    "remind me tomorrow",
    "take a note",
    "read my messages",
    "the quick brown fox",
    "one two three four",
    "stop",
    "cancel that",
    "yes please",
    "no thanks",
    "I am working",
    "let us go",
    "check the news",
    "where is my phone",
    "call my mother",
    "send an email",
    "search the web",
    "show me the calendar",
    "lock the screen",
    "volume up",
    "bonjour",
    "merci beaucoup",
    "il fait beau aujourd hui",
    "ouvre le navigateur",
    "quel temps fait il",
)

# Piper voices used for the synthetic positives and negatives. The tuple is
# (id, path in rhasspy/piper-voices); the size lets the download verify it.
VOICE_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
VOICES = (
    ("en_US-lessac-medium", "en/en_US/lessac/medium", 63201294),
    ("en_US-amy-medium", "en/en_US/amy/medium", 63221984),
    ("en_US-ryan-medium", "en/en_US/ryan/medium", 63221984),
    ("en_GB-alba-medium", "en/en_GB/alba/medium", 63221984),
    (
        "en_GB-northern_english_male-medium",
        "en/en_GB/northern_english_male/medium",
        63201294,
    ),
    ("fr_FR-siwis-medium", "fr/fr_FR/siwis/medium", 63221984),
)

# Prosody spread: piper's rate knob, then a small pitch/tempo resample. The
# second stage is what the design calls pitch; it shifts both, which is fine
# for a detector and avoids a phase-vocoder dependency.
RATES = (0.9, 1.0, 1.1)
RESAMPLES = (0.96, 1.0, 1.04)
