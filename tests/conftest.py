"""Pytest fixtures for kompressor tests."""

import pytest
from pathlib import Path
from PIL import Image
import shutil
from unittest.mock import Mock, patch


@pytest.fixture
def tmp_image_dir(tmp_path):
    """Create a temporary directory for test outputs."""
    test_dir = tmp_path / "test_images"
    test_dir.mkdir()
    return test_dir


@pytest.fixture
def sample_png(tmp_path):
    """Create a small PNG test image."""
    img_path = tmp_path / "test_image.png"
    # Create a simple 100x100 red image
    img = Image.new("RGB", (100, 100), color="red")
    img.save(img_path, "PNG")
    return img_path


@pytest.fixture
def sample_jpeg(tmp_path):
    """Create a small JPEG test image."""
    img_path = tmp_path / "test_image.jpg"
    # Create a simple 100x100 blue image
    img = Image.new("RGB", (100, 100), color="blue")
    img.save(img_path, "JPEG")
    return img_path


@pytest.fixture
def sample_webp(tmp_path):
    """Create a small WebP test image."""
    img_path = tmp_path / "test_image.webp"
    # Create a simple 100x100 green image
    img = Image.new("RGB", (100, 100), color="green")
    img.save(img_path, "WEBP")
    return img_path


@pytest.fixture
def sample_jpeg_with_exif(tmp_path):
    """Create a JPEG test image with EXIF data."""
    img_path = tmp_path / "test_image_exif.jpg"
    # Create a simple 100x100 image with EXIF data
    img = Image.new("RGB", (100, 100), color="yellow")
    # PIL doesn't add EXIF by default, but this creates a valid JPEG for testing
    exif_data = img.getexif()
    exif_data[0x0132] = "2024:01:01 12:00:00"  # DateTime tag
    img.save(img_path, "JPEG", exif=exif_data)
    return img_path


@pytest.fixture
def large_png(tmp_path):
    """Create a larger PNG image for resize testing."""
    img_path = tmp_path / "large_image.png"
    # Create a 1000x800 image
    img = Image.new("RGB", (1000, 800), color="purple")
    img.save(img_path, "PNG")
    return img_path


@pytest.fixture
def mock_subprocess():
    """Mock subprocess for testing without calling external tools."""
    with patch("subprocess.run") as mock_run:
        # Default: return successful result
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "1 image files updated"
        mock_result.stderr = ""
        mock_run.return_value = mock_result
        yield mock_run
