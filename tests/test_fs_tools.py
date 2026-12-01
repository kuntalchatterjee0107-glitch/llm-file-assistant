"""Unit tests for fs_tools.py (Part A: Core File System Tools)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fs_tools import (  # noqa: E402
    execute_tool,
    list_files,
    read_file,
    search_in_file,
    write_file,
)
from scripts.generate_resumes import generate_all  # noqa: E402


@pytest.fixture()
def sample_resumes_dir(tmp_path: Path) -> Path:
    """Create a temporary folder containing all 7 sample resumes (PDF, DOCX, TXT)."""
    resumes_dir = tmp_path / "resumes"
    generate_all(resumes_dir)
    return resumes_dir


class TestListFiles:
    def test_list_all_files(self, sample_resumes_dir: Path) -> None:
        files = list_files(str(sample_resumes_dir))
        assert len(files) == 7
        names = {item["name"] for item in files}
        assert "resume_john_doe.pdf" in names
        assert "resume_alex_rivera.docx" in names
        assert "resume_michael_chen.txt" in names
        for item in files:
            assert {"name", "filepath", "extension", "size", "modified_date"} <= item.keys()

    def test_filter_by_extension_with_and_without_dot(self, sample_resumes_dir: Path) -> None:
        pdfs = list_files(str(sample_resumes_dir), extension=".pdf")
        pdfs_no_dot = list_files(str(sample_resumes_dir), extension="PDF")
        assert len(pdfs) == 3
        assert len(pdfs_no_dot) == 3
        assert all(item["extension"] == ".pdf" for item in pdfs)

        docx_files = list_files(str(sample_resumes_dir), extension=".docx")
        assert len(docx_files) == 2

        txt_files = list_files(str(sample_resumes_dir), extension=".txt")
        assert len(txt_files) == 2

    def test_missing_directory_returns_empty_list(self, tmp_path: Path) -> None:
        assert list_files(str(tmp_path / "does_not_exist")) == []


class TestReadFile:
    def test_read_pdf(self, sample_resumes_dir: Path) -> None:
        res = read_file(str(sample_resumes_dir / "resume_john_doe.pdf"))
        assert res["success"] is True
        assert res["extension"] == ".pdf"
        assert "JOHN DOE" in res["content"]
        assert "Python" in res["content"]
        assert res["metadata"]["page_count"] >= 1
        assert res["metadata"]["word_count"] > 20
        assert res["error"] is None

    def test_read_docx(self, sample_resumes_dir: Path) -> None:
        res = read_file(str(sample_resumes_dir / "resume_alex_rivera.docx"))
        assert res["success"] is True
        assert res["extension"] == ".docx"
        assert "ALEX RIVERA" in res["content"]
        assert "FastAPI" in res["content"]
        assert res["metadata"]["paragraph_count"] > 0

    def test_read_txt(self, sample_resumes_dir: Path) -> None:
        res = read_file(str(sample_resumes_dir / "resume_david_kim.txt"))
        assert res["success"] is True
        assert res["extension"] == ".txt"
        assert "DAVID KIM" in res["content"]
        assert "Pytest" in res["content"]

    def test_read_missing_file_graceful_error(self, tmp_path: Path) -> None:
        res = read_file(str(tmp_path / "nonexistent.pdf"))
        assert res["success"] is False
        assert res["content"] == ""
        assert "not found" in res["error"].lower()

    def test_read_unsupported_extension(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "image.png"
        bad_file.write_bytes(b"fake png bytes")
        res = read_file(str(bad_file))
        assert res["success"] is False
        assert "unsupported" in res["error"].lower()


class TestWriteFile:
    def test_write_creates_nested_directories(self, tmp_path: Path) -> None:
        target = tmp_path / "nested" / "outputs" / "summary.md"
        res = write_file(str(target), "# Summary\nCandidate has Python experience.")
        assert res["success"] is True
        assert target.exists()
        assert "Python experience" in target.read_text(encoding="utf-8")
        assert res["bytes_written"] > 0

    def test_write_to_directory_fails_gracefully(self, tmp_path: Path) -> None:
        res = write_file(str(tmp_path), "content")
        assert res["success"] is False
        assert res["error"] is not None


class TestSearchInFile:
    def test_case_insensitive_search_in_pdf(self, sample_resumes_dir: Path) -> None:
        res = search_in_file(str(sample_resumes_dir / "resume_john_doe.pdf"), "pYtHoN")
        assert res["success"] is True
        assert res["match_count"] >= 3
        for match in res["matches"]:
            assert match["match"].lower() == "python"
            assert "context" in match and len(match["context"]) > len("python")
            assert match["line_number"] >= 1

    def test_search_no_matches(self, sample_resumes_dir: Path) -> None:
        res = search_in_file(str(sample_resumes_dir / "resume_michael_chen.txt"), "Python")
        assert res["success"] is True
        assert res["match_count"] == 0
        assert res["matches"] == []

    def test_search_empty_keyword_fails_gracefully(self, sample_resumes_dir: Path) -> None:
        res = search_in_file(str(sample_resumes_dir / "resume_david_kim.txt"), "   ")
        assert res["success"] is False
        assert res["error"] is not None


class TestToolDispatcher:
    def test_execute_unknown_tool(self) -> None:
        res = execute_tool("nonexistent_tool", {})
        assert res["success"] is False

    def test_execute_list_files_missing_dir(self, tmp_path: Path) -> None:
        res = execute_tool("list_files", {"directory": str(tmp_path / "missing")})
        assert res["success"] is False
        assert res["files"] == []
