"""Office layout planning for Roc4Design AutoCAD POC."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

WindowWall = Literal["north", "south", "east", "west", "unspecified"]

APPROVED_ROOM_TYPES = {
    "open_office",
    "meeting_room",
    "kitchenette",
    "reception",
    "storage",
    "wc",
}


@dataclass
class OfficeLayoutRequest:
    """Structured input for a simple 2D office layout."""

    total_area_m2: float
    occupancy: int
    room_types: list[str] = field(default_factory=lambda: ["open_office"])
    project_id: str = "ROC4T-POC"
    min_room_width_m: float = 2.5
    corridor_width_m: float = 1.2
    window_wall: WindowWall = "unspecified"
    accessibility: bool = True
    scale: str = "1:50"


def _normalize_room_types(room_types: list[str]) -> list[str]:
    normalized = [room.strip().lower() for room in room_types if room.strip()]
    if not normalized:
        normalized = ["open_office"]
    if "open_office" not in normalized:
        normalized.insert(0, "open_office")
    if "meeting_room" in normalized and normalized.count("meeting_room") == 1:
        return normalized
    return normalized


def validate_office_layout_request(request: OfficeLayoutRequest) -> list[str]:
    """Return validation errors for a layout request."""
    errors = []
    if request.total_area_m2 < 20 or request.total_area_m2 > 500:
        errors.append("total_area_m2 must be between 20 and 500")
    if request.occupancy < 1 or request.occupancy > 50:
        errors.append("occupancy must be between 1 and 50")
    if request.min_room_width_m <= 2.0:
        errors.append("min_room_width_m must be greater than 2.0")
    if request.corridor_width_m <= 1.0:
        errors.append("corridor_width_m must be greater than 1.0")
    if request.window_wall not in {"north", "south", "east", "west", "unspecified"}:
        errors.append("window_wall must be north, south, east, west, or unspecified")

    invalid_rooms = sorted(set(request.room_types) - APPROVED_ROOM_TYPES)
    if invalid_rooms:
        errors.append(f"unsupported room_types: {', '.join(invalid_rooms)}")

    density = request.total_area_m2 / request.occupancy if request.occupancy else 0
    if density < 4.0:
        errors.append("density is too high: provide at least 4m2 per person")

    return errors


def plan_office_layout(request: OfficeLayoutRequest) -> dict[str, Any]:
    """Create a deterministic 2D office layout plan in meters."""
    request.room_types = _normalize_room_types(request.room_types)
    errors = validate_office_layout_request(request)
    if errors:
        return {"success": False, "errors": errors}

    width = round(math.sqrt(request.total_area_m2 * 1.4), 2)
    depth = round(request.total_area_m2 / width, 2)
    corridor = request.corridor_width_m
    support_width = max(request.min_room_width_m, round(width * 0.34, 2))
    open_width = round(width - support_width, 2)

    requires_wc = request.accessibility and request.occupancy > 5
    room_types = list(request.room_types)
    if requires_wc and "wc" not in room_types:
        room_types.append("wc")

    support_rooms = [room for room in room_types if room != "open_office"]
    if not support_rooms:
        support_rooms = ["storage"]

    room_depth = round(depth / len(support_rooms), 2)
    rooms = [
        {
            "name": "open_office",
            "label": "Open Office",
            "x": 0.0,
            "y": 0.0,
            "width": open_width,
            "depth": depth,
            "area_m2": round(open_width * depth, 2),
            "layer": "ROC4T-TEXT",
        }
    ]

    for index, room_type in enumerate(support_rooms):
        y = round(index * room_depth, 2)
        current_depth = round(depth - y, 2) if index == len(support_rooms) - 1 else room_depth
        rooms.append(
            {
                "name": room_type,
                "label": room_type.replace("_", " ").title(),
                "x": open_width,
                "y": y,
                "width": support_width,
                "depth": current_depth,
                "area_m2": round(support_width * current_depth, 2),
                "layer": "ROC4T-TEXT",
            }
        )

    operations: list[dict[str, Any]] = [
        {
            "tool": "draw_rectangle",
            "corner1": [0.0, 0.0],
            "corner2": [width, depth],
            "layer": "ROC4T-WALL-EXT",
            "color": 7,
            "lineweight": 50,
        },
        {
            "tool": "draw_line",
            "start": [open_width, 0.0],
            "end": [open_width, depth],
            "layer": "ROC4T-PARTITION",
            "color": 4,
            "lineweight": 25,
        },
    ]

    for index in range(1, len(support_rooms)):
        y = round(index * room_depth, 2)
        operations.append(
            {
                "tool": "draw_line",
                "start": [open_width, y],
                "end": [width, y],
                "layer": "ROC4T-PARTITION",
                "color": 4,
                "lineweight": 25,
            }
        )

    for room in rooms:
        operations.append(
            {
                "tool": "draw_text",
                "position": [round(room["x"] + 0.35, 2), round(room["y"] + room["depth"] / 2, 2)],
                "text": f"{room['label']} {room['area_m2']}m2",
                "height": 0.25,
                "layer": "ROC4T-TEXT",
                "color": 2,
            }
        )

    workstation_cols = max(1, min(request.occupancy, int(open_width // 1.8)))
    for person in range(request.occupancy):
        col = person % workstation_cols
        row = person // workstation_cols
        x = round(0.6 + col * 1.8, 2)
        y = round(0.6 + row * 1.4, 2)
        if y > depth - 1.2:
            y = round(depth - 1.2, 2)
        operations.append(
            {
                "tool": "draw_rectangle",
                "corner1": [x, y],
                "corner2": [round(x + 1.6, 2), round(y + 0.8, 2)],
                "layer": "ROC4T-FURN",
                "color": 6,
                "lineweight": 18,
            }
        )

    operations.extend(
        [
            {
                "tool": "add_dimension",
                "start": [0.0, -0.45],
                "end": [width, -0.45],
                "text_position": [round(width / 2, 2), -0.85],
                "layer": "ROC4T-DIMS",
                "color": 1,
            },
            {
                "tool": "add_dimension",
                "start": [-0.45, 0.0],
                "end": [-0.45, depth],
                "text_position": [-0.85, round(depth / 2, 2)],
                "layer": "ROC4T-DIMS",
                "color": 1,
            },
            {
                "tool": "draw_text",
                "position": [0.0, round(depth + 0.6, 2)],
                "text": f"{request.project_id} | {request.total_area_m2}m2 | {request.occupancy} people | {request.scale}",
                "height": 0.28,
                "layer": "ROC4T-TITLE",
                "color": 7,
            },
        ]
    )

    if request.window_wall != "unspecified":
        operations.append(
            {
                "tool": "draw_text",
                "position": [round(width - 1.2, 2), round(depth + 0.6, 2)],
                "text": f"Windows: {request.window_wall}",
                "height": 0.25,
                "layer": "ROC4T-TEXT",
                "color": 2,
            }
        )

    return {
        "success": True,
        "metadata": {
            "project_id": request.project_id,
            "width_m": width,
            "depth_m": depth,
            "requested_area_m2": request.total_area_m2,
            "actual_area_m2": round(width * depth, 2),
            "occupancy": request.occupancy,
            "workstation_count": request.occupancy,
            "room_count": len(rooms),
            "window_wall": request.window_wall,
            "corridor_width_m": corridor,
        },
        "rooms": rooms,
        "operations": operations,
    }
