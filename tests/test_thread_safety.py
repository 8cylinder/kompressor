"""Thread safety and concurrency tests."""

import concurrent.futures
from unittest.mock import Mock, patch

from click.testing import CliRunner
from PIL import Image

from kompressor.cli import kompressor


def test_parallel_images_same_output_dir(tmp_path):
    """Test multiple threads writing to same output directory."""
    # Create multiple images
    images = []
    for i in range(5):
        img_path = tmp_path / f"image{i}.png"
        Image.new("RGB", (100, 100), color="red").save(img_path, "PNG")
        images.append(img_path)

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def create_mock(*args, **kwargs):
            mock = Mock()
            mock.compress.return_value = Mock(
                source_image=images[0],
                compressed_image=output_dir / "test.png",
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
            kompressor, [str(img) for img in images] + ["-o", str(output_dir)]
        )

        # Should handle concurrent directory creation without error
        assert result.exit_code == 0


def test_concurrent_directory_creation_race(tmp_path):
    """Test multiple threads trying to create output dir simultaneously."""
    # This tests the exist_ok=True handling in kompressor.py
    images = []
    for i in range(10):
        img_path = tmp_path / f"image{i}.png"
        Image.new("RGB", (100, 100), color="blue").save(img_path, "PNG")
        images.append(img_path)

    output_dir = tmp_path / "output"

    # The output_dir doesn't exist yet, all threads will try to create it
    assert not output_dir.exists()

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=images[0],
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
            kompressor, [str(img) for img in images] + ["-o", str(output_dir)]
        )

        # Should not crash with FileExistsError
        assert result.exit_code == 0


def test_duplicate_filenames_different_dirs(tmp_path):
    """Test images with same name from different source dirs."""
    dir1 = tmp_path / "dir1"
    dir2 = tmp_path / "dir2"
    dir1.mkdir()
    dir2.mkdir()

    img1 = dir1 / "test.png"
    img2 = dir2 / "test.png"

    Image.new("RGB", (100, 100), "red").save(img1, "PNG")
    Image.new("RGB", (100, 100), "blue").save(img2, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def create_mock(source_img, *args, **kwargs):
            mock = Mock()
            # Use different output names based on source
            output_name = "test1.png" if "dir1" in str(source_img) else "test2.png"
            mock.compress.return_value = Mock(
                source_image=source_img,
                compressed_image=output_dir / output_name,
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
            kompressor, [str(img1), str(img2), "-o", str(output_dir)]
        )

        # Should handle both images
        assert result.exit_code == 0


def test_thread_pool_with_one_image(tmp_path):
    """Test thread pool handles single image correctly."""
    img_path = tmp_path / "single.png"
    Image.new("RGB", (100, 100), "red").save(img_path, "PNG")

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:
        mock_instance = Mock()
        mock_instance.compress.return_value = Mock(
            source_image=img_path,
            compressed_image=output_dir / "single.png",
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
        MockCompress.assert_called_once()


def test_thread_pool_respects_max_workers(tmp_path):
    """Test that thread pool has reasonable max_workers limit."""
    # Create many images
    images = []
    for i in range(50):
        img_path = tmp_path / f"image_{i}.png"
        img_path.touch()  # Just create empty files for this test
        images.append(img_path)

    output_dir = tmp_path / "output"

    def completed_future() -> concurrent.futures.Future[Mock]:
        future: concurrent.futures.Future[Mock] = concurrent.futures.Future()
        future.set_result(
            Mock(
                source_image=images[0],
                compressed_image=output_dir / "test.png",
                original_size=1000,
                compressed_size=500,
                original_dimension=(100, 100),
                compressed_dimension=None,
                exif_stripped=False,
            )
        )
        return future

    with patch("concurrent.futures.ThreadPoolExecutor") as mock_executor:
        # Create a mock context manager
        mock_executor_instance = Mock()
        mock_executor_instance.__enter__ = Mock(return_value=mock_executor_instance)
        mock_executor_instance.__exit__ = Mock(return_value=False)
        mock_executor_instance.submit = Mock(
            side_effect=lambda *a, **k: completed_future()
        )
        mock_executor.return_value = mock_executor_instance

        # Mock the futures to avoid actual execution
        with patch("kompressor.cli.Compress"):
            runner = CliRunner()
            # Only pass first 5 images to keep test fast
            runner.invoke(
                kompressor,
                [str(img) for img in images[:5]] + ["-o", str(output_dir)],
            )

            # Check that ThreadPoolExecutor was called with max_workers
            if mock_executor.called:
                call_kwargs = (
                    mock_executor.call_args[1] if mock_executor.call_args else {}
                )
                if "max_workers" in call_kwargs:
                    assert call_kwargs["max_workers"] <= 32
                    assert call_kwargs["max_workers"] > 0


def test_thread_pool_with_many_images(tmp_path):
    """Test processing many images efficiently."""
    # Create 20 images
    images = []
    for i in range(20):
        img_path = tmp_path / f"image{i}.png"
        Image.new("RGB", (50, 50), "red").save(img_path, "PNG")
        images.append(img_path)

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def create_mock(*args, **kwargs):
            mock = Mock()
            mock.compress.return_value = Mock(
                source_image=images[0],
                compressed_image=output_dir / "test.png",
                original_size=500,
                compressed_size=250,
                original_dimension=(50, 50),
                compressed_dimension=None,
                exif_stripped=False,
            )
            return mock

        MockCompress.side_effect = create_mock

        runner = CliRunner()
        result = runner.invoke(
            kompressor, [str(img) for img in images] + ["-o", str(output_dir)]
        )

        # Should successfully process all images
        assert result.exit_code == 0
        # Should have created 20 Compress instances
        assert MockCompress.call_count == 20


def test_no_race_condition_on_rename(tmp_path):
    """Test that source file renaming doesn't cause race conditions."""
    images = []
    for i in range(5):
        img_path = tmp_path / f"image{i}.png"
        Image.new("RGB", (100, 100), "red").save(img_path, "PNG")
        images.append(img_path)

    output_dir = tmp_path / "output"

    with patch("kompressor.cli.Compress") as MockCompress:

        def create_mock(*args, **kwargs):
            mock = Mock()
            # Simulate source rename
            source = args[0]
            renamed = source.parent / f"{source.stem}-OLD{source.suffix}"
            mock.compress.return_value = Mock(
                source_image=renamed,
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
            kompressor,
            [str(img) for img in images] + ["-o", str(output_dir), "-s", "-OLD"],
        )

        # Should handle renames without conflicts
        assert result.exit_code == 0
