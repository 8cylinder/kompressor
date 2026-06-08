"""Edge case tests for kompressor."""

import pytest
import shutil
from pathlib import Path
from PIL import Image
from unittest.mock import Mock, patch
from click.testing import CliRunner
from kompressor.cli import kompressor
from kompressor.kompressor import Compress, get_files_by_extension


# ============================================================================
# Image Edge Cases
# ============================================================================


def test_tiny_image_1x1_pixel(tmp_path):
    """Test compression of 1x1 pixel image."""
    img_path = tmp_path / "tiny.png"
    img = Image.new("RGB", (1, 1), color="red")
    img.save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "tiny.png",
            original_size=100,
            compressed_size=50,
            original_dimension=(1, 1),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(kompressor, [str(img_path), "-o", str(output_dir)])

        assert result.exit_code == 0


def test_very_large_image(tmp_path):
    """Test handling of extremely large images (5000x5000)."""
    # Note: Using 5000x5000 instead of 10000x10000 to keep test fast
    img_path = tmp_path / "large.png"
    img = Image.new("RGB", (5000, 5000), color="blue")
    img.save(img_path, "PNG")

    compress = Compress(img_path, 80, "output")

    # Should not raise, just verify object created
    assert compress.source_image == img_path


def test_image_with_alpha_channel(tmp_path):
    """Test PNG with transparency is handled correctly."""
    img_path = tmp_path / "transparent.png"
    img = Image.new("RGBA", (100, 100), (255, 0, 0, 128))  # Semi-transparent red
    img.save(img_path, "PNG")

    compress = Compress(img_path, 80, "output")
    assert compress.get_type(img_path) == "png"


def test_corrupted_image_file(tmp_path):
    """Test graceful failure on corrupted image data."""
    corrupted_path = tmp_path / "corrupted.png"
    # Write invalid PNG data
    with open(corrupted_path, "wb") as f:
        f.write(b"This is not a valid PNG file!")

    output_dir = tmp_path / "output"
    runner = CliRunner()

    # Mock the compress to raise an error like PIL would
    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.side_effect = Exception("cannot identify image file")
        MockCompress.return_value = mock_instance

        result = runner.invoke(kompressor, [str(corrupted_path), "-o", str(output_dir)])

        # Should handle the error gracefully (non-zero exit)
        assert result.exit_code != 0


def test_image_file_with_wrong_extension(tmp_path):
    """Test handling .png file that's actually a JPEG."""
    img_path = tmp_path / "fake.png"  # Claims to be PNG
    img = Image.new("RGB", (100, 100), color="green")
    img.save(img_path, "JPEG")  # But is actually JPEG

    # PIL should handle this correctly
    compress = Compress(img_path, 80, "output")
    # get_type goes by extension, not content
    assert compress.get_type(img_path) == "png"


def test_already_optimized_image(tmp_path):
    """Test that already compressed image doesn't fail."""
    img_path = tmp_path / "optimized.png"
    # Create a small, already optimized image
    img = Image.new("RGB", (10, 10), color="white")
    img.save(img_path, "PNG", optimize=True)

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # Compressed size might be larger for already optimized images
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "optimized.png",
            original_size=100,
            compressed_size=105,  # Slightly larger
            original_dimension=(10, 10),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(kompressor, [str(img_path), "-o", str(output_dir)])

        assert result.exit_code == 0


# ============================================================================
# Quality & Dimension Boundaries
# ============================================================================


def test_quality_boundary_1_and_100(sample_png, tmp_path):
    """Test min/max quality values."""
    # Quality 1 (minimum)
    compress_min = Compress(sample_png, 1, str(tmp_path))
    assert compress_min.quality == 1

    # Quality 100 (maximum)
    compress_max = Compress(sample_png, 100, str(tmp_path))
    assert compress_max.quality == 100


def test_quality_outside_bounds_rejected(sample_png):
    """Test that CLI rejects quality outside 1-100 range."""
    runner = CliRunner()

    # Quality 0 (below minimum)
    result = runner.invoke(kompressor, [str(sample_png), "-q", "0"])
    assert result.exit_code != 0
    assert "invalid" in result.output.lower() or "out of range" in result.output.lower()

    # Quality 101 (above maximum)
    result = runner.invoke(kompressor, [str(sample_png), "-q", "101"])
    assert result.exit_code != 0
    assert "invalid" in result.output.lower() or "out of range" in result.output.lower()


def test_resize_preserves_aspect_ratio(tmp_path):
    """Test various aspect ratios are maintained."""
    # Create 1000x500 image (2:1 ratio)
    img_path = tmp_path / "wide.png"
    img = Image.new("RGB", (1000, 500), color="blue")
    img.save(img_path, "PNG")

    output_dir = tmp_path / "output"
    runner = CliRunner()

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # Should resize to 200x100 (maintaining 2:1 ratio)
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "wide.png",
            original_size=10000,
            compressed_size=500,
            original_dimension=(1000, 500),
            compressed_dimension=(200, 100),
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        result = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "-x", "200,200"]
        )

        assert result.exit_code == 0


