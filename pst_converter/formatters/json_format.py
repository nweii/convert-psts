"""JSON formatter for email export."""

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..extractor import Email


class JSONFormatter:
    """Formats emails as JSON output."""
    
    def __init__(
        self,
        preserve_folders: bool = False,
        include_attachments: bool = False,
        metadata_only: bool = True,
        include_threading: bool = False
    ):
        self.preserve_folders = preserve_folders
        self.include_attachments = include_attachments
        self.metadata_only = metadata_only
        self.include_threading = include_threading
    
    def write(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write emails to JSON files."""
        output_dir = Path(output_dir)
        
        if self.preserve_folders:
            self._write_by_folder(emails, output_dir, base_name)
        else:
            self._write_single_file(emails, output_dir, base_name)
    
    def _write_single_file(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write all emails to a single JSON file."""
        suffix = "_metadata" if self.metadata_only else "_full"
        output_path = output_dir / f"{base_name}{suffix}.json"
        
        data = self._create_export_object(base_name, emails)
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def _write_by_folder(self, emails: list["Email"], output_dir: Path, base_name: str) -> None:
        """Write emails to separate JSON files based on folder structure."""
        by_folder: dict[str, list["Email"]] = defaultdict(list)
        for email in emails:
            by_folder[email.folder].append(email)
        
        suffix = "_metadata" if self.metadata_only else "_full"
        
        for folder, folder_emails in by_folder.items():
            safe_name = folder.replace("/", "_").replace("\\", "_").replace(" ", "_")
            if not safe_name or safe_name == ".":
                safe_name = "Root"
            
            output_path = output_dir / f"{base_name}_{safe_name}{suffix}.json"
            
            data = {
                "metadata": {
                    "source_file": f"{base_name}.pst",
                    "folder": folder,
                    "export_date": datetime.now().isoformat(),
                    "total_emails": len(folder_emails),
                    "content_mode": "metadata_only" if self.metadata_only else "full",
                    "attachments_included": self.include_attachments
                },
                "emails": [
                email.to_dict(
                    include_attachments=self.include_attachments,
                    metadata_only=self.metadata_only,
                    include_threading=self.include_threading
                )
                    for email in folder_emails
                ]
            }
            
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
    
    def _create_export_object(self, base_name: str, emails: list["Email"]) -> dict:
        """Create the export JSON object."""
        folders = sorted(set(email.folder for email in emails))
        
        return {
            "metadata": {
                "source_file": f"{base_name}.pst",
                "export_date": datetime.now().isoformat(),
                "total_emails": len(emails),
                "folders": folders,
                "content_mode": "metadata_only" if self.metadata_only else "full",
                "attachments_included": self.include_attachments
            },
            "emails": [
                email.to_dict(
                    include_attachments=self.include_attachments,
                    metadata_only=self.metadata_only,
                    include_threading=self.include_threading
                )
                for email in emails
            ]
        }
