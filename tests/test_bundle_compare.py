import io
import json

import numpy as np

from edgeforge.bundle import pack, unpack
from edgeforge.cli import main
from edgeforge.compare import compare
from edgeforge.contracts import ModelConfig


def test_weight_change_is_separate_from_contract(config, vectors):
    a = unpack(pack(b"old", vectors, config))
    b = unpack(pack(b"new", vectors, config))
    assert not compare(a, a)["model_changed"]
    report = compare(a, b)
    assert report["model_changed"] and not report["vectors_changed"]
    assert report["changes"] == []


def test_cli_checks_both_archives_and_reports_typed_drift(
    tmp_path, monkeypatch, capsys, config, vectors
):
    left = tmp_path / "a.efb"
    right = tmp_path / "b.efb"
    left.write_bytes(pack(b"same", vectors, config))
    updated = ModelConfig.model_validate(
        {
            **config.model_dump(),
            "threads": 2,
            "inputs": [{"name": "x", "dtype": "float64", "shape": [1]}],
            "preprocessing": {"x": {"scale": 2.0}},
            "outputs": [{"name": "result", "shape": [1], "dtype": "int32"}],
        }
    )
    buffer = io.BytesIO()
    np.savez(buffer, input__x=np.ones((1, 1)), output__result=np.ones((1, 1), dtype="int32"))
    right.write_bytes(pack(b"same", buffer.getvalue(), updated))
    monkeypatch.setattr("sys.argv", ["edgeforge", "compare", str(left), str(right)])
    assert main() == 1
    report = json.loads(capsys.readouterr().out)
    assert report["changes"] == [
        "threads",
        "preprocessing",
        "inputs.x.shape",
        "inputs.x.dtype",
        "outputs.result.added",
        "outputs.y.removed",
    ]
    assert report["vectors_changed"] and not report["model_changed"]
    right.write_bytes(left.read_bytes())
    assert main() == 0
    capsys.readouterr()
    right.write_bytes(b"bad")
    assert main() == 2
    captured = capsys.readouterr()
    assert not captured.out and json.loads(captured.err) == {"error": "invalid_input"}


def test_reordering_positional_inputs_is_visible(config):
    data = config.model_dump()
    data["inputs"].append({**data["inputs"][0], "name": "other"})
    buf = io.BytesIO()
    v = np.ones((1, 2), dtype="float32")
    np.savez(buf, input__x=v, input__other=v, output__y=v)
    a = unpack(pack(b"m", buf.getvalue(), ModelConfig.model_validate(data)))
    data["inputs"].reverse()
    b = unpack(pack(b"m", buf.getvalue(), ModelConfig.model_validate(data)))
    assert compare(a, b)["changes"] == ["inputs.order"]
