import json
import struct
from typing import Dict, List, Tuple

from cad_engine.heatmap import compute_vertex_heatmap
from cad_engine.models import PART_SPEC_MAP, AxisBox, BuiltPart
from cad_engine.schemas import Vec3


def _subdivided_box_mesh(
    box: AxisBox,
    nx: int = 8,
    ny: int = 6,
    nz: int = 3,
) -> Tuple[List[Vec3], List[Vec3], List[int]]:
    """Build smooth outward-facing subdivided box mesh for crisp vertex distance heatmaps."""
    vertices: List[Vec3] = []
    normals: List[Vec3] = []
    indices: List[int] = []

    def add_face(origin: Vec3, u_vec: Vec3, v_vec: Vec3, normal: Vec3, su: int, sv: int) -> None:
        base = len(vertices)
        for j in range(sv + 1):
            tv = j / sv
            for i in range(su + 1):
                tu = i / su
                vertices.append(
                    (
                        origin[0] + u_vec[0] * tu + v_vec[0] * tv,
                        origin[1] + u_vec[1] * tu + v_vec[1] * tv,
                        origin[2] + u_vec[2] * tu + v_vec[2] * tv,
                    )
                )
                normals.append(normal)
        stride = su + 1
        for j in range(sv):
            for i in range(su):
                a = base + j * stride + i
                b = a + 1
                c = a + stride
                d = c + 1
                indices.extend([a, b, d, a, d, c])

    sx, sy, sz = box.size
    x0, y0, z0 = box.xmin, box.ymin, box.zmin
    # +Z top, -Z bottom, +X front, -X rear, +Y left, -Y right
    add_face((x0, y0, z0 + sz), (sx, 0, 0), (0, sy, 0), (0, 0, 1), nx, ny)
    add_face((x0, y0 + sy, z0), (sx, 0, 0), (0, -sy, 0), (0, 0, -1), nx, ny)
    add_face((x0 + sx, y0, z0), (0, sy, 0), (0, 0, sz), (1, 0, 0), ny, nz)
    add_face((x0, y0 + sy, z0), (0, -sy, 0), (0, 0, sz), (-1, 0, 0), ny, nz)
    add_face((x0, y0 + sy, z0), (sx, 0, 0), (0, 0, sz), (0, 1, 0), nx, nz)
    add_face((x0 + sx, y0, z0), (-sx, 0, 0), (0, 0, sz), (0, -1, 0), nx, nz)

    return vertices, normals, indices


