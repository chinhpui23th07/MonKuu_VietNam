"""
description: REST API v1 endpoints.
Tương đương Monkuu0602/Monkuu/app/api/routes/v1.py.
"""
import traceback
from fastapi import APIRouter, HTTPException

from app.core.models import ChatRequest, ChatResponse
from app.nl2sql.main import process_query


router = APIRouter(tags=["Version-1 API"])


@router.post(path="/chat", response_model=ChatResponse)
async def chat(requestbody: ChatRequest):
    """
    Endpoint chính: nhận câu hỏi tiếng Việt, trả về kết quả NL2SQL.

    Flow (theo paper Monkuu Figure 2):
        1. Intent Recognition → 3 nhánh:
           - geo_query_can_solve → text2sql (Schema Mapper → SQL Gen → Execute)
           - chat_query → trả lời thân thiện
           - geo_query_cannot_solve → xin lỗi user

    Returns:
        - geo_query_can_solve: response = {sql, table_name_list, execution, ...}
        - chat_query / cannot_solve: response = string
    """
    try:
        result = process_query(requestbody.user_query)
        return result
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}",
        )


@router.get(path="/health-check")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}
