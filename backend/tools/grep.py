"""
Grep tool — search file contents with regex (ripgrep-style).
"""
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.tools.base import format_error
from backend.constants import Tool


def _create_grep_tool() -> Tool:
    name = "grep"

    description = """Search file contents using regular expressions (ripgrep-style).

Use this when you need to:
- Find where a function or variable is defined or used
- Search for a specific string across all files
- Find all occurrences of a pattern in a codebase

Supports regex patterns, file type filtering, case insensitive search,
context lines, and multiple output modes.

Parameters:
  - pattern: The regex pattern to search for
  - path: File or directory to search in. Defaults to workspace root.
  - glob: Glob pattern to filter which files to search (e.g. "*.py", "*.{ts,tsx}")
  - output_mode: "files_with_matches" (default), "content" (shows matching lines), "count" (shows counts per file)
  - -n: Show line numbers. Default: true.
  - -i: Case insensitive search. Default: false.
  - type: File type filter (e.g. "py", "js", "ts"). Uses ripgrep's type database.
  - head_limit: Limit results to first N entries. Default: 250.
  - -C: Show N lines of context before and after each match.
"""

    parameters = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Regular expression pattern to search for."
            },
            "path": {
                "type": "string",
                "description": "File or directory to search in. Defaults to workspace root."
            },
            "glob": {
                "type": "string",
                "description": "Glob pattern to filter files to search (e.g. '*.py', '*.{ts,tsx}')."
            },
            "output_mode": {
                "type": "string",
                "enum": ["files_with_matches", "content", "count"],
                "description": "Output format: 'files_with_matches' (default), 'content' (matching lines), 'count' (counts per file)."
            },
            "-n": {
                "type": "boolean",
                "description": "Show line numbers in output. Default: true."
            },
            "-i": {
                "type": "boolean",
                "description": "Case insensitive search. Default: false."
            },
            "type": {
                "type": "string",
                "description": "File type to search (e.g. 'py', 'js', 'ts'). Uses ripgrep type database."
            },
            "head_limit": {
                "type": "integer",
                "description": "Limit output to first N entries. Default: 250. Pass 0 for unlimited."
            },
            "-C": {
                "type": "integer",
                "description": "Show N lines of context before and after each match."
            },
        },
        "required": ["pattern"]
    }

    def _iter_files(base: Path, pattern: str, glob: str = None, file_type: str = None) -> List[Path]:
        """Iterate over files matching glob/type filters."""
        import fnmatch

        if glob:
            yield from base.rglob(glob)
        elif file_type:
            ext_map = {"py": ".py", "js": ".js", "ts": ".ts", "tsx": ".tsx",
                       "jsx": ".jsx", "rs": ".rs", "go": ".go", "java": ".java",
                       "rb": ".rb", "c": ".c", "cpp": ".cpp", "h": ".h",
                       "sh": ".sh", "yaml": ".yaml", "yml": ".yml",
                       "json": ".json", "md": ".md", "txt": ".txt",
                       "css": ".css", "scss": ".scss", "html": ".html",
                       "vue": ".vue", "svelte": ".svelte"}
            ext = ext_map.get(file_type, f".{file_type}")
            yield from base.rglob(f"*{ext}")
        else:
            # Default: search all text-like files
            text_exts = {".py", ".js", ".ts", ".tsx", ".jsx", ".rs", ".go",
                         ".java", ".rb", ".c", ".cpp", ".h", ".hpp", ".sh",
                         ".yaml", ".yml", ".json", ".md", ".txt", ".css",
                         ".scss", ".html", ".vue", ".svelte", ".toml",
                         ".ini", ".cfg", ".conf", ".env", ".gitignore"}
            for ext in text_exts:
                yield from base.rglob(f"*{ext}")

    def execute(
        pattern: str,
        path: str = None,
        glob: str = None,
        output_mode: str = "files_with_matches",
        **kwargs
    ) -> str:
        try:
            import re
            from pathlib import Path

            base = Path(path) if path else Path.cwd()
            flags = 0
            if kwargs.get("-i"):
                flags |= re.IGNORECASE

            compiled = re.compile(pattern, flags)

            head_limit = kwargs.get("head_limit", 250)
            show_lines = kwargs.get("-n", True)
            context = kwargs.get("-C", 0)
            file_type = kwargs.get("type")

            results: List[str] = []
            files_with_matches: List[str] = []
            match_count = 0
            total_lines = 0

            for file_path in _iter_files(base, pattern, glob, file_type):
                if file_path.name.startswith("."):
                    continue
                if "node_modules" in file_path.parts or ".git" in file_path.parts:
                    continue

                try:
                    lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
                except Exception:
                    continue

                matching_lines: List[tuple[int, str]] = []
                for i, line in enumerate(lines, 1):
                    if compiled.search(line):
                        matching_lines.append((i, line))

                if matching_lines:
                    files_with_matches.append(str(file_path.relative_to(base)))
                    match_count += len(matching_lines)

                    if output_mode == "content":
                        for ln, ln_text in matching_lines:
                            prefix = f"{file_path.name}:{ln}:" if show_lines else ""
                            ctx_before = max(0, ln - context - 1)
                            ctx_after = min(len(lines) - 1, ln + context - 1)
                            for j in range(ctx_before, ln - 1):
                                results.append(f"{'':>8}  {lines[j]}")
                            results.append(f"{prefix} {ln_text}")
                            for j in range(ln, ctx_after + 1):
                                results.append(f"{'':>8}  {lines[j]}")
                            results.append("")

                    elif output_mode == "count":
                        total_lines += len(matching_lines)

            if output_mode == "count":
                return f"Found {total_lines} match(es) across {len(files_with_matches)} file(s)."

            if not files_with_matches:
                return "No matches found."

            if head_limit and len(files_with_matches) > head_limit:
                files_with_matches = files_with_matches[:head_limit]
                truncated = True
            else:
                truncated = False

            result = f"Found {match_count} match(es) in {len(files_with_matches)} file(s):\n"
            result += "\n".join(files_with_matches)
            if truncated:
                result += f"\n(Results truncated to {head_limit} files)"
            return result

        except re.error as e:
            return f"[RegexError] Invalid regex pattern: {e}"
        except Exception as e:
            return format_error(e)

    return Tool(
        name=name,
        description=description,
        parameters=parameters,
        input_schema_extra={},
        strict=True,
        max_result_size=20000,
        execute=execute,
    )


_grep_tool = _create_grep_tool()


def create_grep_tool() -> Tool:
    return _grep_tool
