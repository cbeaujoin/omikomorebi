"""Train the classifier head on the frozen openWakeWord feature backbone.

The input is exactly what the runtime feeds the model — (16, 96) embedding
windows — and the model is a small MLP, so the whole thing trains on CPU in
minutes. Positives come from held-out-by-clip splits, the background from the
project's real-audio validation features; once training is under way, the
background windows the model scores highest are mined back into the batch.
"""

from __future__ import annotations

import json

import numpy as np
import torch
import torch.nn as nn

import tools

WINDOW = 16
FEATURES = 96
STEPS = 16000
BATCH = 128
POSITIVES_PER_BATCH = 32
ADVERSARIAL_PER_BATCH = 24
LR = 1e-3
WEIGHT_DECAY = 1e-4
EVAL_EVERY = 1000
MINE_EVERY = 1000
MINE_AFTER = 1000
HARD_POOL_SIZE = 6000
MINE_THRESHOLD = 0.3
MINE_ADV_THRESHOLD = 0.2
HARD_PER_BATCH = 48
THRESHOLD = 0.55


class Head(nn.Module):
    """A 128-wide MLP over the flattened 16x96 window (openWakeWord's shape)."""

    def __init__(self) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),
            nn.Linear(WINDOW * FEATURES, 128),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(128, 128),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(128, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def scores(model: nn.Module, data: np.ndarray, chunk: int = 1024) -> np.ndarray:
    # Scoring must not leave dropout off for the training steps that follow.
    was_training = model.training
    model.eval()
    out = []
    try:
        with torch.no_grad():
            for start in range(0, len(data), chunk):
                batch = torch.from_numpy(np.asarray(data[start : start + chunk]))
                out.append(torch.sigmoid(model(batch)).numpy().reshape(-1))
    finally:
        model.train(was_training)
    return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


def background_scores(model: nn.Module, splits: dict) -> np.ndarray:
    return tools.score_background(
        lambda batch: scores(model, batch), splits["background"],
        splits["val_background_starts"],
    )


THRESHOLDS = tuple(round(0.2 + 0.05 * step, 2) for step in range(16))
FA_BUDGET = 0.2
# Match evaluate.py: a checkpoint is judged where it will be deployed.
MIN_THRESHOLD = 0.6


def metrics_from(
    scores_pos: np.ndarray,
    scores_bg: np.ndarray,
    scores_adv: np.ndarray,
    threshold: float = THRESHOLD,
) -> dict:
    hours = len(scores_bg) * 0.08 / 3600.0
    hits = np.asarray(scores_bg) >= threshold
    return {
        "threshold": round(float(threshold), 2),
        "recall": round(float((scores_pos >= threshold).mean()), 4)
        if len(scores_pos)
        else 0.0,
        "fa_per_hour": round(tools.hit_events(hits) / max(hours, 1e-9), 2),
        "fa_windows_per_hour": round(float(hits.sum()) / max(hours, 1e-9), 2),
        "adversarial_fa": round(float((scores_adv >= threshold).mean()), 4)
        if len(scores_adv)
        else 0.0,
        "val_positives": int(len(scores_pos)),
        "val_background": int(len(scores_bg)),
    }


def evaluate(model: nn.Module, splits: dict) -> dict:
    """The best (recall, FA, adversarial) point within the false-accept budget.

    Training judges a checkpoint at the point it would actually be used, not at
    an arbitrary 0.55: the sweep is the evaluation stage's, so the two agree.
    """
    pos = scores(model, splits["val_positives"])
    bg = background_scores(model, splits)
    adv = scores(model, splits["train_negatives"])
    table = [metrics_from(pos, bg, adv, threshold) for threshold in THRESHOLDS]
    safe = [row for row in table if row["threshold"] >= MIN_THRESHOLD]
    within = [row for row in safe if row["fa_per_hour"] <= FA_BUDGET]
    clean = [row for row in within if row["adversarial_fa"] <= 0.0005]
    if clean:
        return max(clean, key=lambda row: (row["recall"], row["threshold"]))
    if within:
        return max(within, key=lambda row: (row["recall"], row["threshold"]))
    if safe:
        return max(safe, key=lambda row: (row["recall"], row["threshold"]))
    return min(table, key=lambda row: (row["fa_per_hour"], -row["recall"]))


def mine_adversarial(model: nn.Module, splits: dict) -> np.ndarray:
    """The near-miss windows the model still scores high.

    These are a fixed, small set, so the loss averages them away long before
    they are suppressed; sampling the current hard ones every mining pass is
    what makes "coast me" stop firing.
    """
    adversarial = splits["train_negatives"]
    scored = scores(model, adversarial, chunk=2048)
    return adversarial[scored >= MINE_ADV_THRESHOLD]


def mine(model: nn.Module, splits: dict) -> np.ndarray:
    """Every training-background window the model is unsure about.

    The false accepts are rare, isolated alignments (a few frames in eight
    hours), so sampling a fraction of the background misses them: sweep the
    whole training split, keep everything above the mining threshold, and let
    the pool accumulate over training.
    """
    background = splits["background"]
    starts = np.arange(0, splits["background_cut"] - 16)
    scored = tools.score_background(
        lambda batch: scores(model, batch), background, starts, chunk=2048
    )
    picked = starts[scored >= MINE_THRESHOLD]
    if len(picked) == 0:
        return np.zeros((0, WINDOW, FEATURES), dtype=np.float32)
    if len(picked) > HARD_POOL_SIZE:  # keep the worst
        order = np.argsort(scored[scored >= MINE_THRESHOLD])[-HARD_POOL_SIZE:]
        picked = picked[order]
    return tools.background_windows(background, picked)


def main() -> int:
    splits = tools.load_splits()
    rng = np.random.default_rng(1)
    background = splits["background"]
    cut = splits["background_cut"]
    train_pos = splits["train_positives"]
    adversarial = splits["train_negatives"]
    if len(train_pos) == 0 or len(adversarial) == 0:
        raise SystemExit("no features: run features.py first")

    model = Head()
    optimizer = torch.optim.Adam(
        model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY
    )
    loss_fn = nn.BCEWithLogitsLoss()
    best_state = None
    best_metrics: dict = {}
    best_key = -1e9
    history = []
    hard = np.zeros((0, WINDOW, FEATURES), dtype=np.float32)
    hard_adv = np.zeros((0, WINDOW, FEATURES), dtype=np.float32)
    background_per_batch = BATCH - POSITIVES_PER_BATCH - ADVERSARIAL_PER_BATCH

    for step in range(1, STEPS + 1):
        if step >= MINE_AFTER and step % MINE_EVERY == 0:
            found = mine(model, splits)
            if len(found):
                hard = found if len(hard) == 0 else np.concatenate([hard, found])
                if len(hard) > HARD_POOL_SIZE:
                    hard = hard[-HARD_POOL_SIZE:]
            hard_adv = mine_adversarial(model, splits)
            tools.log(
                f"step {step}: hard pool {len(hard)} background, "
                f"{len(hard_adv)} adversarial windows"
            )
        positives = train_pos[rng.integers(0, len(train_pos), POSITIVES_PER_BATCH)]
        half = ADVERSARIAL_PER_BATCH // 2
        if len(hard_adv):
            adv = np.concatenate(
                [
                    hard_adv[rng.integers(0, len(hard_adv), half)],
                    adversarial[
                        rng.integers(0, len(adversarial), ADVERSARIAL_PER_BATCH - half)
                    ],
                ]
            )
        else:
            adv = adversarial[
                rng.integers(0, len(adversarial), ADVERSARIAL_PER_BATCH)
            ]
        hard_count = min(len(hard), HARD_PER_BATCH)
        if hard_count:
            background_batch = hard[rng.integers(0, len(hard), hard_count)]
            rows = rng.integers(0, cut - 16, background_per_batch - hard_count)
            background_batch = np.concatenate(
                [background_batch, tools.background_windows(background, rows)]
            )
        else:
            rows = rng.integers(0, cut - 16, background_per_batch)
            background_batch = tools.background_windows(background, rows)
        x = torch.from_numpy(np.concatenate([positives, background_batch, adv]))
        y = torch.cat(
            [torch.ones(len(positives)), torch.zeros(len(background_batch) + len(adv))]
        ).unsqueeze(1).float()
        optimizer.zero_grad()
        loss = loss_fn(model(x), y)
        loss.backward()
        optimizer.step()

        if step % EVAL_EVERY == 0:
            metrics = evaluate(model, splits)
            # A near-miss that fires is the expensive error: weight it well
            # above a point of recall.
            key = metrics["recall"] - 2.0 * metrics["adversarial_fa"]
            history.append({"step": step, "loss": round(float(loss.detach()), 4), **metrics})
            tools.log(
                f"step {step}: loss {float(loss.detach()):.3f} "
                f"t {metrics['threshold']:.2f} "
                f"recall {metrics['recall']:.3f} "
                f"fa/h {metrics['fa_per_hour']:.2f} "
                f"adv {metrics['adversarial_fa']:.3f}"
            )
            if key > best_key:
                best_key = key
                best_metrics = metrics
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    if best_state is None:
        best_metrics = evaluate(model, splits)
        best_state = model.state_dict()
    run = tools.work_dir() / "run"
    run.mkdir(parents=True, exist_ok=True)
    torch.save(best_state, run / "model.pt")
    (run / "train.json").write_text(
        json.dumps(
            {
                "steps": STEPS,
                "batch": BATCH,
                "lr": LR,
                "shape": [WINDOW, FEATURES],
                "best": best_metrics,
                "history": history,
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(best_metrics))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
