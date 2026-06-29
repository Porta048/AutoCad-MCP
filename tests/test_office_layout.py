from roc4design_autocad_mcp.office_layout import OfficeLayoutRequest, plan_office_layout


def test_plan_standard_small_office_layout() -> None:
    plan = plan_office_layout(
        OfficeLayoutRequest(
            total_area_m2=50,
            occupancy=4,
            room_types=["open_office", "meeting_room"],
            project_id="ROC4T-001",
            window_wall="north",
        )
    )

    assert plan["success"] is True
    assert plan["metadata"]["project_id"] == "ROC4T-001"
    assert plan["metadata"]["workstation_count"] == 4
    assert abs(plan["metadata"]["actual_area_m2"] - 50.0) <= 1.0
    assert {room["name"] for room in plan["rooms"]} == {"open_office", "meeting_room"}
    assert all(
        operation.get("layer", "ROC4T-").startswith("ROC4T-")
        for operation in plan["operations"]
        if "layer" in operation
    )


def test_plan_adds_wc_when_accessibility_requires_it() -> None:
    plan = plan_office_layout(
        OfficeLayoutRequest(
            total_area_m2=80,
            occupancy=8,
            room_types=["open_office", "meeting_room", "kitchenette"],
        )
    )

    assert plan["success"] is True
    assert "wc" in {room["name"] for room in plan["rooms"]}


def test_plan_rejects_unrealistic_density() -> None:
    plan = plan_office_layout(
        OfficeLayoutRequest(
            total_area_m2=20,
            occupancy=10,
            room_types=["open_office"],
        )
    )

    assert plan["success"] is False
    assert "density is too high" in plan["errors"][0]