def export_assembly_glb(
    assembly: Dict[str, BuiltPart],
    modified_part_id: str,
    required_clearance_mm: float,
    heatmap_enabled: bool = True,
) -> Tuple[bytes, Dict[str, List[float]]]:
    """Export pure-Python valid glTF 2.0 binary (.glb) with per-part heatmap COLOR_0."""
    bin_chunks: List[bytes] = []
    buffer_views: List[Dict] = []
    accessors: List[Dict] = []
    meshes: List[Dict] = []
    nodes: List[Dict] = []
    vertex_distances: Dict[str, List[float]] = {}

    def push_buffer(raw: bytes, target: int) -> int:
        # 4-byte align each buffer view
        offset = sum(len(c) for c in bin_chunks)
        pad = (4 - (len(raw) % 4)) % 4
        bin_chunks.append(raw + (b"\x00" * pad))
        bv_idx = len(buffer_views)
        buffer_views.append(
            {
                "buffer": 0,
                "byteOffset": offset,
                "byteLength": len(raw),
                "target": target,
            }
        )
        return bv_idx

    neighbors = [
        p for pid, p in assembly.items() if pid != modified_part_id
    ]
    base_colors: Dict[str, Tuple[float, float, float]] = {
        "PART-AID-001": (0.20, 0.45, 0.72),
        "PART-RSP-002": (0.12, 0.22, 0.36),
        "PART-FSP-003": (0.09, 0.47, 1.00),
        "PART-SSH-004": (0.35, 0.40, 0.46),
        "PART-FGR-005": (0.18, 0.24, 0.31),
        "PART-SSK-006": (0.22, 0.34, 0.50),
    }

    for part_id, built in assembly.items():
        # Convert mm -> meters (x1e-3) and Y-up for Babylon.js: (x, z, y)
        verts_mm, norms_mm, indices = _subdivided_box_mesh(built.box)
        verts_m = [(v[0] * 0.001, v[2] * 0.001, v[1] * 0.001) for v in verts_mm]
        norms_y = [(n[0], n[2], n[1]) for n in norms_mm]

        if heatmap_enabled and part_id == modified_part_id:
            dists, colors = compute_vertex_heatmap(verts_mm, neighbors, required_clearance_mm)
        elif heatmap_enabled and part_id in PART_SPEC_MAP[modified_part_id].adjacent_part_ids:
            dists, colors = compute_vertex_heatmap(
                verts_mm, [assembly[modified_part_id]], required_clearance_mm
            )
        else:
            dists = []
            bc = base_colors.get(part_id, (0.4, 0.5, 0.6))
            colors = [bc for _ in verts_mm]

        vertex_distances[part_id] = dists

        pos_bytes = b"".join(struct.pack("<fff", *v) for v in verts_m)
        nrm_bytes = b"".join(struct.pack("<fff", *n) for n in norms_y)
        col_bytes = b"".join(struct.pack("<fff", *c) for c in colors)
        idx_bytes = b"".join(struct.pack("<I", i) for i in indices)

        min_pos = [round(min(v[k] for v in verts_m), 5) for k in range(3)]
        max_pos = [round(max(v[k] for v in verts_m), 5) for k in range(3)]

        bv_pos = push_buffer(pos_bytes, 34962)
        bv_nrm = push_buffer(nrm_bytes, 34962)
        bv_col = push_buffer(col_bytes, 34962)
        bv_idx = push_buffer(idx_bytes, 34963)

        acc_pos = len(accessors)
        accessors.append(
            {
                "bufferView": bv_pos,
                "componentType": 5126,
                "count": len(verts_m),
                "type": "VEC3",
                "min": min_pos,
                "max": max_pos,
            }
        )
        acc_nrm = len(accessors)
        accessors.append(
            {
                "bufferView": bv_nrm,
                "componentType": 5126,
                "count": len(norms_y),
                "type": "VEC3",
            }
        )
        acc_col = len(accessors)
        accessors.append(
            {
                "bufferView": bv_col,
                "componentType": 5126,
                "count": len(colors),
                "type": "VEC3",
            }
        )
        acc_idx = len(accessors)
        accessors.append(
            {
                "bufferView": bv_idx,
                "componentType": 5125,
                "count": len(indices),
                "type": "SCALAR",
            }
        )

        mesh_idx = len(meshes)
        meshes.append(
            {
                "name": part_id,
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": acc_pos,
                            "NORMAL": acc_nrm,
                            "COLOR_0": acc_col,
                        },
                        "indices": acc_idx,
                        "material": 0,
                    }
                ],
            }
        )
        nodes.append({"name": part_id, "mesh": mesh_idx})

    bin_blob = b"".join(bin_chunks)
    gltf = {
        "asset": {"version": "2.0", "generator": "change-agents-cad-engine"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": [
            {
                "name": "heatmap_mat",
                "pbrMetallicRoughness": {"metallicFactor": 0.15, "roughnessFactor": 0.55},
                "doubleSided": True,
            }
        ],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_blob)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_length)  # magic 'glTF', version 2
    chunk0_header = struct.pack("<II", len(json_bytes), 0x4E4F534A)  # 'JSON'
    chunk1_header = struct.pack("<II", len(bin_blob), 0x004E4942)  # 'BIN\0'

    return header + chunk0_header + json_bytes + chunk1_header + bin_blob, vertex_distances
