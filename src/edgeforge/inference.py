"""Execute trusted local bundles with an explicit ONNX CPU provider."""

import math
from time import perf_counter_ns
from typing import Any, TypedDict

import numpy as np

from .bundle import load_vectors, unpack
from .contracts import TensorSpec
from .errors import EdgeForgeError, RuntimeExecutionError, RuntimeUnavailableError

ORT_TYPES = {
    "float32": "tensor(float)",
    "float64": "tensor(double)",
    "int32": "tensor(int32)",
    "int64": "tensor(int64)",
    "uint8": "tensor(uint8)",
    "bool": "tensor(bool)",
}


class OutputAgreement(TypedDict):
    name: str
    mismatched_cases: int
    mismatched_elements: int


class VerificationReport(TypedDict):
    schema_version: int
    bundle_sha256: str
    model_sha256: str
    runtime: str
    runtime_version: str
    provider: str
    threads: int
    cases: int
    passed: bool
    atol: float
    rtol: float
    outputs: list[OutputAgreement]


def _metadata(actual: list[Any], declared: list[TensorSpec], dimensions: dict[str, int]) -> None:
    by_name = {item.name: item for item in actual}
    if len(by_name) != len(actual) or set(by_name) != {spec.name for spec in declared}:
        raise EdgeForgeError("model tensor names differ from the bundle")
    for spec in declared:
        item = by_name[spec.name]
        if item.type != ORT_TYPES[spec.dtype] or len(item.shape) != len(spec.shape):
            raise EdgeForgeError("model tensor dtype or rank differs from the bundle")
        for actual_dim, expected_dim in zip(item.shape, spec.shape, strict=True):
            if isinstance(actual_dim, str) and actual_dim:
                if dimensions.setdefault(actual_dim, expected_dim) != expected_dim:
                    raise EdgeForgeError("conflicting sizes for a shared model dimension")
            if isinstance(actual_dim, int) and actual_dim != expected_dim:
                raise EdgeForgeError("model tensor shape differs from the bundle")


