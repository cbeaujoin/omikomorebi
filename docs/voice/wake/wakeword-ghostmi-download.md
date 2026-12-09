# wakeword-ghostmi-download.md — publishing Ghostmi as a hash-pinned download

**Status: plan only (written 2026-11-22 for 0.27.0, still not shipped after
0.32.0 and the unreleased phase-8 Pocket work).** No download is wired into the
daemon: a fresh install still needs a locally trained or built-in model. This
is the build order for shipping the trained model so a fresh install has the
default wake word without running the 25–35 min pipeline. The artefact and its
terms are in
[`wakeword-ghostmi-metrics.md`](wakeword-ghostmi-metrics.md); the method is
[`wakeword-openwakeword.md`](wakeword-openwakeword.md) §8.

**Phase-8 handoff (2026-11-27):** a Hugging Face model search found no published
Ghostmi artefact, so the pinned constants and `wakeword fetch` verb below are
still unimplemented. `bin/omikomorebi-wire wakeword install <dir>` remains the
local path. Publishing the five files and recording their served-byte hashes
(§3) is the blocker before §§4–8 can become code; do not invent pins or wire a
download to an unverified URL.

## 1. Why a download

`config.DEFAULTS["wakeword"]["model"]` is `"ghostmi"`, but a new install has an
empty `voice/wakewords/`, so the default reports "(not installed)" and the user
must build it themselves: a Python 3.12 venv, ~3 GB of ACAV100M features, and
25–35 min of CPU. Until then, turning the ear on (`wake on` or the Settings
toggle) arms the first installed model instead — a fresh install hears
*something* rather than retrying an absent one forever. The installer already
fetches 325 MB of Kokoro assets through
`_asset_online()`/`_asset_copy()` with size + sha256 verification; Ghostmi is
854,661 B.

**Hugging Face, not a GitHub release asset.** The model is a derivative of the
ACAV100M features (CC-BY-NC-SA-4.0). A model repo carries an explicit
`license:` field and a model card, which keeps the non-commercial / share-alike
artefact visibly separate from this project's MIT code. `huggingface.co/<repo>/resolve/main/<file>`
is a plain URL, so the daemon stays stdlib-only.

## 2. The artefact

| File | Size | SHA-256 |
| --- | --- | --- |
| `model.onnx` | 854,661 B | `6085bd40ae3391bd7daf420d237713224a94892823d5a556ea0eb5068c6d034c` |
| `meta.json` | 4,464 B | `f2a474a636e8381df6c864bcb68155757502cfc3822a10c1d81fb5c489f626b6` |

Reference copies of `eval.json` and `runtime.json` go on the card unverified
(documentation only); only the two files the daemon reads are pinned.

Both hashes are **recomputed from the published bytes** after the upload. A
re-export or a metrics edit changes `meta.json`; the pins and the model card
must move together.

## 3. Publish (manual, one-off)

```bash
mkdir -p /tmp/opencode/ghostmi-hf && cd /tmp/opencode/ghostmi-hf
cp ~/.local/share/omikomorebi/wakewords/_work/out/ghostmi/{model.onnx,meta.json,eval.json,runtime.json} .
sha256sum model.onnx meta.json && stat -c '%n %s' model.onnx meta.json
```

1. Write `README.md` — the model card: what it is, `(16, 96)` openWakeWord
   embedding input, the head, `recommended_threshold: 0.6`, the metrics table
   from the metrics doc, the licence and provenance, and "you can still train
   your own with `mise run voice:wake:train`". Front matter:
   `license: cc-by-nc-sa-4.0`, `tags: [wake-word, openwakeword, onnx, omikomorebi]`.
2. Create the repo (`huggingface-cli repo create ghostmi-wakeword --repo-type model`)
   and upload the five files.
3. Verify the served bytes, not the local ones:

```bash
curl -sI https://huggingface.co/<org>/ghostmi-wakeword/resolve/main/model.onnx
curl -s  https://huggingface.co/<org>/ghostmi-wakeword/resolve/main/model.onnx | sha256sum
```

4. Record the pins in §2 and carry them into `setup/wire.py` (§4). If the endpoints
   answer 403 to a bare `urllib` request, send
   `urllib.request.Request(url, headers={"User-Agent": "omikomorebi-wire"})`.

## 4. `daemon/omikomorebi/setup/wire.py`

Next to the existing asset tables:

```python
WAKEWORD_ID = "ghostmi"
WAKEWORD_BASE = "https://huggingface.co/<org>/ghostmi-wakeword/resolve/main"
WAKEWORD_ASSET = ("model.onnx", 854661, "6085bd40…")
WAKEWORD_META = ("meta.json", 4464, "f2a474a6…")
```

The names are flat because the repo is flat; the destination is
`voice_root() / "wakewords" / WAKEWORD_ID`, the same folder `wakeword_install`
writes.

### `wakeword_fetch(*, from_dir="", mirror="", force=False) -> int`

- Skip a file whose size and sha256 already match, unless `force`.
- Fetch with `_asset_copy()` from `--from-dir` (the work dir's `out/ghostmi` is
  already flat and compatible) or `_asset_online()` from `--mirror` /
  `WAKEWORD_BASE`. Both verify size then sha256 and only `os.replace()` a
  verified `.part` into place.
