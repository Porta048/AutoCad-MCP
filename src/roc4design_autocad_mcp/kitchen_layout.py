"""Commercial kitchen existing-condition layout planning."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class KitchenLayoutRequest:
    """Measured inputs for a schematic commercial kitchen survey plan."""

    room_length_m: float
    room_width_m: float
    aisle_width_m: float = 1.2
    left_run_depth_m: float = 0.8
    right_run_depth_m: float = 0.75
    project_id: str = "ROC4T-KITCHEN-001"
    has_extraction_hood: bool = True
    floor_drains: int = 2
    ceiling_grid: bool = True
    photo_markers: int = 2
    scale: str = "1:50"


def validate_kitchen_layout_request(request: KitchenLayoutRequest) -> list[str]:
    """Return validation errors for commercial kitchen measured inputs."""
    errors = []
    if request.room_length_m < 2.0:
        errors.append("room_length_m must be at least 2.0")
    if request.room_width_m < 2.0:
        errors.append("room_width_m must be at least 2.0")
    if request.aisle_width_m < 0.9:
        errors.append("aisle_width_m must be at least 0.9")
    if request.left_run_depth_m < 0 or request.right_run_depth_m < 0:
        errors.append("run depths must be non-negative")
    if request.floor_drains < 0:
        errors.append("floor_drains must be non-negative")
    if request.photo_markers < 0:
        errors.append("photo_markers must be non-negative")

    required_width = request.left_run_depth_m + request.aisle_width_m + request.right_run_depth_m
    if required_width > request.room_width_m:
        errors.append(
            "left_run_depth_m + aisle_width_m + right_run_depth_m cannot exceed room_width_m"
        )

    return errors


def _rect(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    layer: str,
    color: int,
    lineweight: int = 18,
) -> dict[str, Any]:
    return {
        "tool": "draw_rectangle",
        "corner1": [round(x1, 2), round(y1, 2)],
        "corner2": [round(x2, 2), round(y2, 2)],
        "layer": layer,
        "color": color,
        "lineweight": lineweight,
    }


def _text(x: float, y: float, text: str, layer: str = "ROC4T-TEXT") -> dict[str, Any]:
    return {
        "tool": "draw_text",
        "position": [round(x, 2), round(y, 2)],
        "text": text,
        "height": 0.22,
        "layer": layer,
        "color": 2 if layer == "ROC4T-TEXT" else 7,
    }


def plan_kitchen_layout(request: KitchenLayoutRequest) -> dict[str, Any]:
    """Create a schematic commercial kitchen survey plan in meters."""
    errors = validate_kitchen_layout_request(request)
    if errors:
        return {"success": False, "errors": errors}

    length = request.room_length_m
    width = request.room_width_m
    left_depth = request.left_run_depth_m
    right_depth = request.right_run_depth_m
    aisle_x1 = left_depth
    aisle_x2 = width - right_depth
    aisle_center_x = (aisle_x1 + aisle_x2) / 2

    operations: list[dict[str, Any]] = [
        _rect(0, 0, width, length, "ROC4T-WALL-EXT", 7, 50),
        _rect(0, 0, left_depth, length, "ROC4T-FURN", 6, 18),
        _rect(width - right_depth, 0, width, length, "ROC4T-FURN", 6, 18),
        _text(0.15, length + 0.45, f"{request.project_id} | Commercial kitchen survey | {request.scale}", "ROC4T-TITLE"),
        _text(aisle_center_x - 0.35, length / 2, f"Aisle {request.aisle_width_m}m"),
    ]

    # Cooking hood zone along the left equipment run, matching the reference photos.
    if request.has_extraction_hood and left_depth > 0:
        hood_y1 = round(length * 0.08, 2)
        hood_y2 = round(length * 0.62, 2)
        operations.extend(
            [
                _rect(0.05, hood_y1, max(0.1, left_depth - 0.05), hood_y2, "ROC4T-MEP-HVAC", 4, 25),
                _text(0.12, hood_y2 + 0.15, "Extraction hood / cooking line"),
            ]
        )

    # Prep/service counter tags on both sides.
    operations.extend(
        [
            _text(0.12, length * 0.75, "Left equipment run"),
            _text(width - right_depth + 0.12, length * 0.75, "Right prep/service run"),
        ]
    )

    # Floor drains in the central aisle.
    if request.floor_drains:
        spacing = length / (request.floor_drains + 1)
        for index in range(request.floor_drains):
            y = spacing * (index + 1)
            operations.extend(
                [
                    _rect(aisle_center_x - 0.18, y - 0.45, aisle_center_x + 0.18, y + 0.45, "ROC4T-MEP-PLUMB", 3, 18),
                    _text(aisle_center_x + 0.28, y - 0.08, f"FD-{index + 1}"),
                ]
            )

    # Ceiling service grid markers, schematic only.
    if request.ceiling_grid:
        bay = 1
        y = 1.0
        while y < length:
            operations.append(
                _rect(
                    aisle_center_x - 0.25,
                    y - 0.25,
                    aisle_center_x + 0.25,
                    y + 0.25,
                    "ROC4T-MEP-HVAC",
                    4,
                    18,
                )
            )
            operations.append(_text(aisle_center_x + 0.35, y - 0.06, f"Ceiling grille {bay}"))
            y += 2.4
            bay += 1

    # Photo markers help trace CAD assumptions back to field photos.
    for index in range(request.photo_markers):
        y = 0.5 + index * max(1.0, (length - 1.0) / max(1, request.photo_markers - 1))
        operations.append(_text(width + 0.25, y, f"PHOTO-{index + 1}"))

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
                "end": [-0.45, length],
                "text_position": [-0.85, round(length / 2, 2)],
                "layer": "ROC4T-DIMS",
                "color": 1,
            },
        ]
    )

    return {
        "success": True,
        "metadata": {
            "project_id": request.project_id,
            "room_length_m": round(length, 2),
            "room_width_m": round(width, 2),
            "area_m2": round(length * width, 2),
            "aisle_width_m": request.aisle_width_m,
            "left_run_depth_m": request.left_run_depth_m,
            "right_run_depth_m": request.right_run_depth_m,
            "floor_drains": request.floor_drains,
            "ceiling_grid": request.ceiling_grid,
            "photo_markers": request.photo_markers,
        },
        "zones": [
            {"name": "left_equipment_run", "x": 0.0, "y": 0.0, "width": left_depth, "depth": length},
            {
                "name": "central_aisle",
                "x": round(aisle_x1, 2),
                "y": 0.0,
                "width": round(aisle_x2 - aisle_x1, 2),
                "depth": length,
            },
            {
                "name": "right_prep_run",
                "x": round(width - right_depth, 2),
                "y": 0.0,
                "width": right_depth,
                "depth": length,
            },
        ],
        "operations": operations,
    }
