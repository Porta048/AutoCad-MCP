"""Commercial kitchen existing-condition layout planning."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FT_TO_M = 0.3048
IN_TO_M = 0.0254


@dataclass
class KitchenLayoutRequest:
    """Measured inputs for a schematic commercial kitchen survey plan."""

    room_length_m: float
    room_width_m: float
    aisle_width_m: float = 1.2
    left_run_depth_m: float = 0.8
    right_run_depth_m: float = 0.75
    counter_height_m: float = 0.91
    counter_depth_m: float = 0.76
    hood_length_m: float = 1.8
    hood_depth_m: float = 0.9
    floor_tile_size_m: float = 0.305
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
    if request.counter_height_m <= 0:
        errors.append("counter_height_m must be positive")
    if request.counter_depth_m <= 0:
        errors.append("counter_depth_m must be positive")
    if request.hood_length_m <= 0 or request.hood_depth_m <= 0:
        errors.append("hood dimensions must be positive")
    if request.floor_tile_size_m <= 0:
        errors.append("floor_tile_size_m must be positive")
    if request.floor_drains < 0:
        errors.append("floor_drains must be non-negative")
    if request.photo_markers < 0:
        errors.append("photo_markers must be non-negative")

    required_width = request.left_run_depth_m + request.aisle_width_m + request.right_run_depth_m
    if required_width > request.room_width_m:
        errors.append(
            "left_run_depth_m + aisle_width_m + right_run_depth_m cannot exceed room_width_m"
        )
    if request.hood_length_m > request.room_width_m - 0.4:
        errors.append("hood_length_m must fit inside room_width_m with side clearance")
    if request.hood_depth_m > request.room_length_m:
        errors.append("hood_depth_m cannot exceed room_length_m")

    return errors


def high_end_kitchen_default_request(
    project_id: str = "ROC4T-KITCHEN-HIGH-END-001",
) -> KitchenLayoutRequest:
    """Return the measured defaults from the high-end commercial kitchen brief."""
    return KitchenLayoutRequest(
        room_width_m=round(35 * FT_TO_M, 2),
        room_length_m=round(45 * FT_TO_M, 2),
        aisle_width_m=round(4.5 * FT_TO_M, 2),
        left_run_depth_m=round(30 * IN_TO_M, 2),
        right_run_depth_m=round(30 * IN_TO_M, 2),
        counter_height_m=round(36 * IN_TO_M, 2),
        counter_depth_m=round(30 * IN_TO_M, 2),
        hood_length_m=round(15 * FT_TO_M, 2),
        hood_depth_m=round(4 * FT_TO_M, 2),
        floor_tile_size_m=round(12 * IN_TO_M, 3),
        project_id=project_id,
        has_extraction_hood=True,
        floor_drains=3,
        ceiling_grid=True,
        photo_markers=4,
        scale="1:50",
    )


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


def _equipment(
    tag: str,
    name: str,
    x: float,
    y: float,
    width: float,
    depth: float,
    height: float,
    notes: str,
) -> dict[str, Any]:
    return {
        "tag": tag,
        "name": name,
        "x": round(x, 2),
        "y": round(y, 2),
        "width_m": round(width, 2),
        "depth_m": round(depth, 2),
        "height_m": round(height, 2),
        "material": "brushed_stainless_steel",
        "notes": notes,
    }


def _fixture(
    tag: str,
    name: str,
    x: float,
    y: float,
    width: float,
    depth: float,
    height: float,
    material: str,
    kind: str,
) -> dict[str, Any]:
    return {
        "tag": tag,
        "name": name,
        "x": round(x, 2),
        "y": round(y, 2),
        "width_m": round(width, 2),
        "depth_m": round(depth, 2),
        "height_m": round(height, 2),
        "material": material,
        "kind": kind,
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
    island_depth = min(1.2, max(0.6, request.aisle_width_m * 0.6))
    island_width = min(2.4, max(1.5, width * 0.22))
    island_x1 = round((width - island_width) / 2, 2)
    island_x2 = round(island_x1 + island_width, 2)
    first_island_y = round(length * 0.34, 2)
    second_island_y = round(length * 0.58, 2)
    back_line_y1 = round(length - request.counter_depth_m, 2)
    hood_x1 = round(max(0.2, (width - request.hood_length_m) / 2), 2)
    hood_x2 = round(min(width - 0.2, hood_x1 + request.hood_length_m), 2)
    hood_y1 = round(max(0.2, length - request.hood_depth_m - 0.1), 2)
    hood_y2 = round(min(length - 0.05, hood_y1 + request.hood_depth_m), 2)

    if island_x1 < aisle_x1 or island_x2 > aisle_x2:
        return {"success": False, "errors": ["prep island width must fit inside central aisle"]}
    if second_island_y + island_depth >= back_line_y1:
        return {"success": False, "errors": ["prep islands must not overlap the back cooking line"]}

    fixtures = [
        _fixture(
            "FX-ISLAND-01",
            "Multi-tier prep island 1",
            island_x1,
            first_island_y,
            island_width,
            island_depth,
            request.counter_height_m,
            "brushed_stainless_steel",
            "prep_island",
        ),
        _fixture(
            "FX-ISLAND-02",
            "Multi-tier prep island 2",
            island_x1,
            second_island_y,
            island_width,
            island_depth,
            request.counter_height_m,
            "brushed_stainless_steel",
            "prep_island",
        ),
        _fixture(
            "EQ-SINK-01",
            "Commercial sink basin",
            width - right_depth + 0.08,
            round(length * 0.22, 2),
            right_depth - 0.16,
            0.65,
            0.08,
            "brushed_stainless_steel",
            "sink",
        ),
        _fixture(
            "EQ-SHELF-01",
            "Cold/dry storage shelving left",
            0.08,
            0.65,
            max(0.2, left_depth - 0.14),
            min(2.3, length * 0.18),
            2.0,
            "brushed_stainless_steel",
            "storage_shelving",
        ),
        _fixture(
            "EQ-SHELF-02",
            "Cold/dry storage shelving back",
            min(0.9, left_depth + 0.14),
            0.08,
            min(2.6, width * 0.24),
            0.62,
            2.0,
            "brushed_stainless_steel",
            "storage_shelving",
        ),
    ]

    operations: list[dict[str, Any]] = [
        _rect(0, 0, width, length, "ROC4T-WALL", 7, 50),
        _rect(0, 0, left_depth, length, "ROC4T-FURN", 6, 18),
        _rect(width - right_depth, 0, width, length, "ROC4T-FURN", 6, 18),
        _rect(0, back_line_y1, width, length, "ROC4T-FURN", 6, 18),
        _text(0.15, length + 0.45, f"{request.project_id} | Commercial kitchen survey | {request.scale}", "ROC4T-TITLE"),
        _text(aisle_center_x - 0.35, length / 2, f"Aisle {request.aisle_width_m}m"),
        _text(0.15, 0.25, "Cold/dry storage shelving"),
        _text(width - right_depth + 0.08, length * 0.42, "Warewashing station"),
    ]

    for item in fixtures:
        operations.append(
            _rect(
                item["x"],
                item["y"],
                item["x"] + item["width_m"],
                item["y"] + item["depth_m"],
                "ROC4T-FURN",
                6,
                18,
            )
        )
        operations.append(_text(item["x"], item["y"] + item["depth_m"] + 0.08, item["tag"]))

    # Cooking hood zone along the back cooking line from the kitchen brief.
    if request.has_extraction_hood:
        operations.extend(
            [
                _rect(hood_x1, hood_y1, hood_x2, hood_y2, "ROC4T-MEP-HVAC", 4, 25),
                _text(hood_x1, hood_y1 - 0.3, "15ft x 4ft stainless exhaust hood"),
            ]
        )

    equipment = [
        _equipment(
            "EQ-RANGE-01",
            "6-burner gas range",
            hood_x1,
            back_line_y1 + 0.05,
            0.9,
            request.counter_depth_m,
            request.counter_height_m,
            "Under main exhaust hood",
        ),
        _equipment(
            "EQ-RANGE-02",
            "6-burner gas range",
            hood_x1 + 1.0,
            back_line_y1 + 0.05,
            0.9,
            request.counter_depth_m,
            request.counter_height_m,
            "Under main exhaust hood",
        ),
        _equipment(
            "EQ-GRIDDLE-01",
            "Flat-top griddle",
            hood_x1 + 2.0,
            back_line_y1 + 0.05,
            1.0,
            request.counter_depth_m,
            request.counter_height_m,
            "Under main exhaust hood",
        ),
        _equipment(
            "EQ-COMBI-01",
            "Stacked combi oven with glass doors",
            min(width - 1.3, hood_x2 + 0.25),
            back_line_y1 + 0.05,
            1.0,
            request.counter_depth_m,
            1.8,
            "Adjacent to cooking line",
        ),
        _equipment(
            "EQ-DISH-01",
            "Heavy-duty hood-type dishwasher",
            width - right_depth,
            round(length * 0.38, 2),
            right_depth,
            1.1,
            1.6,
            "Dedicated warewashing station",
        ),
    ]

    for item in equipment:
        operations.append(
            _rect(
                item["x"],
                item["y"],
                item["x"] + item["width_m"],
                item["y"] + item["depth_m"],
                "ROC4T-FURN",
                6,
                18,
            )
        )
        operations.append(_text(item["x"], item["y"] + item["depth_m"] + 0.08, item["tag"]))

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
            "counter_height_m": request.counter_height_m,
            "counter_depth_m": request.counter_depth_m,
            "hood_length_m": request.hood_length_m,
            "hood_depth_m": request.hood_depth_m,
            "floor_tile_size_m": request.floor_tile_size_m,
            "materials": {
                "primary_metal": "brushed_stainless_steel",
                "floor": "12in_matte_gray_ceramic_tile_dark_grout",
                "walls": "white_and_light_gray_hygienic_panels",
            },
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
            {
                "name": "central_cooking_line",
                "x": 0.0,
                "y": back_line_y1,
                "width": width,
                "depth": request.counter_depth_m,
            },
            {
                "name": "prep_islands",
                "x": island_x1,
                "y": first_island_y,
                "width": island_width,
                "depth": round((second_island_y + island_depth) - first_island_y, 2),
            },
            {
                "name": "warewashing_station",
                "x": round(width - right_depth, 2),
                "y": round(length * 0.38, 2),
                "width": right_depth,
                "depth": 1.1,
            },
            {
                "name": "cold_dry_storage",
                "x": 0.0,
                "y": 0.0,
                "width": left_depth,
                "depth": round(length * 0.2, 2),
            },
        ],
        "equipment": equipment,
        "fixtures": fixtures,
        "review_3d": {
            "room_shell": {
                "width_m": round(width, 2),
                "length_m": round(length, 2),
                "assumed_height_m": 3.0,
            },
            "materials": ["brushed_stainless_steel", "matte_gray_ceramic_tile", "white_gray_wall_panels"],
            "asset_sources": ["Evermotion/Archmodels", "Chaos Cosmos", "Sketchfab", "Blender Market/Superhive"],
            "export_targets": ["DXF/DWG", "IFC", "glTF"],
        },
        "operations": operations,
    }


def kitchen_layout_to_viewer_spec(plan: dict[str, Any]) -> dict[str, Any]:
    """Convert a successful kitchen layout plan to the 3D viewer spec shape."""
    if not plan.get("success"):
        return {
            "success": False,
            "errors": plan.get("errors", ["Kitchen layout plan was not successful"]),
        }

    metadata = plan["metadata"]
    review_3d = plan["review_3d"]
    room_shell = review_3d["room_shell"]

    return {
        "success": True,
        "projectId": metadata["project_id"],
        "name": "High-End Commercial Kitchen",
        "dimensions": {
            "width": room_shell["width_m"],
            "depth": room_shell["length_m"],
            "height": room_shell["assumed_height_m"],
            "counterHeight": metadata["counter_height_m"],
            "counterDepth": metadata["counter_depth_m"],
            "aisleWidth": metadata["aisle_width_m"],
            "hoodLength": metadata["hood_length_m"],
            "hoodDepth": metadata["hood_depth_m"],
            "tileSize": metadata["floor_tile_size_m"],
        },
        "materials": {
            "floor": "12 in matte gray ceramic tile with dark grout",
            "wall": "white and light gray wall panels",
            "equipment": "brushed stainless steel",
            "hood": "stainless steel exhaust hood",
        },
        "zones": [zone["name"] for zone in plan["zones"]],
        "equipment": [
            {
                "id": item["tag"],
                "label": item["name"],
                "x": item["x"],
                "y": item["y"],
                "width": item["width_m"],
                "depth": item["depth_m"],
                "height": item["height_m"],
                "material": item["material"],
            }
            for item in plan["equipment"]
        ],
        "fixtures": [
            {
                "id": item["tag"],
                "label": item["name"],
                "kind": item["kind"],
                "x": item["x"],
                "y": item["y"],
                "width": item["width_m"],
                "depth": item["depth_m"],
                "height": item["height_m"],
                "material": item["material"],
            }
            for item in plan["fixtures"]
        ],
        "exportTargets": review_3d["export_targets"],
        "assetSources": review_3d["asset_sources"],
    }


def audit_kitchen_layout_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Audit a kitchen layout plan for the canonical coordination requirements."""
    if not plan.get("success"):
        return {
            "success": False,
            "issues": [{"severity": "error", "message": "Plan was not successful"}],
            "warnings": [],
        }

    required_layers = {
        "ROC4T-WALL",
        "ROC4T-FURN",
        "ROC4T-MEP-HVAC",
        "ROC4T-MEP-PLUMB",
        "ROC4T-DIMS",
    }
    required_zones = {
        "central_cooking_line",
        "prep_islands",
        "warewashing_station",
        "cold_dry_storage",
    }
    required_equipment = {
        "EQ-RANGE-01",
        "EQ-RANGE-02",
        "EQ-GRIDDLE-01",
        "EQ-COMBI-01",
        "EQ-DISH-01",
    }
    required_fixtures = {
        "FX-ISLAND-01",
        "FX-ISLAND-02",
        "EQ-SINK-01",
        "EQ-SHELF-01",
    }

    layers = {operation.get("layer") for operation in plan["operations"] if operation.get("layer")}
    zones = {zone["name"] for zone in plan["zones"]}
    equipment = {item["tag"] for item in plan["equipment"]}
    fixtures = {item["tag"] for item in plan["fixtures"]}

    issues = []
    for layer in sorted(required_layers - layers):
        issues.append({"severity": "error", "type": "missing_layer", "message": f"Missing layer {layer}"})
    for zone in sorted(required_zones - zones):
        issues.append({"severity": "error", "type": "missing_zone", "message": f"Missing zone {zone}"})
    for tag in sorted(required_equipment - equipment):
        issues.append({"severity": "error", "type": "missing_equipment", "message": f"Missing equipment {tag}"})
    for tag in sorted(required_fixtures - fixtures):
        issues.append({"severity": "error", "type": "missing_fixture", "message": f"Missing fixture {tag}"})

    metadata = plan["metadata"]
    warnings = []
    if metadata["hood_length_m"] > metadata["room_width_m"]:
        warnings.append({"severity": "warning", "type": "hood_width", "message": "Hood length exceeds room width"})
    if metadata["aisle_width_m"] < 1.22:
        warnings.append({"severity": "warning", "type": "aisle_width", "message": "Aisle width is below 4 ft"})

    return {
        "success": not issues,
        "issues": issues,
        "warnings": warnings,
        "summary": {
            "layers": sorted(layers),
            "zones": sorted(zones),
            "equipment": sorted(equipment),
            "fixtures": sorted(fixtures),
            "operation_count": len(plan["operations"]),
        },
    }
