"""
description: Toponym tree cho Area Disambiguation (Module 3.3.2 của paper).
Tương đương Monkuu0602/Monkuu/app/database/areadb.py — adapt cho Việt Nam:
    Cấp 0: Quốc gia (root)
    Cấp 1: Tỉnh/Thành phố (63)        ← boundary1.GID_1
    Cấp 2: Quận/Huyện (712)            ← boundary2.GID_2
    Cấp 3: Xã/Phường (11,166)          ← boundary3.GID_3

Dùng:
    - Build tree 1 lần qua build_areadb.py → lưu file area_tree.pkl
    - Runtime gọi search_location_in_areadb(name) → trả candidates ranked
"""
from typing import Dict, List, Union
import dill


# ============================================================================
# CẤU TRÚC CÂY (giữ y pattern tác giả, không sửa)
# ============================================================================
class TreeNode:
    """Một nút trong toponym tree. `data` lưu polygon_id để JOIN sang boundary."""

    def __init__(self, name, data=None, parent=None, level=0):
        self.name = name
        self.data = data    # polygon_id (= GID_x)
        self.level = level  # 0=root, 1=tỉnh, 2=huyện, 3=xã
        self.parent = None
        self.children = []
        if parent is not None:
            self.set_parent(parent)

    def set_parent(self, parent):
        if parent is not None and self in parent.get_all_children():
            raise ValueError("Cannot set parent due to circular reference")
        if self.parent is not None:
            self.parent.remove_child(self)
        self.parent = parent
        if parent is not None:
            parent.add_child(self)

    def add_child(self, child):
        if child is not None and self in child.get_all_children():
            raise ValueError("Cannot add child due to circular reference")
        if child == self:
            raise ValueError("Cannot add node as its own child")
        if child.parent is not None:
            child.parent.remove_child(child)
        child.parent = self
        self.children.append(child)

    def remove_child(self, child):
        if child in self.children:
            self.children.remove(child)

    def get_all_children(self):
        return list(self.children)


class Tree:
    """Toponym tree với khả năng search cross-level."""

    def __init__(self, rootNode):
        self.rootNode = rootNode

    def getRootNode(self):
        return self.rootNode

    def getNode(self, name: str) -> Dict[int, List[TreeNode]]:
        """
        Tìm tất cả node có name khớp (exact hoặc substring).

        Trả về dict 4 keys:
            0: exact match (bất kể cấp nào) — ưu tiên cao nhất
            1: substring match ở cấp 1 (tỉnh)
            2: substring match ở cấp 2 (huyện)
            3: substring match ở cấp 3 (xã/phường)

        Khớp tên không phân biệt hoa thường, có hỗ trợ tên không dấu nếu lưu trong tree.
        """
        matching_nodes: Dict[int, List[TreeNode]] = {0: [], 1: [], 2: [], 3: []}
        normalized_query = name.strip().lower()

        def traverse(nodes, level=1):
            if level > 3:
                return
            for node in nodes:
                node_name_lower = node.name.lower()
                if normalized_query == node_name_lower:
                    matching_nodes[0].append(node)
                elif normalized_query in node_name_lower:
                    matching_nodes[level].append(node)
                traverse(node.get_all_children(), level + 1)

        try:
            traverse(self.rootNode.get_all_children())
        except Exception as e:
            print(f"Tree traversal error: {e}")

        return matching_nodes

    def getPath(self, node: TreeNode) -> str:
        """
        Đường dẫn từ root đến node, định dạng "Hà Nội-Hoàn Kiếm-Hàng Bạc".
        Tương đương `getPath()` của tác giả.
        """
        if node is None:
            return None
        if node is self.rootNode:
            return ""

        parts = []
        try:
            while node is not self.rootNode:
                parts.append(node.name)
                node = node.parent
        except AttributeError:
            return None
        return "-".join(reversed(parts))


# ============================================================================
# SEARCH API — public function
# Tác giả: search_location_in_areadb()
# ============================================================================
def search_location_in_areadb(
    search_name: str,
    data_path: str,
    verbose: bool = False,
) -> List[Dict[str, Union[str, int]]]:
    """
    Tìm địa danh trong toponym tree, trả về list candidate đã rank theo độ khớp.

    Args:
        search_name: tên địa danh user nhập (có/không có dấu đều được)
        data_path: đường dẫn tới file area_tree.pkl
        verbose: True để in log debug

    Returns:
        list of dict {
            "full_address": "Hồ Chí Minh-Quận 1-Bến Nghé",
            "name": "Bến Nghé",
            "polygon_id": "VNM.69.1.4_1" (GID),
            "level": 3
        }
        Sắp xếp theo độ ưu tiên: exact match → tỉnh → huyện → xã
    """
    with open(data_path, "rb") as f:
        data_tree: Tree = dill.load(f)

    if verbose:
        print(f"Searching '{search_name}' in toponym tree...")

    nodes = data_tree.getNode(search_name)

    candidates: List[Dict] = []
    level_types = [
        "Khớp chính xác",
        "Cấp tỉnh",
        "Cấp huyện",
        "Cấp xã/phường",
    ]

    for i, level_type in enumerate(level_types):
        if verbose and nodes[i]:
            print(f"\n-- {level_type} ({len(nodes[i])} kết quả) --")
        for node in nodes[i]:
            path = data_tree.getPath(node)
            if verbose:
                print(f"  {path} (GID={node.data}, level={node.level})")
            candidates.append({
                "full_address": path,
                "name": node.name,
                "polygon_id": node.data,  # GID string từ GADM
                "level": node.level,
            })

    return candidates
