"""End-to-end tests for the XQR command-line interface."""

from __future__ import annotations

import json
import os

from xqr.cli import main


def test_cli_version(capsys):
    rc = main(["version"])
    assert rc == 0
    assert "xqr" in capsys.readouterr().out.lower()


def test_cli_capacity_json(capsys):
    rc = main(["capacity", "--ecc-pct", "15", "--json"])
    assert rc == 0
    rows = json.loads(capsys.readouterr().out)
    by_n = {r["states"]: r for r in rows}
    assert by_n[6]["data_bytes"] == 8264
    assert by_n[6]["fits_8kb_raw"] is True
    assert by_n[4]["fits_8kb_raw"] is False


def test_cli_encode_info_decode_roundtrip(tmp_path, capsys):
    payload = os.urandom(1024)
    in_file = tmp_path / "in.bin"
    png_file = tmp_path / "sym.png"
    out_file = tmp_path / "out.bin"
    in_file.write_bytes(payload)

    rc = main(
        [
            "encode",
            str(in_file),
            "-o",
            str(png_file),
            "--kind",
            "color",
            "--states",
            "6",
            "--ecc-pct",
            "15",
            "--scale",
            "4",
            "--json",
        ]
    )
    assert rc == 0
    enc_meta = json.loads(capsys.readouterr().out)
    assert enc_meta["states"] == 6
    assert png_file.exists()

    rc = main(["info", str(png_file), "--json"])
    assert rc == 0
    info = json.loads(capsys.readouterr().out)
    assert info["header"]["kind"] == "color"
    assert info["header"]["original_len"] == 1024

    rc = main(["decode", str(png_file), "-o", str(out_file), "--json"])
    assert rc == 0
    dec = json.loads(capsys.readouterr().out)
    assert dec["success"] is True
    assert out_file.read_bytes() == payload
