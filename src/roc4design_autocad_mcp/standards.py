"""Roc4Design CAD standards used by the AutoCAD MCP server."""

from __future__ import annotations

from typing import Any

ROC4T_STANDARD_LAYERS: dict[str, dict[str, Any]] = {
    "ROC4T-WALL": {
        "color": 7,
        "linetype": "Continuous",
        "lineweight": "0.35mm",
        "description": "All walls",
    },
    "ROC4T-WALL-EXT": {
        "color": 7,
        "linetype": "Continuous",
        "lineweight": "0.50mm",
        "description": "External walls",
    },
    "ROC4T-PARTITION": {
        "color": 4,
        "linetype": "Continuous",
        "lineweight": "0.25mm",
        "description": "Internal partitions",
    },
    "ROC4T-DOOR": {
        "color": 3,
        "linetype": "Continuous",
        "lineweight": "0.25mm",
        "description": "Door swings and frames",
    },
    "ROC4T-WINDOW": {
        "color": 3,
        "linetype": "Continuous",
        "lineweight": "0.25mm",
        "description": "Windows",
    },
    "ROC4T-FURN": {
        "color": 6,
        "linetype": "Continuous",
        "lineweight": "0.18mm",
        "description": "Furniture blocks",
    },
    "ROC4T-DIMS": {
        "color": 1,
        "linetype": "Continuous",
        "lineweight": "0.18mm",
        "description": "Dimensions",
    },
    "ROC4T-TEXT": {
        "color": 2,
        "linetype": "Continuous",
        "lineweight": "0.18mm",
        "description": "Labels and notes",
    },
    "ROC4T-HATCH": {
        "color": 8,
        "linetype": "Continuous",
        "lineweight": "0.18mm",
        "description": "Floor material hatches",
    },
    "ROC4T-TITLE": {
        "color": 7,
        "linetype": "Continuous",
        "lineweight": "0.35mm",
        "description": "Title block content",
    },
    "0": {
        "color": 7,
        "linetype": "Continuous",
        "lineweight": "Default",
        "description": "AutoCAD default layer",
    },
}

LAYER_SUGGESTIONS = ["ROC4T-WALL", "ROC4T-PARTITION", "ROC4T-FURN", "ROC4T-TEXT"]


def validate_layer_name(
    layer_name: str,
    allowed_prefixes: list[str],
    enforce_prefixes: bool = True,
) -> dict[str, Any]:
    """Validate a layer name against Roc4Design layer naming rules."""
    if not enforce_prefixes:
        return {"success": True, "valid": True, "message": "Layer prefix enforcement disabled"}

    if not layer_name:
        return {"success": True, "valid": True, "message": "No layer specified, will use current layer"}

    layer_upper = layer_name.upper()
    if any(layer_upper == prefix or layer_upper.startswith(prefix) for prefix in allowed_prefixes):
        return {"success": True, "valid": True, "layer": layer_name}

    return {
        "success": False,
        "valid": False,
        "error": f"Layer '{layer_name}' does not match allowed prefixes: {allowed_prefixes}",
        "suggestions": LAYER_SUGGESTIONS,
    }
