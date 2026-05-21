"""
description: Helper utilities — load schema, extract SQL từ output LLM.
Tương đương Monkuu0602/Monkuu/app/core/toolkit.py.
"""
import json
import re
from pathlib import Path


# Đường dẫn tới schema_documentation.json (cùng cấp với folder app/core/)
SCHEMA_DOC_PATH = Path(__file__).parent.parent / "schema_documentation.json"


def load_schema_documentation() -> dict:
    """Load full schema_documentation.json."""
    with open(SCHEMA_DOC_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_schema_by_name(table_name: str) -> dict | None:
    """
    Lookup full schema của một bảng/VIEW theo tên.
    Tác giả: `get_schema_by_name()` trong core/toolkit.py.
    """
    try:
        data = load_schema_documentation()
        for table in data["tables"]:
            if table["name"] == table_name:
                return table
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"Error loading schema: {e}")
    return None


def build_schema_abstract(schema_doc: dict) -> str:
    """
    Tạo "Schema Abstract" — bản tóm tắt ngắn dùng cho Schema Mapper prompt.
    Theo paper Section 3.2.3:
    "simplified yet sufficiently complete representation of database schemas,
    maximizing the LLM's available context window."
    """
    lines = []
    for tbl in schema_doc["tables"]:
        key_cols = [
            c["name"]
            for c in tbl["columns"]
            if c.get("aliases") or c["name"] == "geom"
        ]
        aliases = ", ".join(tbl.get("aliases", []))
        line = f"- {tbl['name']}: {tbl['description']}"
        if aliases:
            line += f" [Aliases: {aliases}]"
        if key_cols:
            line += f" [Key columns: {', '.join(key_cols)}]"
        lines.append(line)
    return "\n".join(lines)


def extract_sql_from_llm_response(llm_response: str) -> str:
    """
    Extract câu SELECT...; đầu tiên trong output LLM.
    Tác giả: `extract_sql_from_llm_response()` trong core/toolkit.py.
    """
    sql_pattern = r"(?i)(SELECT)[\s\S]*?;"
    match = re.search(sql_pattern, llm_response)
    if not match:
        raise ValueError(f"Không tìm thấy SQL SELECT trong output:\n{llm_response}")
    return match.group(0).strip()


def extract_json_from_llm_response(llm_response: str) -> dict:
    """
    Extract JSON object đầu tiên trong output LLM (dùng cho Schema Mapper).
    """
    # Cho phép JSON nằm trong markdown code block hoặc raw
    match = re.search(r"\{[\s\S]*?\}", llm_response)
    if not match:
        raise ValueError(f"Không parse được JSON từ output:\n{llm_response}")
    return json.loads(match.group(0))
