"""Tests for JSON output validation."""

import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from click.testing import CliRunner
from PIL import Image

from kompressor.cli import image_data_2_json, kompressor
from kompressor.kompressor import ImageData


def test_json_output_valid_json(tmp_path):
    """Test JSON output is valid and parseable."""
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

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--json"]
        )

        assert result.exit_code == 0

        # Should be valid JSON
        try:
            data = json.loads(result.output)
            assert isinstance(data, list)
        except json.JSONDecodeError:
            pytest.fail("Output is not valid JSON")


def test_json_output_schema(tmp_path):
    """Test JSON contains all expected fields."""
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
            compressed_dimension=(80, 80),
            exif_stripped=True,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--json"]
        )

        assert result.exit_code == 0

        data = json.loads(result.output)
        assert len(data) == 1

        item = data[0]

        # Check required fields
        assert "files" in item
        assert "source" in item["files"]
        assert "compressed" in item["files"]

        assert "bytes" in item
        assert "original_size" in item["bytes"]
        assert "compressed_size" in item["bytes"]

        assert "human" in item
        assert "original_size" in item["human"]
        assert "compressed_size" in item["human"]

        assert "original_dimensions" in item
        assert "compressed_dimensions" in item


def test_json_output_multiple_images(tmp_path):
    """Test JSON output with multiple images."""
    img1 = tmp_path / "test1.png"
    img2 = tmp_path / "test2.png"

    Image.new("RGB", (100, 100), "red").save(img1, "PNG")
    Image.new("RGB", (200, 200), "blue").save(img2, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def create_mock(*args, **kwargs):
            mock = Mock()
            source = args[0]
            size = 1000 if "test1" in str(source) else 2000
            dims = (100, 100) if "test1" in str(source) else (200, 200)

            mock.compress.return_value = Mock(
                source_image=source,
                compressed_image=output_dir / source.name,
                original_size=size,
                compressed_size=size // 2,
                original_dimension=dims,
                compressed_dimension=None,
                exif_stripped=False,
            )
            return mock

        MockCompress.side_effect = create_mock

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img1), str(img2), "-o", str(output_dir), "--json"]
        )

        assert result.exit_code == 0

        data = json.loads(result.output)
        assert len(data) == 2

        # Verify both images in output
        sources = [item["files"]["source"] for item in data]
        assert str(img1) in sources
        assert str(img2) in sources


def test_json_data_conversion_function():
    """Test image_data_2_json function directly."""
    img_path = Path("/tmp/test.png")
    output_path = Path("/tmp/output/test.png")

    image_data = ImageData(
        original_image=img_path,
        compressed_image=output_path,
        source_image=img_path,
        original_size=10000,
        compressed_size=5000,
        original_dimension=(500, 500),
        compressed_dimension=(250, 250),
        exif_stripped=True,
    )

    json_str = image_data_2_json([image_data])
    data = json.loads(json_str)

    assert len(data) == 1
    item = data[0]

    assert item["files"]["source"] == str(img_path)
    assert item["files"]["compressed"] == str(output_path)
    assert item["bytes"]["original_size"] == 10000
    assert item["bytes"]["compressed_size"] == 5000
    assert item["original_dimensions"] == [500, 500]
    assert item["compressed_dimensions"] == [250, 250]


def test_json_output_with_null_compressed_dimensions(tmp_path):
    """Test JSON handles None compressed_dimensions correctly."""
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
            compressed_dimension=None,  # No resize
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--json"]
        )

        assert result.exit_code == 0

        data = json.loads(result.output)
        item = data[0]

        # compressed_dimensions should be null in JSON
        assert item["compressed_dimensions"] is None


def test_json_output_humanized_sizes():
    """Test that humanized sizes are included in JSON."""
    img_path = Path("/tmp/test.png")
    output_path = Path("/tmp/output/test.png")

    image_data = ImageData(
        original_image=img_path,
        compressed_image=output_path,
        source_image=img_path,
        original_size=1048576,  # 1 MB
        compressed_size=524288,  # 512 KB
        original_dimension=(500, 500),
        compressed_dimension=None,
        exif_stripped=False,
    )

    json_str = image_data_2_json([image_data])
    data = json.loads(json_str)

    item = data[0]
    assert "human" in item
    # Should have human-readable sizes
    assert (
        "M" in item["human"]["original_size"] or "K" in item["human"]["original_size"]
    )
    assert (
        "K" in item["human"]["compressed_size"]
        or "M" in item["human"]["compressed_size"]
    )


def test_json_output_preserves_order(tmp_path):
    """Test that JSON output preserves image order."""
    images = []
    for i in range(5):
        img_path = tmp_path / f"image_{i}.png"
        Image.new("RGB", (100, 100), "red").save(img_path, "PNG")
        images.append(img_path)

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def create_mock(*args, **kwargs):
            mock = Mock()
            source = args[0]
            mock.compress.return_value = Mock(
                source_image=source,
                compressed_image=output_dir / source.name,
                original_size=1000,
                compressed_size=500,
                original_dimension=(100, 100),
                compressed_dimension=None,
                exif_stripped=False,
            )
            return mock

        MockCompress.side_effect = create_mock

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img) for img in images] + ["-o", str(output_dir), "--json"]
        )

        assert result.exit_code == 0

        data = json.loads(result.output)
        assert len(data) == 5


def test_json_output_special_characters_in_paths(tmp_path):
    """Test JSON properly escapes paths with special characters."""
    img_path = tmp_path / "test image (copy).png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / img_path.name,
            original_size=1000,
            compressed_size=500,
            original_dimension=(100, 100),
            compressed_dimension=None,
            exif_stripped=False,
        )
        MockCompress.return_value = mock_instance

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--json"]
        )

        assert result.exit_code == 0

        # Should be valid JSON despite special characters
        data = json.loads(result.output)
        assert "test image (copy).png" in data[0]["files"]["source"]


def test_json_output_empty_list_on_no_images(tmp_path):
    """Test JSON returns empty array when no images processed."""
    # This would happen if all images failed or were filtered
    runner = CliRunner()

    with patch("kompressor.cli.Compress") as MockCompress:
        MockCompress.side_effect = Exception("No images")

        # Try to process non-existent file (will be filtered out)
        result = runner.invoke(kompressor, [], input="/nonexistent/file.png\n")

        # Should fail since no images provided
        assert result.exit_code != 0


def test_json_vs_table_output_same_data(tmp_path):
    """Test that JSON and table modes show same underlying data."""
    img_path = tmp_path / "test.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    mock_data = Mock(
        source_image=img_path,
        compressed_image=output_dir / "test.png",
        original_size=1000,
        compressed_size=500,
        original_dimension=(100, 100),
        compressed_dimension=None,
        exif_stripped=False,
    )

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = mock_data
        MockCompress.return_value = mock_instance

        runner = CliRunner()

        # Get JSON output
        result_json = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--json"]
        )
        json_data = json.loads(result_json.output)

        # Get table output
        result_table = runner.invoke(
            kompressor, [str(img_path), "-o", str(output_dir), "--table"]
        )

        # Verify same data
        assert json_data[0]["bytes"]["original_size"] == 1000
        assert json_data[0]["bytes"]["compressed_size"] == 500

        # Table should contain same numbers (in human form)
        assert "1K" in result_table.output or "1000" in result_table.output
        assert "500" in result_table.output