def verify(data: bytes, *, atol: float = 1e-5, rtol: float = 1e-5) -> VerificationReport:
    """Verify every case; integer/bool outputs compare exactly, floats use tolerances.

    The case axis belongs to the vector archive, not to an implicit model batch.
    Execution is in-process and is not a sandbox or a resource/time quota.
    """
    for tolerance in (atol, rtol):
        if isinstance(tolerance, bool) or not isinstance(tolerance, (float, int)):
            raise EdgeForgeError("tolerances must be finite nonnegative numbers")
        try:
            valid = math.isfinite(tolerance) and tolerance >= 0
        except OverflowError:
            valid = False
        if not valid:
            raise EdgeForgeError("tolerances must be finite nonnegative numbers")
    bundle = unpack(data)
    config = bundle.manifest.config
    if config.runtime != "onnx" or config.provider != "CPUExecutionProvider":
        raise EdgeForgeError("verification supports only ONNX CPUExecutionProvider")
    try:
        import onnxruntime as ort
    except (ImportError, OSError) as error:
        raise RuntimeUnavailableError("install the onnx extra") from error
    if "CPUExecutionProvider" not in ort.get_available_providers():
        raise RuntimeUnavailableError("CPUExecutionProvider is unavailable")
    try:
        options = ort.SessionOptions()
        options.intra_op_num_threads = config.threads
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.log_severity_level = 4
        options.add_session_config_entry("session.load_model_format", "ONNX")
        session = ort.InferenceSession(
            bundle.model, sess_options=options, providers=["CPUExecutionProvider"]
        )
        session.disable_fallback()
        if session.get_providers() != ["CPUExecutionProvider"]:
            raise RuntimeExecutionError("unexpected execution provider")
        # ONNX named dimensions share a scope across the model interface.
        dimensions: dict[str, int] = {}
        _metadata(session.get_inputs(), config.inputs, dimensions)
        _metadata(session.get_outputs(), config.outputs, dimensions)
        if session.get_overridable_initializers():
            raise EdgeForgeError("overridable initializers are not supported")
    except EdgeForgeError:
        raise
    except Exception as error:
        raise RuntimeExecutionError("model initialization failed") from error
    vectors = load_vectors(bundle.vectors, config)
    cases = len(vectors[f"input__{config.inputs[0].name}"])
    summaries: list[OutputAgreement] = [
        {"name": spec.name, "mismatched_cases": 0, "mismatched_elements": 0}
        for spec in config.outputs
    ]
    for case in range(cases):
        feeds = {}
        for spec in config.inputs:
            value = np.array(vectors[f"input__{spec.name}"][case], copy=True)
            if spec.name in config.preprocessing:
                affine = config.preprocessing[spec.name]
                with np.errstate(over="ignore", invalid="ignore"):
                    value = (value.astype(np.float64) * affine.scale + affine.offset).astype(
                        spec.dtype
                    )
                if not np.isfinite(value).all():
                    raise EdgeForgeError("preprocessing produced nonfinite input")
            # np.ascontiguousarray changes scalar shape (); copy preserves it.
            feeds[spec.name] = value.copy(order="C")
        try:
            actual_outputs = session.run([spec.name for spec in config.outputs], feeds)
        except Exception as error:
            raise RuntimeExecutionError("model execution failed") from error
        if len(actual_outputs) != len(config.outputs):
            raise RuntimeExecutionError("runtime output count differs from the bundle")
        for actual, spec, summary in zip(actual_outputs, config.outputs, summaries, strict=True):
            if (
                not isinstance(actual, np.ndarray)
                or actual.dtype != np.dtype(spec.dtype)
                or actual.shape != tuple(spec.shape)
                or not np.isfinite(actual).all()
            ):
                raise RuntimeExecutionError("runtime output violates its tensor contract")
            expected = vectors[f"output__{spec.name}"][case]
            if spec.dtype in {"float32", "float64"}:
                a, e = actual.astype(np.float64), expected.astype(np.float64)
                # Dividing both operands first can move an exact boundary by one ULP.
                # Scale only when the difference and allowance both overflow.
                with np.errstate(over="ignore", under="ignore"):
                    delta = np.abs(a - e)
                    allowance = float(atol) + float(rtol) * np.abs(e)
                    equal = delta <= allowance
                    ambiguous = np.isinf(delta) & np.isinf(allowance)
                    if np.any(ambiguous):
                        half_delta = np.abs(a * 0.5 - e * 0.5)
                        half_allowance = float(atol) * 0.5 + float(rtol) * (np.abs(e) * 0.5)
                        equal = np.where(ambiguous, half_delta <= half_allowance, equal)
            else:
                equal = actual == expected
            mismatched = int(np.count_nonzero(~equal))
            summary["mismatched_elements"] += mismatched
            summary["mismatched_cases"] += int(mismatched > 0)
    return {
        "schema_version": 1,
        "bundle_sha256": bundle.sha256,
        "model_sha256": bundle.manifest.model.sha256,
        "runtime": "onnx",
        "runtime_version": ort.__version__,
        "provider": "CPUExecutionProvider",
        "threads": config.threads,
        "cases": cases,
        "passed": all(summary["mismatched_elements"] == 0 for summary in summaries),
        "atol": float(atol),
        "rtol": float(rtol),
        "outputs": summaries,
    }


def benchmark(data: bytes, repeats: int = 3) -> dict[str, object]:
    """Measure complete CPU verifications with fresh sessions after one warmup."""
    if type(repeats) is not int or not 1 <= repeats <= 20:
        raise EdgeForgeError("expected 1 to 20 measured verifications")
    report = verify(data)
    samples: list[int] = []
    if report["passed"]:
        for _ in range(repeats):
            start = perf_counter_ns()
            report = verify(data)
            elapsed = perf_counter_ns() - start
            if not report["passed"]:
                samples.clear()
                break
            samples.append(elapsed)
    return {
        "schema_version": 1,
        "scope": "onnx_cpu_full_verification",
        "warmups": 1,
        "requested_repeats": repeats,
        "samples_ns": samples,
        "passed": report["passed"],
        "verification": report,
    }
