"""
NotebookEdit tool — edit Jupyter notebook (.ipynb) cells.
"""
import json
from pathlib import Path

from backend.tools.base import format_error
from backend.constants import Tool


def _create_notebook_edit_tool() -> Tool:
    name = "notebook_edit"

    description = """Edit cells in a Jupyter notebook (.ipynb file).

Use this when you need to:
- Add a new code cell to a notebook
- Modify or delete existing notebook cells
- Insert markdown explanations between code cells

Supports three edit modes: replace (default), insert, and delete.

Parameters:
  - notebook_path: Absolute path to the .ipynb file (required)
  - new_source: The content for the cell
  - cell_id: Cell ID to edit/delete. For insert: new cell is placed after this ID.
  - cell_type: "code" or "markdown". Required for insert mode.
  - edit_mode: "replace" (default), "insert", "delete"
"""

    parameters = {
        "type": "object",
        "properties": {
            "notebook_path": {
                "type": "string",
                "description": "Absolute path to the Jupyter notebook (.ipynb) file."
            },
            "cell_id": {
                "type": "string",
                "description": "Cell ID to edit, delete, or insert after. Omit for insert at start."
            },
            "new_source": {
                "type": "string",
                "description": "The content for the cell (code or markdown text)."
            },
            "cell_type": {
                "type": "string",
                "enum": ["code", "markdown"],
                "description": "Type of cell: 'code' or 'markdown'. Required for insert mode."
            },
            "edit_mode": {
                "type": "string",
                "enum": ["replace", "insert", "delete"],
                "description": "Edit type: 'replace' (default), 'insert', 'delete'."
            },
        },
        "required": ["notebook_path", "new_source"]
    }

    def _gen_id() -> str:
        import random
        return random.randint(10**14, 10**15 - 1).__str__()

    def execute(
        notebook_path: str,
        new_source: str = "",
        cell_id: str = None,
        cell_type: str = "code",
        edit_mode: str = "replace",
        **kwargs
    ) -> str:
        try:
            from pathlib import Path
            path = Path(notebook_path)
            if not path.exists():
                return f"[Error] Notebook file not found: {notebook_path}"
            if path.suffix != ".ipynb":
                return f"[Error] File is not a Jupyter notebook: {notebook_path}"

            with open(path, "r", encoding="utf-8") as f:
                nb = json.load(f)

            cells = nb.get("cells", [])

            if edit_mode == "delete":
                if cell_id is None:
                    return "[Error] cell_id required for delete mode"
                idx = next((i for i, c in enumerate(cells) if c.get("id") == cell_id), None)
                if idx is None:
                    return f"[Error] Cell with id '{cell_id}' not found"
                cells.pop(idx)
                nb["cells"] = cells
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(nb, f, indent=1)
                return f"Deleted cell {cell_id}"

            if edit_mode == "insert":
                new_cell = {
                    "cell_type": cell_type or "code",
                    "id": _gen_id(),
                    "source": new_source,
                    "metadata": {},
                }
                if cell_type == "code" or (not cell_type):
                    new_cell["execution_count"] = None
                    new_cell["outputs"] = []
                if cell_id is None:
                    cells.insert(0, new_cell)
                else:
                    idx = next((i for i, c in enumerate(cells) if c.get("id") == cell_id), None)
                    if idx is not None:
                        cells.insert(idx + 1, new_cell)
                    else:
                        cells.append(new_cell)
                nb["cells"] = cells
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(nb, f, indent=1)
                return f"Inserted new {cell_type} cell with id {new_cell['id']}"

            # replace mode
            if cell_id is None:
                return "[Error] cell_id required for replace mode"
            idx = next((i for i, c in enumerate(cells) if c.get("id") == cell_id), None)
            if idx is None:
                return f"[Error] Cell with id '{cell_id}' not found"
            cells[idx]["source"] = new_source
            if cell_type:
                cells[idx]["cell_type"] = cell_type
            if cells[idx].get("cell_type") == "code":
                cells[idx]["execution_count"] = None
                cells[idx]["outputs"] = []
            nb["cells"] = cells
            with open(path, "w", encoding="utf-8") as f:
                json.dump(nb, f, indent=1)
            return f"Updated cell {cell_id} with {len(new_source)} chars"

        except json.JSONDecodeError:
            return "[Error] Notebook is not valid JSON"
        except Exception as e:
            return format_error(e)

    return Tool(
        name=name,
        description=description,
        parameters=parameters,
        input_schema_extra={},
        strict=True,
        max_result_size=100000,
        execute=execute,
    )


_notebook_edit_tool = _create_notebook_edit_tool()


def create_notebook_edit_tool() -> Tool:
    return _notebook_edit_tool
