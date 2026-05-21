"""
description: Execute SQL trên PostgreSQL/PostGIS, convert kết quả sang GeoJSON.
Tương đương Monkuu0602/Monkuu/app/database/postgres.py — class SQLToGeoJSON.

Logic:
    1. Connect tới PostgreSQL
    2. Execute SELECT
    3. Nếu kết quả có cột `geom` → convert WKB → GeoJSON FeatureCollection
    4. Nếu không có `geom` → trả về list dict bình thường (cho COUNT, aggregation)
    5. Giới hạn 2000 features để tránh response quá to
"""
import json
from datetime import datetime, date
from typing import Dict, List, Union, Any

import psycopg2
from psycopg2.extras import RealDictCursor
from shapely.wkb import loads as wkb_loads
from shapely.geometry import mapping

from app.core.config import settings


class SQLToGeoJSON:
    """Execute SQL → GeoJSON converter (theo tác giả)."""

    MAX_FEATURES = 2000

    def __init__(self, db_params: Dict[str, str] | None = None):
        self.db_params = db_params or {
            "dbname": settings.pgdatabase,
            "user": settings.pguser,
            "password": settings.pgpassword,
            "host": settings.pghost,
            "port": settings.pgport,
        }

    def _create_connection(self):
        return psycopg2.connect(**self.db_params)

    @staticmethod
    def _is_geometry_query(cursor) -> bool:
        return any(desc[0].lower() == "geom" for desc in cursor.description)

    @classmethod
    def _convert_to_geojson(cls, rows: List[Dict]) -> Dict:
        """Convert list of rows (có cột geom WKB) → GeoJSON FeatureCollection."""
        features = []
        for i, row in enumerate(rows):
            if i >= cls.MAX_FEATURES:
                break

            geom_field = next(
                (f for f in row.keys() if f.lower() == "geom"), None
            )
            if not geom_field or row[geom_field] is None:
                continue

            try:
                raw = row[geom_field]
                # psycopg2 + PostGIS có thể trả về:
                #   - str (hex WKB) — phổ biến nhất
                #   - memoryview / bytes (binary WKB)
                if isinstance(raw, str):
                    geometry = wkb_loads(raw, hex=True)
                elif isinstance(raw, (bytes, bytearray, memoryview)):
                    geometry = wkb_loads(bytes(raw))
                else:
                    geometry = wkb_loads(bytes(raw))
                geometry_dict = mapping(geometry)
            except Exception as e:
                print(f"  Warning: cannot parse geom at row {i}: {e}")
                continue

            properties = {}
            for key, value in row.items():
                if key.lower() == "geom":
                    continue
                if isinstance(value, (datetime, date)):
                    properties[key] = value.isoformat()
                else:
                    properties[key] = value

            features.append({
                "type": "Feature",
                "geometry": geometry_dict,
                "properties": properties,
            })

        return {
            "type": "FeatureCollection",
            "features": features,
        }

    @staticmethod
    def _format_regular_result(rows: List[Dict]) -> List[Dict]:
        """Format kết quả không có geometry (COUNT, aggregation)."""
        formatted = []
        for row in rows:
            r = {}
            for key, value in row.items():
                if isinstance(value, (datetime, date)):
                    r[key] = value.isoformat()
                else:
                    r[key] = value
            formatted.append(r)
        return formatted

    def execute_query(self, sql: str) -> Dict[str, Any]:
        """
        Execute SQL và trả về dict với schema:
            {"status": "success"|"failed", "is_geometry_query": bool, "result": ...}
        Hoặc nếu lỗi:
            {"status": "failed", "message": "..."}
        """
        try:
            with self._create_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    cursor.execute(sql)

                    if cursor.description is None:
                        return {
                            "status": "failed",
                            "message": "Query không trả về dữ liệu (có thể là statement không phải SELECT)",
                        }

                    rows = cursor.fetchall()
                    if not rows:
                        return {
                            "status": "success",
                            "is_geometry_query": False,
                            "result": [],
                            "message": "Không tìm thấy kết quả.",
                        }

                    if self._is_geometry_query(cursor):
                        return {
                            "status": "success",
                            "is_geometry_query": True,
                            "result": self._convert_to_geojson(rows),
                            "row_count": len(rows),
                        }
                    else:
                        return {
                            "status": "success",
                            "is_geometry_query": False,
                            "result": self._format_regular_result(rows),
                            "row_count": len(rows),
                        }

        except psycopg2.Error as e:
            return {
                "status": "failed",
                "message": f"Database error: {str(e).strip()}",
            }
        except Exception as e:
            return {
                "status": "failed",
                "message": f"Unexpected error: {str(e).strip()}",
            }
