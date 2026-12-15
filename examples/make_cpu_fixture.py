"""Generate a local y=2*x+1 ONNX model and independent reference cases."""

import argparse
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper

from edgeforge.contracts import ModelConfig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New fixture directory")
    directory = parser.parse_args().output
    graph = helper.make_graph(
        [
            helper.make_node("Mul", ["x", "scale"], ["scaled"]),
            helper.make_node("Add", ["scaled", "bias"], ["y"]),
        ],
        "edgeforge-affine-example",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [2])],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, [2])],
        initializer=[
            helper.make_tensor("scale", TensorProto.FLOAT, [], [2]),
            helper.make_tensor("bias", TensorProto.FLOAT, [], [1]),
        ],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)], ir_version=10)
    onnx.checker.check_model(model)
    config = ModelConfig.model_validate(
        {
            "runtime": "onnx",
            "inputs": [{"name": "x", "dtype": "float32", "shape": [2]}],
            "outputs": [{"name": "y", "dtype": "float32", "shape": [2]}],
        }
    )
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "model.onnx").write_bytes(model.SerializeToString())
    (directory / "config.json").write_text(
        config.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    np.savez(
        directory / "vectors.npz",
        input__x=np.array([[0, 1], [-2, 4], [0.5, -0.5]], dtype="float32"),
        output__y=np.array([[1, 3], [-3, 9], [2, 0]], dtype="float32"),
    )
    print("Created the model, config and three reference cases.")


if __name__ == "__main__":
    main()
