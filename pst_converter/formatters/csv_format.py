"""CSV formatter for email export - metadata only."""

import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..extractor import Email


class CSVFormatter:
    """Formats emails as CSV output (metadata only)."""
    
    def __init__(
        self,
        preserve_folders: bool = False,
        include_threading: bool = False
    ):
        self.preserve_folders = preserve_folders
        self.include_threading = include_threading
        # CSV fields for metadata export
        self.fields = ["date", "from", "to", "cc", "subject", "folder"]
        if include_threading:
            self.fields.extend(["message_id", "in_reply_to", "references"])
    
    def write(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write emails to CSV files."""
        output_dir = Path(output_dir)
        
        if self.preserve_folders:
            self._write_by_folder(emails, output_dir, base_name)
        else:
            self._write_single_file(emails, output_dir, base_name)
    
    def _write_single_file(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write all emails to a single CSV file."""
        output_path = output_dir / f"{base_name}_metadata.csv"
        
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.fields)
            writer.writeheader()
            
            for email in emails:
                writer.writerow(self._email_to_row(email))
    
    def _write_by_folder(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write emails to separate CSV files based on folder structure."""
        by_folder: dict[str, list["Email"]] = defaultdict(list)
        for email in emails:
            by_folder[email.folder].append(email)
        
        for folder, folder_emails in by_folder.items():
            safe_name = folder.replace("/", "_").replace("\\", "_").replace(" ", "_")
            if not safe_name or safe_name == ".":
                safe_name = "Root"
            
            output_path = output_dir / f"{base_name}_{safe_name}_metadata.csv"
            
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.fields)
                writer.writeheader()
                
                for email in folder_emails:
                    writer.writerow(self._email_to_row(email))
    
    def _email_to_row(self, email: "Email") -> dict:
        """Convert email to CSV row dict."""
        row = {
            "date": email.date,
            "from": email.from_address,
            "to": "; ".join(email.to_addresses),
            "cc": "; ".join(email.cc_addresses) if email.cc_addresses else "",
            "subject": email.subject,
            "folder": email.folder,
        }
        if self.include_threading:
            row["message_id"] = email.message_id or ""
            row["in_reply_to"] = email.in_reply_to or ""
            row["references"] = " ".join(email.references) if email.references else ""
        return row
