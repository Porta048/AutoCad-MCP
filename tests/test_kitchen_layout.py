from roc4design_autocad_mcp.kitchen_layout import (
    KitchenLayoutRequest,
    audit_kitchen_layout_plan,
    high_end_kitchen_default_request,
    kitchen_layout_to_viewer_spec,
    plan_kitchen_layout,
)


def test_plan_commercial_kitchen_layout_from_measured_inputs() -> None:
    plan = plan_kitchen_layout(
        KitchenLayoutRequest(
            room_length_m=12.0,
            room_width_m=3.2,
            aisle_width_m=1.2,
            left_run_depth_m=0.8,
            right_run_depth_m=0.75,
            project_id="ROC4T-KITCHEN-001",
            floor_drains=2,
            photo_markers=2,
        )
    )

    assert plan["success"] is True
    assert plan["metadata"]["area_m2"] == 38.4
    assert plan["metadata"]["floor_drains"] == 2
    assert {
        "left_equipment_run",
        "central_aisle",
        "right_prep_run",
    } <= {zone["name"] for zone in plan["zones"]}
    assert any(operation.get("layer") == "ROC4T-MEP-HVAC" for operation in plan["operations"])
    assert any(operation.get("layer") == "ROC4T-MEP-PLUMB" for operation in plan["operations"])
    assert any("PHOTO-1" == operation.get("text") for operation in plan["operations"])


def test_plan_rejects_runs_that_do_not_fit_room_width() -> None:
    plan = plan_kitchen_layout(
        KitchenLayoutRequest(
            room_length_m=8.0,
            room_width_m=2.0,
            aisle_width_m=1.2,
            left_run_depth_m=0.8,
            right_run_depth_m=0.75,
        )
    )

    assert plan["success"] is False
    assert "cannot exceed room_width_m" in plan["errors"][0]


def test_plan_high_end_commercial_kitchen_brief() -> None:
    plan = plan_kitchen_layout(high_end_kitchen_default_request())

    assert plan["success"] is True
    assert plan["metadata"]["room_width_m"] == 10.67
    assert plan["metadata"]["room_length_m"] == 13.72
    assert plan["metadata"]["counter_height_m"] == 0.91
    assert plan["metadata"]["counter_depth_m"] == 0.76
    assert plan["metadata"]["hood_length_m"] == 4.57
    assert plan["metadata"]["hood_depth_m"] == 1.22
    assert plan["metadata"]["floor_tile_size_m"] == 0.305
    assert plan["metadata"]["materials"]["primary_metal"] == "brushed_stainless_steel"
    assert plan["metadata"]["materials"]["floor"] == "12in_matte_gray_ceramic_tile_dark_grout"

    equipment_tags = {item["tag"] for item in plan["equipment"]}
    assert {"EQ-RANGE-01", "EQ-RANGE-02", "EQ-GRIDDLE-01", "EQ-COMBI-01", "EQ-DISH-01"} <= equipment_tags

    fixture_tags = {item["tag"] for item in plan["fixtures"]}
    assert {"FX-ISLAND-01", "FX-ISLAND-02", "EQ-SINK-01", "EQ-SHELF-01"} <= fixture_tags
    island = next(item for item in plan["fixtures"] if item["tag"] == "FX-ISLAND-01")
    assert island["width_m"] == 2.35
    assert island["depth_m"] == 0.82

    zone_names = {zone["name"] for zone in plan["zones"]}
    assert {"central_cooking_line", "prep_islands", "warewashing_station", "cold_dry_storage"} <= zone_names

    assert plan["review_3d"]["room_shell"]["width_m"] == 10.67
    assert "IFC" in plan["review_3d"]["export_targets"]
    assert "glTF" in plan["review_3d"]["export_targets"]


def test_high_end_kitchen_viewer_spec_matches_plan() -> None:
    plan = plan_kitchen_layout(high_end_kitchen_default_request())
    spec = kitchen_layout_to_viewer_spec(plan)

    assert spec["success"] is True
    assert spec["projectId"] == "ROC4T-KITCHEN-HIGH-END-001"
    assert spec["dimensions"]["width"] == plan["metadata"]["room_width_m"]
    assert spec["dimensions"]["depth"] == plan["metadata"]["room_length_m"]
    assert spec["dimensions"]["counterHeight"] == 0.91
    assert spec["dimensions"]["counterDepth"] == 0.76
    assert spec["materials"]["equipment"] == "brushed stainless steel"
    assert "central_cooking_line" in spec["zones"]
    assert "IFC" in spec["exportTargets"]
    assert "glTF" in spec["exportTargets"]

    equipment_ids = {item["id"] for item in spec["equipment"]}
    assert {"EQ-RANGE-01", "EQ-RANGE-02", "EQ-GRIDDLE-01", "EQ-COMBI-01", "EQ-DISH-01"} <= equipment_ids

    fixture_ids = {item["id"] for item in spec["fixtures"]}
    assert {"FX-ISLAND-01", "FX-ISLAND-02", "EQ-SINK-01", "EQ-SHELF-01"} <= fixture_ids
    island = next(item for item in spec["fixtures"] if item["id"] == "FX-ISLAND-01")
    assert island["width"] == 2.35
    assert island["depth"] == 0.82


def test_plan_rejects_hood_that_does_not_fit_width() -> None:
    plan = plan_kitchen_layout(
        KitchenLayoutRequest(
            room_length_m=8.0,
            room_width_m=4.0,
            aisle_width_m=1.2,
            left_run_depth_m=0.7,
            right_run_depth_m=0.7,
            hood_length_m=3.8,
        )
    )

    assert plan["success"] is False
    assert "hood_length_m must fit" in plan["errors"][0]


def test_audit_high_end_kitchen_layout_plan() -> None:
    plan = plan_kitchen_layout(high_end_kitchen_default_request())
    audit = audit_kitchen_layout_plan(plan)

    assert audit["success"] is True
    assert audit["issues"] == []
    assert audit["summary"]["operation_count"] == len(plan["operations"])
    assert "ROC4T-WALL" in audit["summary"]["layers"]
    assert "EQ-SINK-01" in audit["summary"]["fixtures"]
