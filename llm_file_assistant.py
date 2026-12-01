"""LLM File Assistant integrating fs_tools with OpenAI, Anthropic, Gemini, and Mock mode.

Supports autonomous multi-step function calling / tool use across local resume
files (.pdf, .docx, .txt) via interactive chat, single-query execution, or a
built-in demo showcase mode.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

from fs_tools import TOOL_SCHEMAS, execute_tool

load_dotenv()

DEFAULT_RESUMES_DIR = "resumes"
DEFAULT_OUTPUTS_DIR = "outputs"
MAX_TOOL_ITERATIONS = 15

SYSTEM_PROMPT = """You are a helpful, precise File & Resume Analysis Assistant.
You have access to structured file system tools to inspect directories, read
resume files (.pdf, .txt, .docx), search inside files for keywords, and write
output files (such as candidate summaries or reports).

Guidelines:
1. Always rely on tool outputs rather than guessing file contents or filenames.
2. Resume files are stored inside '{resumes_dir}' by default. When a user
   mentions a folder or a bare filename (like 'resume_john_doe.pdf') without
   a folder path, call list_files(directory='{resumes_dir}') first (or retry
   inside '{resumes_dir}' if read_file says File not found).
3. When asked to find resumes mentioning a skill or keyword, call list_files
   first and then search_in_file on each resume so you report exact matches,
   line numbers, and surrounding context.
4. When asked to create a summary file for a resume, locate and read the resume
   with list_files / read_file first, craft a clean plain Markdown summary
   (without any XML/citation tags), and save it with write_file under
   '{outputs_dir}/<resume_stem>_summary.md' unless the user specifies another
   destination path.