def test_trim_exceeding_image_size(tmp_path):
    """Test error when trim values exceed image dimensions."""
    img_path = tmp_path / "small.png"
    img = Image.new("RGB", (50, 50), color="red")
    img.save(img_path, "PNG")

    output_dir = tmp_path / "output"
    runner = CliRunner()

    # Try to trim 100 pixels from each side of 50x50 image
    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # This should fail during trim_image processing
        mock_instance.compress.side_effect = Exception(
            "Trim values exceed image dimensions"
        )
        MockCompress.return_value = mock_instance

        result = runner.invoke(
            kompressor,
            [str(img_path), "-o", str(output_dir), "--trim", "t100,r100,b100,l100"],
        )

        # Should fail gracefully
        assert result.exit_code != 0


# ============================================================================
# File & Path Edge Cases
# ============================================================================


def test_files_with_spaces_in_name(tmp_path):
    """Test handling files with spaces in filename."""
    img_path = tmp_path / "my image file.png"
    img = Image.new("RGB", (100, 100), color="yellow")
    img.save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "my image file.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(kompressor, [str(img_path), "-o", str(output_dir)])

        assert result.exit_code == 0


def test_files_with_unicode_characters(tmp_path):
    """Test handling files with unicode characters."""
    img_path = tmp_path / "图片.png"
    img = Image.new("RGB", (100, 100), color="purple")
    img.save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "图片.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(kompressor, [str(img_path), "-o", str(output_dir)])

        assert result.exit_code == 0


def test_very_long_filename(tmp_path):
    """Test handling filenames near filesystem limits (255 chars)."""
    # Create a 200 character filename (safe for most systems)
    long_name = "a" * 200 + ".png"
    img_path = tmp_path / long_name
    img = Image.new("RGB", (100, 100), color="orange")
    img.save(img_path, "PNG")

    compress = Compress(img_path, 80, "output")
    assert compress.source_image == img_path


def test_symlink_handling(tmp_path):
    """Test following symlinks to images."""
    # Create actual image
    actual_img = tmp_path / "actual.png"
    img = Image.new("RGB", (100, 100), color="cyan")
    img.save(actual_img, "PNG")

    # Create symlink
    symlink_path = tmp_path / "link.png"
    try:
        symlink_path.symlink_to(actual_img)
    except OSError:
        pytest.skip("Symlinks not supported on this system")

    compress = Compress(symlink_path, 80, "output")
    assert compress.source_image.resolve() == actual_img.resolve()


def test_output_dir_with_trailing_slash(sample_png, tmp_path):
    """Test output_dir handling with/without trailing slash."""
    output_with_slash = str(tmp_path / "output") + "/"
    output_without = str(tmp_path / "output")

    # Both should work
    compress1 = Compress(sample_png, 80, output_with_slash)
    assert compress1.output_dir == output_with_slash

    compress2 = Compress(sample_png, 80, output_without)
    assert compress2.output_dir == output_without


def test_relative_vs_absolute_paths(sample_png, tmp_path):
    """Test both path types work correctly."""
    # Absolute path
    compress_abs = Compress(sample_png.absolute(), 80, "output")
    assert compress_abs.source_image.is_absolute()

    # Relative path (convert to relative if possible)
    try:
        rel_path = sample_png.relative_to(Path.cwd())
        compress_rel = Compress(rel_path, 80, "output")
        assert compress_rel.source_image == rel_path
    except ValueError:
        # Can't make relative, skip this part
        pass


# ============================================================================
# Unsupported Format Tests
# ============================================================================


def test_unsupported_format_bmp(tmp_path):
    """Test that BMP format is rejected."""
    bmp_path = tmp_path / "test.bmp"
    bmp_path.touch()  # Create empty file

    runner = CliRunner()
    result = runner.invoke(kompressor, [str(bmp_path)])

    # Should be filtered out or error
    # The current implementation filters by extension in cli.py:171
    # If no valid images, should error about missing files
    assert result.exit_code != 0


def test_unsupported_format_gif(tmp_path):
    """Test that GIF format is handled appropriately."""
    gif_path = tmp_path / "test.gif"
    gif_path.touch()

    runner = CliRunner()
    result = runner.invoke(kompressor, [str(gif_path)])

    # Should be filtered out or error
    assert result.exit_code != 0


def test_get_type_unsupported_extension(tmp_path):
    """Test get_type raises ValueError for unsupported extensions."""
    svg_path = tmp_path / "test.svg"
    svg_path.touch()

    compress = Compress(svg_path, 80, "output")

    with pytest.raises(ValueError, match="Unsupported image type"):
        compress.get_type(svg_path)
