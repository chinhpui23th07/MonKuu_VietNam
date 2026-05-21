"""
description: Pydantic models cho request/response của API.
Tương đương Monkuu0602/Monkuu/app/core/models.py — định nghĩa contract API.
"""
from typing import Any, Optional
from pydantic import BaseModel


# ============================================================================
# /v1/chat
# ============================================================================
class ChatRequest(BaseModel):
    user_query: str


class ChatResponse(BaseModel):
    query_type: str  # geo_query_can_solve | chat_query | geo_query_cannot_solve
    response: Any    # Khi can_solve: dict {sql, table_name_list, execution, ...}
                     # Khi chat/cannot_solve: string
