# Monkuu Vietnam — NL2SQL cho dữ liệu địa lý Việt Nam

> **Trạng thái: đang phát triển.** Backend API đã chạy được cho luồng NL2SQL chính. Disambiguation cho `Point` (Google Maps) và frontend bản đồ chưa hoàn thiện.

Hệ thống cho phép hỏi bằng **tiếng Việt tự nhiên** rồi tự động sinh **SQL PostGIS** và trả về kết quả dạng GeoJSON. Adapt từ paper *Monkuu (Yu et al., 2025)* sang dữ liệu Việt Nam (GADM 4.1 + OpenStreetMap).

Ví dụ truy vấn:

- "Có bao nhiêu bệnh viện ở Hà Nội?"
- "Trạm xăng ở quận 1, TP.HCM"
- "Hiển thị ranh giới phường Bến Nghé"
- "Trường đại học gần Hồ Hoàn Kiếm trong vòng 2km"

---

## 1. Kiến trúc tổng quan

Pipeline 4 module theo Figure 2 của paper:

```
User Query
    │
    ▼
[1] Intent Recognition  ──► chat_query        ──► chat_query_llm
    │                   ──► geo_cannot_solve  ──► cannot_solve_llm
    │                   ──► geo_can_solve
    ▼
[2] GeoEntity Extractor  (trích "Hà Nội", "Hồ Hoàn Kiếm"…)
    │
    ▼
[2.5] Area Disambiguation  (toponym tree GADM 3 cấp)
    │   ├─ 1 candidate  → tự dùng
    │   └─ >1 candidate → trả về cho user chọn (ví dụ "Châu Thành" có 10 tỉnh/huyện)
    ▼
[3] Schema Mapper        (chọn bảng/VIEW liên quan trong vietnam_gis)
    │
    ▼
[4] SQL Generator        (sinh SQL PostGIS, có few-shot)
    │
    ▼
PostgreSQL + PostGIS  ──► GeoJSON FeatureCollection
```

Cache hội thoại 2 lượt (Turn 1: hỏi → Turn 2: chọn candidate) lưu trong SQLite.

---

## 2. Cấu trúc thư mục

```
MonKuu_Project/
├── app/
│   ├── main.py                        # FastAPI entry point
│   ├── api/routes/v1.py               # POST /v1/chat, GET /v1/health-check
│   ├── core/
│   │   ├── config.py                  # đọc .env qua pydantic-settings
│   │   ├── llm.py                     # wrapper gọi Groq (OpenAI SDK)
│   │   ├── prompts.py                 # tất cả prompt (intent / extractor / mapper / sql)
│   │   ├── toolkit.py                 # load schema, parse SQL/JSON từ output LLM
│   │   ├── disambiguous.py            # Area / Point disambiguation
│   │   └── models.py                  # ChatRequest / ChatResponse
│   ├── database/
│   │   ├── postgres.py                # SQLToGeoJSON: execute SQL → GeoJSON
│   │   ├── areadb.py                  # toponym Tree + search
│   │   ├── build_areadb.py            # build area_tree.pkl từ boundary1/2/3
│   │   ├── sqlite_cache.py            # cache conversation/message
│   │   └── area_tree.pkl              # KHÔNG commit, build lại tại chỗ
│   ├── nl2sql/main.py                 # orchestrator pipeline + CLI test
│   ├── schema_documentation.json      # mô tả bảng/cột cho Schema Mapper
│   └── .env                           # KHÔNG commit (xem .env.example)
├── DATASET-20260424T130154Z-3-001/    # KHÔNG commit (gpkg/pbf rất lớn)
├── layer1.md                          # ghi chú ETL Bronze (HDFS + GeoParquet)
├── layer2.md                          # ghi chú Silver (Spark + Sedona + PostGIS)
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 3. Yêu cầu môi trường

- Python 3.10+
- PostgreSQL 14+ với extension **PostGIS 3.x**
- Groq API key (https://console.groq.com/keys)

Dữ liệu nguồn (không kèm trong repo do dung lượng lớn):

- GADM 4.1 cho Việt Nam: `gadm41_VNM.gpkg`, `gadm41_XPI.gpkg`, `gadm41_XSP.gpkg` ([gadm.org](https://gadm.org/download_country.html))
- OpenStreetMap Vietnam: `vietnam-260313.osm.pbf` ([Geofabrik](https://download.geofabrik.de/asia/vietnam.html))

Quy trình ETL load dữ liệu vào PostgreSQL nằm ở [`layer1.md`](./layer1.md) (Bronze: HDFS + GeoParquet) và [`layer2.md`](./layer2.md) (Silver: Spark + Sedona → PostGIS).

---

## 4. Cài đặt nhanh

### 4.1. Clone và tạo virtualenv

```bat
git clone https://github.com/<your-username>/monkuu-vietnam.git
cd monkuu-vietnam

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
```

### 4.2. Tạo `.env`

```bat
copy app\.env.example app\.env
```

Mở `app\.env` rồi điền `GROQ_API_KEY` và `PGPASSWORD` thật.

### 4.3. Chuẩn bị PostgreSQL/PostGIS

Database cần các bảng/VIEW: `boundary1`, `boundary2`, `boundary3`, `osm_point`, `hospitals`, `schools`, `gas_stations`, `restaurants`, `tourist_attractions`, `main_roads`. Quy trình load nằm trong `layer1.md` + `layer2.md`. Sau khi load xong, bật PostGIS:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
```

