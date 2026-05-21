"""
Build toponym tree VN từ database PostgreSQL.
Chạy 1 lần để tạo file area_tree.pkl.

Cách chạy:
    cd d:\\MonKuu
    python -m app.database.build_areadb

Output: app/database/area_tree.pkl
"""
import time
from pathlib import Path

import dill
import psycopg2

from app.core.config import settings
from app.database.areadb import Tree, TreeNode


OUTPUT_PATH = Path(__file__).parent / "area_tree.pkl"


def build_tree() -> Tree:
    """Build toponym tree 3 cấp từ boundary1/2/3 PostgreSQL."""
    print("=" * 70)
    print("BUILD TOPONYM TREE VIETNAM")
    print("=" * 70)

    conn = psycopg2.connect(
        host=settings.pghost,
        port=settings.pgport,
        dbname=settings.pgdatabase,
        user=settings.pguser,
        password=settings.pgpassword,
    )
    cur = conn.cursor()

    # ----------------------------------------------------------------
    # Cấp 0: Root
    # ----------------------------------------------------------------
    root = TreeNode(name="Vietnam", data=None, level=0)
    tree = Tree(root)
    print(f"[0] Created root node: {root.name}")

    # ----------------------------------------------------------------
    # Cấp 1: Tỉnh/Thành phố (63)
    # ----------------------------------------------------------------
    print(f"\n[1/3] Loading boundary1 (provinces)...")
    cur.execute('SELECT "NAME_1", "GID_1" FROM boundary1 ORDER BY "GID_1"')
    province_nodes = {}  # gid_1 → TreeNode
    for name, gid_1 in cur.fetchall():
        node = TreeNode(name=name, data=gid_1, level=1, parent=root)
        province_nodes[gid_1] = node
    print(f"      ✓ {len(province_nodes)} tỉnh/thành")

    # ----------------------------------------------------------------
    # Cấp 2: Quận/Huyện (712)
    # ----------------------------------------------------------------
    print(f"\n[2/3] Loading boundary2 (districts)...")
    cur.execute('SELECT "NAME_2", "GID_2", "GID_1" FROM boundary2 ORDER BY "GID_2"')
    district_nodes = {}
    skipped = 0
    for name, gid_2, gid_1 in cur.fetchall():
        parent = province_nodes.get(gid_1)
        if parent is None:
            skipped += 1
            continue
        node = TreeNode(name=name, data=gid_2, level=2, parent=parent)
        district_nodes[gid_2] = node
    print(f"      ✓ {len(district_nodes)} huyện/quận (skip {skipped} không có parent)")

    # ----------------------------------------------------------------
    # Cấp 3: Xã/Phường (11,166)
    # ----------------------------------------------------------------
    print(f"\n[3/3] Loading boundary3 (communes)...")
    cur.execute('SELECT "NAME_3", "GID_3", "GID_2" FROM boundary3 ORDER BY "GID_3"')
    commune_count = 0
    skipped = 0
    for name, gid_3, gid_2 in cur.fetchall():
        parent = district_nodes.get(gid_2)
        if parent is None:
            skipped += 1
            continue
        TreeNode(name=name, data=gid_3, level=3, parent=parent)
        commune_count += 1
    print(f"      ✓ {commune_count} xã/phường (skip {skipped} không có parent)")

    cur.close()
    conn.close()
    return tree


def main():
    start = time.time()
    tree = build_tree()

    # Lưu xuống file
    print(f"\n[Save] Serializing tree to {OUTPUT_PATH}...")
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "wb") as f:
        dill.dump(tree, f)

    size_kb = OUTPUT_PATH.stat().st_size / 1024
    elapsed = time.time() - start
    print(f"      ✓ Đã lưu ({size_kb:.0f} KB) trong {elapsed:.1f}s")
    print("\n" + "=" * 70)
    print(f"Tree saved to: {OUTPUT_PATH}")
    print("=" * 70)

    # Quick smoke test
    print("\nQuick test: tìm 'Châu Thành'")
    from app.database.areadb import search_location_in_areadb
    results = search_location_in_areadb("Châu Thành", str(OUTPUT_PATH), verbose=False)
    print(f"  → {len(results)} kết quả")
    for r in results[:5]:
        print(f"    {r['full_address']} (level={r['level']})")
    if len(results) > 5:
        print(f"    ... và {len(results) - 5} kết quả khác")


if __name__ == "__main__":
    main()
