"""Score the exported ONNX model, choose the threshold, and write `meta.json`.

The calibration target is the design's: recall at the threshold that keeps
false accepts at or below ~2 per hour on the held-out background, with the
adversarial clips as a hard negative check. The whole DET is written so the
recommendation can be revisited without retraining.
"""

from __future__ import annotations

import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import onnxruntime as rt

import tools
from phrases import POSITIVES

THRESHOLD_GRID = np.round(np.arange(0.05, 0.96, 0.05), 2)
# The gate: at most one false accept per five hours of background, and never
# a recommendation below 0.6 (a low threshold costs a wake every few minutes).
# The validation tail is ~2.1 h, so "within budget" means no observed event.
FA_BUDGET_PER_HOUR = 0.2
MIN_THRESHOLD = 0.6


def scores(session, data: np.ndarray, chunk: int = 512) -> np.ndarray:
    out = []
    for start in range(0, len(data), chunk):
        batch = np.asarray(data[start : start + chunk], dtype=np.float32)
        out.append(session.run(None, {"input": batch})[0].reshape(-1))
    return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


def version(name: str) -> str:
    try:
        import importlib.metadata as meta

        return meta.version(name)
    except Exception:  # noqa: BLE001 - cosmetic
        return ""


def main() -> int:
    work = tools.work_dir()
    out = work / "out" / "ghostmi"
    model_path = out / "model.onnx"
    if not model_path.is_file():
        raise SystemExit("run export.py first (no model.onnx)")

    session = rt.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    splits = tools.load_splits()
    val_pos = splits["val_positives"]
    adversarial = splits["train_negatives"]

    pos_scores = scores(session, val_pos)
    bg_scores = tools.score_background(
        lambda batch: session.run(None, {"input": np.asarray(batch, dtype=np.float32)})[0].reshape(-1),
        splits["background"],
        splits["val_background_starts"],
    )
    adv_scores = scores(session, adversarial)
    hours = len(bg_scores) * 0.08 / 3600.0

    det = []
    for threshold in THRESHOLD_GRID:
        hits = bg_scores >= threshold
        det.append(
            {
                "threshold": float(threshold),
                "recall": round(float((pos_scores >= threshold).mean()), 4),
                "fa_per_hour": round(tools.hit_events(hits) / max(hours, 1e-9), 2),
                "fa_windows_per_hour": round(
                    float(hits.sum()) / max(hours, 1e-9), 2
                ),
                "adversarial_fa": round(
                    float((adv_scores >= threshold).mean()), 4
                ),
            }
        )

    safe = [row for row in det if row["threshold"] >= MIN_THRESHOLD]
    within = [row for row in safe if row["fa_per_hour"] <= FA_BUDGET_PER_HOUR]
    # Prefer a threshold where no near-miss window fires at all: one
    # "ghostly" that wakes Omi costs more than a point of window recall, and
    # the per-clip runtime check is what decides whether a phrase is heard.
    clean = [row for row in within if row["adversarial_fa"] <= 0.0005]
    if clean:
        best = max(clean, key=lambda row: (row["recall"], row["threshold"]))
    elif within:
        best = max(within, key=lambda row: (row["recall"], row["threshold"]))
    elif safe:
        best = max(safe, key=lambda row: (row["recall"], row["threshold"]))
    else:
        best = min(det, key=lambda row: (row["fa_per_hour"], -row["recall"]))

    digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
    export_path = work / "run" / "export.json"
    export = {}
    if export_path.is_file():
        try:
            export = json.loads(export_path.read_text())
        except ValueError:
            export = {}
    metrics = {
        "threshold": best["threshold"],
        "recall": best["recall"],
        "fa_per_hour": best["fa_per_hour"],
        "adversarial_fa": best["adversarial_fa"],
        "val_positives": int(len(pos_scores)),
        "val_background": int(len(bg_scores)),
        "background_hours": round(hours, 2),
        "det": det,
    }
    meta = {
        "id": "ghostmi",
        "label": "Ghostmi",
        "phrases": list(POSITIVES),
        "recommended_threshold": best["threshold"],
        "input_shape": [16, 96],
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": {
            "file": "model.onnx",
            "size": model_path.stat().st_size,
            "sha256": digest,
            "opset": export.get("opset"),
            "onnx_parity": export.get("parity"),
        },
        "metrics": metrics,
        "split": {
            "positives": "four of every five generated clips train, the fifth "
            "validates (seed 0); the split is by clip, never by window",
            "background": "the first 80 % of the frame sequence trains and is "
            "swept for hard negatives; the last 20 % (~2.1 h) is the "
            "false-accept estimate",
        },
        "versions": {
            "python": platform.python_version(),
            "torch": version("torch"),
            "onnxruntime": version("onnxruntime"),
            "onnx": version("onnx"),
            "openwakeword": version("openwakeword"),
        },
        "notes": "trained locally from synthetic piper audio, the MIT impulse "
        "responses and the openWakeWord validation features (CC-BY-NC-SA-4.0); "
        "not committed to the repository.",
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    (out / "eval.json").write_text(json.dumps(metrics, indent=2) + "\n")

    print(f"threshold  recall  FA/hour  adversarial")
    for row in det:
        marker = "  <- chosen" if row["threshold"] == best["threshold"] else ""
        print(
            f"{row['threshold']:.2f}       {row['recall']:.3f}   "
            f"{row['fa_per_hour']:7.2f}   {row['adversarial_fa']:.3f}{marker}"
        )
    print(json.dumps({k: metrics[k] for k in ("threshold", "recall", "fa_per_hour", "adversarial_fa")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
