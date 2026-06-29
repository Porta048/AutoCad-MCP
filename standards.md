# Roc4Design AutoCAD Standards

## Overview

This document defines the Roc4Design standards for AutoCAD drawings managed through the MCP server. All automated drawing operations must comply with these standards to ensure consistency across projects and disciplines.

## 1. Layer Naming Convention

All layers must use a prefixed naming system. The prefix identifies the discipline and system.

### Allowed Prefixes

| Prefix | Discipline | Example |
|--------|-----------|---------|
| `MEP_HVAC_` | Mechanical - HVAC | `MEP_HVAC_DUCTwork` |
| `MEP_PLUMBING_` | Mechanical - Plumbing | `MEP_PLUMBING_COLD_WATER` |
| `MEP_ELECTRICAL_` | Electrical | `MEP_ELECTRICAL_POWER` |
| `MEP_FIRE_` | Fire Protection | `MEP_FIRE_SPRINKLER` |
| `ARCH_` | Architecture | `ARCH_WALLS` |
| `STR_` | Structural | `STR_COLUMNS` |
| `CIV_` | Civil | `CIV_CONTOURS` |
| `GEN_` | General | `GEN_TITLE_BLOCK` |
| `0` | AutoCAD default | `0` |

### Rules

1. **Prefix is mandatory** — All custom layers must start with one of the allowed prefixes.
2. **No raw layer names** — Layers like `Walls`, `Pipes`, or `Text` are not allowed.
3. **Alphanumeric only** — Use only letters, numbers, and underscores after the prefix.
4. **Max 50 characters** — Total layer name length must not exceed 50 characters.
5. **Case-insensitive** — AutoCAD handles layers case-insensitively, but Roc4Design uses UPPERCASE for consistency.

## 2. Color Standards

| Color Index | Usage |
|-------------|-------|
| 1 (Red) | MEP_HVAC — Hot / Supply |
| 2 (Yellow) | MEP_HVAC — Return / Exhaust |
| 3 (Green) | MEP_PLUMBING — Cold Water |
| 4 (Cyan) | MEP_PLUMBING — Hot Water |
| 5 (Blue) | MEP_ELECTRICAL |
| 6 (Magenta) | MEP_FIRE |
| 7 (White/Black) | General / Annotations |
| 8 (Gray) | Dimensions / Construction lines |
| 30 (Orange) | ARCH — Existing elements |
| 33 (Brown) | STR — Foundations |

## 3. Text Standards

| Element | Height (mm) | Style |
|---------|-------------|-------|
| Drawing title | 5.0 | `Roc4Design_Title` |
| Room labels | 3.5 | `Roc4Design_Label` |
| General text | 2.5 | `Roc4Design_Standard` |
| Dimensions | 2.5 | `Roc4Design_Dim` |
| Notes | 2.0 | `Roc4Design_Note` |

## 4. Dimension Standards

- **Style**: `Roc4Design_Standard`
- **Text height**: 2.5 mm
- **Arrow size**: 2.5 mm
- **Extension line offset**: 1.0 mm
- **Extension line extension**: 2.0 mm
- **Precision**: 0 mm for architectural, 0.0 mm for engineering

## 5. Line Weights

| Thickness | Use Case |
|-----------|----------|
| 0.18 mm | Hatching, fills |
| 0.25 mm | Hidden lines, center lines |
| 0.35 mm | Secondary elements, annotations |
| 0.50 mm | Primary elements, walls |
| 0.70 mm | Cut lines, bold outlines |
| 1.00 mm | Title block borders |

## 6. Block Library

Standard blocks are stored in the block library path (configurable, default: `./blocks`).

### MEP Blocks

| Block Name | Description |
|------------|-------------|
| `MEP_HVAC_DIFFUSER` | Ceiling diffuser |
| `MEP_HVAC_GRILLE` | Return grille |
| `MEP_HVAC_DAMPER` | Volume control damper |
| `MEP_PLUMBING_VALVE` | Gate valve |
| `MEP_PLUMBING_BALL_VALVE` | Ball valve |
| `MEP_PLUMBING_CHECK_VALVE` | Check valve |
| `MEP_ELECTRICAL_OUTLET` | Power outlet |
| `MEP_ELECTRICAL_SWITCH` | Light switch |
| `MEP_ELECTRICAL_PANEL` | Electrical panel |
| `MEP_FIRE_SPRINKLER` | Fire sprinkler head |
| `MEP_FIRE_HYDRANT` | Fire hydrant |

### Structural Blocks

| Block Name | Description |
|------------|-------------|
| `STR_COLUMN` | Concrete column |
| `STR_BEAM` | Steel beam |
| `STR_FOUNDATION` | Footing |

### Architectural Blocks

| Block Name | Description |
|------------|-------------|
| `ARCH_DOOR` | Standard door |
| `ARCH_WINDOW` | Standard window |
| `ARCH_STAIR` | Stair section |
| `ARCH_ELEVATOR` | Elevator shaft |

## 7. Export Standards

### PDF Export

- **Paper size**: A1 (default) or A0 for large plans
- **Scale**: 1:100 for general plans, 1:50 for details
- **Color**: Use plot styles (CTB), not RGB
- **Layers**: All layers visible by default, but check for frozen layers

### DWF Export

- **Format**: DWFx (compatible with Autodesk Design Review)
- **Quality**: High (2400 DPI)
- **Include**: Layer information, properties, and metadata

### DXF Export

- **Version**: AutoCAD 2018 (AC1032) or earlier for compatibility
- **Include**: All geometry, layers, blocks, and text

## 8. Drawing Templates (DWT)

Roc4Design provides standard templates with pre-configured:

- Layers (all allowed prefixes with default colors)
- Text styles (`Roc4Design_Title`, `Roc4Design_Label`, `Roc4Design_Standard`, `Roc4Design_Dim`, `Roc4Design_Note`)
- Dimension style (`Roc4Design_Standard`)
- Title block with project metadata fields
- Viewports and layout tabs

## 9. Compliance Checking

The MCP server provides a `check_standards_compliance` tool that audits a drawing for:

- Layer naming violations (non-prefixed layers)
- Color violations (layers not using standard colors)
- Text height violations (text outside standard heights)
- Missing title block information
- Orphaned layers (empty layers with no entities)
- Duplicate block definitions

## 10. Configuration

Standards settings are loaded from `config.json` or environment variables:

```json
{
  "standards": {
    "enabled": true,
    "standards_path": "./standards",
    "block_library_path": "./blocks",
    "enforce_layer_prefixes": true,
    "allowed_layer_prefixes": [
      "MEP_HVAC_",
      "MEP_PLUMBING_",
      "MEP_ELECTRICAL_",
      "MEP_FIRE_",
      "ARCH_",
      "STR_",
      "CIV_",
      "GEN_",
      "0"
    ],
    "default_text_height": 2.5,
    "default_dim_style": "Roc4Design_Standard"
  }
}
```

---

*Version: 1.0.0 | Roc4Design Engineering Team*
