"""
description: Orchestrator NL2SQL pipeline.
Tương đương Monkuu0602/Monkuu/app/nl2sql/main.py — gọi tuần tự các module
theo Figure 2 của paper:
    User Query → Intent Recognition → [route]
                  ├── chat_query → chat_query_llm
                  ├── geo_query_cannot_solve → cannot_solve_llm
                  └── geo_query_can_solve → Schema Mapper → SQL Gen → Execute

Cách chạy test:
    python -m app.nl2sql.main "Có bao nhiêu bệnh viện ở Hà Nội?"
    python -m app.nl2sql.main             # interactive mode
"""
import sys
import json
from typing import Optional

from app.core.llm import (
    schema_mapping_llm,
    sql_generation_llm,
    sql_generation_with_area_llm,
    intent_recognition_llm,
    chat_query_llm,
    cannot_solve_llm,
    geo_entity_extractor_llm,
)
from app.core.toolkit import (
    load_schema_documentation,
    build_schema_abstract,
    get_schema_by_name,
    extract_sql_from_llm_response,
    extract_json_from_llm_response,
)
from app.core.disambiguous import area_disambiguous, is_ambiguous
from app.database.postgres import SQLToGeoJSON
from app.database.sqlite_cache import (
    cache_db,
    new_conversation_id,
    new_message_id,
)


VALID_INTENTS = ("geo_query_can_solve", "chat_query", "geo_query_cannot_solve")


# ============================================================================
# Module 1: Intent Recognition
# ============================================================================
def get_query_type(user_query: str) -> str:
    """
    Phân loại câu hỏi vào 1 trong 3 nhãn.
    Tác giả: `get_query_type()` trong core/dify.py.
    """
    raw = intent_recognition_llm(user_query)
    # Clean output (LLM có thể thêm dấu nháy hoặc backtick)
    cleaned = raw.strip().strip("`").strip("'").strip('"').lower()
    # Lấy token đầu tiên match VALID_INTENTS
    for intent in VALID_INTENTS:
        if intent in cleaned:
            return intent
    # Fallback nếu không match
    return cleaned


# ============================================================================
# Module 2: GeoEntity Extractor
# ============================================================================
def get_geoname_and_type(user_query: str) -> dict:
    """
    Trích xuất thực thể địa lý (tên + type) từ câu hỏi.
    Tác giả: `get_geoname_and_type()` trong core/dify.py.

    Returns:
        dict {
            "geoentity_name": "Hà Nội" | None,
            "geoentity_type": "Point" | "Area" | None,
            "geoentity_name_english": "Ha Noi" | None
        }
    """
    raw = geo_entity_extractor_llm(user_query)
    return extract_json_from_llm_response(raw)


# ============================================================================
# Module 3: Schema Mapper
# ============================================================================
def get_schema_mapping(user_query: str) -> dict:
    """
    Schema Mapper — chọn các bảng/VIEW liên quan từ database.
    Trả về dict {"table_name_list": [...]}.
    """
    schema_doc = load_schema_documentation()
    schema_abstract = build_schema_abstract(schema_doc)
    raw_response = schema_mapping_llm(user_query, schema_abstract)
    return extract_json_from_llm_response(raw_response)


