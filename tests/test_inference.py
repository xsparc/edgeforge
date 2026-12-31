import io
import json
import sys

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper

from edgeforge.bundle import pack
from edgeforge.cli import main
from edgeforge.contracts import ModelConfig
from edgeforge.errors import EdgeForgeError, RuntimeExecutionError, RuntimeUnavailableError
from edgeforge.inference import verify

ort = pytest.importorskip("onnxruntime")


def identity_model(dtype, shape):
    tensor_type = helper.np_dtype_to_tensor_dtype(np.dtype(dtype))
    graph = helper.make_graph(
        [helper.make_node("Identity", ["x"], ["y"])],
        "identity",
        [helper.make_tensor_value_info("x", tensor_type, shape)],
        [helper.make_tensor_value_info("y", tensor_type, shape)],
    )
    return helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)], ir_version=10)


def bundle(inputs, expected=None, *, model=None, config=None):
    if expected is None:
        expected = inputs.copy()
    dtype, shape = str(inputs.dtype), list(inputs.shape[1:])
    if config is None:
        config = ModelConfig.model_validate(
            {
                "runtime": "onnx",
                "inputs": [{"name": "x", "dtype": dtype, "shape": shape}],
                "outputs": [{"name": "y", "dtype": str(expected.dtype), "shape": shape}],
            }
        )
    if model is None:
        model = identity_model(dtype, shape)
    stream = io.BytesIO()
    np.savez(stream, input__x=inputs, output__y=expected)
    return pack(model.SerializeToString(), stream.getvalue(), config)


@pytest.mark.parametrize("dtype", ["float32", "float64", "int32", "int64", "uint8", "bool"])
@pytest.mark.parametrize("shape", [(3, 2), (3,)])
def test_real_cpu_tensor_types_and_scalar_cases(dtype, shape):
    inputs = np.arange(np.prod(shape)).reshape(shape).astype(dtype)
    source = inputs.copy()
    data = bundle(inputs)
    report = verify(data, atol=0, rtol=0)
    assert report["passed"] is True
    assert report["provider"] == "CPUExecutionProvider"
    assert report["runtime_version"] == ort.__version__
    assert report["cases"] == 3
    assert report["outputs"] == [{"name": "y", "mismatched_cases": 0, "mismatched_elements": 0}]
    assert np.array_equal(inputs, source)


def test_real_dynamic_shape_and_preprocessing():
    inputs = np.array([[1, 2], [-1, 0]], dtype="float32")
    config = ModelConfig.model_validate(
        {
            "runtime": "onnx",
            "inputs": [{"name": "x", "dtype": "float32", "shape": [2]}],
            "outputs": [{"name": "y", "dtype": "float32", "shape": [2]}],
            "preprocessing": {"x": {"scale": 2.0, "offset": 1.0}},
            "threads": 2,
        }
    )
    report = verify(
        bundle(inputs, inputs * 2 + 1, config=config, model=identity_model("float32", ["width"]))
    )
    assert report["passed"] and report["threads"] == 2
    config.preprocessing["x"].scale = 1e308
    with pytest.raises(EdgeForgeError, match="preprocessing"):
        verify(bundle(inputs, inputs * 2 + 1, config=config))


def test_agreement_tolerance_and_exact_large_integers():
    inputs = np.array([[1.0, 2.0], [3.0, 4.0]], dtype="float64")
    expected = inputs.copy()
    expected[0, 1] += 0.001
    data = bundle(inputs, expected)
    assert verify(data, atol=0.002, rtol=0)["passed"]
    report = verify(data, atol=0, rtol=0)
    assert not report["passed"]
    assert report["outputs"][0] == {"name": "y", "mismatched_cases": 1, "mismatched_elements": 1}
    integers = np.array([[2**63 - 1]], dtype="int64")
    assert not verify(bundle(integers, integers - 1), atol=1e100, rtol=1e100)["passed"]
    extreme = np.array([[np.finfo("float64").max]], dtype="float64")
    assert not verify(bundle(extreme, -extreme), atol=0, rtol=1.9)["passed"]
    assert verify(bundle(extreme, -extreme), atol=0, rtol=2)["passed"]


@pytest.mark.parametrize("tolerance", [-1, float("nan"), float("inf"), True, "1", 10**1000])
def test_invalid_tolerances_rejected_before_execution(tolerance):
    with pytest.raises(EdgeForgeError, match="tolerances"):
        verify(b"not even a bundle", atol=tolerance)


@pytest.mark.parametrize("kind", ["name", "shape", "dtype"])
def test_model_metadata_must_match_declared_tensors(kind):
    model = identity_model("float32", [2])
    if kind == "name":
        model.graph.output[0].name = "other"
        model.graph.node[0].output[0] = "other"
    elif kind == "shape":
        model = identity_model("float32", [3])
    else:
        model = identity_model("float64", [2])
    with pytest.raises(EdgeForgeError, match="differ"):
        verify(bundle(np.zeros((1, 2), dtype="float32"), model=model))


