#!/usr/bin/env python3
"""CLI entry point for PST to AI converter."""

import argparse
import sys
from pathlib import Path

try:
    from .extractor import PSTExtractor, check_readpst_available
    from .formatters.markdown import MarkdownFormatter
    from .formatters.json_format import JSONFormatter
    from .formatters.csv_format import CSVFormatter
except ImportError:
    # Allow running directly as a script (not as a module)
    from extractor import PSTExtractor, check_readpst_available
    from formatters.markdown import MarkdownFormatter
    from formatters.json_format import JSONFormatter
    from formatters.csv_format import CSVFormatter


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="pst-to-ai",
        description="Convert Outlook PST files to AI-friendly Markdown or JSON format.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m pst_converter.cli archive.pst                    # Metadata-only (default)
  python -m pst_converter.cli archive.pst --full             # Include email bodies
  python -m pst_converter.cli archive.pst -f json            # JSON output
  python -m pst_converter.cli archive.pst --folders          # Preserve folder structure
        """
    )
    
    parser.add_argument(
        "pst_file",
        type=Path,
        help="Path to the PST file to convert"
    )
    
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=Path("./output"),
        help="Output directory (default: ./output)"
    )
    
    parser.add_argument(
        "-f", "--format",
        choices=["markdown", "json", "csv", "both", "all"],
        default="markdown",
        help="Output format: markdown, json, csv, both (md+json), or all (default: markdown)"
    )
    
    # Folder structure options
    structure_group = parser.add_mutually_exclusive_group()
    structure_group.add_argument(
        "--folders",
        action="store_true",
        help="Preserve PST folder structure (create separate files per folder)"
    )
    structure_group.add_argument(
        "--flat",
        action="store_true",
        default=True,
        help="Single file output (default)"
    )
    
    # Attachment options
    attachment_group = parser.add_mutually_exclusive_group()
    attachment_group.add_argument(
        "--include-attachments",
        action="store_true",
        help="Include attachments in output"
    )
    attachment_group.add_argument(
        "--no-attachments",
        action="store_true",
        default=True,
        help="Exclude attachments (default)"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output"
    )
    
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of emails to process (useful for testing)"
    )
    
    # Content mode options
    content_group = parser.add_mutually_exclusive_group()
    content_group.add_argument(
        "--metadata-only",
        action="store_true",
        default=True,
        help="Export only headers/metadata, no body content (default - token efficient)"
    )
    content_group.add_argument(
        "--full",
        action="store_true",
        help="Export full email content including bodies"
    )
    
    parser.add_argument(
        "--include-threading",
        action="store_true",
        help="Include message_id, in_reply_to, references for thread linking (verbose)"
    )
    
    return parser


def main(args=None):
    """Main entry point for the CLI."""
    parser = create_parser()
    opts = parser.parse_args(args)
    
    # Check for readpst availability
    if not check_readpst_available():
        print("Error: 'readpst' command not found.", file=sys.stderr)
        print("\nTo install on macOS:", file=sys.stderr)
        print("  brew install libpst", file=sys.stderr)
        print("\nTo install on Ubuntu/Debian:", file=sys.stderr)
        print("  sudo apt-get install pst-utils", file=sys.stderr)
        sys.exit(1)
    
    # Validate input file
    if not opts.pst_file.exists():
        print(f"Error: PST file not found: {opts.pst_file}", file=sys.stderr)
        sys.exit(1)
    
    if not opts.pst_file.suffix.lower() == ".pst":
        print(f"Warning: File does not have .pst extension: {opts.pst_file}", file=sys.stderr)
    
    # Create output directory
    opts.output.mkdir(parents=True, exist_ok=True)
    
    if opts.verbose:
        print(f"Processing: {opts.pst_file}")
        print(f"Output directory: {opts.output}")
        print(f"Format: {opts.format}")
        print(f"Content mode: {'full' if opts.full else 'metadata-only'}")
        print(f"Include attachments: {opts.include_attachments}")
        print(f"Folder structure: {'preserved' if opts.folders else 'flat'}")
    
    # Extract emails from PST
    extractor = PSTExtractor(
        pst_path=opts.pst_file,
        include_attachments=opts.include_attachments,
        verbose=opts.verbose
    )
    
    try:
        emails = extractor.extract()
        
        if opts.limit:
            emails = emails[:opts.limit]
        
        if opts.verbose:
            print(f"Extracted {len(emails)} emails")
        
        # Format and write output
        # Determine content mode
        metadata_only = not opts.full
        
        if opts.format in ("markdown", "both", "all"):
            formatter = MarkdownFormatter(
                preserve_folders=opts.folders,
                include_attachments=opts.include_attachments,
                metadata_only=metadata_only
            )
            formatter.write(emails, opts.output, opts.pst_file.stem)
            if opts.verbose:
                print(f"Markdown output written to: {opts.output}")
        
        if opts.format in ("json", "both", "all"):
            formatter = JSONFormatter(
                preserve_folders=opts.folders,
                include_attachments=opts.include_attachments,
                metadata_only=metadata_only,
                include_threading=opts.include_threading
            )
            formatter.write(emails, opts.output, opts.pst_file.stem)
            if opts.verbose:
                print(f"JSON output written to: {opts.output}")
        
        if opts.format in ("csv", "all"):
            formatter = CSVFormatter(
                preserve_folders=opts.folders,
                include_threading=opts.include_threading
            )
            formatter.write(emails, opts.output, opts.pst_file.stem)
            if opts.verbose:
                print(f"CSV output written to: {opts.output}")
        
        print(f"✓ Converted {len(emails)} emails from {opts.pst_file.name}")
        
    except Exception as e:
        print(f"Error processing PST file: {e}", file=sys.stderr)
        if opts.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
