"""PST extraction using readpst command-line tool."""

import os
import re
import shutil
import subprocess
import tempfile
import mailbox
from dataclasses import dataclass, field
from email import policy
from email.parser import BytesParser
from pathlib import Path
from typing import Optional
import base64


@dataclass
class EmailAttachment:
    """Represents an email attachment."""
    filename: str
    content_type: str
    size: int
    data: Optional[bytes] = None  # Only populated if include_attachments=True
    
    def to_dict(self, include_data: bool = False) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            "filename": self.filename,
            "content_type": self.content_type,
            "size": self.size
        }
        if include_data and self.data:
            result["data_base64"] = base64.b64encode(self.data).decode("utf-8")
        return result


@dataclass
class Email:
    """Represents a parsed email message."""
    subject: str
    from_address: str
    to_addresses: list[str]
    cc_addresses: list[str]
    date: str
    folder: str
    body_text: str
    body_html: Optional[str] = None
    message_id: Optional[str] = None
    in_reply_to: Optional[str] = None  # For thread linking
    references: list[str] = field(default_factory=list)  # Message-IDs of thread
    attachments: list[EmailAttachment] = field(default_factory=list)
    
    def to_dict(self, include_attachments: bool = False, metadata_only: bool = False, include_threading: bool = False) -> dict:
        """Convert to dictionary for JSON serialization.
        
        Args:
            include_attachments: Include attachment data
            metadata_only: If True, exclude body content for token efficiency
            include_threading: If True, include message_id, in_reply_to, references
        """
        result = {
            "subject": self.subject,
            "from": self.from_address,
            "to": self.to_addresses,
            "cc": self.cc_addresses,
            "date": self.date,
            "folder": self.folder,
        }
        
        # Threading info is optional and verbose
        if include_threading:
            result["message_id"] = self.message_id
            result["in_reply_to"] = self.in_reply_to
            result["references"] = self.references if self.references else None
        
        if not metadata_only:
            result["body_text"] = self.body_text
            result["body_html"] = self.body_html
            result["attachments"] = [
                a.to_dict(include_attachments) for a in self.attachments
            ] if self.attachments else []
        else:
            # In metadata mode, just note if there are attachments
            if self.attachments:
                result["attachment_count"] = len(self.attachments)
        
        return result


def check_readpst_available() -> bool:
    """Check if readpst command is available."""
    return shutil.which("readpst") is not None