def test_real_nonfinite_output_is_runtime_error():
    model = identity_model("float32", [2])
    model.graph.node[0].op_type = "Div"
    model.graph.node[0].input.extend(["zero"])
    model.graph.initializer.append(helper.make_tensor("zero", TensorProto.FLOAT, [], [0]))
    with pytest.raises(RuntimeExecutionError, match="output"):
        verify(bundle(np.ones((1, 2), dtype="float32"), model=model))


def test_runtime_missing_and_provider_refusal(monkeypatch):
    data = bundle(np.ones((1, 2), dtype="float32"))
    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, "onnxruntime", None)
        with pytest.raises(RuntimeUnavailableError):
            verify(data)
    monkeypatch.setattr(ort, "get_available_providers", lambda: [])
    with pytest.raises(RuntimeUnavailableError):
        verify(data)


def test_cli_real_execution_mismatch_and_sanitized_failure(tmp_path, monkeypatch, capsys):
    path = tmp_path / "private-artifact.efb"
    inputs = np.ones((2, 2), dtype="float32")
    path.write_bytes(bundle(inputs))
    monkeypatch.setattr(sys, "argv", ["edgeforge", "verify", str(path)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["passed"]
    path.write_bytes(bundle(inputs, inputs * 2))
    original = path.read_bytes()
    assert main() == 1
    assert json.loads(capsys.readouterr().out)["outputs"][0]["mismatched_cases"] == 2
    assert path.read_bytes() == original
    bad = identity_model("float32", [2])
    bad.graph.node[0].op_type = "MissingPrivateOperator"
    path.write_bytes(bundle(inputs, model=bad))
    assert main() == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err) == {"error": "runtime_error"}


def test_model_checker_fixture_is_valid():
    onnx.checker.check_model(identity_model("float32", [2]))


def test_multiple_real_inputs_and_outputs_are_all_checked():
    graph = helper.make_graph(
        [
            helper.make_node("Add", ["a", "b"], ["sum"]),
            helper.make_node("Sub", ["a", "b"], ["difference"]),
        ],
        "arithmetic",
        [helper.make_tensor_value_info(name, TensorProto.FLOAT, [2]) for name in ("a", "b")],
        [
            helper.make_tensor_value_info(name, TensorProto.FLOAT, [2])
            for name in ("sum", "difference")
        ],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)], ir_version=10)
    config = ModelConfig.model_validate(
        {
            "runtime": "onnx",
            "inputs": [{"name": n, "dtype": "float32", "shape": [2]} for n in ("b", "a")],
            "outputs": [
                {"name": n, "dtype": "float32", "shape": [2]} for n in ("difference", "sum")
            ],
        }
    )
    a = np.array([[1, 2], [-3, 4]], dtype="float32")
    b = np.array([[3, 4], [1, -2]], dtype="float32")
    stream = io.BytesIO()
    np.savez(stream, input__a=a, input__b=b, output__sum=a + b, output__difference=a - b)
    report = verify(pack(model.SerializeToString(), stream.getvalue(), config), atol=0, rtol=0)
    assert report["passed"]
    assert [row["name"] for row in report["outputs"]] == ["difference", "sum"]


def test_declared_provider_and_runtime_are_not_silently_replaced():
    inputs = np.ones((1, 2), dtype="float32")
    config = ModelConfig.model_validate(
        {
            "runtime": "onnx",
            "provider": "CUDAExecutionProvider",
            "inputs": [{"name": "x", "dtype": "float32", "shape": [2]}],
            "outputs": [{"name": "y", "dtype": "float32", "shape": [2]}],
        }
    )
    with pytest.raises(EdgeForgeError, match="only ONNX CPU"):
        verify(bundle(inputs, config=config))
    config = config.model_copy(update={"runtime": "executorch", "provider": "portable"})
    with pytest.raises(EdgeForgeError, match="only ONNX CPU"):
        verify(bundle(inputs, config=config))


def test_dynamic_output_is_checked_against_concrete_contract():
    model = identity_model("float32", [2])
    model.graph.node[0].op_type = "NonZero"
    model.graph.output[0].CopyFrom(
        helper.make_tensor_value_info("y", TensorProto.INT64, [1, "nonzero_count"])
    )
    config = ModelConfig.model_validate(
        {
            "runtime": "onnx",
            "inputs": [{"name": "x", "dtype": "float32", "shape": [2]}],
            "outputs": [{"name": "y", "dtype": "int64", "shape": [1, 2]}],
        }
    )
    with pytest.raises(RuntimeExecutionError, match="output"):
        verify(
            bundle(
                np.array([[0, 1]], dtype="float32"),
                np.zeros((1, 1, 2), dtype="int64"),
                model=model,
                config=config,
            )
        )


def test_external_weight_model_is_rejected_even_if_file_exists(tmp_path, monkeypatch):
    model = identity_model("float32", [2])
    model.graph.node[0].op_type = "Add"
    model.graph.node[0].input.append("weight")
    weight = onnx.numpy_helper.from_array(np.array([1, 1], dtype="float32"), "weight")
    onnx.external_data_helper.set_external_data(weight, location="weight.bin")
    (tmp_path / "weight.bin").write_bytes(weight.raw_data)
    weight.ClearField("raw_data")
    model.graph.initializer.append(weight)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeExecutionError, match="initialization"):
        verify(bundle(np.ones((1, 2), dtype="float32"), model=model))


