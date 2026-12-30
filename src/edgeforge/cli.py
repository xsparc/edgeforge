"""Small CLI; JSON on stdout and stable error categories on stderr."""

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from .bundle import MAX_BUNDLE_BYTES, MAX_MODEL_BYTES, MAX_VECTOR_BYTES, pack, read_bounded, unpack
from .compare import compare
from .contracts import Manifest, ModelConfig
from .errors import EdgeForgeError, RuntimeExecutionError, RuntimeUnavailableError


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="edgeforge", description="Portable edge AI bundles")
    commands = root.add_subparsers(dest="command", required=True)
    build = commands.add_parser("pack", help="Build a reproducible deployment bundle")
    build.add_argument("--model", type=Path, required=True)
    build.add_argument("--vectors", type=Path, required=True)
    build.add_argument("--config", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    diff = commands.add_parser("compare", help="Compare two verified bundle contracts")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    inspect = commands.add_parser("inspect", help="Verify and inspect a bundle")
    inspect.add_argument("bundle", type=Path)
    verify = commands.add_parser("verify", help="Execute all reference cases with ONNX CPU")
    verify.add_argument("bundle", type=Path)
    verify.add_argument("--atol", type=float, default=1e-5)
    verify.add_argument("--rtol", type=float, default=1e-5)
    bench = commands.add_parser("benchmark", help="Time fresh ONNX CPU verifications")
    bench.add_argument("bundle", type=Path)
    bench.add_argument("--repeats", type=int, default=3, help="measured runs (1 to 20)")
    commands.add_parser("schema", help="Print the manifest JSON Schema")
    return root


def run(args: argparse.Namespace) -> dict:
    if args.command == "benchmark":
        from .inference import benchmark

        return benchmark(read_bounded(args.bundle, MAX_BUNDLE_BYTES), args.repeats)
    if args.command == "verify":
        from .inference import verify

        return dict(
            verify(read_bounded(args.bundle, MAX_BUNDLE_BYTES), atol=args.atol, rtol=args.rtol)
        )
    if args.command == "compare":
        return compare(
            unpack(read_bounded(args.before, MAX_BUNDLE_BYTES)),
            unpack(read_bounded(args.after, MAX_BUNDLE_BYTES)),
        )
    if args.command == "schema":
        return Manifest.model_json_schema()
    if args.command == "pack":
        config = ModelConfig.model_validate_json(read_bounded(args.config, 65536))
        data = pack(
            read_bounded(args.model, MAX_MODEL_BYTES),
            read_bounded(args.vectors, MAX_VECTOR_BYTES),
            config,
        )
        # Exclusive creation prevents accidental replacement of a model or previous result.
        bundle = unpack(data)
        with args.output.open("xb") as stream:
            stream.write(data)
    else:
        bundle = unpack(read_bounded(args.bundle, MAX_BUNDLE_BYTES))
    return {
        "bundle_sha256": bundle.sha256,
        "size_bytes": bundle.size_bytes,
        "manifest": bundle.manifest.model_dump(),
    }


def main() -> int:
    args = parser().parse_args()
    try:
        result = run(args)
        print(json.dumps(result, indent=2, allow_nan=False))
        if args.command == "compare" and result["contract_changed"]:
            return 1
        return int(args.command in {"verify", "benchmark"} and not result["passed"])
    except (EdgeForgeError, ValidationError, OSError) as exc:
        code = "io_error" if isinstance(exc, OSError) else "invalid_input"
        if isinstance(exc, RuntimeUnavailableError):
            code = "runtime_unavailable"
        elif isinstance(exc, RuntimeExecutionError):
            code = "runtime_error"
        print(json.dumps({"error": code}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