### 4.4. Build toponym tree (chạy 1 lần)

```bat
python -m app.database.build_areadb
```

Lệnh này đọc `boundary1/2/3` từ Postgres rồi serialize ra `app/database/area_tree.pkl` (file này không commit lên Git).

### 4.5. Chạy API

```bat
uvicorn app.main:app --reload --port 8000
```

Mở trình duyệt:

- Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/v1/health-check

Test nhanh từ CLI:

```bat
python -m app.nl2sql.main "Có bao nhiêu bệnh viện ở Hà Nội?"
python -m app.nl2sql.main "Bệnh viện ở Châu Thành" --choose 1
```

---

## 5. API

### `POST /v1/chat`

Request:

```json
{ "user_query": "Có bao nhiêu bệnh viện ở Hà Nội?" }
```

Response (geo_query_can_solve):

```json
{
  "query_type": "geo_query_can_solve",
  "response": {
    "user_query": "...",
    "conversation_id": "conversation_...",
    "message_id": "message_...",
    "geo_entity": { "geoentity_name": "Hà Nội", "geoentity_type": "Area" },
    "needs_disambiguation": false,
    "table_name_list": ["hospitals", "boundary1"],
    "sql": "SELECT COUNT(*) ... ;",
    "execution": { "status": "success", "is_geometry_query": false, "result": [...] }
  }
}
```

Khi tên địa danh mơ hồ (ví dụ "Châu Thành"), `needs_disambiguation = true` và `disambiguation.datalist` trả về danh sách candidate kèm `polygon_id` để frontend cho user chọn.

---

## 6. Lộ trình (TODO)

- [x] Pipeline NL2SQL 4 module
- [x] Area disambiguation qua toponym tree GADM
- [x] Cache hội thoại 2 lượt (SQLite)
- [x] Sinh GeoJSON từ kết quả PostGIS
- [ ] Endpoint riêng cho Turn 2 (`/v1/query-with-user-choice`)
- [ ] Point disambiguation (Google Maps API)
- [ ] Frontend bản đồ (Leaflet / MapLibre)
- [ ] Đóng gói Docker Compose (Postgres + API)
- [ ] Test tự động với pytest

---

## 7. Tham khảo

- Yu et al. *Monkuu: An LLM-powered NL2SQL system for spatial databases.* 2025.
- GADM Database of Global Administrative Areas — https://gadm.org
- OpenStreetMap Vietnam (Geofabrik) — https://download.geofabrik.de/asia/vietnam.html

---

## 8. Giấy phép

Đồ án học thuật, dùng cho mục đích nghiên cứu/giảng dạy. Dữ liệu GADM và OSM giữ giấy phép gốc của bên cung cấp.