def test_compare_cannot_substitute_for_execution(tmp_path, monkeypatch, capsys):
    x = np.arange(6, dtype=np.float32).reshape(3, 2)
    before, after = tmp_path / "original", tmp_path / "candidate"
    before.write_bytes(bundle(x))
    after.write_bytes(bundle(x, x + 1))
    original = after.read_bytes()
    monkeypatch.setattr(sys, "argv", ["edgeforge", "compare", str(before), str(after)])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["contract_changed"] is False
    for path, expected in [(before, True), (after, False)]:
        monkeypatch.setattr(sys, "argv", ["edgeforge", "verify", str(path)])
        assert main() == int(not expected)
        assert json.loads(capsys.readouterr().out)["passed"] is expected
    assert after.read_bytes() == original


@pytest.mark.parametrize("shape", [(3,), (1, 3)])
def test_inclusive_boundary_with_overflow_in_same_batch(shape):
    limit = np.finfo("float64").max
    actual = np.array([3.0, np.nextafter(3.0, 4.0), limit]).reshape(shape)
    expected = np.array([2.0, 2.0, -limit]).reshape(shape)
    data = bundle(actual, expected)
    for absolute, relative in [(1.0, 0.0), (0.0, 0.5)]:
        report = verify(data, atol=absolute, rtol=relative)
        assert report["outputs"][0]["mismatched_elements"] == 2
        assert not report["passed"]
    assert verify(data, atol=0, rtol=1.9)["outputs"][0]["mismatched_elements"] == 1
    assert verify(data, atol=0, rtol=2.0)["passed"]


def test_repeated_dimension_requires_square_cases_but_anonymous_axes_do_not():
    rectangular = np.arange(6, dtype="float32").reshape(1, 2, 3)
    square = np.arange(4, dtype="float32").reshape(1, 2, 2)
    named = identity_model("float32", ["private_axis", "private_axis"])
    assert verify(bundle(square, model=named))["passed"]
    with pytest.raises(EdgeForgeError, match="shared model dimension") as error:
        verify(bundle(rectangular, model=named))
    assert "private_axis" not in str(error.value)
    for axes in ([None, None], ["height", "width"]):
        assert verify(bundle(rectangular, model=identity_model("float32", axes)))["passed"]


def test_symbols_bind_across_independent_onnx_inputs():
    inputs = [
        {"name": name, "dtype": "float32", "shape": [size]}
        for name, size in (("left", 2), ("right", 3))
    ]
    outputs = [{"name": "out", "dtype": "float32", "shape": [2]}]
    config = ModelConfig.model_validate({"runtime": "onnx", "inputs": inputs, "outputs": outputs})
    graph = helper.make_graph(
        [helper.make_node("Identity", ["left"], ["out"])],
        "bindings",
        [
            helper.make_tensor_value_info(name, TensorProto.FLOAT, ["shared"])
            for name in ("left", "right")
        ],
        [helper.make_tensor_value_info("out", TensorProto.FLOAT, ["shared"])],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)], ir_version=10)
    data = io.BytesIO()
    left = np.ones((1, 2), dtype="float32")
    np.savez(
        data, input__left=left, input__right=np.ones((1, 3), dtype="float32"), output__out=left
    )
    with pytest.raises(EdgeForgeError, match="shared model dimension"):
        verify(pack(model.SerializeToString(), data.getvalue(), config))


def test_cpu_benchmark_receipt_and_mismatch(tmp_path, monkeypatch, capsys):
    path = tmp_path / "local.bundle"
    inputs = np.array([[1, 2], [3, 4]], dtype="int64")
    data = bundle(inputs)
    path.write_bytes(data)
    args = ["edgeforge", "benchmark", str(path), "--repeats"]
    monkeypatch.setattr(sys, "argv", [*args, "2"])
    assert main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["verification"] == verify(data)
    assert result["passed"] and result["warmups"] == 1
    assert len(result["samples_ns"]) == 2
    assert all(isinstance(n, int) and n >= 0 for n in result["samples_ns"])
    assert path.read_bytes() == data
    path.write_bytes(bundle(inputs, inputs + 1))
    assert main() == 1
    failed = json.loads(capsys.readouterr().out)
    assert failed["samples_ns"] == [] and not failed["passed"]
    for value in ("0", "21"):
        monkeypatch.setattr(sys, "argv", [*args, value])
        assert main() == 2
        error = capsys.readouterr()
        assert not error.out and json.loads(error.err) == {"error": "invalid_input"}


def test_late_disagreement_discards_partial_timings(monkeypatch):
    from edgeforge import inference

    results = iter([{"passed": True}, {"passed": True}, {"passed": False}])
    monkeypatch.setattr(inference, "verify", lambda data: next(results))
    receipt = inference.benchmark(b"fixture", 3)
    assert not receipt["passed"] and receipt["samples_ns"] == []
