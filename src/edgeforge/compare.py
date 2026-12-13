"""Compare verified deployment contracts without loading a model runtime."""

from typing import Any

from .bundle import Bundle
from .contracts import TensorSpec


def compare(before: Bundle, after: Bundle) -> dict[str, Any]:
    old, new = before.manifest, after.manifest
    changes: list[str] = []
    for field in ("runtime", "provider", "threads", "preprocessing"):
        if getattr(old.config, field) != getattr(new.config, field):
            changes.append(field)

    def tensors(side: str, left: list[TensorSpec], right: list[TensorSpec]) -> None:
        original = {s.name: s for s in left}
        candidate = {s.name: s for s in right}
        for name in sorted(original.keys() | candidate.keys()):
            prefix = f"{side}.{name}"
            if name not in original:
                changes.append(prefix + ".added")
            elif name not in candidate:
                changes.append(prefix + ".removed")
            else:
                for field in ("shape", "dtype"):
                    if getattr(original[name], field) != getattr(candidate[name], field):
                        changes.append(prefix + "." + field)
        if original.keys() == candidate.keys() and list(original) != list(candidate):
            changes.append(side + ".order")

    tensors("inputs", old.config.inputs, new.config.inputs)
    tensors("outputs", old.config.outputs, new.config.outputs)
    return {
        "schema_version": 1,
        "before_sha256": before.sha256,
        "after_sha256": after.sha256,
        "model_changed": old.model.sha256 != new.model.sha256,
        "vectors_changed": old.vectors.sha256 != new.vectors.sha256,
        "contract_changed": bool(changes),
        "changes": changes,
    }
