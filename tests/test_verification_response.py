import json
import sys
from pathlib import Path

import pytest
from test_bundle_identity_export import pair

from edgeforge.cli import main
from edgeforge.comparison_bundle import create_bundle, encode_bundle, render_bundle
from edgeforge.verification_response import (
    BundleVerificationResponse,
    read_bundle_verification_response,
)


def test_cli_schema_and_actual_responses(tmp_path, monkeypatch, capsys):
    def cli(args):
        monkeypatch.setattr(sys, "argv", ["edgeforge", *map(str, args)])
        return main()

    assert cli(["comparison-bundle-verification-schema"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert schema == BundleVerificationResponse.model_json_schema()
    assert schema == json.loads(
        Path("schemas/bundle-verification-response.schema.json").read_text()
    )
    bundle = create_bundle(*pair())
    path = tmp_path / "bundle"
    path.write_bytes(encode_bundle(bundle))
    commands = [["comparison-bundle-verify", path]]
    for format in ("html", "csv"):
        export = tmp_path / format
        export.write_bytes(render_bundle(bundle, format))
        commands.append(["comparison-bundle-verify-export", path, export, "--format", format])
    for command in commands:
        assert cli(command) == 0
        response = read_bundle_verification_response(capsys.readouterr().out.encode())
        assert response.verified and not response.source_checked and not response.identity_checked
    path.write_bytes(b"{}")
    assert cli(commands[0]) == 2
    assert not capsys.readouterr().out


@pytest.mark.parametrize(
    "update",
    [
        {"schema_version": True},
        {"verified": 1},
        {"verified": False},
        {"source_checked": 1},
        {"identity_checked": "true"},
        {"interpretation": "attested"},
        {"extra": 1},
    ],
)
def test_rejects_false_or_unsupported_claims(update):
    value = dict(
        schema_version=1,
        verified=True,
        source_checked=False,
        identity_checked=False,
        interpretation="local_source_consistency_only",
    )
    with pytest.raises(ValueError):
        read_bundle_verification_response(json.dumps(value | update).encode())


@pytest.mark.parametrize(
    "raw", [b"{}", b"[]", b" " * 4097, b'{"verified":true,"verified":true}', b"\xff"]
)
def test_malformed(raw):
    with pytest.raises(ValueError):
        read_bundle_verification_response(raw)
