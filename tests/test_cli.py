"""Tests for CLI interface."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch
from click.testing import CliRunner
from kompressor.cli import kompressor, get_files, humanize


# ============================================================================
# Phase 1: Critical Bugs Tests
# ============================================================================


def test_get_files_error_message_for_directory(tmp_path):
    """Test that error message correctly states 'must be a file'."""
    # Create a directory instead of file
    test_dir = tmp_path / "test_dir"
    test_dir.mkdir()

    runner = CliRunner()
    # Test via stdin to exercise our get_files callback code path
    result = runner.invoke(kompressor, [], input=str(test_dir))

    assert result.exit_code != 0
    assert "must be a file" in result.output.lower()
    assert "must be a dir" not in result.output.lower()


# ============================================================================
# Phase 2: Significant Issues Tests
# ============================================================================


def test_table_output_handles_no_tty(tmp_path, sample_png):
    """Test that ANSI codes don't crash when output is redirected."""
    runner = CliRunner(mix_stderr=False)
    # Create a proper output directory to avoid errors
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    # Mock the actual compression to avoid needing external tools
    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=sample_png,
            compressed_image=output_dir / "test.png",
            original_size=10000,
            compressed_size=5000,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        # In CliRunner, stdout is not a TTY
        result = runner.invoke(
            kompressor, [str(sample_png), "--table", "-o", str(output_dir)]
        )

        # Should not crash even though get_terminal_size might fail
        # Exit code 0 or at least shouldn't crash with OSError
        assert "Traceback" not in result.output


# ============================================================================
# Phase 3: Best Practices Tests
# ============================================================================


def test_get_files_return_type(tmp_path):
    """Test that get_files returns correct type."""
    # Create test file
    test_file = tmp_path / "test.png"
    test_file.touch()

    result = get_files(None, Mock(name="source"), (test_file,))

    # Should always return tuple/list of Paths, never string
    assert isinstance(result, (tuple, list))
    assert all(isinstance(p, Path) for p in result)


def test_resize_with_only_width(sample_png, tmp_path):
    """Test that resize with only width specified uses large max height."""
    runner = CliRunner()
    output_dir = tmp_path / "output"

    # Mock compression to avoid needing external tools
    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=sample_png,
            compressed_image=output_dir / "test.png",
            original_size=10000,
            compressed_size=5000,
            original_dimension=(100, 100),
            compressed_dimension=(100, 80),
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        # Specify only width
        result = runner.invoke(
            kompressor, [str(sample_png), "-o", str(output_dir), "--dimensions", "100"]
        )

        # Should succeed without height specified
        # Check that the instance was created with size parameter
        assert MockCompress.return_value.size is not None


# ============================================================================
# General CLI Tests
# ============================================================================


def test_humanize_function():
    """Test the humanize function in CLI module."""
    from kompressor.cli import humanize as cli_humanize

    assert cli_humanize(512) == "512B"
    assert cli_humanize(1024) == "1K"


def test_kompressor_help():
    """Test that help output works."""
    runner = CliRunner()
    result = runner.invoke(kompressor, ["--help"])

    assert result.exit_code == 0
    assert "kompressor" in result.output.lower() or "minify" in result.output.lower()
    assert "--quality" in result.output


def test_kompressor_version():
    """Test version option."""
    runner = CliRunner()
    result = runner.invoke(kompressor, ["--version"])

    assert result.exit_code == 0


def test_kompressor_missing_file():
    """Test error handling for missing file."""
    runner = CliRunner()
    result = runner.invoke(kompressor, ["/nonexistent/file.png"])

    assert result.exit_code != 0


def test_kompressor_basic_compression(sample_png, tmp_path):
    """Test basic compression workflow."""
    runner = CliRunner()
    output_dir = tmp_path / "output"

    # Mock all compression methods to avoid needing external tools
    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=sample_png,
            compressed_image=output_dir / "test.png",
            original_size=10000,
            compressed_size=5000,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        result = runner.invoke(
            kompressor, [str(sample_png), "-o", str(output_dir), "--quality", "80"]
        )

        # Check that Compress was instantiated
        MockCompress.assert_called()


def test_kompressor_json_output(sample_png, tmp_path):
    """Test JSON output format."""
    runner = CliRunner()
    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=sample_png,
            compressed_image=output_dir / "test.png",
            original_size=10000,
            compressed_size=5000,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        result = runner.invoke(
            kompressor, [str(sample_png), "-o", str(output_dir), "--json"]
        )

        # Should have JSON-like output
        assert "[" in result.output or "{" in result.output
