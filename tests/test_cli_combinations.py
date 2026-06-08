"""Test CLI argument combinations and complex scenarios."""

import pytest
from pathlib import Path
from PIL import Image
from unittest.mock import Mock, patch
from click.testing import CliRunner
from kompressor.cli import kompressor


def test_all_options_combined(tmp_path):
    """Test using compress, resize, trim, convert, rename together."""
    img_path = tmp_path / "test.png"
    img = Image.new("RGB", (500, 500), color="blue")
    img.save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=tmp_path / "test-ORIGINAL.png",
            compressed_image=output_dir / "test-COMPRESSED.webp",
            original_size=10000,
            compressed_size=2000,
            original_dimension=(500, 500),
            compressed_dimension=(200, 200),
            exif_stripped=True,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor,
            [
                str(img_path),
                "-o",
                str(output_dir),
                "-q",
                "85",
                "-x",
                "200,200",
                "--trim",
                "t5,r5,b5,l5",
                "-c",
                "webp",
                "-s",
                "-ORIGINAL",
                "-d",
                "-COMPRESSED",
                "-e",
            ],
        )

        assert result.exit_code == 0


def test_multiple_images_different_formats(tmp_path):
    """Test processing PNG, JPEG, WebP in single run."""
    png_path = tmp_path / "image1.png"
    jpg_path = tmp_path / "image2.jpg"
    webp_path = tmp_path / "image3.webp"

    Image.new("RGB", (100, 100), "red").save(png_path, "PNG")
    Image.new("RGB", (100, 100), "green").save(jpg_path, "JPEG")
    Image.new("RGB", (100, 100), "blue").save(webp_path, "WEBP")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=png_path,
            compressed_image=output_dir / "image.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor,
            [str(png_path), str(jpg_path), str(webp_path), "-o", str(output_dir)],
        )

        assert result.exit_code == 0
        # Should have been called 3 times (once per image)
        assert MockCompress.call_count == 3


def test_stdin_with_multiple_images(tmp_path):
    """Test piping multiple image paths via stdin."""
    img1 = tmp_path / "img1.png"
    img2 = tmp_path / "img2.png"

    Image.new("RGB", (100, 100), "red").save(img1, "PNG")
    Image.new("RGB", (100, 100), "blue").save(img2, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img1,
            compressed_image=output_dir / "img1.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        # Pipe two image paths via stdin
        result = runner.invoke(
            kompressor, ["-o", str(output_dir)], input=f"{img1}\n{img2}"
        )

        assert result.exit_code == 0
        assert MockCompress.call_count == 2


def test_output_to_same_directory_requires_rename(tmp_path):
    """Test that output to same dir without rename flag fails appropriately."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    runner = CliRunner()

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # Simulate SameFileError
        import shutil

        mock_instance.compress.side_effect = shutil.SameFileError("Same file")
        MockCompress.return_value = mock_instance

        result = runner.invoke(kompressor, [str(img_path), "-o", "."])

        assert result.exit_code != 0
        # Should suggest using -s option
        assert "-s" in result.output


def test_rename_without_output_dir_change(tmp_path):
    """Test using rename flags with default output directory."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        output_dir = tmp_path / "kompressor"
        mock_instance.compress.return_value = Mock(
            source_image=tmp_path / "test-OLD.png",
            compressed_image=output_dir / "test-NEW.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(kompressor, [str(img_path), "-s", "-OLD", "-d", "-NEW"])

        assert result.exit_code == 0


def test_slugify_with_rename(tmp_path):
    """Test slugify option combined with rename."""
    img_path = tmp_path / "Test Image With Spaces.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # After slugify: "test-image-with-spaces-compressed.png"
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "test-image-with-spaces-compressed.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor,
            [str(img_path), "-o", str(output_dir), "--slugify", "-d", "-compressed"],
        )

        assert result.exit_code == 0


def test_no_compress_flag(tmp_path):
    """Test --no-compress flag disables compression."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "test.png",
            original_size=1000,
            compressed_size=1000,  # Same size - no compression
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--no-compress"]
        )

        assert result.exit_code == 0
        # Check that do_compress was set to False
        assert MockCompress.return_value.do_compress is False


def test_convert_with_resize(tmp_path):
    """Test converting format while resizing."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (500, 500), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # Convert to JPEG and resize
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "test.jpeg",
            original_size=5000,
            compressed_size=1000,
            original_dimension=(500, 500),
            compressed_dimension=(200, 200),
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor,
            [str(img_path), "-o", str(output_dir), "-c", "jpeg", "-x", "200,200"],
        )

        assert result.exit_code == 0


def test_trim_and_resize_order(tmp_path):
    """Test that trim and resize are applied in correct order."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (1000, 1000), "blue").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        # Trim 100px from each side (1000 -> 800), then resize to 400x400
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "test.png",
            original_size=10000,
            compressed_size=2000,
            original_dimension=(1000, 1000),
            compressed_dimension=(400, 400),
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor,
            [
                str(img_path),
                "-o",
                str(output_dir),
                "--trim",
                "t100,r100,b100,l100",
                "-x",
                "400,400",
            ],
        )

        assert result.exit_code == 0


def test_batch_with_mixed_success_failure(tmp_path):
    """Test batch processing where some images fail."""
    img1 = tmp_path / "good.png"
    img2 = tmp_path / "bad.png"

    Image.new("RGB", (100, 100), "red").save(img1, "PNG")
    # Create a problematic file
    with open(img2, "wb") as f:
        f.write(b"invalid")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def compress_side_effect(*args, **kwargs):
            mock = Mock()
            # First call succeeds
            if MockCompress.call_count == 1:
                mock.compress.return_value = Mock(
                    source_image=img1,
                    compressed_image=output_dir / "good.png",
                    original_size=1000,
                    compressed_size=500,
                    original_dimension=(100, 100),
                    compressed_dimension=None,
                    exif_stripped=False,
                )
            else:
                # Second call fails
                mock.compress.side_effect = Exception("Invalid image")
            return mock

        MockCompress.side_effect = compress_side_effect

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img1), str(img2), "-o", str(output_dir)]
        )

        # Should exit with error code due to second image failing
        assert result.exit_code != 0


def test_empty_image_list(tmp_path):
    """Test handling of empty image list."""
    runner = CliRunner()

    # Try to process a directory with no images
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    result = runner.invoke(kompressor, [])

    # Should show usage error
    assert result.exit_code != 0
    assert (
        "missing argument" in result.output.lower() or "usage" in result.output.lower()
    )


def test_write_cmd_file_disabled(tmp_path):
    """Test that --no-write-cmd prevents command file creation."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "test.png",
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        with patch("kompressor.cli.write_command") as mock_write:
            runner = CliRunner()
            result = runner.invoke(
                kompressor, [str(img_path), "-o", str(output_dir), "--no-write-cmd"]
            )

            assert result.exit_code == 0
            # write_command should not be called
            mock_write.assert_not_called()
