# LLM File Assistant

An intelligent file system and resume-analysis assistant demonstrating **LLM function calling / tool use**, structured tool schemas, programmatic file I/O, and multi-format document parsing (`.pdf`, `.txt`, `.docx`).

## Features

### Part A — Core File System Tools (`fs_tools.py`)
- **`read_file(filepath: str) -> dict`**  
  Extracts text from `.pdf` (`pypdf`), `.docx` (`python-docx`, including tables), and `.txt` (with encoding fallback) files, returning structured content, file metadata (`size_bytes`, `modified_date`, `word_count`, `page_count`/`paragraph_count`), and graceful error messages.
- **`list_files(directory: str, extension: str | None = None) -> list`**  
  Lists files in a directory with metadata (`name`, `filepath`, `extension`, `size`, `size_human`, `modified_date`) and optional case-insensitive extension filtering (e.g. `.pdf` or `pdf`).
- **`write_file(filepath: str, content: str) -> dict`**  
  Writes UTF-8 content to disk, automatically creating missing parent directories, and returns a structured success/failure status.
- **`search_in_file(filepath: str, keyword: str) -> dict`**  
  Performs case-insensitive keyword search across `.pdf`, `.docx`, and `.txt` files and returns matching line numbers, offsets, and surrounding context snippets.

### Part B — LLM Integration (`llm_file_assistant.py`)
- Multi-provider structured tool-calling loop supporting:
  - **OpenAI & OpenAI-compatible APIs** (`OPENAI_API_KEY`, optional `OPENAI_BASE_URL`)
  - **Anthropic Claude** (`ANTHROPIC_API_KEY`)
  - **Google Gemini** (`GEMINI_API_KEY` or `GOOGLE_API_KEY`)
  - **Cohere Command** (`COHERE_API_KEY` or `CO_API_KEY`, default `command-a-03-2025`)
  - **Local Mock / Demo Mode** (`--provider mock` or automatic fallback when no API key is set) that executes real `fs_tools.py` operations in an interactive multi-step trace
- Real-time console trace logs showing every `[Tool Call]` and `[Tool Result]`
- Built-in `--demo` showcase mode running the three assignment example queries

---

## Project Structure

```text
llm-file-assistant/
├── fs_tools.py                 # Part A: File system & document tools + schemas
├── llm_file_assistant.py       # Part B: Multi-provider LLM tool-calling assistant
├── requirements.txt            # Python dependencies
├── README.md                   # Setup and usage documentation
├── resumes/                    # 7 sample dummy resumes (PDF, DOCX, TXT)
│   ├── resume_john_doe.pdf
│   ├── resume_jane_smith.pdf
│   ├── resume_sara_alvarez.pdf
│   ├── resume_alex_rivera.docx
│   ├── resume_priya_patel.docx
│   ├── resume_michael_chen.txt
│   └── resume_david_kim.txt
├── scripts/
│   └── generate_resumes.py     # Script used to generate the sample resumes
└── tests/
    ├── test_fs_tools.py        # Unit tests for all fs_tools functions
    └── test_assistant.py       # Unit tests for tool-calling loop & providers
```

---

## Setup Instructions

1. **Navigate to the project folder:**
   ```bash
   cd llm-file-assistant
   ```

2. **(Optional) Create and activate a virtual environment:**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure an LLM API key (optional if using `--provider mock`):**
   Set any one of the following environment variables (or place them in a `.env` file):
   ```bash
   # OpenAI (or OpenAI-compatible server via OPENAI_BASE_URL)
   export OPENAI_API_KEY="sk-..."

   # Anthropic
   export ANTHROPIC_API_KEY="sk-ant-..."

   # Google Gemini
   export GEMINI_API_KEY="AIza..."

   # Cohere
   export COHERE_API_KEY="your-cohere-api-key"
   ```
   On Windows PowerShell:
   ```powershell
   $env:COHERE_API_KEY="your-cohere-api-key"
   ```

---

## Usage Examples

### 1. Run the Built-in Assignment Demo
Runs the three assignment queries sequentially with full tool-calling traces:
- `"Read all resumes in the resumes folder"`
- `"Find resumes mentioning Python experience"`
- `"Create a summary file for resume_john_doe.pdf"`

```bash
python llm_file_assistant.py --demo
```

To force a specific provider:
```bash
python llm_file_assistant.py --provider cohere --demo
python llm_file_assistant.py --provider openai --demo
python llm_file_assistant.py --provider anthropic --demo
python llm_file_assistant.py --provider gemini --demo
python llm_file_assistant.py --provider mock --demo
```

### 2. Run a Single Query
```bash
python llm_file_assistant.py --query "Find resumes mentioning Python experience"
python llm_file_assistant.py --query "Create a summary file for resume_john_doe.pdf"
```

### 3. Interactive Chat Mode
```bash
python llm_file_assistant.py
```
Inside interactive mode:
- Ask natural-language questions (e.g., `"List only PDF resumes in resumes"`, `"Search for Kubernetes across resumes"`).
- Type `/tools` to inspect registered tool schemas.
- Type `/clear` to reset conversation history.
- Type `exit` or `quit` to exit.

### 4. Regenerate Sample Resumes (Optional)
```bash
python scripts/generate_resumes.py
```

---

## Running Tests

```bash
python -m pytest -v
```

---

## Demo Video Recording Guide (2–3 Minutes)

To record your 2–3 minute submission demo video:
1. Show the `resumes/` directory containing `.pdf`, `.docx`, and `.txt` sample resumes.
2. Run `python llm_file_assistant.py --demo` (with your API key set, or `--provider mock` offline) and highlight the `[Tool Call]` and `[Tool Result]` logs in the terminal.
3. Open the generated `outputs/resume_john_doe_summary.md` file to show the result of `write_file`.
4. Optionally run `python -m pytest -v` to show all tests passing.