5. Report tool errors clearly if a file or directory truly does not exist.
"""


@dataclass
class ToolCallRecord:
    """Record of a single tool invocation made during a turn."""

    name: str
    arguments: dict[str, Any]
    result: Any


@dataclass
class AssistantResponse:
    """Final assistant answer alongside the trace of executed tool calls."""

    text: str
    provider: str
    model: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)


def _truncate_for_display(data: Any, limit: int = 240) -> str:
    """Render a compact JSON preview for terminal trace logs."""
    raw = json.dumps(data, ensure_ascii=False)
    if len(raw) <= limit:
        return raw
    return raw[: limit - 3] + "..."


class ConsoleLogger:
    """Prints clean tool-calling traces to stdout."""

    def __init__(self, verbose: bool = True) -> None:
        self.verbose = verbose

    def info(self, message: str) -> None:
        if self.verbose:
            print(message)

    def tool_call(self, name: str, arguments: dict[str, Any]) -> None:
        if self.verbose:
            args_str = json.dumps(arguments, ensure_ascii=False)
            print(f"  [Tool Call]   {name}({args_str})")

    def tool_result(self, name: str, result: Any) -> None:
        if self.verbose:
            print(f"  [Tool Result] {name} -> {_truncate_for_display(result)}")


def _openai_tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": schema["name"],
                "description": schema["description"],
                "parameters": schema["parameters"],
            },
        }
        for schema in TOOL_SCHEMAS
    ]


def _anthropic_tools() -> list[dict[str, Any]]:
    return [
        {
            "name": schema["name"],
            "description": schema["description"],
            "input_schema": schema["parameters"],
        }
        for schema in TOOL_SCHEMAS
    ]


class OpenAIProvider:
    """Tool-calling integration using OpenAI or any OpenAI-compatible endpoint."""

    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "openai package is not installed. Run: pip install openai"
            ) from exc

        key = api_key or os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("OPENAI_API_KEY is required for the OpenAI provider.")

        resolved_base_url = base_url or os.getenv("OPENAI_BASE_URL") or None
        self.model = model or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
        self.client = OpenAI(api_key=key, base_url=resolved_base_url)

    def run_turn(
        self,
        user_query: str,
        history: list[dict[str, Any]],
        system_prompt: str,
        logger: ConsoleLogger,
        tool_executor: Callable[[str, dict[str, Any]], Any] = execute_tool,
    ) -> AssistantResponse:
        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_query})

        tools = _openai_tools()
        trace: list[ToolCallRecord] = []

        for _ in range(MAX_TOOL_ITERATIONS):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
            message = response.choices[0].message

            if not message.tool_calls:
                final_text = message.content or ""
                history.append({"role": "user", "content": user_query})
                history.append({"role": "assistant", "content": final_text})
                return AssistantResponse(
                    text=final_text,
                    provider=self.name,
                    model=self.model,
                    tool_calls=trace,
                )

            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ],
            }
            messages.append(assistant_msg)

            for tc in message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                logger.tool_call(tc.function.name, args)
                result = tool_executor(tc.function.name, args)
                logger.tool_result(tc.function.name, result)
                trace.append(ToolCallRecord(name=tc.function.name, arguments=args, result=result))
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        raise RuntimeError("Exceeded maximum tool-calling iterations in OpenAIProvider.")


class AnthropicProvider:
    """Tool-calling integration using the Anthropic Messages API."""

    name = "anthropic"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise RuntimeError(
                "anthropic package is not installed. Run: pip install anthropic"
            ) from exc

        key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError("ANTHROPIC_API_KEY is required for the Anthropic provider.")

        self.model = model or os.getenv("ANTHROPIC_MODEL") or "claude-3-5-sonnet-latest"
        self.client = Anthropic(api_key=key)

    def run_turn(
        self,
        user_query: str,
        history: list[dict[str, Any]],
        system_prompt: str,
        logger: ConsoleLogger,
        tool_executor: Callable[[str, dict[str, Any]], Any] = execute_tool,
    ) -> AssistantResponse:
        messages: list[dict[str, Any]] = list(history)
        messages.append({"role": "user", "content": user_query})

        tools = _anthropic_tools()
        trace: list[ToolCallRecord] = []

        for _ in range(MAX_TOOL_ITERATIONS):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=system_prompt,
                tools=tools,
                messages=messages,
            )

            tool_uses = [block for block in response.content if block.type == "tool_use"]
            text_parts = [block.text for block in response.content if block.type == "text"]

            if not tool_uses:
                final_text = "\n".join(text_parts).strip()
                history.append({"role": "user", "content": user_query})
                history.append({"role": "assistant", "content": final_text})
                return AssistantResponse(
                    text=final_text,
                    provider=self.name,
                    model=self.model,
                    tool_calls=trace,
                )

            messages.append({"role": "assistant", "content": response.content})
            tool_results: list[dict[str, Any]] = []
            for block in tool_uses:
                args = block.input if isinstance(block.input, dict) else {}
                logger.tool_call(block.name, args)
                result = tool_executor(block.name, args)
                logger.tool_result(block.name, result)
                trace.append(ToolCallRecord(name=block.name, arguments=args, result=result))
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
            messages.append({"role": "user", "content": tool_results})

        raise RuntimeError("Exceeded maximum tool-calling iterations in AnthropicProvider.")


class GeminiProvider:
    """Tool-calling integration using the Google GenAI SDK."""

    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError(
                "google-genai package is not installed. Run: pip install google-genai"
            ) from exc

        key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise ValueError(
                "GEMINI_API_KEY (or GOOGLE_API_KEY) is required for the Gemini provider."
            )

        self.types = types
        self.model = model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
        self.client = genai.Client(api_key=key)

    def _build_tools(self) -> list[Any]:
        declarations = [
            self.types.FunctionDeclaration(
                name=schema["name"],
                description=schema["description"],
                parameters_json_schema=schema["parameters"],
            )
            for schema in TOOL_SCHEMAS
        ]
        return [self.types.Tool(function_declarations=declarations)]

    def run_turn(
        self,
        user_query: str,
        history: list[dict[str, Any]],
        system_prompt: str,
        logger: ConsoleLogger,
        tool_executor: Callable[[str, dict[str, Any]], Any] = execute_tool,
    ) -> AssistantResponse:
        contents: list[Any] = []
        for item in history:
            role = "model" if item["role"] == "assistant" else "user"
            contents.append(
                self.types.Content(
                    role=role,
                    parts=[self.types.Part.from_text(text=str(item["content"]))],
                )
            )
        contents.append(
            self.types.Content(
                role="user",
                parts=[self.types.Part.from_text(text=user_query)],
            )
        )

        config = self.types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=self._build_tools(),
        )
        trace: list[ToolCallRecord] = []

        for _ in range(MAX_TOOL_ITERATIONS):
            response = self.client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )

            function_calls = list(response.function_calls or [])
            if not function_calls:
                final_text = (response.text or "").strip()
                history.append({"role": "user", "content": user_query})
                history.append({"role": "assistant", "content": final_text})
                return AssistantResponse(
                    text=final_text,
                    provider=self.name,
                    model=self.model,
                    tool_calls=trace,
                )

            if response.candidates and response.candidates[0].content:
                contents.append(response.candidates[0].content)

            response_parts: list[Any] = []
            for fc in function_calls:
                args = dict(fc.args) if fc.args else {}
                logger.tool_call(fc.name, args)
                result = tool_executor(fc.name, args)
                logger.tool_result(fc.name, result)
                trace.append(ToolCallRecord(name=fc.name, arguments=args, result=result))
                response_parts.append(
                    self.types.Part.from_function_response(
                        name=fc.name,
                        response={"result": result},
                    )
                )

            contents.append(self.types.Content(role="user", parts=response_parts))

        raise RuntimeError("Exceeded maximum tool-calling iterations in GeminiProvider.")


class CohereProvider:
    """Tool-calling integration using the Cohere v2 Chat API."""

    name = "cohere"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        try:
            import cohere
        except ImportError as exc:
            raise RuntimeError(
                "cohere package is not installed. Run: pip install cohere"
            ) from exc

        key = api_key or os.getenv("COHERE_API_KEY") or os.getenv("CO_API_KEY")
        if not key:
            raise ValueError(
                "COHERE_API_KEY (or CO_API_KEY) is required for the Cohere provider."
            )

        self.model = model or os.getenv("COHERE_MODEL") or "command-a-03-2025"
        self.client = cohere.ClientV2(api_key=key)

    @staticmethod
    def _extract_text(content_items: Any) -> str:
        if not content_items:
            return ""
        if isinstance(content_items, str):
            return content_items
        parts = [
            item.text
            for item in content_items
            if getattr(item, "type", None) == "text" and getattr(item, "text", None)
        ]
        return "\n".join(parts).strip()

    def run_turn(
        self,
        user_query: str,
        history: list[dict[str, Any]],
        system_prompt: str,
        logger: ConsoleLogger,
        tool_executor: Callable[[str, dict[str, Any]], Any] = execute_tool,
    ) -> AssistantResponse:
        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_query})

        tools = _openai_tools()
        trace: list[ToolCallRecord] = []

        for _ in range(MAX_TOOL_ITERATIONS):
            response = self.client.chat(
                model=self.model,
                messages=messages,
                tools=tools,
                citation_options={"mode": "OFF"},
            )
            msg = response.message

            if not msg.tool_calls:
                final_text = self._extract_text(msg.content)
                history.append({"role": "user", "content": user_query})
                history.append({"role": "assistant", "content": final_text})
                return AssistantResponse(
                    text=final_text,
                    provider=self.name,
                    model=self.model,
                    tool_calls=trace,
                )

            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments or "{}",
                        },
                    }
                    for tc in msg.tool_calls
                    if tc.function is not None
                ],
            }
            if getattr(msg, "tool_plan", None):
                assistant_msg["tool_plan"] = msg.tool_plan
            messages.append(assistant_msg)

            for tc in msg.tool_calls:
                if tc.function is None or not tc.function.name:
                    continue
                raw_args = tc.function.arguments or "{}"
                if isinstance(raw_args, dict):
                    args = raw_args
                else:
                    try:
                        args = json.loads(raw_args)
                    except json.JSONDecodeError:
                        args = {}
                logger.tool_call(tc.function.name, args)
                result = tool_executor(tc.function.name, args)
                logger.tool_result(tc.function.name, result)
                trace.append(
                    ToolCallRecord(name=tc.function.name, arguments=args, result=result)
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        raise RuntimeError("Exceeded maximum tool-calling iterations in CohereProvider.")


class MockProvider:
    """Deterministic local tool-calling simulator for offline demos and testing.

    Executes real fs_tools calls against the workspace so users can verify and
    demonstrate multi-step tool calling even without an external LLM API key.
    """

    name = "mock"

    def __init__(
        self,
        model: str | None = None,
        resumes_dir: str = DEFAULT_RESUMES_DIR,
        outputs_dir: str = DEFAULT_OUTPUTS_DIR,
    ) -> None:
        self.model = model or "local-tool-simulator"
        self.resumes_dir = resumes_dir
        self.outputs_dir = outputs_dir

    @staticmethod
    def _invoke(
        name: str,
        args: dict[str, Any],
        logger: ConsoleLogger,
        trace: list[ToolCallRecord],
        tool_executor: Callable[[str, dict[str, Any]], Any],
    ) -> Any:
        logger.tool_call(name, args)
        result = tool_executor(name, args)
        logger.tool_result(name, result)
        trace.append(ToolCallRecord(name=name, arguments=args, result=result))
        return result

    @staticmethod
    def _extract_extension(query: str) -> str | None:
        match = re.search(r"\b(pdf|docx|txt)\b", query, re.IGNORECASE)
        return f".{match.group(1).lower()}" if match else None

    @staticmethod
    def _extract_filename(query: str) -> str | None:
        match = re.search(r"([A-Za-z0-9_.\-]+\.(?:pdf|docx|txt))", query, re.IGNORECASE)
        return match.group(1) if match else None

    @staticmethod
    def _extract_search_keyword(query: str) -> str:
        patterns = [
            r"mentioning\s+([A-Za-z0-9_+#.\-]+)",
            r"containing\s+([A-Za-z0-9_+#.\-]+)",
            r"search(?:\s+for)?\s+[\"']?([A-Za-z0-9_+#.\- ]+?)[\"']?(?:\s+in|\s*$)",
            r"(?:with|have|has|know)\s+([A-Za-z0-9_+#.\-]+)\s+experience",
            r"for\s+([A-Za-z0-9_+#.\-]+)\s+(?:skills?|experience)",
        ]
        for pat in patterns:
            match = re.search(pat, query, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        stop_words = {
            "find", "resumes", "resume", "all", "in", "the", "folder",
            "mentioning", "experience", "with", "for", "show", "me", "who",
            "has", "have", "files", "file", "about", "search",
        }
        tokens = [t.strip(".,?!\"'") for t in query.split()]
        candidates = [t for t in tokens if t and t.lower() not in stop_words]
        return candidates[-1] if candidates else "Python"

    @staticmethod
    def _build_summary_markdown(filename: str, read_res: dict[str, Any]) -> str:
        content = read_res.get("content", "")
        meta = read_res.get("metadata", {})
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        candidate_name = lines[0] if lines else Path(filename).stem
        headline = lines[1] if len(lines) > 1 else "Candidate Resume"

        highlights = [
            line for line in lines if line.startswith("-") or "Experience" in line
        ][:8]
        highlight_block = "\n".join(highlights) if highlights else "\n".join(lines[:10])

        return (
            f"# Resume Summary: {candidate_name}\n\n"
            f"- **Source File:** `{filename}`\n"
            f"- **Headline:** {headline}\n"
            f"- **Word Count:** {meta.get('word_count', 'N/A')}\n"
            f"- **Format:** `{read_res.get('extension', '')}`\n\n"
            f"## Key Highlights & Skills\n\n"
            f"{highlight_block}\n"
        )

    def run_turn(
        self,
        user_query: str,
        history: list[dict[str, Any]],
        system_prompt: str,
        logger: ConsoleLogger,
        tool_executor: Callable[[str, dict[str, Any]], Any] = execute_tool,
    ) -> AssistantResponse:
        del system_prompt  # MockProvider routes directly using local intent rules
        lower = user_query.lower()
        trace: list[ToolCallRecord] = []
        resumes_dir = self.resumes_dir

        folder_match = re.search(
            r"in\s+(?:the\s+)?([A-Za-z0-9_.\-/\\]+)\s+folder", user_query, re.IGNORECASE
        )
        if folder_match and Path(folder_match.group(1)).exists():
            resumes_dir = folder_match.group(1)

        target_file = self._extract_filename(user_query)

        if any(word in lower for word in ("summary", "summarize", "create", "write")) and target_file:
            listed = self._invoke(
                "list_files", {"directory": resumes_dir}, logger, trace, tool_executor
            )
            matched_path = next(
                (
                    f["filepath"]
                    for f in listed.get("files", [])
                    if f["name"].lower() == target_file.lower()
                ),
                str(Path(resumes_dir) / target_file),
            )
            read_res = self._invoke(
                "read_file", {"filepath": matched_path}, logger, trace, tool_executor
            )
            if not read_res.get("success"):
                text = f"Could not create summary: {read_res.get('error')}"
            else:
                summary_md = self._build_summary_markdown(read_res["filename"], read_res)
                out_path = str(
                    Path(self.outputs_dir) / f"{Path(read_res['filename']).stem}_summary.md"
                )
                write_res = self._invoke(
                    "write_file",
                    {"filepath": out_path, "content": summary_md},
                    logger,
                    trace,
                    tool_executor,
                )
                if write_res.get("success"):
                    text = (
                        f"Created summary file at `{write_res['filepath']}` "
                        f"({write_res['bytes_written']} bytes).\n\n{summary_md}"
                    )
                else:
                    text = f"Failed to write summary: {write_res.get('error')}"

        elif any(word in lower for word in ("find", "search", "mention", "keyword")):
            keyword = self._extract_search_keyword(user_query)
            ext = self._extract_extension(user_query)
            list_args: dict[str, Any] = {"directory": resumes_dir}
            if ext:
                list_args["extension"] = ext
            listed = self._invoke("list_files", list_args, logger, trace, tool_executor)

            hits: list[str] = []
            for entry in listed.get("files", []):
                search_res = self._invoke(
                    "search_in_file",
                    {"filepath": entry["filepath"], "keyword": keyword},
                    logger,
                    trace,
                    tool_executor,
                )
                if search_res.get("success") and search_res.get("match_count", 0) > 0:
                    first_ctx = search_res["matches"][0]["context"]
                    hits.append(
                        f"- **{entry['name']}** ({search_res['match_count']} match(es)) — `{first_ctx}`"
                    )

            if hits:
                text = (
                    f"Found **{len(hits)}** resume(s) mentioning `{keyword}`:\n\n"
                    + "\n".join(hits)
                )
            else:
                text = f"No resumes in `{resumes_dir}` matched `{keyword}`."

        elif target_file:
            read_res = self._invoke(
                "read_file",
                {"filepath": str(Path(resumes_dir) / target_file)},
                logger,
                trace,
                tool_executor,
            )
            if read_res.get("success"):
                text = (
                    f"### {read_res['filename']}\n"
                    f"Words: {read_res['metadata'].get('word_count')} | "
                    f"Format: {read_res['extension']}\n\n"
                    f"{read_res['content'][:900]}"
                )
            else:
                text = f"Error reading `{target_file}`: {read_res.get('error')}"

        elif "read" in lower and ("all" in lower or "resume" in lower):
            ext = self._extract_extension(user_query)
            list_args = {"directory": resumes_dir}
            if ext:
                list_args["extension"] = ext
            listed = self._invoke("list_files", list_args, logger, trace, tool_executor)

            summaries: list[str] = []
            for entry in listed.get("files", []):
                read_res = self._invoke(
                    "read_file",
                    {"filepath": entry["filepath"]},
                    logger,
                    trace,
                    tool_executor,
                )
                if read_res.get("success"):
                    lines = [ln.strip() for ln in read_res["content"].splitlines() if ln.strip()]
                    name = lines[0] if lines else entry["name"]
                    role = lines[1] if len(lines) > 1 else ""
                    words = read_res["metadata"].get("word_count", 0)
                    summaries.append(
                        f"- **{entry['name']}**: {name} — {role} ({words} words)"
                    )
                else:
                    summaries.append(f"- **{entry['name']}**: Error — {read_res.get('error')}")

            text = (
                f"Read **{len(summaries)}** resume(s) from `{resumes_dir}`:\n\n"
                + "\n".join(summaries)
                if summaries
                else f"No resumes found in `{resumes_dir}`."
            )

        else:
            ext = self._extract_extension(user_query)
            list_args = {"directory": resumes_dir}
            if ext:
                list_args["extension"] = ext
            listed = self._invoke("list_files", list_args, logger, trace, tool_executor)
            files = listed.get("files", [])
            if not files:
                text = f"No files found in `{resumes_dir}`."
            else:
                lines = [
                    f"- `{f['name']}` ({f['size_human']}, modified {f['modified_date']})"
                    for f in files
                ]
                text = f"Files in `{resumes_dir}` ({len(files)} total):\n\n" + "\n".join(lines)

        history.append({"role": "user", "content": user_query})
        history.append({"role": "assistant", "content": text})
        return AssistantResponse(
            text=text,
            provider=self.name,
            model=self.model,
            tool_calls=trace,
        )


def resolve_provider(provider_name: str = "auto", model: str | None = None) -> Any:
    """Instantiate the requested LLM provider, or auto-detect from environment keys."""
    choice = (provider_name or os.getenv("LLM_PROVIDER") or "auto").lower()

    if choice == "auto":
        if os.getenv("OPENAI_API_KEY"):
            choice = "openai"
        elif os.getenv("ANTHROPIC_API_KEY"):
            choice = "anthropic"
        elif os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
            choice = "gemini"
        elif os.getenv("COHERE_API_KEY") or os.getenv("CO_API_KEY"):
            choice = "cohere"
        else:
            choice = "mock"

    if choice == "openai":
        return OpenAIProvider(model=model)
    if choice == "anthropic":
        return AnthropicProvider(model=model)
    if choice == "gemini":
        return GeminiProvider(model=model)
    if choice == "cohere":
        return CohereProvider(model=model)
    if choice == "mock":
        return MockProvider(model=model)
    raise ValueError(
        f"Unsupported provider '{choice}'. Choose from: auto, openai, anthropic, gemini, cohere, mock."
    )


class LLMFileAssistant:
    """High-level assistant coordinating conversation state and tool execution."""

    def __init__(
        self,
        provider: Any | None = None,
        resumes_dir: str = DEFAULT_RESUMES_DIR,
        outputs_dir: str = DEFAULT_OUTPUTS_DIR,
        verbose: bool = True,
    ) -> None:
        self.provider = provider or resolve_provider("auto")
        if isinstance(self.provider, MockProvider):
            self.provider.resumes_dir = resumes_dir
            self.provider.outputs_dir = outputs_dir
        self.resumes_dir = resumes_dir
        self.outputs_dir = outputs_dir
        self.logger = ConsoleLogger(verbose=verbose)
        self.history: list[dict[str, Any]] = []
        self.system_prompt = SYSTEM_PROMPT.format(
            resumes_dir=resumes_dir,
            outputs_dir=outputs_dir,
        )

    def ask(self, query: str) -> AssistantResponse:
        """Send a single user query through the provider's tool-calling loop."""
        return self.provider.run_turn(
            user_query=query,
            history=self.history,
            system_prompt=self.system_prompt,
            logger=self.logger,
        )

    def clear_history(self) -> None:
        """Reset conversation history."""
        self.history.clear()


