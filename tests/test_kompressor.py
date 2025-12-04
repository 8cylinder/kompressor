"""Tests for core kompressor compression functionality."""

import pytest
import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from kompressor.kompressor import (
    Compress,
    ImageData,
    humanize,
    scale_image,
    image_dimensions,
    convert_image,
    trim_image,
    strip_exif,
)


# ============================================================================
# Phase 1: Critical Bugs Tests
# ============================================================================


def test_compress_avif_calls_run_cmd(sample_png, tmp_path):
    """Test that compress_avif actually executes the avif command."""
    compress = Compress(sample_png, 80, str(tmp_path))
    dest_image = tmp_path / "test.avif"

    with patch.object(Compress, "run_cmd") as mock_run_cmd:
        compress.compress_avif(dest_image)

        # Verify run_cmd was called with avif command
        mock_run_cmd.assert_called_once()
        cmd = mock_run_cmd.call_args[0][0]
        assert "avif" in cmd
        assert "--quality" in cmd
        assert str(dest_image) in " ".join(cmd)


def test_make_filenames_type_safety(sample_png, tmp_path):
    """Test that make_filenames handles None correctly."""
    compress = Compress(sample_png, 80, "output")
    # Should not require source rename
    dest_name, source_new_name = compress.make_filenames(tmp_path)

    assert dest_name is not None
    assert isinstance(dest_name, Path)
    # source_new_name should be None when no source_extra_name set
    assert source_new_name is None


def test_run_cmd_raises_on_failure():
    """Test that run_cmd raises exception when subprocess fails."""
    with pytest.raises(subprocess.CalledProcessError):
        # Use 'false' command which always returns exit code 1
        Compress.run_cmd(["false"])


def test_run_cmd_with_failing_tool(sample_png, tmp_path):
    """Test compression fails gracefully when external tool errors."""
    compress = Compress(sample_png, 80, str(tmp_path))

    # Mock pngquant to fail
    with patch("subprocess.run") as mock_run:
        mock_run.side_effect = subprocess.CalledProcessError(1, "pngquant")

        with pytest.raises(subprocess.CalledProcessError):
            compress.compress_png(sample_png)


# ============================================================================
# Phase 2: Significant Issues Tests
# ============================================================================


def test_strip_exif_no_stdout_output(sample_jpeg_with_exif, tmp_path, capsys):
    """Test that strip_exif doesn't print to stdout."""
    test_image = tmp_path / "test.jpg"
    shutil.copy(sample_jpeg_with_exif, test_image)

    with patch("subprocess.run") as mock_run:
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "1 image files updated"
        mock_result.stderr = ""
        mock_run.return_value = mock_result

        result = strip_exif(test_image)

    captured = capsys.readouterr()
    # Should not print anything to stdout
    assert captured.out == ""
    # Result should be boolean
    assert isinstance(result, bool)


def test_compress_convert_default_is_none(sample_png):
    """Test that convert attribute defaults to None, not empty string."""
    compress = Compress(sample_png, 80, "output")

    # Should be None, not empty string
    assert compress.convert is None
    assert compress.convert is not ""

    # Type checking: should work with None
    if compress.convert:
        # This block should not execute
        pytest.fail("convert should be falsy when None")


# ============================================================================
# Phase 3: Best Practices Tests
# ============================================================================


def test_convert_image_only_deletes_after_success(sample_png, tmp_path):
    """Test that original is only deleted after successful conversion."""
    test_image = tmp_path / "test.png"
    shutil.copy(sample_png, test_image)

    with patch("PIL.Image.open") as mock_open:
        # Simulate save failure
        mock_img = Mock()
        mock_img.save.side_effect = IOError("Save failed")
        mock_img.__enter__ = Mock(return_value=mock_img)
        mock_img.__exit__ = Mock(return_value=False)
        mock_open.return_value = mock_img

        with pytest.raises(IOError):
            convert_image(test_image, "webp")

        # Original should still exist since save failed
        assert test_image.exists()


# ============================================================================
# General Functionality Tests
# ============================================================================


def test_humanize_bytes():
    """Test humanize function for byte conversion."""
    assert humanize(512) == "512B"
    assert humanize(1024) == "1K"
    assert humanize(1024 * 1024) == "1.0M"  # Function uses 1 decimal for M/G units
    assert humanize(1024 * 1024 * 1024) == "1.0G"


def test_image_dimensions(sample_png):
    """Test getting image dimensions."""
    dims = image_dimensions(sample_png)
    assert dims == (100, 100)


def test_scale_image(large_png, tmp_path):
    """Test scaling image to fit within bounds."""
    test_image = tmp_path / "scale_test.png"
    shutil.copy(large_png, test_image)

    new_dims = scale_image(test_image, 500, 400)

    # Should be scaled down
    assert new_dims[0] <= 500
    assert new_dims[1] <= 400
    # Aspect ratio should be maintained (1000:800 = 1.25:1)
    assert abs(new_dims[0] / new_dims[1] - 1.25) < 0.01


def test_trim_image(sample_png, tmp_path):
    """Test trimming pixels from image edges."""
    test_image = tmp_path / "trim_test.png"
    shutil.copy(sample_png, test_image)

    # Trim 10 pixels from each side
    trim_values = {"t": 10, "r": 10, "b": 10, "l": 10}
    new_dims = trim_image(test_image, trim_values)

    # Should be 80x80 (100 - 10 - 10 on each side)
    assert new_dims == (80, 80)


def test_compress_class_initialization(sample_png):
    """Test Compress class initializes correctly."""
    compress = Compress(sample_png, 85, "output_dir")

    assert compress.source_image == sample_png
    assert compress.quality == 85
    assert compress.output_dir == "output_dir"
    assert compress.do_compress is True
    assert compress.dest_extra_name == ""
    assert compress.source_extra_name == ""


def test_get_type(sample_png, sample_jpeg, sample_webp):
    """Test image type detection."""
    compress = Compress(sample_png, 80, "output")

    assert compress.get_type(sample_png) == "png"
    assert compress.get_type(sample_jpeg) == "jpeg"
    assert compress.get_type(sample_webp) == "webp"


def test_get_type_unsupported(tmp_path):
    """Test that unsupported image types raise ValueError."""
    fake_image = tmp_path / "test.bmp"
    fake_image.touch()

    compress = Compress(fake_image, 80, "output")

    with pytest.raises(ValueError, match="Unsupported image type"):
        compress.get_type(fake_image)
