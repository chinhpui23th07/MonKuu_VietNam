"""
description: Wrapper gọi LLM (Groq qua OpenAI SDK).
Tương đương Monkuu0602/Monkuu/app/core/llm.py — gom mọi hàm chat ở đây
để các module khác chỉ cần import.
"""
from openai import OpenAI

from app.core.config import settings
from app.core.prompts import prompts


# Khởi tạo client 1 lần duy nhất
client = OpenAI(
    api_key=settings.groq_api_key,
    base_url=settings.llm_base_url,
)


def chat_with_llm(messages: list, model: str | None = None, temperature: float = 0.0) -> str:
    """
    Hàm chung gọi LLM. Tương đương `chat_with_openai()` của tác giả.

    Args:
        messages: list các message {"role": ..., "content": ...}
        model: tên model, nếu None thì dùng settings.default_model
        temperature: 0.0 = deterministic, dùng cho task phân loại

    Returns:
        Text response từ LLM
    """
    response = client.chat.completions.create(
        model=model or settings.default_model,
        messages=messages,
        temperature=temperature,
    )
    return response.choices[0].message.content


# ============================================================================
# INTENT RECOGNITION (Module 1) — phân loại 3 nhãn
# ============================================================================
def intent_recognition_llm(user_query: str) -> str:
    """
    Tác giả: tương đương `get_query_type()` trong core/dify.py.
    Dùng LLM trực tiếp thay vì Dify workflow.
    """
    prompt = prompts.intent_recognition_prompt.format(user_query=user_query)
    messages = [{"role": "system", "content": prompt}]
    # Task phân loại đơn giản → dùng model nhẹ tiết kiệm token
    return chat_with_llm(messages, model="llama-3.1-8b-instant")


# ============================================================================
# CHAT QUERY (trả lời câu hỏi chat thông thường)
# Tác giả: chat_query() trong core/llm.py
# ============================================================================
def chat_query_llm(user_query: str) -> str:
    messages = [
        {"role": "system", "content": prompts.chat_query_prompt},
        {"role": "user", "content": user_query},
    ]
    return chat_with_llm(messages, temperature=0.3)


# ============================================================================
# CANNOT SOLVE (xin lỗi user khi câu hỏi ngoài phạm vi)
# Tác giả: chat_geo_query_cannot_solve() trong core/llm.py
# ============================================================================
def cannot_solve_llm(user_query: str) -> str:
    prompt = prompts.cannot_solve_prompt.format(user_query=user_query)
    messages = [
        {"role": "system", "content": prompt},
    ]
    return chat_with_llm(messages, temperature=0.3)


# ============================================================================
# GEOENTITY EXTRACTOR (Module 2) — trích thực thể địa lý
# Tác giả: tương đương `get_geoname_and_type()` trong core/dify.py
# ============================================================================
def geo_entity_extractor_llm(user_query: str) -> str:
    """
    Trích xuất tên địa danh + type (Point/Area) từ câu hỏi.
    Đây là tiền đề cho Disambiguation workflow.

    Note: Cần model mạnh (70B) vì tiếng Việt có dấu + ngữ cảnh phức tạp,
    model 8B trả về None không ổn định.
    """
    prompt = prompts.geo_entity_extractor_prompt.format(user_query=user_query)
    messages = [{"role": "system", "content": prompt}]
    return chat_with_llm(messages)  # default model = llama-3.3-70b-versatile


# ============================================================================
# SCHEMA MAPPER (Module 3) — gọi LLM với prompt schema_mapper_prompt
# ============================================================================
def schema_mapping_llm(user_query: str, schema_abstract: str) -> str:
    """
    Tác giả: tương đương `get_schema_mapping()` trong core/dify.py
    nhưng dùng LLM trực tiếp thay vì Dify workflow.
    """
    prompt = prompts.schema_mapper_prompt.format(
        schema_abstract=schema_abstract,
        user_query=user_query,
    )
    messages = [{"role": "system", "content": prompt}]
    return chat_with_llm(messages)


# ============================================================================
# SQL GENERATOR (Module 4) — gọi LLM với prompt sql_generation_system_prompt
# ============================================================================
def sql_generation_llm(related_schema: str, user_query: str) -> str:
    """
    Tác giả: `sql_generation()` trong core/llm.py.
    Truyền 3 messages: system instruction + system schema + user query.
    """
    messages = [
        {"role": "system", "content": prompts.sql_generation_system_prompt},
        {"role": "system", "content": f"# RELATED SCHEMA\n{related_schema}"},
        {"role": "user", "content": user_query},
    ]
    return chat_with_llm(messages)


# ============================================================================
# SQL GENERATOR — VỚI AREA DISAMBIGUATION
# Tác giả: sql_generation_area_disambiguous() trong core/llm.py
# ============================================================================
def sql_generation_with_area_llm(
    related_schema: str,
    user_query: str,
    area_name: str,
    full_address: str,
    polygon_id: str,
    level: int,
) -> str:
    """
    Sinh SQL khi user đã chọn 1 area cụ thể qua disambiguation.
    LLM được inject thông tin polygon_id để filter chính xác.
    """
    prompt = prompts.sql_generation_with_area_prompt.format(
        related_schema=related_schema,
        user_query=user_query,
        area_name=area_name,
        full_address=full_address,
        polygon_id=polygon_id,
        level=level,
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": user_query},
    ]
    return chat_with_llm(messages)
