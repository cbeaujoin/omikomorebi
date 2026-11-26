"""Score the exported model the way the daemon does.

`evaluate.py` measures feature windows; this runs openWakeWord's own
`Model.predict` over every generated clip, one 1280-sample frame at a time,
and takes the maximum score the runtime would see. That is the number that
decides whether a near-miss wakes Omi, and whether a held-out positive is
heard at all.

Exit status is the gate: at least 90 % of the held-out positives above the
threshold, and at most 5 % of the negatives.
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np
from openwakeword.model import Model

import tools

POSITIVE_RATE = 0.9
NEGATIVE_RATE = 0.05
# The live stream does not stop when the clip file does; keep feeding silence
# and take the maximum, exactly as the daemon's worker will.
PAD_SECONDS = 1.0


def best(model, path: str) -> float:
    with wave.open(path) as handle:
        rate = handle.getframerate()
        data = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16)
    data = np.concatenate(
        [data, np.zeros(int(PAD_SECONDS * rate), dtype=np.int16)]
    )
    model.reset()
    best_score = 0.0
    for start in range(0, len(data) - 1280 + 1, 1280):
        best_score = max(best_score, max(model.predict(data[start : start + 1280]).values()))
    return float(best_score)


def main() -> int:
    work = tools.work_dir()
    out = work / "out" / "ghostmi"
    model_path = out / "model.onnx"
    meta_path = out / "meta.json"
    if not model_path.is_file() or not meta_path.is_file():
        raise SystemExit("run export.py and evaluate.py first")
    meta = json.loads(meta_path.read_text())
    threshold = float(meta.get("recommended_threshold") or 0.6)

    manifest = tools.load_manifest()
    groups = np.load(work / "features" / "positives_groups.npy")
    held = set(sorted(set(int(group) for group in groups.tolist()))[::5])
    positives = [manifest["positives"][index] for index in sorted(held)]
    negatives = manifest["negatives"]

    model = Model(wakeword_models=[str(model_path)], inference_framework="onnx")
    pos_scores = [
        (best(model, row["path"]), Path(row["path"]).name) for row in positives
    ]
    neg_scores = [
        (best(model, row["path"]), Path(row["path"]).name) for row in negatives
    ]
    pos_scores.sort()
    neg_scores.sort(reverse=True)
    pos_hits = sum(1 for score, _ in pos_scores if score >= threshold)
    neg_hits = sum(1 for score, _ in neg_scores if score >= threshold)
    report = {
        "threshold": threshold,
        "positives": {
            "clips": len(pos_scores),
            "detected": pos_hits,
            "rate": round(pos_hits / max(len(pos_scores), 1), 4),
            "min": round(pos_scores[0][0], 4) if pos_scores else None,
            "max": round(pos_scores[-1][0], 4) if pos_scores else None,
            "misses": [
                name for score, name in pos_scores if score < threshold
            ],
        },
        "negatives": {
            "clips": len(neg_scores),
            "false_accepts": neg_hits,
            "rate": round(neg_hits / max(len(neg_scores), 1), 4),
            "max": round(neg_scores[0][0], 4) if neg_scores else None,
            "fired": [
                {"clip": name, "score": round(score, 4)}
                for score, name in neg_scores
                if score >= threshold
            ],
        },
    }
    (out / "runtime.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    ok = (
        report["positives"]["rate"] >= POSITIVE_RATE
        and report["negatives"]["rate"] <= NEGATIVE_RATE
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