- After both land, cross-check the downloaded meta: `meta["id"] == "ghostmi"`
  and `meta["model"]["sha256"] == WAKEWORD_ASSET[2]`. On mismatch unlink both
  and fail — a swapped `meta.json` must not be able to point the daemon at a
  different model.
- Never rewrite `meta.json`; its hash is pinned. Provenance goes in the
  manifest instead (below).
- Print the `wakeword_install` success line, so both paths look the same:
  `omikomorebi-wire: installed ghostmi in <dir> (threshold 0.6)`.

### `voice/assets.json`

Add a `wakeword` record under `assets` so `voice_verify()` and `voice_remove()`
already cover it with no new code:

```python
"wakeword": {"name": "model.onnx", "size": …, "sha256": …,
             "path": str(target / "model.onnx"),
             "source": WAKEWORD_BASE}
```

Read-modify-write the manifest rather than overwriting it: `wakeword fetch` run
before `voice setup` must not clobber `assets` or `wake_models`, and `voice
setup` must not drop an existing `wakeword` record.

### `voice_setup`

After `_wake_models()`, call the fetch **best-effort**: a warning on stderr, not
a failed setup. Wake is optional, and a missing Ghostmi degrades to the
built-ins, whereas a failed Kokoro asset is fatal.

- `--from-dir`: copy only if the files are there; skip silently otherwise.
- New `--no-wakeword` skips the step for offline installs.

### CLI

```
omikomorebi-wire wakeword fetch [--from-dir DIR] [--mirror URL] [--force]
omikomorebi-wire wakeword install <dir> | list
```

Update the `usage:` strings in `main()` and the docstring in
`bin/omikomorebi-wire`.

`config.DEFAULTS["wakeword"]["model"]` stays `"ghostmi"` — a fresh install now
actually has it. `wake.models()` needs no change: it already lists any
`wakewords/*/meta.json` with a `model.onnx` beside it.

## 5. Tests (`daemon/tests/test_wire.py`, no network)

Serve fixtures by monkeypatching `wire.urllib.request.urlopen`, or by pointing
`--mirror` at a `file://` directory.

| Test | Asserts |
| --- | --- |
| `test_wakeword_fetch_installs_the_pinned_files` | both files land in `voice/wakewords/ghostmi/`; manifest gains the `wakeword` record |
| `test_wakeword_fetch_rejects_a_bad_model_hash` | exit 1, "sha256" on stderr, no `model.onnx`, no `.part` left |
| `test_wakeword_fetch_rejects_a_meta_that_points_elsewhere` | valid meta hash but wrong inner `model.sha256`; both files removed |
| `test_wakeword_fetch_from_dir_copies_and_verifies` | good dir works; a truncated file fails on size |
| `test_wakeword_fetch_is_idempotent` | second run prints "already installed"; `--force` re-copies |
| `test_voice_setup_warns_when_the_wakeword_fetch_fails` | the best-effort helper returns a warning, raises nothing |
| `test_voice_verify_catches_a_tampered_wakeword` | one flipped byte → `wakeword: sha256 mismatch` |
| `test_voice_remove_removes_the_fetched_model` | after fetch, `voice remove` deletes it and the empty `wakewords/` |

## 6. Docs that move with the code

- `wakeword-ghostmi-metrics.md`: a "Get it without training" section before
  "Reproduce" — one command, the repo link, the §2 pins, the licence sentence;
  the status line becomes "shipped in 0.25.0, published as a download in 0.27.0".
- `wakeword-openwakeword.md` §8: `wakeword fetch` first, manual install as the
  offline path.
- `README.md`: the requirements bullet says setup downloads the built-ins
  **and Ghostmi**; add this document to the docs tree; keep "train your own".
- `THIRD_PARTY.md`: the training-data bullet gains the published model — it
  inherits CC-BY-NC-SA-4.0 and is not covered by the project's MIT licence.
- `tools/voice/wake/wakeword/README.md`: `out/ghostmi` is what gets published.
- `CHANGELOG.md` 0.27.0; bump `manifest.json` and
  `daemon/omikomorebi/__init__.py`.

## 7. Verify on this machine

```bash
mise run check
bin/omikomorebi-wire wakeword fetch --force        # the real download, not a fixture
sha256sum ~/.local/share/omikomorebi/voice/wakewords/ghostmi/model.onnx
bin/omikomorebi-wire voice verify
bin/omikomorebi-wire wakeword list
mise run install
omikomorebi-ctl wake status                        # armed at ghostmi, threshold 0.6
```

Also walk the offline path: `voice remove` → `wakeword fetch --from-dir
~/.local/share/omikomorebi/wakewords/_work/out/ghostmi` → `voice verify`, then
restore. Confirm the daemon still starts with `wakewords/` empty and the
built-ins present ("(not installed)" plus a selectable builtin).

## 8. Release

One commit — `feat: Omikomorebi 0.27.0 — Ghostmi as a hash-pinned download` —
after `mise run check` and `mise run install`. Then re-check the published card
against `setup/wire.py` so the two never drift.

Risks: the manifest merge (read-modify-write, never clobber), and the inner-meta
cross-check (without it a pinned `meta.json` could name any model). Everything
else reuses machinery that is already tested.
