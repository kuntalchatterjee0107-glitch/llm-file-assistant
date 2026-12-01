"""Tests for llm_file_assistant.py (Part B: LLM Integration & Tool Calling)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_file_assistant import (  # noqa: E402
    CohereProvider,
    LLMFileAssistant,
    MockProvider,
    OpenAIProvider,
    resolve_provider,
)
from scripts.generate_resumes import generate_all  # noqa: E402


@pytest.fixture()
def workspace(tmp_path: Path) -> tuple[Path, Path]:
    resumes_dir = tmp_path / "resumes"
    outputs_dir = tmp_path / "outputs"
    generate_all(resumes_dir)
    return resumes_dir, outputs_dir


class TestMockToolCallingLoop:
    def test_read_all_resumes(self, workspace: tuple[Path, Path]) -> None:
        resumes_dir, outputs_dir = workspace
        assistant = LLMFileAssistant(
            provider=MockProvider(),
            resumes_dir=str(resumes_dir),
            outputs_dir=str(outputs_dir),
            verbose=False,
        )
        res = assistant.ask("Read all resumes in the resumes folder")
        assert len(res.tool_calls) == 8  # 1 list_files + 7 read_file
        assert res.tool_calls[0].name == "list_files"
        assert sum(1 for tc in res.tool_calls if tc.name == "read_file") == 7
        assert "JOHN DOE" in res.text
        assert "JANE SMITH" in res.text

    def test_find_resumes_mentioning_python(self, workspace: tuple[Path, Path]) -> None:
        resumes_dir, outputs_dir = workspace
        assistant = LLMFileAssistant(
            provider=MockProvider(),
            resumes_dir=str(resumes_dir),
            outputs_dir=str(outputs_dir),
            verbose=False,
        )
        res = assistant.ask("Find resumes mentioning Python experience")
        assert res.tool_calls[0].name == "list_files"
        search_calls = [tc for tc in res.tool_calls if tc.name == "search_in_file"]
        assert len(search_calls) == 7
        assert "resume_john_doe.pdf" in res.text
        assert "resume_jane_smith.pdf" in res.text
        assert "resume_michael_chen.txt" not in res.text
        assert "resume_sara_alvarez.pdf" not in res.text

    def test_create_summary_file_for_john_doe(self, workspace: tuple[Path, Path]) -> None:
        resumes_dir, outputs_dir = workspace
        assistant = LLMFileAssistant(
            provider=MockProvider(),
            resumes_dir=str(resumes_dir),
            outputs_dir=str(outputs_dir),
            verbose=False,
        )
        res = assistant.ask("Create a summary file for resume_john_doe.pdf")
        tool_names = [tc.name for tc in res.tool_calls]
        assert "read_file" in tool_names
        assert "write_file" in tool_names

        summary_file = outputs_dir / "resume_john_doe_summary.md"
        assert summary_file.exists()
        content = summary_file.read_text(encoding="utf-8")
        assert "JOHN DOE" in content
        assert "Python" in content


class TestOpenAIProviderToolLoop:
    def test_openai_tool_call_roundtrip(
        self, workspace: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        resumes_dir, outputs_dir = workspace
        provider = OpenAIProvider(api_key="test-key", model="gpt-4o-mini")

        calls_seen = []

        def fake_create(**kwargs):
            calls_seen.append(kwargs)
            if len(calls_seen) == 1:
                tool_call = SimpleNamespace(
                    id="call_1",
                    function=SimpleNamespace(
                        name="list_files",
                        arguments=json.dumps({"directory": str(resumes_dir), "extension": ".pdf"}),
                    ),
                )
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content=None, tool_calls=[tool_call])
                        )
                    ]
                )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content="Found 3 PDF resumes including resume_john_doe.pdf.",
                            tool_calls=None,
                        )
                    )
                ]
            )

        monkeypatch.setattr(provider.client.chat.completions, "create", fake_create)
        assistant = LLMFileAssistant(
            provider=provider,
            resumes_dir=str(resumes_dir),
            outputs_dir=str(outputs_dir),
            verbose=False,
        )
        res = assistant.ask("List PDF resumes")
        assert len(calls_seen) == 2
        assert len(res.tool_calls) == 1
        assert res.tool_calls[0].name == "list_files"
        assert res.tool_calls[0].result["count"] == 3
        assert "resume_john_doe.pdf" in res.text


class TestCohereProviderToolLoop:
    def test_cohere_tool_call_roundtrip(
        self, workspace: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        resumes_dir, outputs_dir = workspace
        provider = CohereProvider(api_key="test-cohere-key", model="command-a-03-2025")

        calls_seen = []

        def fake_chat(**kwargs):
            calls_seen.append(kwargs)
            if len(calls_seen) == 1:
                tool_call = SimpleNamespace(
                    id="cohere_call_1",
                    function=SimpleNamespace(
                        name="list_files",
                        arguments=json.dumps({"directory": str(resumes_dir), "extension": ".pdf"}),
                    ),
                )
                return SimpleNamespace(
                    message=SimpleNamespace(
                        tool_calls=[tool_call],
                        tool_plan="List PDF files in resumes directory.",
                        content=None,
                    )
                )
            return SimpleNamespace(
                message=SimpleNamespace(
                    tool_calls=None,
                    tool_plan=None,
                    content=[
                        SimpleNamespace(
                            type="text",
                            text="Found 3 PDF resumes including resume_john_doe.pdf.",
                        )
                    ],
                )
            )

        monkeypatch.setattr(provider.client, "chat", fake_chat)
        assistant = LLMFileAssistant(
            provider=provider,
            resumes_dir=str(resumes_dir),
            outputs_dir=str(outputs_dir),
            verbose=False,
        )
        res = assistant.ask("List PDF resumes")
        assert len(calls_seen) == 2
        assert len(res.tool_calls) == 1
        assert res.tool_calls[0].name == "list_files"
        assert res.tool_calls[0].result["count"] == 3
        assert "resume_john_doe.pdf" in res.text


def test_resolve_provider_defaults_to_mock_without_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "LLM_PROVIDER",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "COHERE_API_KEY",
        "CO_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    provider = resolve_provider("auto")
    assert provider.name == "mock"