# ============================================================================
# Module 4: SQL Generator + Execute
# ============================================================================
def text2sql(
    user_query: str,
    verbose: bool = False,
    execute: bool = True,
    conversation_id: Optional[str] = None,
    message_id: Optional[str] = None,
) -> dict:
    """
    Sub-pipeline cho nhánh geo_query_can_solve:
        1. GeoEntity Extractor → extract entity
        2. Disambiguation check (chỉ với Area) → nếu ambiguous → return candidates
        3. Schema Mapper → chọn table_name_list
        4. Get full schema cho từng bảng
        5. SQL Generator → sinh SQL
        6. Execute SQL trên PostgreSQL/PostGIS
        7. Lưu vào SQLite cache (cho multi-turn)
    """
    # Nếu chưa có conversation_id thì tạo mới
    if conversation_id is None:
        conversation_id = new_conversation_id()
    if message_id is None:
        message_id = new_message_id()
    # Bước 1: GeoEntity Extractor (Module 2)
    if verbose:
        print(f"\n[1/6] GeoEntity Extractor...")
    try:
        geo_entity = get_geoname_and_type(user_query)
        if verbose:
            print(f"      Entity: {geo_entity}")
    except Exception as e:
        if verbose:
            print(f"      ⚠️ Failed: {e}")
        geo_entity = {
            "geoentity_name": None,
            "geoentity_type": None,
            "geoentity_name_english": None,
        }

    # Bước 2: Area Disambiguation check
    if verbose:
        print(f"\n[2/6] Area Disambiguation check...")
    disambiguation_result = None
    needs_user_choice = False
    if (
        geo_entity.get("geoentity_type") == "Area"
        and geo_entity.get("geoentity_name")
    ):
        disambiguation_result = area_disambiguous(geo_entity["geoentity_name"])
        n_candidates = len(disambiguation_result["datalist"])
        if verbose:
            print(f"      Found {n_candidates} candidate(s) in toponym tree")
        if is_ambiguous(disambiguation_result):
            needs_user_choice = True
            if verbose:
                print(f"      ⚠️ AMBIGUOUS — cần user chọn 1 trong {n_candidates}")
    elif verbose:
        print("      Skip (entity type không phải Area hoặc rỗng)")

    if needs_user_choice:
        # Trả về candidates cho user chọn, KHÔNG sinh SQL
        # Lưu cache để Turn 2 (user chọn) có thể tra lại
        cache_db.save_message(
            conversation_id=conversation_id,
            message_id=message_id,
            user_query=user_query,
            geoentity_name=geo_entity.get("geoentity_name"),
            geoentity_name_english=geo_entity.get("geoentity_name_english"),
            geoentity_type=geo_entity.get("geoentity_type"),
            needs_disambiguation=True,
            sql=None,
        )
        return {
            "user_query": user_query,
            "conversation_id": conversation_id,
            "message_id": message_id,
            "geo_entity": geo_entity,
            "needs_disambiguation": True,
            "disambiguation": disambiguation_result,
            "table_name_list": None,
            "sql": None,
            "execution": None,
        }

    # Bước 3: Schema Mapper (Module 3)
    if verbose:
        print(f"\n[3/6] Schema Mapper...")
    schema_mapping = get_schema_mapping(user_query)
    table_list = schema_mapping["table_name_list"]
    if verbose:
        print(f"      Tables: {table_list}")

    if not table_list:
        raise ValueError("Schema Mapper không tìm được bảng phù hợp với câu hỏi.")

    # Bước 4: Get full schema
    if verbose:
        print(f"\n[4/6] Loading full schema for selected tables...")
    related_schema = []
    for tbl in table_list:
        schema = get_schema_by_name(tbl)
        if schema:
            related_schema.append(schema)
    schema_str = json.dumps(related_schema, ensure_ascii=False, indent=2)

    # Bước 5: SQL Generation (Module 4)
    if verbose:
        print(f"\n[5/6] SQL Generator...")
    raw_llm_output = sql_generation_llm(schema_str, user_query)
    sql = extract_sql_from_llm_response(raw_llm_output)
    if verbose:
        print(f"      SQL:\n{sql}")

    result = {
        "user_query": user_query,
        "conversation_id": conversation_id,
        "message_id": message_id,
        "geo_entity": geo_entity,
        "needs_disambiguation": False,
        "disambiguation": disambiguation_result,
        "table_name_list": table_list,
        "raw_llm_output": raw_llm_output,
        "sql": sql,
        "execution": None,
    }

    # Bước 6: Execute SQL trên PostgreSQL
    if execute:
        if verbose:
            print(f"\n[6/6] Executing SQL on PostgreSQL...")
        converter = SQLToGeoJSON()
        execution = converter.execute_query(sql)
        result["execution"] = execution
        if verbose:
            if execution["status"] == "success":
                if execution["is_geometry_query"]:
                    n = len(execution["result"]["features"])
                    print(f"      ✓ Trả về {n} feature (GeoJSON)")
                else:
                    print(f"      ✓ Trả về {execution.get('row_count', 0)} dòng dữ liệu")
            else:
                print(f"      ✗ FAILED: {execution['message']}")

    # Bước 7: Lưu cache (cho phép multi-turn nếu user hỏi thêm)
    cache_db.save_message(
        conversation_id=conversation_id,
        message_id=message_id,
        user_query=user_query,
        geoentity_name=geo_entity.get("geoentity_name"),
        geoentity_name_english=geo_entity.get("geoentity_name_english"),
        geoentity_type=geo_entity.get("geoentity_type"),
        needs_disambiguation=False,
        sql=sql,
    )

    return result


