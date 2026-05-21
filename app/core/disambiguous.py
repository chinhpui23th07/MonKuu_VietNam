"""
description: Disambiguation workflow (Module 3.3 của paper).
Tương đương Monkuu0602/Monkuu/app/core/disambiguous.py.

Flow:
    - geo_entity_type = "Area"  → area_disambiguous() — dùng toponym tree VN
    - geo_entity_type = "Point" → point_disambiguous() — Google Maps API (chưa làm)

Đầu ra trả về list candidate cho user chọn, ví dụ "Châu Thành" có 10 kết quả:
    [
        {"full_address": "An Giang-Châu Thành", "name": "Châu Thành", "polygon_id": "VNM.1.5_1", "level": 2},
        {"full_address": "Bến Tre-Châu Thành",  "name": "Châu Thành", "polygon_id": "VNM.5.5_1", "level": 2},
        ...
    ]
"""
from pathlib import Path
from typing import Dict, List, Union

from app.database.areadb import search_location_in_areadb


# Đường dẫn tới file area_tree.pkl đã build sẵn
AREA_TREE_PATH = str(Path(__file__).parent.parent / "database" / "area_tree.pkl")


def area_disambiguous(geoentity_name: str) -> Dict[str, Union[str, List]]:
    """
    Tìm các candidate area khớp với tên user nhập.
    Tác giả: `area_disambiguous()` trong core/disambiguous.py.

    Args:
        geoentity_name: tên địa danh trích từ GeoEntity Extractor (có dấu, ví dụ "Châu Thành")

    Returns:
        dict {
            "type": "Area",
            "datalist": [list candidate]
        }
    """
    candidates = search_location_in_areadb(
        search_name=geoentity_name,
        data_path=AREA_TREE_PATH,
    )
    return {
        "type": "Area",
        "datalist": candidates,
    }


def point_disambiguous(geoentity_name: str) -> Dict[str, Union[str, List]]:
    """
    Placeholder cho Point disambiguation (cần Google Maps API).
    Hiện tại trả về list rỗng — sẽ implement ở module sau.
    """
    return {
        "type": "Point",
        "datalist": [],
        "note": "Point disambiguation chưa được implement (cần Google Maps API key)",
    }


def is_ambiguous(disambig_result: Dict) -> bool:
    """
    Quy ước: nếu có > 1 candidate → ambiguous, cần user chọn.
    Nếu = 1 → tự động dùng candidate đó.
    Nếu = 0 → không có match (sẽ fallback sang flow thường).
    """
    return len(disambig_result.get("datalist", [])) > 1
