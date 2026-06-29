import ezdxf
import pytest

from roc4design_autocad_mcp.dxf_export import _signed_offset, write_operations_to_dxf


def test_rectangle_becomes_closed_polyline(tmp_path) -> None:
    operations = [
        {
            "tool": "draw_rectangle",
            "corner1": [0.0, 0.0],
            "corner2": [2.0, 1.0],
            "layer": "ROC4T-WALL",
            "color": 7,
            "lineweight": 50,
        }
    ]
    output_path = tmp_path / "rect.dxf"

    result = write_operations_to_dxf(operations, str(output_path))

    assert result["success"] is True
    assert result["operations_executed"] == 1
    assert not result["failures"]

    doc = ezdxf.readfile(str(output_path))
    msp = doc.modelspace()
    entities = list(msp)
    assert len(entities) == 1

    polyline = entities[0]
    assert polyline.dxftype() == "LWPOLYLINE"
    assert polyline.closed is True
    assert polyline.dxf.layer == "ROC4T-WALL"
    assert polyline.dxf.color == 7
    assert set(polyline.get_points("xy")) == {(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)}

    assert "ROC4T-WALL" in {layer.dxf.name for layer in doc.layers}


def test_text_entity_has_correct_insert_point_and_value(tmp_path) -> None:
    operations = [
        {
            "tool": "draw_text",
            "position": [1.5, 2.5],
            "text": "EQ-RANGE-01",
            "height": 0.22,
            "layer": "ROC4T-TEXT",
            "color": 2,
        }
    ]
    output_path = tmp_path / "text.dxf"

    result = write_operations_to_dxf(operations, str(output_path))
    assert result["success"] is True

    doc = ezdxf.readfile(str(output_path))
    text_entity = next(iter(doc.modelspace()))
    assert text_entity.dxftype() == "TEXT"
    assert text_entity.dxf.text == "EQ-RANGE-01"
    assert tuple(text_entity.dxf.insert)[:2] == (1.5, 2.5)
    assert text_entity.dxf.height == 0.22
    assert text_entity.dxf.layer == "ROC4T-TEXT"


def test_dimension_becomes_real_aligned_dimension(tmp_path) -> None:
    operations = [
        {
            "tool": "add_dimension",
            "start": [0.0, -0.45],
            "end": [10.0, -0.45],
            "text_position": [5.0, -0.85],
            "layer": "ROC4T-DIMS",
            "color": 1,
        }
    ]
    output_path = tmp_path / "dim.dxf"

    result = write_operations_to_dxf(operations, str(output_path))
    assert result["success"] is True

    doc = ezdxf.readfile(str(output_path))
    dim_entities = [e for e in doc.modelspace() if e.dxftype() == "DIMENSION"]
    assert len(dim_entities) == 1
    assert dim_entities[0].dxf.layer == "ROC4T-DIMS"
    assert dim_entities[0].get_measurement() == pytest.approx(10.0)
    # An aligned dimension renders a virtual block with the actual line/text geometry (MTEXT, not TEXT).
    block = doc.blocks[dim_entities[0].dxf.geometry]
    assert any(e.dxftype() == "MTEXT" for e in block)


def test_signed_offset_matches_perpendicular_distance() -> None:
    # Horizontal line along X; a point below it should have a negative offset.
    distance = _signed_offset((0.0, -0.45), (10.0, -0.45), (5.0, -0.85))
    assert distance == pytest.approx(-0.4)


def test_unsupported_operation_is_reported_as_failure_without_aborting(tmp_path) -> None:
    operations = [
        {"tool": "draw_circle", "center": [0, 0], "radius": 1},
        {"tool": "draw_text", "position": [0, 0], "text": "after-failure", "layer": "ROC4T-TEXT"},
    ]
    output_path = tmp_path / "mixed.dxf"

    result = write_operations_to_dxf(operations, str(output_path))

    assert result["success"] is False
    assert result["operations_planned"] == 2
    assert result["operations_executed"] == 2
    assert len(result["failures"]) == 1
    assert "draw_circle" in result["failures"][0]["operation"]["tool"]

    # The DXF is still written, and the operation after the failure still ran.
    doc = ezdxf.readfile(str(output_path))
    texts = [e for e in doc.modelspace() if e.dxftype() == "TEXT"]
    assert texts[0].dxf.text == "after-failure"


def test_round_trip_preserves_entity_and_layer_count(tmp_path) -> None:
    operations = [
        {"tool": "draw_rectangle", "corner1": [0, 0], "corner2": [1, 1], "layer": "ROC4T-WALL", "color": 7},
        {"tool": "draw_rectangle", "corner1": [2, 2], "corner2": [3, 3], "layer": "ROC4T-FURN", "color": 6},
        {"tool": "draw_text", "position": [0, 0], "text": "tag", "layer": "ROC4T-TEXT", "color": 2},
    ]
    output_path = tmp_path / "roundtrip.dxf"

    result = write_operations_to_dxf(operations, str(output_path))
    assert result["success"] is True

    doc = ezdxf.readfile(str(output_path))
    msp = doc.modelspace()
    assert len(msp) == 3
    named_layers = {layer.dxf.name for layer in doc.layers}
    assert {"ROC4T-WALL", "ROC4T-FURN", "ROC4T-TEXT"} <= named_layers
