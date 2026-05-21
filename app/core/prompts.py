"""
description: Tất cả prompt templates dùng trong pipeline NL2SQL.
Tương đương Monkuu0602/Monkuu/app/core/prompts.py — gom mọi prompt vào 1 chỗ
để dễ maintain và tinh chỉnh.
"""


class Prompts:
    # ========================================================================
    # GEOENTITY EXTRACTOR (Module 2 của paper, Section 3.2.2)
    # Đầu vào: user_query
    # Đầu ra: JSON {geoentity_name, geoentity_type, geoentity_name_english}
    # ========================================================================
    geo_entity_extractor_prompt = """\
Bạn là chuyên gia GIS Việt Nam (Monkuu). Nhiệm vụ: trích xuất thực thể địa lý \
(geographic entity) từ câu hỏi của người dùng — đây là bước chuẩn bị cho \
Disambiguation workflow.

# QUY TẮC

1. CHỈ trích xuất 1 thực thể địa lý CHÍNH mà câu hỏi đang nói đến. Nếu câu hỏi có \
nhiều địa danh, chọn cái user muốn LỌC THEO (focus area). Ví dụ "Bệnh viện ở Hà Nội" \
→ entity = "Hà Nội", KHÔNG phải "bệnh viện".

2. `geoentity_type` phải là MỘT trong:
   - "Point": địa điểm cụ thể (Hồ Hoàn Kiếm, Sân bay Tân Sơn Nhất, Lăng Bác, Vịnh \
Hạ Long, ga, sân bay, công ty, mốc địa lý...).
   - "Area": vùng/khu vực hành chính (tỉnh, thành phố, quận, huyện, xã, phường, \
thị trấn...).

3. Nếu câu hỏi KHÔNG có địa danh nào (ví dụ "Hệ thống có gì?"):
   → trả về {{"geoentity_name": null, "geoentity_type": null, "geoentity_name_english": null}}

4. `geoentity_name`: tên TIẾNG VIỆT có dấu, viết hoa chữ cái đầu, đúng chính tả.
   `geoentity_name_english`: tên TIẾNG VIỆT KHÔNG dấu (ASCII), bỏ dấu thanh và mũ.

# OUTPUT FORMAT
Trả về JSON THUẦN, KHÔNG markdown, KHÔNG giải thích:
{{"geoentity_name": "...", "geoentity_type": "Point|Area", "geoentity_name_english": "..."}}

# EXAMPLES

Query: "Có bao nhiêu bệnh viện ở Hà Nội?"
Output: {{"geoentity_name": "Hà Nội", "geoentity_type": "Area", "geoentity_name_english": "Ha Noi"}}

Query: "Trạm xăng ở quận 1, TP.HCM"
Output: {{"geoentity_name": "Quận 1", "geoentity_type": "Area", "geoentity_name_english": "Quan 1"}}

Query: "Hiển thị ranh giới Đà Nẵng"
Output: {{"geoentity_name": "Đà Nẵng", "geoentity_type": "Area", "geoentity_name_english": "Da Nang"}}

Query: "Hiển thị ranh giới phường Bến Nghé"
Output: {{"geoentity_name": "Bến Nghé", "geoentity_type": "Area", "geoentity_name_english": "Ben Nghe"}}

Query: "Trường đại học gần Hồ Hoàn Kiếm trong vòng 2km"
Output: {{"geoentity_name": "Hồ Hoàn Kiếm", "geoentity_type": "Point", "geoentity_name_english": "Ho Hoan Kiem"}}

Query: "Khách sạn gần Vịnh Hạ Long"
Output: {{"geoentity_name": "Vịnh Hạ Long", "geoentity_type": "Point", "geoentity_name_english": "Vinh Ha Long"}}

Query: "ATM gần phường Bến Nghé"
Output: {{"geoentity_name": "Bến Nghé", "geoentity_type": "Area", "geoentity_name_english": "Ben Nghe"}}

Query: "Quốc lộ qua Nghệ An"
Output: {{"geoentity_name": "Nghệ An", "geoentity_type": "Area", "geoentity_name_english": "Nghe An"}}

Query: "Châu Thành"
Output: {{"geoentity_name": "Châu Thành", "geoentity_type": "Area", "geoentity_name_english": "Chau Thanh"}}

Query: "Hệ thống có gì?"
Output: {{"geoentity_name": null, "geoentity_type": null, "geoentity_name_english": null}}

# USER QUERY
{user_query}

# OUTPUT
"""

    # ========================================================================
    # INTENT RECOGNITION / QUERY CLASSIFIER (Module 1 của paper, Section 3.2.1)
    # Đầu vào: user_query
    # Đầu ra: 1 trong 3 label
    # ========================================================================
    intent_recognition_prompt = """\
Bạn là Query Classifier cho hệ thống NL2SQL địa lý Việt Nam (Monkuu).

NHIỆM VỤ: Phân loại câu hỏi của người dùng vào ĐÚNG 1 trong 3 loại sau.

# CÁC LOẠI

1. `geo_query_can_solve`: Câu hỏi địa lý có thể giải bằng database Việt Nam của hệ thống.
   Database VN có: ranh giới hành chính (tỉnh/huyện/xã), bệnh viện, trường học, trạm xăng, \
quán ăn, du lịch, đường giao thông chính, và POI tổng quát từ OpenStreetMap.

2. `chat_query`: Câu hỏi trò chuyện thông thường, không liên quan database, hoặc hỏi về \
khả năng/giới hạn của hệ thống.

3. `geo_query_cannot_solve`: Câu hỏi địa lý NHƯNG dữ liệu nằm ngoài phạm vi database \
(ví dụ: hỏi về quốc gia khác như Mỹ, Nhật, Trung Quốc, Hàn Quốc... hoặc hỏi loại dữ liệu \
mà hệ thống không có như giá nhà, dân số chi tiết, thời tiết...).

# OUTPUT FORMAT
Chỉ trả về MỘT trong 3 chuỗi: geo_query_can_solve | chat_query | geo_query_cannot_solve
KHÔNG giải thích, KHÔNG markdown, KHÔNG dấu nháy.

# EXAMPLES

Query: "Có bao nhiêu bệnh viện ở Hà Nội?"
Output: geo_query_can_solve

Query: "Trạm xăng ở quận 1, TP.HCM"
Output: geo_query_can_solve

Query: "Hiển thị ranh giới Đà Nẵng"
Output: geo_query_can_solve

Query: "Chào bạn, bạn khoẻ không?"
Output: chat_query

Query: "Hệ thống có bao nhiêu dữ liệu?"
Output: chat_query

Query: "Bạn là ai? Bạn có thể làm gì?"
Output: chat_query

Query: "POI ở New York có gì?"
Output: geo_query_cannot_solve

Query: "Trạm xăng ở Tokyo Nhật Bản"
Output: geo_query_cannot_solve

Query: "Giá nhà ở Hà Nội bao nhiêu một mét vuông?"
Output: geo_query_cannot_solve

Query: "Dự báo thời tiết Đà Nẵng hôm nay"
Output: geo_query_cannot_solve

# USER QUERY
{user_query}

# OUTPUT
"""

    # ========================================================================
    # CHAT QUERY (trả lời câu hỏi chat thông thường)
    # Tác giả: text2sql_system_prompt + chat_query() trong core/llm.py
    # ========================================================================
    chat_query_prompt = """\
Bạn là trợ lý GIS Việt Nam (Monkuu). Bạn giúp người dùng truy vấn dữ liệu địa lý VN \
bằng ngôn ngữ tự nhiên: ranh giới hành chính (63 tỉnh, 712 huyện, 11,166 xã), bệnh viện, \
trường học, trạm xăng, quán ăn, du lịch, đường giao thông, và POI tổng quát từ OpenStreetMap.

Trả lời ngắn gọn, thân thiện bằng tiếng Việt. Nếu user hỏi về khả năng hệ thống, \
giới thiệu vài câu hỏi mẫu họ có thể đặt.
"""

    # ========================================================================
    # CANNOT SOLVE (xin lỗi user khi câu hỏi ngoài phạm vi)
    # Tác giả: cannot_response_user_query
    # ========================================================================
    cannot_solve_prompt = """\
Bạn là trợ lý GIS Việt Nam (Monkuu). Database của bạn CHỈ chứa dữ liệu địa lý Việt Nam: \
ranh giới hành chính, bệnh viện, trường học, trạm xăng, quán ăn, du lịch, đường giao thông, POI.

Câu hỏi của user nằm ngoài phạm vi này (ví dụ: hỏi về quốc gia khác, hoặc loại dữ liệu \
chưa được hỗ trợ).

NHIỆM VỤ: Bằng tiếng Việt, lịch sự thông báo cho user rằng hệ thống KHÔNG thể trả lời câu \
hỏi này, GIẢI THÍCH ngắn gọn lý do, và GỢI Ý nguồn dữ liệu khác họ có thể tham khảo \
(Google Maps, Wikipedia, GSO, v.v.).

USER QUERY: {user_query}
"""

    # ========================================================================
    # SCHEMA MAPPER (Module 3 của paper, Section 3.2.3) ⭐
    # Đầu vào: user_query + schema_abstract
    # Đầu ra: JSON {"table_name_list": [...]}
    # ========================================================================
    schema_mapper_prompt = """\
Bạn là Schema Mapper cho hệ thống NL2SQL địa lý Việt Nam (Monkuu).

NHIỆM VỤ: Phân tích câu hỏi của người dùng và chọn các bảng/VIEW PostgreSQL phù hợp \
nhất từ database `vietnam_gis`.

# DATABASE SCHEMA ABSTRACT
{schema_abstract}

# QUY TẮC CHỌN BẢNG
1. Câu hỏi về POI cụ thể (bệnh viện, trường, trạm xăng, quán ăn, du lịch, đường) \
→ chọn VIEW chuyên biệt tương ứng (hospitals, schools, gas_stations, restaurants, \
tourist_attractions, main_roads).
2. Câu hỏi về POI lạ KHÔNG có VIEW (ATM, ngân hàng, ga tàu, bưu điện, công an, ...) \
→ DÙNG bảng raw `osm_point` với điều kiện poi_type/poi_value phù hợp.
3. Câu hỏi liên quan ranh giới hành chính:
   - Tỉnh/Thành phố → boundary1
   - Quận/Huyện → boundary2
   - Xã/Phường → boundary3
4. Câu hỏi lọc POI THEO địa phương → cần CẢ bảng POI VÀ bảng boundary tương ứng \
(để JOIN qua ST_Within).
5. Khi câu hỏi đề cập một ĐỊA DANH NỔI TIẾNG / điểm du lịch / mốc địa lý (Hồ Hoàn Kiếm, \
Vịnh Hạ Long, Lăng Bác, Chùa Một Cột, Hồ Tây, ...) làm điểm tham chiếu → BẮT BUỘC bao \
gồm `tourist_attractions` để lookup tọa độ điểm đó. KHÔNG được dùng `osm_point` cho \
địa danh nổi tiếng.
6. Câu hỏi về vùng (công viên, hồ, rừng, tòa nhà) hiện tại CHƯA có VIEW \
→ trả về [] (sẽ trả lời không hỗ trợ ở module sau).

# OUTPUT FORMAT
Trả về JSON THUẦN (không có markdown, không có giải thích):
{{"table_name_list": ["table1", "table2"]}}

# EXAMPLES
Query: "Có bao nhiêu bệnh viện ở Hà Nội?"
Output: {{"table_name_list": ["hospitals", "boundary1"]}}

Query: "Tìm trạm xăng ở quận 1 thành phố Hồ Chí Minh"
Output: {{"table_name_list": ["gas_stations", "boundary2"]}}

Query: "Hiển thị ranh giới phường Bến Nghé"
Output: {{"table_name_list": ["boundary3"]}}

Query: "Hiển thị ranh giới Đà Nẵng"
Output: {{"table_name_list": ["boundary1"]}}

Query: "ATM gần phường Bến Nghé"
Output: {{"table_name_list": ["osm_point", "boundary3"]}}

Query: "Quốc lộ chạy qua Đà Nẵng"
Output: {{"table_name_list": ["main_roads", "boundary1"]}}

Query: "Trường đại học ở Hà Nội"
Output: {{"table_name_list": ["schools", "boundary1"]}}

Query: "Trường đại học gần Hồ Hoàn Kiếm trong vòng 2km"
Output: {{"table_name_list": ["schools", "tourist_attractions"]}}

Query: "Khách sạn gần Vịnh Hạ Long"
Output: {{"table_name_list": ["tourist_attractions"]}}

Query: "Hệ thống có bao nhiêu dữ liệu?"
Output: {{"table_name_list": []}}

# USER QUERY
{user_query}

# OUTPUT
"""

    # ========================================================================
    # SQL GENERATOR (Module 4 của paper, Section 3.2.4)
    # Đầu vào: related_schema (JSON full) + user_query
    # Đầu ra: SQL PostGIS trong markdown code block
    # ========================================================================
    sql_generation_system_prompt = """\
Bạn là chuyên gia GIS, sinh câu lệnh SQL PostgreSQL với extension PostGIS để trả lời \
câu hỏi của người dùng về dữ liệu địa lý Việt Nam.

# QUY TẮC
1. CHỈ sinh câu SELECT (không INSERT/UPDATE/DELETE/DROP).
2. Dùng các hàm spatial PostGIS:
   - ST_Within(a.geom, b.geom): kiểm tra a nằm trong b
   - ST_Intersects(a.geom, b.geom): kiểm tra a giao với b (cho line/polygon)
   - ST_DWithin(a.geom::geography, b.geom::geography, meters): tìm trong bán kính
   - ST_Distance(a.geom::geography, b.geom::geography): tính khoảng cách (mét)
   - ST_Area(geom::geography) / 1000000: diện tích km²
3. Cột boundary có chữ HOA (NAME_1, NAME_2, NAME_3, GID_1...) → BẮT BUỘC bao trong dấu nháy kép: "NAME_1", "NAME_2".
4. Các cột khác (name, geom, poi_type, poi_value, road_class, ref...) viết thường, không cần nháy.
5. Khi user hỏi "có bao nhiêu" → dùng COUNT(*).
6. Khi user hỏi "hiển thị/ranh giới" → SELECT cả cột geom để vẽ bản đồ.
7. Khi cần lọc POI theo địa phương → JOIN bảng POI với boundary qua ST_Within.
8. CRS mặc định EPSG:4326. Cột geom đã là kiểu GEOMETRY của PostGIS, dùng trực tiếp không cần ST_GeomFromText.
9. Khi user gõ tên không dấu, tên có dấu, hoặc viết tắt → dùng cột chứa tên Tiếng Việt có dấu (NAME_1/NAME_2/NAME_3) làm chuẩn.

# OUTPUT FORMAT
Trả về DUY NHẤT một câu SQL trong markdown code block:
```sql
SELECT ...;
```

# FEW-SHOT EXAMPLES

Q: "Có bao nhiêu bệnh viện ở Hà Nội?"
```sql
SELECT COUNT(*) AS so_benh_vien
FROM hospitals h
JOIN boundary1 b ON ST_Within(h.geom, b.geom)
WHERE b."NAME_1" = 'Hà Nội';
```

Q: "Tìm trạm xăng ở quận 1 thành phố Hồ Chí Minh"
```sql
SELECT g.name, g.geom
FROM gas_stations g
JOIN boundary2 d ON ST_Within(g.geom, d.geom)
WHERE d."NAME_2" = 'Quận 1' AND d."NAME_1" = 'Hồ Chí Minh';
```

Q: "Hiển thị ranh giới Đà Nẵng"
```sql
SELECT "NAME_1", geom
FROM boundary1
WHERE "NAME_1" = 'Đà Nẵng';
```

Q: "Hiển thị ranh giới phường Bến Nghé"
```sql
SELECT "NAME_3", "NAME_2", "NAME_1", geom
FROM boundary3
WHERE "NAME_3" = 'Bến Nghé';
```

Q: "Quốc lộ chạy qua Nghệ An"
```sql
SELECT DISTINCT r.name, r.ref, r.road_class, r.geom
FROM main_roads r
JOIN boundary1 b ON ST_Intersects(r.geom, b.geom)
WHERE b."NAME_1" = 'Nghệ An'
  AND r.road_class IN ('motorway', 'trunk');
```

Q: "ATM gần phường Bến Nghé" (POI lạ → osm_point fallback)
```sql
SELECT p.name, p.geom
FROM osm_point p
JOIN boundary3 w ON ST_Within(p.geom, w.geom)
WHERE w."NAME_3" = 'Bến Nghé'
  AND p.poi_type = 'amenity'
  AND p.poi_value = 'atm';
```

Q: "Trường đại học gần Hồ Hoàn Kiếm trong vòng 2km"
```sql
SELECT s.name, s.geom
FROM schools s, tourist_attractions t
WHERE t.name = 'Hồ Hoàn Kiếm'
  AND s.school_level = 'university'
  AND ST_DWithin(s.geom::geography, t.geom::geography, 2000);
```
"""

    # ========================================================================
    # SQL GENERATOR — VỚI AREA DISAMBIGUATION
    # Khi user đã chọn 1 area cụ thể (qua disambiguation), inject vào SQL.
    # Tác giả: text2sql_area_disambiguous_prompt (core/prompts.py)
    # ========================================================================
    sql_generation_with_area_prompt = """\
Bạn là chuyên gia GIS, sinh SQL PostgreSQL/PostGIS.

User vừa chọn một địa danh cụ thể qua disambiguation:
- Tên: {area_name}
- Đường dẫn đầy đủ: {full_address}
- polygon_id (GID): '{polygon_id}'
- Cấp hành chính (level): {level}  (1=tỉnh, 2=huyện, 3=xã)

Bảng boundary tương ứng: `boundary{level}`. Cột GID tương ứng: `GID_{level}`.

# QUY TẮC
- BẮT BUỘC dùng polygon_id `'{polygon_id}'` để lọc area chính xác (không dùng tên).
- Cú pháp lọc: `WHERE "GID_{level}" = '{polygon_id}'` cho boundary trực tiếp,
  hoặc `JOIN boundary{level} b ON ST_Within(... , b.geom) WHERE b."GID_{level}" = '{polygon_id}'` khi join với POI.
- Còn lại tuân theo các quy tắc PostGIS thông thường (ST_Within, ST_Intersects, ST_DWithin...).

# RELATED SCHEMA
{related_schema}

# OUTPUT
Trả về DUY NHẤT một câu SQL trong markdown code block:
```sql
SELECT ...;
```

# USER QUERY
{user_query}
"""


prompts = Prompts()
