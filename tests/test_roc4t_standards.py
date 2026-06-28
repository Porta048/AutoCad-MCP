from roc4design_autocad_mcp.config import Config
from roc4design_autocad_mcp.standards import ROC4T_STANDARD_LAYERS, validate_layer_name


def test_default_config_enforces_roc4t_layers() -> None:
    config = Config()

    assert config.standards.enforce_layer_prefixes is True
    assert config.standards.allowed_layer_prefixes == ["ROC4T-", "0"]


def test_layer_validation_accepts_roc4t_layers_without_autocad() -> None:
    result = validate_layer_name("ROC4T-WALL", ["ROC4T-", "0"])

    assert result["success"] is True
    assert result["valid"] is True


def test_layer_validation_rejects_legacy_discipline_prefixes() -> None:
    result = validate_layer_name("ARCH_WALLS", ["ROC4T-", "0"])

    assert result["success"] is False
    assert result["valid"] is False
    assert "ROC4T-WALL" in result["suggestions"]


def test_standard_layer_catalog_matches_phase_one_spec() -> None:
    assert len(ROC4T_STANDARD_LAYERS) == 11
    assert ROC4T_STANDARD_LAYERS["ROC4T-WALL"]["lineweight"] == "0.35mm"
    assert ROC4T_STANDARD_LAYERS["ROC4T-WALL-EXT"]["lineweight"] == "0.50mm"
    assert ROC4T_STANDARD_LAYERS["ROC4T-FURN"]["color"] == 6