# ============================================================================
# Sub-pipeline: SAU KHI USER ĐÃ CHỌN candidate ở bước disambiguation
# Tác giả: text2sql_area_disambiguous() trong nl2sql/main.py
# ============================================================================
def text2sql_with_area_choice(
    user_query: str,
    polygon_id: str,
    full_address: str,
    name: str,
    level: int,
    verbose: bool = False,
    execute: bool = True,
    conversation_id: Optional[str] = None,
    message_id: Optional[str] = None,
) -> dict:
    """
    Sinh SQL với area đã được user chọn (qua disambiguation).
    Inject polygon_id vào SQL để lọc chính xác.

    Nếu có message_id (từ Turn 1) → update cache message với choice.
    """
    # Schema Mapper (vẫn cần để chọn POI/data tables)
    if verbose:
        print(f"\n[1/4] Schema Mapper...")
    schema_mapping = get_schema_mapping(user_query)
    table_list = schema_mapping["table_name_list"]
    boundary_table = f"boundary{level}"
    if boundary_table not in table_list:
        table_list.append(boundary_table)
    if verbose:
        print(f"      Tables: {table_list}")

    # Get full schema
    related_schema = []
    for tbl in table_list:
        s = get_schema_by_name(tbl)
        if s:
            related_schema.append(s)
    schema_str = json.dumps(related_schema, ensure_ascii=False, indent=2)

    # SQL Generation với polygon_id
    if verbose:
        print(f"\n[2/4] SQL Generator with polygon_id={polygon_id}...")
    raw_llm_output = sql_generation_with_area_llm(
        related_schema=schema_str,
        user_query=user_query,
        area_name=name,
        full_address=full_address,
        polygon_id=polygon_id,
        level=level,
    )
    sql = extract_sql_from_llm_response(raw_llm_output)
    if verbose:
        print(f"      SQL:\n{sql}")

    result = {
        "user_query": user_query,
        "conversation_id": conversation_id,
        "message_id": message_id,
        "user_choice": {
            "name": name,
            "full_address": full_address,
            "polygon_id": polygon_id,
            "level": level,
        },
        "table_name_list": table_list,
        "raw_llm_output": raw_llm_output,
        "sql": sql,
        "execution": None,
    }

    if execute:
        if verbose:
            print(f"\n[3/4] Executing SQL on PostgreSQL...")
        converter = SQLToGeoJSON()
        execution = converter.execute_query(sql)
        result["execution"] = execution
        if verbose:
            if execution["status"] == "success":
                if execution["is_geometry_query"]:
                    n = len(execution["result"]["features"])
                    print(f"      ✓ Trả về {n} feature (GeoJSON)")
                else:
                    print(f"      ✓ Trả về {execution.get('row_count', 0)} dòng")
            else:
                print(f"      ✗ FAILED: {execution['message']}")

    # Update cache nếu có message_id từ Turn 1
    if message_id:
        cache_db.update_choice(
            message_id=message_id,
            chosen_polygon_id=polygon_id,
            chosen_full_address=full_address,
            chosen_level=level,
            sql=sql,
        )

    return result


# ============================================================================
# MAIN PIPELINE — Router 3 nhánh theo paper
# ============================================================================
def process_query(user_query: str, verbose: bool = False) -> dict:
    """
    Pipeline chính: Intent Recognition → route → handler tương ứng.

    Returns:
        dict {"query_type": "...", "response": ...}
    """
    # Bước 0: Intent Recognition
    if verbose:
        print(f"\n[0] Intent Recognition...")
    query_type = get_query_type(user_query)
    if verbose:
        print(f"    Intent: {query_type}")

    if query_type == "chat_query":
        if verbose:
            print("    → chat_query handler")
        response = chat_query_llm(user_query)
        return {"query_type": query_type, "response": response}

    if query_type == "geo_query_cannot_solve":
        if verbose:
            print("    → cannot_solve handler")
        response = cannot_solve_llm(user_query)
        return {"query_type": query_type, "response": response}

    if query_type == "geo_query_can_solve":
        if verbose:
            print("    → text2sql handler")
        response = text2sql(user_query, verbose=verbose)
        return {"query_type": query_type, "response": response}

    # Intent không hợp lệ → coi như chat_query
    if verbose:
        print(f"    ⚠️ Intent không nhận dạng được ({query_type}), fallback chat_query")
    response = chat_query_llm(user_query)
    return {"query_type": "chat_query", "response": response}


# ============================================================================
# CLI
# ============================================================================
def _print_execution(execution: dict):
    """Pretty print kết quả execution của text2sql."""
    if execution is None:
        return

    if execution["status"] != "success":
        print(f"  ✗ DB Error: {execution['message']}")
        return

    if execution["is_geometry_query"]:
        features = execution["result"]["features"]
        print(f"  ✓ {len(features)} feature(s) GeoJSON")
        for i, feat in enumerate(features[:3], 1):
            props = feat.get("properties", {})
            geom_type = feat["geometry"].get("type", "?") if feat.get("geometry") else "?"
            print(f"    {i}. [{geom_type}] {props}")
        if len(features) > 3:
            print(f"    ... và {len(features) - 3} feature khác")
    else:
        rows = execution["result"]
        print(f"  ✓ {len(rows)} dòng:")
        for row in rows[:5]:
            print(f"    {row}")
        if len(rows) > 5:
            print(f"    ... và {len(rows) - 5} dòng khác")