class PSTExtractor:
    """Extracts emails from PST files using readpst."""
    
    def __init__(
        self,
        pst_path: Path,
        include_attachments: bool = False,
        verbose: bool = False
    ):
        self.pst_path = Path(pst_path)
        self.include_attachments = include_attachments
        self.verbose = verbose
        self.parser = BytesParser(policy=policy.default)
    
    def extract(self) -> list[Email]:
        """Extract all emails from the PST file."""
        emails = []
        
        # Create a temporary directory for extraction
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Run readpst to extract emails to mbox files
            self._run_readpst(temp_path)
            
            # Parse all extracted mbox files
            emails = self._parse_mbox_files(temp_path)
        
        return emails
    
    def _run_readpst(self, output_dir: Path) -> None:
        """Run readpst to extract PST contents."""
        # Ensure output directory exists
        output_dir.mkdir(parents=True, exist_ok=True)
        
        cmd = [
            "readpst",
            "-r",           # Recursive (preserve folder structure)
            "-o", str(output_dir),
            str(self.pst_path)
        ]
        
        if self.verbose:
            print(f"Running: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False  # Don't raise on non-zero exit (readpst has warnings)
            )
            if self.verbose and result.stdout:
                print(result.stdout)
            if self.verbose and result.stderr:
                print(result.stderr)
            # Check if any mbox files were created
            mbox_files = list(output_dir.rglob("mbox"))
            if not mbox_files and result.returncode != 0:
                raise RuntimeError(f"readpst failed: {result.stderr}")
        except FileNotFoundError:
            raise RuntimeError("readpst not found. Install with: brew install libpst")
    
    def _parse_mbox_files(self, root_dir: Path) -> list[Email]:
        """Parse all mbox files in the extracted directory structure."""
        emails = []
        
        # Find all mbox files
        for mbox_path in root_dir.rglob("mbox"):
            try:
                folder_name = self._get_folder_name(mbox_path, root_dir)
                folder_emails = self._parse_mbox_file(mbox_path, folder_name)
                emails.extend(folder_emails)
                if self.verbose:
                    print(f"Parsed {len(folder_emails)} emails from {folder_name}")
            except Exception as e:
                if self.verbose:
                    print(f"Warning: Failed to parse {mbox_path}: {e}")
        
        return emails
    
    def _get_folder_name(self, mbox_path: Path, root_dir: Path) -> str:
        """Get the folder name from the mbox file path."""
        # The folder is the parent directory of the mbox file
        relative = mbox_path.parent.relative_to(root_dir)
        parts = list(relative.parts)
        
        # First part is usually the PST filename, skip it
        if len(parts) > 1:
            return "/".join(parts[1:])
        elif len(parts) == 1:
            return parts[0]
        return "Root"
    
    def _parse_mbox_file(self, mbox_path: Path, folder_name: str) -> list[Email]:
        """Parse a single mbox file into Email objects."""
        emails = []
        
        try:
            mbox = mailbox.mbox(str(mbox_path))
            for msg in mbox:
                try:
                    email = self._parse_message(msg, folder_name)
                    if email:
                        emails.append(email)
                except Exception as e:
                    if self.verbose:
                        print(f"Warning: Failed to parse message: {e}")
            mbox.close()
        except Exception as e:
            if self.verbose:
                print(f"Warning: Failed to open mbox {mbox_path}: {e}")
        
        return emails
    
    def _parse_message(self, msg, folder: str) -> Optional[Email]:
        """Parse a single message into an Email object."""
        # Extract body
        body_text = ""
        body_html = None
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type == "text/plain" and not body_text:
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        body_text = payload.decode(charset, errors="replace")
                elif content_type == "text/html" and body_html is None:
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        body_html = payload.decode(charset, errors="replace")
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                if msg.get_content_type() == "text/html":
                    body_html = payload.decode(charset, errors="replace")
                else:
                    body_text = payload.decode(charset, errors="replace")
        
        # If we only have HTML, convert to plain text (simple approach)
        if not body_text and body_html:
            body_text = self._html_to_text(body_html)
        
        # Extract attachments
        attachments = []
        if self.include_attachments and msg.is_multipart():
            for part in msg.walk():
                disposition = part.get("Content-Disposition", "")
                if "attachment" in disposition:
                    filename = part.get_filename() or "unnamed"
                    content_type = part.get_content_type()
                    payload = part.get_payload(decode=True)
                    if payload:
                        attachments.append(EmailAttachment(
                            filename=filename,
                            content_type=content_type,
                            size=len(payload),
                            data=payload if self.include_attachments else None
                        ))
        
        # Parse addresses
        to_addresses = self._parse_addresses(msg.get("To", ""))
        cc_addresses = self._parse_addresses(msg.get("Cc", ""))
        
        # Extract threading info
        in_reply_to = msg.get("In-Reply-To", "").strip() or None
        references_str = msg.get("References", "")
        references = [r.strip() for r in references_str.split() if r.strip()] if references_str else []
        
        return Email(
            subject=msg.get("Subject", "(No Subject)"),
            from_address=msg.get("From", ""),
            to_addresses=to_addresses,
            cc_addresses=cc_addresses,
            date=msg.get("Date", ""),
            folder=folder,
            body_text=body_text,
            body_html=body_html,
            message_id=msg.get("Message-ID"),
            in_reply_to=in_reply_to,
            references=references,
            attachments=attachments
        )
    
    def _parse_addresses(self, address_str: str) -> list[str]:
        """Parse a comma-separated list of email addresses."""
        if not address_str:
            return []
        # Simple split on comma, trim whitespace
        return [addr.strip() for addr in address_str.split(",") if addr.strip()]
    
    def _html_to_text(self, html: str) -> str:
        """Convert HTML to plain text (simple approach)."""
        # Remove script and style elements
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        # Replace <br> and </p> with newlines
        html = re.sub(r'<br\s*/?\s*>', '\n', html, flags=re.IGNORECASE)
        html = re.sub(r'</p>', '\n\n', html, flags=re.IGNORECASE)
        html = re.sub(r'</div>', '\n', html, flags=re.IGNORECASE)
        # Remove all other tags
        html = re.sub(r'<[^>]+>', '', html)
        # Decode HTML entities
        import html as html_module
        html = html_module.unescape(html)
        # Collapse multiple newlines
        html = re.sub(r'\n{3,}', '\n\n', html)
        return html.strip()
