"""Write planner operations directly to a DXF file, with no CAD application or license required."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any


def _signed_offset(start: tuple[float, float], end: tuple[float, float], point: tuple[float, float]) -> float:
    """Signed perpendicular distance from the start->end line to point, matching ezdxf's aligned-dim convention."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return 0.0
    perp_x, perp_y = -dy / length, dx / length
    offset_x, offset_y = point[0] - start[0], point[1] - start[1]
    return offset_x * perp_x + offset_y * perp_y


def write_operations_to_dxf(
    operations: list[dict[str, Any]],
    output_path: str,
    dxf_version: str = "R2018",
) -> dict[str, Any]:
    """Render planner operations (draw_rectangle/draw_line/draw_text/add_dimension) to a real DXF file."""
    try:
        import ezdxf
    except ImportError as exc:
        return {"success": False, "error": f"ezdxf is not installed: {exc}"}

    doc = ezdxf.new(dxfversion=dxf_version)
    msp = doc.modelspace()

    known_layers: set[str] = set()

    def ensure_layer(layer: str | None, color: int | None) -> None:
        if not layer or layer in known_layers or layer == "0":
            return
        doc.layers.add(name=layer, color=color if color is not None else 7)
        known_layers.add(layer)

    results = []
    failures = []

    def base_attribs(operation: dict[str, Any]) -> dict[str, Any]:
        """Only set layer/color/lineweight when provided - ezdxf rejects an explicit None for these."""
        attribs: dict[str, Any] = {}
        if operation.get("layer") is not None:
            attribs["layer"] = operation["layer"]
        if operation.get("color") is not None:
            attribs["color"] = operation["color"]
        if operation.get("lineweight") is not None:
            attribs["lineweight"] = operation["lineweight"]
        return attribs

    for operation in operations:
        tool = operation["tool"]
        layer = operation.get("layer")
        color = operation.get("color")
        ensure_layer(layer, color)

        try:
            if tool == "draw_rectangle":
                x1, y1 = operation["corner1"]
                x2, y2 = operation["corner2"]
                pline = msp.add_lwpolyline(
                    [(x1, y1), (x2, y1), (x2, y2), (x1, y2)],
                    dxfattribs=base_attribs(operation),
                )
                pline.closed = True
                results.append({"operation": operation, "result": {"success": True}})

            elif tool == "draw_line":
                msp.add_line(
                    tuple(operation["start"]), tuple(operation["end"]), dxfattribs=base_attribs(operation)
                )
                results.append({"operation": operation, "result": {"success": True}})

            elif tool == "draw_text":
                x, y = operation["position"]
                attribs = base_attribs(operation)
                attribs["height"] = operation.get("height", 2.5)
                attribs["rotation"] = operation.get("rotation", 0)
                text_entity = msp.add_text(operation["text"], dxfattribs=attribs)
                text_entity.dxf.insert = (x, y, 0)
                results.append({"operation": operation, "result": {"success": True}})

            elif tool == "add_dimension":
                start = tuple(operation["start"][:2])
                end = tuple(operation["end"][:2])
                text_position = tuple(operation["text_position"][:2])
                distance = _signed_offset(start, end, text_position)
                msp.add_aligned_dim(
                    p1=start,
                    p2=end,
                    distance=distance,
                    dxfattribs=base_attribs(operation),
                ).render()
                results.append({"operation": operation, "result": {"success": True}})

            else:
                result = {"success": False, "error": f"Unsupported DXF operation: {tool}"}
                results.append({"operation": operation, "result": result})
                failures.append({"operation": operation, "result": result})

        except Exception as exc:  # noqa: BLE001 - surface any single bad operation without aborting the rest
            result = {"success": False, "error": str(exc)}
            results.append({"operation": operation, "result": result})
            failures.append({"operation": operation, "result": result})

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(output_path)

    return {
        "success": not failures,
        "output_path": str(output_path),
        "operations_planned": len(operations),
        "operations_executed": len(results),
        "failures": failures,
        "results": results,
    }