def run_demo(assistant: LLMFileAssistant) -> None:
    """Run the three canonical assignment queries sequentially."""
    demo_queries = [
        f"Read all resumes in the {assistant.resumes_dir} folder",
        "Find resumes mentioning Python experience",
        "Create a summary file for resume_john_doe.pdf",
    ]
    print(
        f"=== LLM File Assistant Demo (provider={assistant.provider.name}, "
        f"model={assistant.provider.model}) ==="
    )
    for idx, query in enumerate(demo_queries, start=1):
        print(f"\n--- Demo Query {idx}: {query} ---")
        response = assistant.ask(query)
        print(f"\n[Assistant Response]\n{response.text}\n")


def run_interactive(assistant: LLMFileAssistant) -> None:
    """Start an interactive CLI loop for conversing with the file assistant."""
    print(
        f"LLM File Assistant ready (provider={assistant.provider.name}, "
        f"model={assistant.provider.model})."
    )
    print("Type a question about your resumes, '/tools' to list tools, '/clear', or 'exit'.\n")

    while True:
        try:
            user_input = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "/exit", "/quit"}:
            print("Goodbye!")
            break
        if user_input.lower() == "/clear":
            assistant.clear_history()
            print("Conversation history cleared.\n")
            continue
        if user_input.lower() == "/tools":
            for schema in TOOL_SCHEMAS:
                print(f"  - {schema['name']}: {schema['description']}")
            print()
            continue

        try:
            response = assistant.ask(user_input)
            print(f"\nAssistant>\n{response.text}\n")
        except Exception as exc:
            print(f"\n[Error] {exc}\n", file=sys.stderr)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="LLM File Assistant with structured file system tool calling."
    )
    parser.add_argument(
        "--provider",
        choices=["auto", "openai", "anthropic", "gemini", "cohere", "mock"],
        default="auto",
        help="LLM provider to use (default: auto-detect from API key env vars, fallback to mock).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override the default model name for the selected provider.",
    )
    parser.add_argument(
        "--resumes-dir",
        default=DEFAULT_RESUMES_DIR,
        help=f"Directory containing resume files (default: {DEFAULT_RESUMES_DIR}).",
    )
    parser.add_argument(
        "--outputs-dir",
        default=DEFAULT_OUTPUTS_DIR,
        help=f"Directory for generated output files (default: {DEFAULT_OUTPUTS_DIR}).",
    )
    parser.add_argument(
        "--query",
        default=None,
        help="Run a single query non-interactively and exit.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run all 3 example queries from the assignment brief sequentially.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Hide tool-call trace logs.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    provider = resolve_provider(args.provider, model=args.model)
    assistant = LLMFileAssistant(
        provider=provider,
        resumes_dir=args.resumes_dir,
        outputs_dir=args.outputs_dir,
        verbose=not args.quiet,
    )

    if args.demo:
        run_demo(assistant)
        return 0
    if args.query:
        response = assistant.ask(args.query)
        print(f"\n{response.text}")
        return 0

    run_interactive(assistant)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
