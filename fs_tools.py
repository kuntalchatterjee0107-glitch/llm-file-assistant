"""Core file system and document-parsing tools for the LLM File Assistant.

Provides structured, error-handled tools for reading resumes (PDF, TXT, DOCX),
listing directory contents with metadata, writing output files, and performing
case-insensitive keyword search with surrounding context.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx"}


def _format_size(size_bytes: int) -> str:
    """Return a human-readable file size string."""
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size_bytes} B"


def _iso_mtime(stat_result: os.stat_result) -> str:
    """Convert a stat mtime timestamp to a UTC ISO-8601 string."""
    return datetime.fromtimestamp(stat_result.st_mtime, tz=timezone.utc).isoformat()


def _extract_txt(path: Path) -> tuple[str, dict[str, Any]]:
    """Extract text from a plain-text file with encoding fallbacks."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw.decode(encoding)
            return text, {"encoding": encoding}
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Unable to decode text file with supported encodings: {path.name}")


def _extract_pdf(path: Path) -> tuple[str, dict[str, Any]]:
    """Extract text from a PDF file using pypdf."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "pypdf is required to read PDF files. Install it with: pip install pypdf"
        ) from exc

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ValueError(f"PDF file is encrypted and cannot be read: {path.name}") from exc

    pages_text: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").strip()
        if extracted:
            pages_text.append(extracted)
        else:
            pages_text.append(f"[Page {idx}: no extractable text]")

    content = "\n\n".join(pages_text).strip()
    return content, {"page_count": len(reader.pages)}


def _extract_docx(path: Path) -> tuple[str, dict[str, Any]]:
    """Extract text from paragraphs and tables in a DOCX file."""
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError(
            "python-docx is required to read DOCX files. Install it with: pip install python-docx"
        ) from exc

    document = Document(str(path))
    blocks: list[str] = []

    for para in document.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))

    content = "\n".join(blocks).strip()
    return content, {
        "paragraph_count": len(document.paragraphs),
        "table_count": len(document.tables),
    }


_EXTRACTORS = {
    ".txt": _extract_txt,
    ".pdf": _extract_pdf,
    ".docx": _extract_docx,
}


def read_file(filepath: str) -> dict[str, Any]:
    """Read a resume file (PDF, TXT, or DOCX) and return content plus metadata.

    Args:
        filepath: Path to the target file.

    Returns:
        A dictionary containing:
            - success (bool): Whether reading succeeded.
            - filepath (str): Resolved path to the file.
            - filename (str): Base filename.
            - extension (str): Lowercase file extension.
            - content (str): Extracted text content (empty on failure).
            - metadata (dict): Size, modified timestamp, counts, and format metadata.
            - error (str | None): Error message if reading failed.
    """
    if not filepath or not isinstance(filepath, str):
        return {
            "success": False,
            "filepath": str(filepath or ""),
            "filename": "",
            "extension": "",
            "content": "",
            "metadata": {},
            "error": "Invalid filepath: must be a non-empty string.",
        }

    path = Path(filepath).expanduser()
    if not path.exists():
        return {
            "success": False,
            "filepath": str(path),
            "filename": path.name,
            "extension": path.suffix.lower(),
            "content": "",
            "metadata": {},
            "error": f"File not found: {filepath}",
        }

    if not path.is_file():
        return {
            "success": False,
            "filepath": str(path.resolve()),
            "filename": path.name,
            "extension": path.suffix.lower(),
            "content": "",
            "metadata": {},
            "error": f"Path is not a regular file: {filepath}",
        }

    ext = path.suffix.lower()
    extractor = _EXTRACTORS.get(ext)
    if extractor is None:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        return {
            "success": False,
            "filepath": str(path.resolve()),
            "filename": path.name,
            "extension": ext,
            "content": "",
            "metadata": {},
            "error": f"Unsupported file format '{ext}'. Supported formats: {supported}",
        }

    try:
        stat = path.stat()
        content, format_meta = extractor(path)
        metadata: dict[str, Any] = {
            "size_bytes": stat.st_size,
            "size_human": _format_size(stat.st_size),
            "modified_date": _iso_mtime(stat),
            "char_count": len(content),
            "word_count": len(content.split()),
            "line_count": len(content.splitlines()),
            **format_meta,
        }
        return {
            "success": True,
            "filepath": str(path.resolve()),
            "filename": path.name,
            "extension": ext,
            "content": content,
            "metadata": metadata,
            "error": None,
        }
    except Exception as exc:
        return {
            "success": False,
            "filepath": str(path.resolve()),
            "filename": path.name,
            "extension": ext,
            "content": "",
            "metadata": {},
            "error": f"Failed to read '{path.name}': {exc}",
        }


def list_files(directory: str, extension: str | None = None) -> list[dict[str, Any]]:
    """List files in a directory, optionally filtering by extension.

    Args:
        directory: Path to the directory to inspect.
        extension: Optional extension filter (e.g., '.pdf' or 'pdf').

    Returns:
        A sorted list of dictionaries containing metadata for each matching file:
            - name (str): File name.
            - filepath (str): Resolved full path.
            - extension (str): Lowercase file extension.
            - size (int): File size in bytes.
            - size_human (str): Human-readable file size.
            - modified_date (str): Last modified UTC timestamp (ISO 8601).
        Returns an empty list if the directory does not exist or has no matches.
    """
    if not directory or not isinstance(directory, str):
        return []

    dir_path = Path(directory).expanduser()
    if not dir_path.exists() or not dir_path.is_dir():
        return []

    normalized_ext: str | None = None
    if extension is not None and str(extension).strip():
        normalized_ext = str(extension).strip().lower()
        if not normalized_ext.startswith("."):
            normalized_ext = f".{normalized_ext}"

    results: list[dict[str, Any]] = []
    try:
        entries = sorted(dir_path.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []

    for entry in entries:
        if not entry.is_file():
            continue
        ext = entry.suffix.lower()
        if normalized_ext is not None and ext != normalized_ext:
            continue
        try:
            stat = entry.stat()
            results.append(
                {
                    "name": entry.name,
                    "filepath": str(entry.resolve()),
                    "extension": ext,
                    "size": stat.st_size,
                    "size_human": _format_size(stat.st_size),
                    "modified_date": _iso_mtime(stat),
                }
            )
        except OSError:
            continue

    return results


def write_file(filepath: str, content: str) -> dict[str, Any]:
    """Write text content to a file, creating parent directories if needed.

    Args:
        filepath: Destination file path.
        content: Text content to write as UTF-8.

    Returns:
        A dictionary containing success/failure status, filepath, bytes written,
        message, and error (if any).
    """
    if not filepath or not isinstance(filepath, str):
        return {
            "success": False,
            "filepath": str(filepath or ""),
            "bytes_written": 0,
            "message": "",
            "error": "Invalid filepath: must be a non-empty string.",
        }

    if not isinstance(content, str):
        return {
            "success": False,
            "filepath": str(filepath),
            "bytes_written": 0,
            "message": "",
            "error": "Invalid content: must be a string.",
        }

    path = Path(filepath).expanduser()
    if path.exists() and path.is_dir():
        return {
            "success": False,
            "filepath": str(path.resolve()),
            "bytes_written": 0,
            "message": "",
            "error": f"Destination is an existing directory: {filepath}",
        }

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = content.encode("utf-8")
        path.write_bytes(encoded)
        return {
            "success": True,
            "filepath": str(path.resolve()),
            "bytes_written": len(encoded),
            "message": f"Successfully wrote {len(encoded)} bytes to {path.name}.",
            "error": None,
        }
    except Exception as exc:
        return {
            "success": False,
            "filepath": str(path),
            "bytes_written": 0,
            "message": "",
            "error": f"Failed to write file '{filepath}': {exc}",
        }


def search_in_file(
    filepath: str, keyword: str, context_chars: int = 80
) -> dict[str, Any]:
    """Search for a keyword in a resume file (case-insensitive) with context.

    Args:
        filepath: Path to the target file (PDF, TXT, or DOCX).
        keyword: Keyword or phrase to search for.
        context_chars: Number of surrounding characters to include on each side.

    Returns:
        A dictionary containing success status, filename, keyword, match_count,
        matches (each with line_number, match, context, start_index, end_index),
        and error (if any).
    """
    if not keyword or not isinstance(keyword, str) or not keyword.strip():
        return {
            "success": False,
            "filepath": str(filepath or ""),
            "filename": Path(filepath).name if filepath else "",
            "keyword": str(keyword or ""),
            "match_count": 0,
            "matches": [],
            "error": "Invalid keyword: must be a non-empty string.",
        }

    read_result = read_file(filepath)
    if not read_result["success"]:
        return {
            "success": False,
            "filepath": read_result["filepath"],
            "filename": read_result["filename"],
            "keyword": keyword,
            "match_count": 0,
            "matches": [],
            "error": read_result["error"],
        }

    content = read_result["content"]
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)
    matches: list[dict[str, Any]] = []

    for match in pattern.finditer(content):
        start, end = match.span()
        ctx_start = max(0, start - context_chars)
        ctx_end = min(len(content), end + context_chars)
        snippet = (
            content[ctx_start:ctx_end]
            .replace("\r\n", " ")
            .replace("\r", " ")
            .replace("\n", " ")
            .strip()
        )
        if ctx_start > 0:
            snippet = f"...{snippet}"
        if ctx_end < len(content):
            snippet = f"{snippet}..."

        line_number = content.count("\n", 0, start) + 1
        matches.append(
            {
                "line_number": line_number,
                "match": match.group(0),
                "context": snippet,
                "start_index": start,
                "end_index": end,
            }
        )

    return {
        "success": True,
        "filepath": read_result["filepath"],
        "filename": read_result["filename"],
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches,
        "error": None,
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "read_file",
        "description": (
            "Read a resume file (.pdf, .txt, or .docx), extract its full text "
            "content, and return structured content and file metadata."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to the file to read (e.g., 'resumes/resume_john_doe.pdf').",
                }
            },
            "required": ["filepath"],
        },
    },
    {
        "name": "list_files",
        "description": (
            "List all files inside a directory with metadata (name, filepath, "
            "extension, size, modified_date). Optionally filter by file extension."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Path to the directory to list (e.g., 'resumes').",
                },
                "extension": {
                    "type": "string",
                    "description": "Optional file extension filter such as '.pdf', '.docx', or '.txt'.",
                },
            },
            "required": ["directory"],
        },
    },
    {
        "name": "write_file",
        "description": (
            "Write text content to a file, automatically creating parent "
            "directories if they do not exist."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Destination file path (e.g., 'outputs/john_doe_summary.md').",
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write into the file.",
                },
            },
            "required": ["filepath", "content"],
        },
    },
    {
        "name": "search_in_file",
        "description": (
            "Perform a case-insensitive keyword search inside a resume file "
            "(.pdf, .txt, or .docx) and return matches with surrounding context."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to the file to search.",
                },
                "keyword": {
                    "type": "string",
                    "description": "Keyword or phrase to search for (case-insensitive).",
                },
            },
            "required": ["filepath", "keyword"],
        },
    },
]


def execute_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    """Dispatch a structured LLM tool call to the matching fs_tools function."""
    args = arguments or {}
    if tool_name == "read_file":
        return read_file(filepath=args.get("filepath", ""))
    if tool_name == "list_files":
        directory = args.get("directory", "")
        dir_path = Path(directory).expanduser() if directory else None
        if dir_path is None or not dir_path.exists() or not dir_path.is_dir():
            return {
                "success": False,
                "directory": str(directory),
                "files": [],
                "error": f"Directory not found or not a directory: {directory}",
            }
        files = list_files(directory=directory, extension=args.get("extension"))
        return {
            "success": True,
            "directory": str(dir_path.resolve()),
            "count": len(files),
            "files": files,
        }
    if tool_name == "write_file":
        return write_file(
            filepath=args.get("filepath", ""),
            content=args.get("content", ""),
        )
    if tool_name == "search_in_file":
        return search_in_file(
            filepath=args.get("filepath", ""),
            keyword=args.get("keyword", ""),
        )
    return {"success": False, "error": f"Unknown tool: {tool_name}"}
