"""Export the trained head to ONNX (opset 17) and check the parity.

The runtime loads this file with openWakeWord's ONNX framework, so the graph
must take a `(batch, 16, 96)` float32 tensor and return one score per row.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import torch

import tools
from train import FEATURES, WINDOW, Head

OPSET = 17


class Scored(torch.nn.Module):
    """openWakeWord heads return a probability, not a logit: wrap the trained
    head with its sigmoid for the exported graph only (training keeps the
    logits for `BCEWithLogitsLoss`)."""

    def __init__(self, head: Head) -> None:
        super().__init__()
        self.head = head

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.head(x))


def main() -> int:
    work = tools.work_dir()
    checkpoint = work / "run" / "model.pt"
    if not checkpoint.is_file():
        raise SystemExit("run train.py first (no checkpoint)")
    head = Head()
    head.load_state_dict(torch.load(checkpoint, map_location="cpu"))
    head.eval()
    model = Scored(head).eval()

    out = work / "out" / "ghostmi"
    out.mkdir(parents=True, exist_ok=True)
    onnx_path = out / "model.onnx"
    dummy = torch.zeros(1, WINDOW, FEATURES, dtype=torch.float32)
    torch.onnx.export(
        model,
        dummy,
        onnx_path,
        opset_version=OPSET,
        input_names=["input"],
        output_names=["score"],
        dynamic_axes={"input": {0: "batch"}, "score": {0: "batch"}},
        do_constant_folding=True,
        # The legacy TorchScript exporter: no onnxscript dependency, and the
        # graph is tiny and static apart from the batch axis.
        dynamo=False,
    )

    import onnx
    import onnxruntime as rt

    onnx.checker.check_model(str(onnx_path))
    loaded = onnx.load(str(onnx_path))
    opset = loaded.opset_import[0].version
    session = rt.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    sample = np.random.default_rng(7).normal(size=(8, WINDOW, FEATURES)).astype(np.float32)
    with torch.no_grad():
        torch_scores = model(torch.from_numpy(sample)).numpy().reshape(-1)
    onnx_scores = session.run(None, {"input": sample})[0].reshape(-1)
    difference = float(np.max(np.abs(torch_scores - onnx_scores)))
    if difference > 1e-4:
        raise SystemExit(f"ONNX parity failed: max |diff| = {difference}")

    digest = hashlib.sha256(onnx_path.read_bytes()).hexdigest()
    info = {
        "path": str(onnx_path),
        "opset": int(opset),
        "size": onnx_path.stat().st_size,
        "sha256": digest,
        "parity": round(difference, 8),
    }
    (work / "run" / "export.json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
