# Roc4Design AutoCAD MCP Server

Enterprise-grade MCP server for controlling AutoCAD through Claude Desktop, with **Roc4Design standards compliance** built-in.

> Forked and extended from [Porta048/AutoCad-MCP](https://github.com/Porta048/AutoCad-MCP)

## Features

- **11 drawing tools** — lines, circles, arcs, ellipses, rectangles, polylines, text, hatch, dimensions
- **Layer standards enforcement** — mandatory prefixes (`MEP_HVAC_`, `ARCH_`, `STR_`, etc.)
- **Block library** — insert standard MEP/structural/architectural blocks
- **Export** — DWG, DXF, PDF, DWF
- **Standards compliance checker** — audit drawings against Roc4Design rules
- **Natural language** — English and French command parsing
- **Multi-CAD support** — AutoCAD, GstarCAD, ZWCAD

## Requirements

- **Windows** (COM interface required)
- **Python 3.10+**
- **AutoCAD** / GstarCAD / ZWCAD

## Installation

```bash
git clone https://github.com/roc4design/roc4design-autocad-mcp.git
cd roc4design-autocad-mcp
pip install -e .
```

## Claude Desktop Configuration

Add to `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "roc4design-autocad": {
      "command": "roc4design-autocad-mcp"
    }
  }
}
```

## Usage

```bash
roc4design-autocad-mcp
```

## Tools (16 total)

| Tool | Description |
|------|-------------|
| `draw_line` | Line between two points |
| `draw_circle` | Circle (center + radius) |
| `draw_arc` | Arc with angles |
| `draw_ellipse` | Ellipse |
| `draw_rectangle` | Rectangle |
| `draw_polyline` | Polyline |
| `draw_text` | Text |
| `draw_hatch` | Pattern fill |
| `add_dimension` | Dimension |
| `save_drawing` | Save DWG |
| `process_command` | Natural language command |
| `plan_office_layout_2d` | Plan a standard office layout without drawing |
| `generate_office_layout_2d` | Generate a standard office layout in AutoCAD |
| `plan_kitchen_layout_2d` | Plan a measured commercial kitchen survey layout without drawing |
| `generate_kitchen_layout_2d` | Generate a measured commercial kitchen survey layout in AutoCAD |
| `validate_layer_name` | Check layer against Roc4Design standards |
| `list_standard_layers` | List all standard layers |
| `insert_block` | Insert standard block (valve, diffuser, etc.) |
| `export_drawing` | Export to DWG/DXF/PDF/DWF |
| `check_standards_compliance` | Audit drawing compliance |

## Roc4Design Layer Standards

All layers must use a discipline prefix:

| Prefix | Discipline | Example |
|--------|-----------|---------|
| `MEP_HVAC_` | Mechanical — HVAC | `MEP_HVAC_SUPPLY` |
| `MEP_PLUMBING_` | Plumbing | `MEP_PLUMBING_COLD_WATER` |
| `MEP_ELECTRICAL_` | Electrical | `MEP_ELECTRICAL_POWER` |
| `MEP_FIRE_` | Fire Protection | `MEP_FIRE_SPRINKLER` |
| `ARCH_` | Architecture | `ARCH_WALLS` |
| `STR_` | Structural | `STR_COLUMNS` |
| `CIV_` | Civil | `CIV_CONTOURS` |
| `GEN_` | General | `GEN_TITLE_BLOCK` |

## Configuration

Edit `config.json` to customize standards and output:

```json
{
  "server": {
    "name": "Roc4Design AutoCAD MCP Server",
    "version": "1.0.0"
  },
  "cad": {
    "type": "AUTOCAD",
    "startup_wait_time": 20,
    "command_delay": 0.5
  },
  "standards": {
    "enabled": true,
    "standards_path": "./standards",
    "block_library_path": "./blocks",
    "enforce_layer_prefixes": true,
    "allowed_layer_prefixes": [
      "MEP_HVAC_", "MEP_PLUMBING_", "MEP_ELECTRICAL_",
      "MEP_FIRE_", "ARCH_", "STR_", "CIV_", "GEN_", "0"
    ],
    "default_text_height": 2.5,
    "default_dim_style": "Roc4Design_Standard"
  },
  "output": {
    "directory": "./output",
    "default_filename": "drawing.dwg",
    "export_formats": ["dwg", "pdf", "dwf", "dxf"]
  }
}
```

## License

MIT
