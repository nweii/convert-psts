"""Markdown formatter for email export."""

from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..extractor import Email


class MarkdownFormatter:
    """Formats emails as Markdown output."""
    
    def __init__(
        self,
        preserve_folders: bool = False,
        include_attachments: bool = False,
        metadata_only: bool = True
    ):
        self.preserve_folders = preserve_folders
        self.include_attachments = include_attachments
        self.metadata_only = metadata_only
    
    def write(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write emails to markdown files."""
        output_dir = Path(output_dir)
        
        if self.preserve_folders:
            self._write_by_folder(emails, output_dir, base_name)
        else:
            self._write_single_file(emails, output_dir, base_name)
    
    def _write_single_file(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write all emails to a single markdown file."""
        suffix = "_metadata" if self.metadata_only else "_full"
        output_path = output_dir / f"{base_name}{suffix}.md"
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(self._format_header(base_name, len(emails)))
            
            if self.metadata_only:
                # Compact table format for metadata-only
                f.write(self._format_metadata_table(emails))
            else:
                # Full format with bodies
                for i, email in enumerate(emails, 1):
                    f.write(self._format_email_full(email, i))
                    f.write("\n---\n\n")
    
    def _write_by_folder(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write emails to separate files based on folder structure."""
        by_folder: dict[str, list["Email"]] = defaultdict(list)
        for email in emails:
            by_folder[email.folder].append(email)
        
        suffix = "_metadata" if self.metadata_only else "_full"
        
        for folder, folder_emails in by_folder.items():
            safe_name = folder.replace("/", "_").replace("\\", "_").replace(" ", "_")
            if not safe_name or safe_name == ".":
                safe_name = "Root"
            
            output_path = output_dir / f"{base_name}_{safe_name}{suffix}.md"
            
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"# Email Export: {folder}\n\n")
                f.write(f"**Source:** {base_name}.pst | **Folder:** {folder}\n")
                f.write(f"**Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M')} | **Emails:** {len(folder_emails)}\n\n")
                
                if self.metadata_only:
                    f.write(self._format_metadata_table(folder_emails))
                else:
                    f.write("---\n\n")
                    for i, email in enumerate(folder_emails, 1):
                        f.write(self._format_email_full(email, i))
                        f.write("\n---\n\n")
    
    def _format_header(self, base_name: str, email_count: int) -> str:
        """Format the document header."""
        mode = "Metadata Only" if self.metadata_only else "Full Content"
        return f"""# Email Export: {base_name}

**Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M')} | **Emails:** {email_count} | **Mode:** {mode}

"""
    
    def _format_metadata_table(self, emails: list["Email"]) -> str:
        """Format emails as a compact metadata table."""
        lines = []
        lines.append("| Date | From | To | Subject | Folder |")
        lines.append("|------|------|-----|---------|--------|")
        
        for email in emails:
            # Parse date to be more compact
            date_str = email.date[:16] if email.date else ""  # Trim to just date/time
            from_str = self._truncate(self._clean_addr(email.from_address), 30)
            to_str = self._truncate(self._clean_addr(", ".join(email.to_addresses)), 25)
            subject_str = self._truncate(self._escape(email.subject), 50)
            folder_str = email.folder.split("/")[-1]  # Just the leaf folder
            
            lines.append(f"| {date_str} | {from_str} | {to_str} | {subject_str} | {folder_str} |")
        
        lines.append("")
        return "\n".join(lines)
    
    def _format_email_full(self, email: "Email", index: int) -> str:
        """Format a single email with full content."""
        lines = []
        
        subject = email.subject or "(No Subject)"
        lines.append(f"## {index}. {subject}\n")
        
        lines.append("| Field | Value |")
        lines.append("|-------|-------|")
        lines.append(f"| **From** | {self._escape(email.from_address)} |")
        lines.append(f"| **To** | {self._escape(', '.join(email.to_addresses))} |")
        if email.cc_addresses:
            lines.append(f"| **CC** | {self._escape(', '.join(email.cc_addresses))} |")
        lines.append(f"| **Date** | {email.date} |")
        lines.append(f"| **Folder** | {email.folder} |")
        
        if email.attachments:
            attachment_list = ", ".join(a.filename for a in email.attachments)
            lines.append(f"| **Attachments** | {self._escape(attachment_list)} |")
        
        lines.append("")
        lines.append("### Content\n")
        if email.body_text:
            lines.append(email.body_text)
        else:
            lines.append("*(No text content)*")
        
        lines.append("")
        return "\n".join(lines)
    
    def _escape(self, text: str) -> str:
        """Escape markdown special characters in table cells."""
        if not text:
            return ""
        return text.replace("|", "\\|").replace("\n", " ")
    
    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate text to max length."""
        if len(text) <= max_len:
            return text
        return text[:max_len-3] + "..."
    
    def _clean_addr(self, addr: str) -> str:
        """Clean email address for display."""
        # Remove quotes and angle brackets for compactness
        addr = addr.replace('"', '').replace("'", "")
        if "<" in addr and ">" in addr:
            # Extract just the email part
            start = addr.find("<")
            end = addr.find(">")
            return addr[start+1:end]
        return addr
