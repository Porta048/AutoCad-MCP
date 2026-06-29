import importlib.util

import pytest

from roc4design_autocad_mcp.ifc_export import export_kitchen_plan_to_ifc, query_kitchen_ifc
from roc4design_autocad_mcp.kitchen_layout import high_end_kitchen_default_request, plan_kitchen_layout


@pytest.mark.skipif(importlib.util.find_spec("ifcopenshell") is None, reason="ifcopenshell not installed")
def test_export_and_query_high_end_kitchen_ifc(tmp_path) -> None:
    plan = plan_kitchen_layout(high_end_kitchen_default_request())
    output_path = tmp_path / "kitchen.ifc"

    export = export_kitchen_plan_to_ifc(plan, str(output_path))
    query_all = query_kitchen_ifc(str(output_path))
    query_equipment = query_kitchen_ifc(str(output_path), "equipment")

    assert export["success"] is True
    assert export["products"] == 17
    assert output_path.exists()
    assert query_all["success"] is True
    assert query_all["count"] == 17
    assert query_equipment["success"] is True
    assert query_equipment["count"] == 5
    assert {"EQ-RANGE-01", "EQ-RANGE-02", "EQ-GRIDDLE-01", "EQ-COMBI-01", "EQ-DISH-01"} <= {
        item["name"] for item in query_equipment["elements"]
    }

    import ifcopenshell
    import ifcopenshell.geom

    ifc_file = ifcopenshell.open(str(output_path))
    range_01 = next(p for p in ifc_file.by_type("IfcBuildingElementProxy") if p.Name == "EQ-RANGE-01")
    assert range_01.ObjectPlacement is not None
    assert range_01.Representation is not None

    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    shape = ifcopenshell.geom.create_shape(settings, range_01)
    verts = shape.geometry.verts
    xs, ys = verts[0::3], verts[1::3]
    range_01_plan = next(item for item in plan["equipment"] if item["tag"] == "EQ-RANGE-01")
    assert round(min(xs), 2) == range_01_plan["x"]
    assert round(min(ys), 2) == range_01_plan["y"]
    assert round(max(xs) - min(xs), 2) == range_01_plan["width_m"]
    assert round(max(ys) - min(ys), 2) == range_01_plan["depth_m"]


def test_query_kitchen_ifc_reports_missing_file(tmp_path) -> None:
    result = query_kitchen_ifc(str(tmp_path / "missing.ifc"))

    if importlib.util.find_spec("ifcopenshell") is None:
        assert result["success"] is False
        assert "ifcopenshell is not installed" in result["error"]
    else:
        assert result["success"] is False
        assert "does not exist" in result["error"]


def test_export_kitchen_ifc_rejects_failed_plan(tmp_path) -> None:
    result = export_kitchen_plan_to_ifc({"success": False}, str(tmp_path / "bad.ifc"))

    assert result["success"] is False
    assert "not successful" in result["error"]
