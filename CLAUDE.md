# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Kompressor is a Python CLI tool for compressing, converting, resizing, trimming, and slugifying images. It supports PNG, JPEG, WebP, and AVIF formats and wraps external command-line tools (pngquant, jpegoptim, cwebp, avif, exiftool) to perform the actual compression.

## Development guidelines
- run `make check` after each task (ruff format/lint, ty, pytest)
- don't use emojis in any generated documents

## Development Commands

### Running the Tool
```bash
# Run kompressor in development mode
uv run kompressor --help

# Example usage during development
uv run kompressor path/to/image.png --quality 80
```

### Building
```bash
# Build the distribution packages
uv build

# This creates wheel and source distributions in ./dist/
```

### Installation
```bash
# Install from built distribution (replace XXXXX with actual version)
uv tool install ./dist/kompressor-XXXXX-py3-none-any.whl

# Install in editable mode for development
uv tool install --editable .

# Install with pipx (alternative)
pipx install ./dist/kompressor-XXXXX-py3-none-any.whl
```

### Testing
Tests live in `tests/` and use pytest:
```bash
uv run pytest
# or run everything: format check, lint, types, and tests
make check
```

### Formatting and Linting
```bash
make fmt    # uv run ruff format .
make lint   # uv run ruff check --fix .
```

### Type Checking
```bash
# Run ty for type checking (checks src/ by default)
uv run ty check
```

### Publishing
```bash
# Upload to TestPyPI
twine upload --repository testpypi dist/*

# Upload to PyPI
twine upload dist/*
```

## Architecture

### Entry Point Flow
1. `src/kompressor/__init__.py` - Package entry point that immediately calls `kompressor()` from cli module
2. `src/kompressor/cli.py` - Click-based CLI interface, argument parsing, and output formatting
3. `src/kompressor/kompressor.py` - Core `Compress` class and image processing logic

### Core Components

**CLI Layer (`cli.py`)**
- Uses Click for command-line argument parsing
- `kompressor()` - Main CLI command with all options
- `-h` is aliased to `--help`
- `--completions` writes a static bash completion script and exits (see `completions.py`)
- `get_files()` - Callback to handle both file arguments and piped input from stdin
- `wait_for_images()` - Collects results from worker futures and reports errors
- Parallel processing using `concurrent.futures.ThreadPoolExecutor`
- Two output modes: table (default) and JSON (`--table/--json`)
- Progress bar and ANSI cursor control are only used when stdout is a TTY, so
  piped output contains no escape codes
- `write_command()` - Writes the full kompressor command to `.kompressor-cmd` file in output directory

**Completions (`completions.py`)**
- Builds a standalone bash completion script from the Click command
- Writes to `$XDG_DATA_HOME/bash-completion/completions/kompressor`, falling
  back to `~/.local/share/...`
- Warns when bash on `PATH` is older than 4.4 (the script uses `compopt` and
  `complete -o nosort`); bash only, no zsh

**Core Logic (`kompressor.py`)**
- `Compress` class - Main workhorse that processes a single image
  - Constructor takes: source_image path, quality (1-100), output_dir name
  - `compress()` method orchestrates: copy → trim → convert → resize → compress → exif strip
  - Format-specific compression methods: `compress_jpeg()`, `compress_png()`, `compress_webp()`, `compress_avif()`
  - Each compression method shells out to external tools (jpegoptim, pngquant, cwebp, avif)
- `ImageData` dataclass - Return type containing all metadata about the compression operation
- Helper functions: `scale_image()`, `convert_image()`, `trim_image()`, `strip_exif()`, `humanize()`

### Processing Pipeline

When a user runs kompressor with images, the flow is:
1. CLI parses arguments and validates files (supports piping from stdin)
2. For each image file, create a `Compress` instance with settings
3. Submit all compression tasks to ThreadPoolExecutor for parallel processing
4. Each task runs `Compress.compress()`:
   - Create output directory if needed
   - Copy source image to destination (with optional source renaming)
   - Apply transformations in order: trim → convert → resize → compress → strip exif
   - Return `ImageData` with before/after metadata
5. Collect all results and display as table or JSON

### Key Design Patterns

- **External Tool Delegation**: Uses subprocess to shell out to specialized compression tools rather than implementing compression algorithms
- **Parallel Processing**: Uses ThreadPoolExecutor to compress multiple images concurrently
- **Immutable Source Option**: Can rename source images with `--source-rename` or leave them untouched
- **Flexible Output**: Default behavior creates a `kompressor/` subdirectory next to each source image, but can be overridden with `--output-dir`

### External Dependencies

**Runtime Requirements (must be installed separately):**
- `pngquant` - PNG compression
- `jpegoptim` - JPEG compression
- `cwebp` - WebP compression
- `avif` (npm package) - AVIF compression
- `exiftool` - EXIF metadata stripping (optional, used with `--strip-exif`)

**Python Dependencies:**
- `click` - CLI framework
- `pillow` - Image manipulation (resize, trim, convert, dimension reading)
- `pillow-avif-plugin` - Adds AVIF support to Pillow
- `python-slugify` - Filename slugification

### File Naming Logic

The `Compress.create_new_name()` and `Compress.make_filenames()` methods handle complex renaming:
- Destination files can have suffix added via `--destination-rename`
- Source files can be renamed with suffix via `--source-rename`
- Optional slugification converts filenames to URL-friendly format
- Extension changes when using `--convert`

### Output Directory Behavior

- Default: Creates `kompressor/` subdirectory in same directory as each source image
- `--output-dir subdir`: Creates custom subdirectory name
- `--output-dir .`: Outputs to same directory as source (requires rename flags to avoid collision)
- Multiple source images in different directories → multiple output directories created

## Important Notes

- The `compress_avif()` method in `kompressor.py:198-207` is missing the `self.run_cmd(cmd)` call - this appears to be a bug
- AVIF support requires the `pillow-avif-plugin` which wraps the format until official Pillow support is added
- Missing external tools raise `MissingExternalToolError`, which the CLI catches and reports (naming the tool) before exiting with status 1
- Thread-safe directory creation uses `exist_ok=True` to handle race conditions
- The package uses modern Python packaging with `pyproject.toml` and hatchling build backend
