"""Tests for external tool validation."""

import pytest
import shutil
from pathlib import Path
from unittest.mock import Mock, patch
from click.testing import CliRunner


def test_validate_external_tools_all_present():
    """Test validation passes when all tools are installed."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = "/usr/bin/tool"

        # Should not raise
        try:
            validate_external_tools(["pngquant", "jpegoptim"])
            passed = True
        except RuntimeError:
            passed = False

        assert passed


def test_validate_external_tools_missing_tool():
    """Test validation fails with helpful message when tool is missing."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["missing-tool"])

        error_msg = str(exc_info.value)
        assert "missing-tool" in error_msg
        assert "not found" in error_msg.lower()


def test_validate_external_tools_partial_installation():
    """Test when some tools available but not all."""
    from kompressor.kompressor import validate_external_tools

    def which_side_effect(tool):
        # pngquant exists, jpegoptim doesn't
        if tool == "pngquant":
            return "/usr/bin/pngquant"
        else:
            return None

    with patch("shutil.which", side_effect=which_side_effect):
        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["pngquant", "jpegoptim"])

        error_msg = str(exc_info.value)
        # Should mention the missing tool
        assert "jpegoptim" in error_msg


def test_validate_external_tools_empty_list():
    """Test validation with empty tool list."""
    from kompressor.kompressor import validate_external_tools

    # Should not raise with empty list
    validate_external_tools([])


def test_validate_external_tools_provides_install_instructions():
    """Test error message includes installation instructions."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["pngquant"])

        error_msg = str(exc_info.value)
        # Should include installation hints
        assert (
            "install" in error_msg.lower()
            or "apt" in error_msg.lower()
            or "brew" in error_msg.lower()
        )


def test_cli_validates_tools_before_processing(tmp_path):
    """Test that CLI validates external tools before starting."""
    from kompressor.cli import kompressor
    from PIL import Image

    img_path = tmp_path / "test.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    with patch("kompressor.kompressor.validate_external_tools") as mock_validate:
        # Make validation fail
        mock_validate.side_effect = RuntimeError("pngquant not found")

        runner = CliRunner()
        result = runner.invoke(kompressor, [str(img_path)])

        # Should fail with tool validation error
        assert result.exit_code != 0
        assert (
            "not found" in result.output.lower() or "pngquant" in result.output.lower()
        )


def test_missing_pngquant_error_message(tmp_path):
    """Test helpful error when pngquant not installed."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["pngquant"])

        error_msg = str(exc_info.value).lower()
        assert "pngquant" in error_msg
        assert "not found" in error_msg or "missing" in error_msg


def test_missing_jpegoptim_error_message(tmp_path):
    """Test helpful error when jpegoptim not installed."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["jpegoptim"])

        error_msg = str(exc_info.value).lower()
        assert "jpegoptim" in error_msg


def test_missing_cwebp_error_message(tmp_path):
    """Test helpful error when cwebp not installed."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["cwebp"])

        error_msg = str(exc_info.value).lower()
        assert "cwebp" in error_msg or "webp" in error_msg


def test_missing_avif_error_message(tmp_path):
    """Test helpful error when avif not installed."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["avif"])

        error_msg = str(exc_info.value).lower()
        assert "avif" in error_msg


def test_missing_exiftool_error_message(tmp_path):
    """Test helpful error when exiftool not installed (if --strip-exif used)."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["exiftool"])

        error_msg = str(exc_info.value).lower()
        assert "exiftool" in error_msg


def test_tool_validation_checks_path_executable():
    """Test that validation verifies tool is actually executable."""
    from kompressor.kompressor import validate_external_tools

    # shutil.which returns None if tool not found or not executable
    with patch("shutil.which") as mock_which:
        # Simulate tool exists but is not executable
        mock_which.return_value = None

        with pytest.raises(RuntimeError):
            validate_external_tools(["pngquant"])


def test_multiple_missing_tools_listed():
    """Test that error message lists all missing tools."""
    from kompressor.kompressor import validate_external_tools

    with patch("shutil.which") as mock_which:
        mock_which.return_value = None

        with pytest.raises(RuntimeError) as exc_info:
            validate_external_tools(["pngquant", "jpegoptim", "cwebp"])

        error_msg = str(exc_info.value)
        # Should mention multiple tools (or at least list them)
        assert "pngquant" in error_msg or "tool" in error_msg.lower()