def _print_result(result: dict):
    """Pretty print kết quả process_query."""
    qtype = result["query_type"]
    resp = result["response"]
    print(f"  Intent: {qtype}")

    if qtype == "geo_query_can_solve":
        if "geo_entity" in resp and resp["geo_entity"]:
            entity = resp["geo_entity"]
            print(f"  Entity: {entity.get('geoentity_name')} ({entity.get('geoentity_type')})")

        # Trường hợp ambiguous → in candidates
        if resp.get("needs_disambiguation"):
            datalist = resp["disambiguation"]["datalist"]
            print(f"  ⚠️ AMBIGUOUS — có {len(datalist)} ứng viên, vui lòng chọn 1:")
            for i, c in enumerate(datalist[:15], 1):
                print(f"    [{i}] {c['full_address']} (level={c['level']}, GID={c['polygon_id']})")
            if len(datalist) > 15:
                print(f"    ... và {len(datalist) - 15} ứng viên khác")
            return

        print(f"  Tables: {resp['table_name_list']}")
        print(f"  SQL:")
        for line in resp["sql"].splitlines():
            print(f"    {line}")
        _print_execution(resp["execution"])
    else:
        # chat_query hoặc cannot_solve — response là string
        print(f"  Response:")
        for line in resp.splitlines():
            print(f"    {line}")


def main():
    if len(sys.argv) > 1:
        # Phát hiện flag --choose để test disambiguation choice
        if "--choose" in sys.argv:
            idx = sys.argv.index("--choose")
            query = " ".join(sys.argv[1:idx])
            choice_idx = int(sys.argv[idx + 1])  # candidate index 1-based

            # Bước 1: Detect ambiguous + lấy danh sách
            print(f"Step 1: Detecting candidates for query='{query}'")
            initial = process_query(query, verbose=False)
            resp = initial["response"]
            if not resp.get("needs_disambiguation"):
                print("Query không ambiguous, không cần --choose. Bỏ qua.")
                _print_result(initial)
                return

            datalist = resp["disambiguation"]["datalist"]
            print(f"Có {len(datalist)} candidates. Đã chọn [{choice_idx}]:")
            chosen = datalist[choice_idx - 1]
            print(f"  → {chosen['full_address']}")

            # Bước 2: Sinh SQL với area đã chọn
            print(f"\nStep 2: Generating SQL with chosen area...")
            result = text2sql_with_area_choice(
                user_query=query,
                polygon_id=chosen["polygon_id"],
                full_address=chosen["full_address"],
                name=chosen["name"],
                level=chosen["level"],
                verbose=True,
            )

            print("\n" + "=" * 80)
            print("FINAL SQL:")
            print("=" * 80)
            print(result["sql"])
            print("\n" + "=" * 80)
            print("EXECUTION:")
            print("=" * 80)
            _print_execution(result["execution"])
            return

        # Mode bình thường
        query = " ".join(sys.argv[1:])
        result = process_query(query, verbose=True)
        print("\n" + "=" * 80)
        print("RESULT")
        print("=" * 80)
        _print_result(result)
    else:
        print("Monkuu NL2SQL Test Mode (gõ 'exit' để thoát)\n")
        while True:
            try:
                query = input("Query > ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not query or query.lower() in ("exit", "quit", "q"):
                break
            try:
                result = process_query(query)
                _print_result(result)

                # Nếu ambiguous → hỏi user chọn ngay trong CLI
                resp = result["response"]
                if isinstance(resp, dict) and resp.get("needs_disambiguation"):
                    datalist = resp["disambiguation"]["datalist"]
                    try:
                        choice = input(
                            f"Chọn [1-{len(datalist)}] hoặc Enter để bỏ qua: "
                        ).strip()
                    except (EOFError, KeyboardInterrupt):
                        print()
                        continue
                    if choice.isdigit():
                        i = int(choice)
                        if 1 <= i <= len(datalist):
                            chosen = datalist[i - 1]
                            print(f"\n→ Chọn: {chosen['full_address']}")
                            r2 = text2sql_with_area_choice(
                                user_query=query,
                                polygon_id=chosen["polygon_id"],
                                full_address=chosen["full_address"],
                                name=chosen["name"],
                                level=chosen["level"],
                                conversation_id=resp.get("conversation_id"),
                                message_id=resp.get("message_id"),
                            )
                            print(f"  Conversation: {r2.get('conversation_id')}")
                            print(f"  Tables: {r2['table_name_list']}")
                            print(f"  SQL:")
                            for line in r2["sql"].splitlines():
                                print(f"    {line}")
                            _print_execution(r2["execution"])
                print()
            except Exception as e:
                print(f"  ✗ Error: {e}\n")


if __name__ == "__main__":
    main()
