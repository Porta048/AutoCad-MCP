from roc4design_autocad_mcp.kitchen_layout import KitchenLayoutRequest, plan_kitchen_layout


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
    assert {zone["name"] for zone in plan["zones"]} == {
        "left_equipment_run",
        "central_aisle",
        "right_prep_run",
    }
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
