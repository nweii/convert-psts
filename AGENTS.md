# Agents Context

This file contains context and instructions for AI agents working in this repository.

## Project Context

`convert-psts` is a Python-based CLI tool designed to convert Microsoft Outlook `.pst` files into AI-friendly formats (Markdown, JSON, CSV). It focuses on extracting email metadata and content efficiently for downstream processing by LLMs or data analysis tools.

## Key Capabilities

- **Extraction**: Reads `.pst` files using `libpst` (via `readpst` command line tool).
- **Formatting**: Converts extracted emails into:
  - **Markdown**: Compact, optimized for context windows.
  - **JSON**: Structured, good for programmatic use.
  - **CSV**: Flat, good for spreadsheets.
- **Filtering**: Can extract metadata-only (headers) or full body content.

## Architecture

- `pst_converter/`: The core package, which also supports the **Agent Skills standard**.
  - `cli.py`: Main CLI entry point. Can be run as a module or directly as a script.
  - `SKILL.md`: Skill definition and instructions for AI agents.
  - `extractor.py`: Wraps `readpst`.
  - `formatters/`: Output logic.

## Agent Skill Support

In addition to being a standalone CLI tool, the `pst_converter/` directory is compatible with the [Agent Skills](https://github.com/agentskills/agentskills) standard.

- Agents can find the skill definition in `pst_converter/SKILL.md`.
- To understand the underlying standard, agents can refer to the official [Agent Skills repository](https://github.com/agentskills/agentskills).
- When operating as a skill, the tool can be run directly via `python cli.py` within the package directory.

## Development Environment

- **Language**: Python 3.8+
- **Dependencies**: `libpst` (system dependency). No external Python packages required (uses standard library).

## Common Commands

- **Run Converter (Standard)**: `python -m pst_converter.cli <pst_file> [options]`
- **Run Converter (Skill Mode)**: `python pst_converter/cli.py <pst_file> [options]`
- **Help**: `python -m pst_converter.cli --help`

## Code Style

- Follow PEP 8.
- Type hinting is encouraged.
- Docstrings for all public modules, classes, and functions.

## Testing

- Currently manual testing via `test_output/`.
- Use `python -m pst_converter.cli --limit 10 ...` for quick tests.
