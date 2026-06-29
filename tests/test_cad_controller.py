from roc4design_autocad_mcp.cad_controller import cad_app_ids_for_type, validate_lineweight


def test_gcad_uses_registered_gstarcad_progid_candidates() -> None:
    candidates = cad_app_ids_for_type("GCAD")

    assert "Gcad.Application" in candidates
    assert "GStarCAD.Application" in candidates
    assert all("GCAD.Application" != candidate for candidate in candidates)


def test_unknown_cad_type_has_no_progid_candidates() -> None:
    assert cad_app_ids_for_type("UNKNOWN") == ()


def test_invalid_lineweight_falls_back_to_zero() -> None:
    assert validate_lineweight(123456) == 0
