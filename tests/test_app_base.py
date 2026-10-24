"""Tests for the app-base requirements: help, completions, and pipe output."""

import subprocess
from unittest.mock import Mock, patch

from click.testing import CliRunner
from PIL import Image

from kompressor import completions
from kompressor.cli import kompressor


def test_dash_h_shows_help():
    result = CliRunner().invoke(kompressor, ["-h"])

    assert result.exit_code == 0
    assert "Usage:" in result.output


def test_completions_writes_script_to_xdg_data_home(tmp_path):
    data_home = tmp_path / "xdg"
    result = CliRunner().invoke(
        kompressor, ["--completions"], env={"XDG_DATA_HOME": str(data_home)}
    )

    assert result.exit_code == 0
    script = data_home / "bash-completion" / "completions" / "kompressor"
    assert script.is_file()
    assert str(script) in result.output
    assert f"source {script}" in result.output


def test_completions_falls_back_to_local_share(tmp_path, monkeypatch):
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))

    result = CliRunner().invoke(kompressor, ["--completions"])

    assert result.exit_code == 0
    script = tmp_path / ".local" / "share" / "bash-completion" / "completions"
    assert (script / "kompressor").is_file()


def test_completion_script_is_valid_bash():
    script = completions.build_script(kompressor, app_name="kompressor-test")

    assert (
        "complete -o nosort -F _kompressor_test_completions kompressor-test" in script
    )
    assert "compopt" in script
    assert "--convert" in script
    assert "jpeg png webp avif" in script
    assert "-h --help" in script or "--help -h" in script

    result = subprocess.run(
        ["bash", "-n"], input=script, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_completions_warns_about_old_bash(tmp_path, monkeypatch):
    monkeypatch.setattr(completions, "bash_version", lambda: (3, 2))

    result = CliRunner().invoke(
        kompressor, ["--completions"], env={"XDG_DATA_HOME": str(tmp_path)}
    )

    assert result.exit_code == 0
    assert "3.2" in result.output
    assert "4.4" in result.output
    assert "macOS" in result.output
    assert "zsh" in result.output


def test_table_output_has_no_ansi_when_piped(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    image_path = tmp_path / "test_image.png"
    Image.new("RGB", (10, 10), "red").save(image_path, "PNG")
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    with patch("kompressor.cli.Compress") as MockCompress:
        instance = Mock()
        instance.compress.return_value = Mock(
            source_image=image_path,
            compressed_image=output_dir / "test_image.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(10, 10),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = instance

        result = CliRunner().invoke(
            kompressor, [str(image_path), "--table", "-o", str(output_dir)]
        )

    assert result.exit_code == 0
    assert "test_image.png" in result.output
    assert "\x1b[" not in result.output
