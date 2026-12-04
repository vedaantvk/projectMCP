# Folio

Chat with your folders. Folio is a Windows desktop app that lets a Gemini-powered AI agent explore a folder you choose and explain what it finds in plain language. Under the hood, a Python [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server exposes read-only filesystem tools to the agent.

> Your filesystem. Now AI-accessible.

<!-- TODO: add a screenshot or GIF of the app using dummy data (no real paths) -->

## Download and set up

1. Go to the [Releases](https://github.com/vedaantvk/projectMCP/releases) page.
2. Download the latest installer (`.exe`) and run it.
3. Open Folio and fill in two fields:
   - **Gemini API key:** get a free key from [Google AI Studio](https://aistudio.google.com/).
   - **Folder path:** the folder you want Folio to explore, in quotes. In File Explorer, hold **Shift**, right-click the folder, and choose **Copy as path**. This gives you the path with quotes, for example `"C:\Demo\Projects"`.
4. Start asking questions about the folder.

> The installer is not code-signed, so Windows SmartScreen may show a warning. Click **More info → Run anyway**.

## How it works

```
You ask a question
      ↓
Gemini agent picks and calls MCP tools
      ↓
MCP server (server.py) reads folder and file metadata
      ↓
Gemini explains the results in natural language
```

You give Folio a folder path, and every tool call is limited to that folder.

## What it can do

The MCP server exposes 11 read-only tools:

| Tool | Description |
|---|---|
| `get_folder` | List the folders directly inside the base folder |
| `list_files` | List files and subfolders inside one folder |
| `get_folder_metadata` | Creation, modified and last-access times, total size and file count |
| `get_file_metadata` | Size and timestamps for one file |
| `get_all_files_metadata` | Size and timestamps for every file in a folder and its subfolders |
| `search_files` | Find files by exact name |
| `search_files_by_name_keyword` | Find files whose name contains a keyword |
| `search_files_by_extension` | Find files by extension, such as `.pdf` |
| `search_files_by_size` | Find files within a size range in bytes |
| `search_files_by_date_range` | Find files created or modified between two dates |
| `search_files_by_access_date` | Find files last accessed between two dates |

### Example questions

- "What folders are in here?"
- "Find all PDFs in this folder."
- "Which files are larger than 10 MB?"
- "What was modified in the last month?"

## Privacy and safety

- **Read-only.** Folio cannot write, move or delete files, and the tools do not read file contents. They list, search and report metadata.
- **Limited to one folder.** Every path is checked, and anything outside the chosen folder is rejected.
- **Your API key** is stored in the Windows credential store, not in a file in the app folder.
- **Your questions and the tool results** are sent to Google's Gemini API so it can answer. Do not point Folio at folders whose file names or metadata are sensitive.

## Run from source (developers)

Requirements: Python (see `.python-version`), [uv](https://docs.astral.sh/uv/), and a Gemini API key.

```bash
git clone https://github.com/vedaantvk/projectMCP.git
cd projectMCP
uv sync
```

Set the key as an environment variable (a developer fallback; the app normally stores it in the credential store):

```powershell
$env:GEMINI_API_KEY = "your_key_here"
```

Run the server on its own, passing the base folder:

```bash
uv run server.py "C:\path\to\folder"
```

<!-- TODO: add the commands to run client.py and app.py -->

## Build the installer

<!-- TODO: confirm these commands match your setup -->

```bash
uv run pyinstaller Folio.spec
```

Then open `Folio.iss` in [Inno Setup](https://jrsoftware.org/isinfo.php) and compile it to produce the installer.

## Known limitations

- Name, extension and keyword searches are case-sensitive.
- `search_files_by_date_range` with `modified` compares against midnight of the end date, so files modified later that day are missed. `created` includes the whole end date.
- Tools that scan subfolders can be slow on very large directories.

## Project structure

```
server.py      MCP server and filesystem tools
client.py      Gemini agent that calls the tools
app.py         App backend
frontend/      App frontend
ui/            UI assets
installer/     Installer files
Folio.spec     PyInstaller build config
Folio.iss      Inno Setup installer script
```

## License

<!-- TODO: add a license or delete this section -->
