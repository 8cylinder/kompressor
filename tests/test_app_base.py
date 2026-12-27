"""Tests for the app-base requirements: help, completions, and pipe output."""

import shlex
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest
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
        kompressor,
        ["--completions"],
        env={
            "XDG_DATA_HOME": str(data_home),
            "BASH_COMPLETION_USER_DIR": "",
        },
    )

    assert result.exit_code == 0
    script = data_home / "bash-completion" / "completions" / "kompressor.bash"
    assert script.is_file()
    assert str(script) in result.output
    assert f"source {script}" in result.output


def test_completions_uses_bash_completion_user_dir(tmp_path):
    result = CliRunner().invoke(
        kompressor,
        ["--completions"],
        env={"BASH_COMPLETION_USER_DIR": str(tmp_path / "user")},
    )

    assert result.exit_code == 0
    script = tmp_path / "user" / "completions" / "kompressor.bash"
    assert script.is_file()
    assert str(script) in result.output


def test_completions_falls_back_to_local_share(tmp_path, monkeypatch):
    monkeypatch.delenv("BASH_COMPLETION_USER_DIR", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))

    result = CliRunner().invoke(kompressor, ["--completions"])

    assert result.exit_code == 0
    script = tmp_path / ".local" / "share" / "bash-completion" / "completions"
    assert (script / "kompressor.bash").is_file()


def test_completion_script_is_valid_bash():
    script = completions.generate_bash(kompressor, "kompressor-test", "0.3.0")

    assert (
        "complete -o nosort -o bashdefault -o default "
        "-F _kompressor_test_complete kompressor-test" in script
    )
    assert "compopt" in script
    assert "--convert" in script
    assert "jpeg png webp avif" in script
    assert " -h " in script and " --help " in script

    result = subprocess.run(
        ["bash", "-n"], input=script, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_completion_suggests_options_and_choice_values(tmp_path):
    script = tmp_path / "kompressor.bash"
    script.write_text(
        completions.generate_bash(kompressor, "kompressor", "0.3.0"),
        encoding="utf-8",
    )

    def complete(words):
        quoted = " ".join(shlex.quote(word) for word in words)
        command = f"""
        source {shlex.quote(str(script))}
        COMP_WORDS=({quoted})
        COMP_CWORD={len(words) - 1}
        COMPREPLY=()
        cur="${{COMP_WORDS[COMP_CWORD]}}"
        prev="${{COMP_WORDS[COMP_CWORD-1]}}"
        _kompressor_complete kompressor "$cur" "$prev"
        printf '%s\\n' "${{COMPREPLY[@]}}"
        """
        result = subprocess.run(
            ["bash", "-c", command],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout.splitlines()

    assert "--convert" in complete(["kompressor", "--conv"])
    assert set(complete(["kompressor", "--convert", ""])) == {
        "jpeg",
        "png",
        "webp",
        "avif",
    }
    assert complete(["kompressor", "--convert=w"]) == ["--convert=webp"]
    assert complete(["kompressor", "--convert", "web"]) == ["webp"]


def test_completions_warns_about_missing_bash(tmp_path, monkeypatch):
    monkeypatch.setattr(completions.shutil, "which", lambda _name: None)

    result = CliRunner().invoke(
        kompressor,
        ["--completions"],
        env={"XDG_DATA_HOME": str(tmp_path), "BASH_COMPLETION_USER_DIR": ""},
    )

    assert result.exit_code == 0
    assert "bash was not found" in result.output


@pytest.mark.parametrize(
    "args, is_tty, show_progress",
    [
        ([], True, False),
        (["-p"], True, True),
        (["--progress"], True, True),
        (["--progress"], False, False),
    ],
)
def test_progress_requires_flag_and_terminal(
    sample_png, monkeypatch, capsys, args, is_tty, show_progress
):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: is_tty)
    kompressor.main(
        [str(sample_png), "--no-compress", "--no-write-cmd", *args],
        standalone_mode=False,
    )

    output = capsys.readouterr().out
    assert sample_png.name in output
    assert ("■" in output) is show_progress
    assert ("\x1b[1A" in output) is show_progress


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
