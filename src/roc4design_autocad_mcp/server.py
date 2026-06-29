"""
AutoCAD MCP Server.

Model Context Protocol server for controlling AutoCAD through Claude Desktop.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    GetPromptResult,
    Prompt,
    PromptArgument,
    PromptMessage,
    Resource,
    TextContent,
    Tool,
)

from roc4design_autocad_mcp.cad_controller import CADController, _ensure_3d_point
from roc4design_autocad_mcp.config import load_config
from roc4design_autocad_mcp.dxf_export import write_operations_to_dxf
from roc4design_autocad_mcp.ifc_export import export_kitchen_plan_to_ifc, query_kitchen_ifc
from roc4design_autocad_mcp.kitchen_layout import (
    KitchenLayoutRequest,
    audit_kitchen_layout_plan,
    high_end_kitchen_default_request,
    kitchen_layout_to_viewer_spec,
    plan_kitchen_layout,
)
from roc4design_autocad_mcp.nlp_processor import NLPProcessor
from roc4design_autocad_mcp.office_layout import OfficeLayoutRequest, plan_office_layout
from roc4design_autocad_mcp.standards import ROC4T_STANDARD_LAYERS, validate_layer_name

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr),
        logging.FileHandler("roc4design_autocad_mcp.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


@dataclass
class DrawingState:
    """Current state of the CAD drawing."""

    entities: list[dict[str, Any]] = field(default_factory=list)
    current_layer: str = "0"
    last_command: str = ""
    last_result: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "entities": self.entities,
            "current_layer": self.current_layer,
            "last_command": self.last_command,
            "last_result": self.last_result,
            "entity_count": len(self.entities),
        }

    def add_entity(self, entity: dict[str, Any]) -> None:
        """Add an entity to the drawing state."""
        self.entities.append(entity)


class CADService:
    """High-level service for CAD operations."""

    def __init__(self) -> None:
        """Initialize CAD service."""
        self.config = load_config()
        self.controller = CADController(self.config.cad)
        self.nlp = NLPProcessor()
        self.state = DrawingState()
        self._initialized = False

    def ensure_initialized(self) -> bool:
        """Ensure CAD is initialized."""
        if self._initialized and self.controller.is_running():
            return True

        logger.info("Initializing CAD connection...")
        if self.controller.start():
            self._initialized = True
            return True

        logger.error("Failed to initialize CAD")
        return False

    def draw_line(
        self,
        start: list[float],
        end: list[float],
        layer: str | None = None,
        color: int | None = None,
        lineweight: int | None = None,
    ) -> dict[str, Any]:
        """Draw a line."""
        if len(start) < 2 or len(end) < 2:
            return {"success": False, "error": "Coordinates must have at least 2 values"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.draw_line(
            tuple(start), tuple(end), layer, color, lineweight
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_line({start}, {end})"
            self.state.last_result = "success"
        return result

    def draw_circle(
        self,
        center: list[float],
        radius: float,
        layer: str | None = None,
        color: int | None = None,
        lineweight: int | None = None,
    ) -> dict[str, Any]:
        """Draw a circle."""
        if len(center) < 2:
            return {"success": False, "error": "Center must have at least 2 coordinates"}
        
        if radius <= 0:
            return {"success": False, "error": "Radius must be positive"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.draw_circle(
            tuple(center), radius, layer, color, lineweight
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_circle({center}, {radius})"
            self.state.last_result = "success"
        return result

    def draw_arc(
        self,
        center: list[float],
        radius: float,
        start_angle: float,
        end_angle: float,
        layer: str | None = None,
        color: int | None = None,
        lineweight: int | None = None,
    ) -> dict[str, Any]:
        """Draw an arc."""
        if len(center) < 2:
            return {"success": False, "error": "Center must have at least 2 coordinates"}
        
        if radius <= 0:
            return {"success": False, "error": "Radius must be positive"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.draw_arc(
            tuple(center), radius, start_angle, end_angle, layer, color, lineweight
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_arc({center}, {radius}, {start_angle}, {end_angle})"
            self.state.last_result = "success"
        return result

    def draw_ellipse(
        self,
        center: list[float],
        major_axis: float,
        minor_axis: float,
        rotation: float = 0.0,
        layer: str | None = None,
        color: int | None = None,
        lineweight: int | None = None,
    ) -> dict[str, Any]:
        """Draw an ellipse."""
        if len(center) < 2:
            return {"success": False, "error": "Center must have at least 2 coordinates"}
        
        if major_axis <= 0:
            return {"success": False, "error": "Major axis must be positive"}
        
        if minor_axis < 0:
            return {"success": False, "error": "Minor axis must be non-negative"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.draw_ellipse(
            tuple(center), major_axis, minor_axis, rotation, layer, color, lineweight
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_ellipse({center}, {major_axis}, {minor_axis})"
            self.state.last_result = "success"
        return result

    def draw_polyline(
        self,
        points: list[list[float]],
        closed: bool = False,
        layer: str | None = None,
        color: int | None = None,
        lineweight: int | None = None,
    ) -> dict[str, Any]:
        """Draw a polyline."""
        if len(points) < 2:
            return {"success": False, "error": "Polyline requires at least 2 points"}
        
        for i, pt in enumerate(points):
            if len(pt) < 2:
                return {"success": False, "error": f"Point {i} must have at least 2 coordinates"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        tuple_points = [tuple(p) for p in points]
        result = self.controller.draw_polyline(
            tuple_points, closed, layer, color, lineweight
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_polyline({len(points)} points, closed={closed})"
            self.state.last_result = "success"
        return result

    def draw_rectangle(
        self,
        corner1: list[float],
        corner2: list[float],
        layer: str | None = None,
        color: int | None = None,
        lineweight: int | None = None,
    ) -> dict[str, Any]:
        """Draw a rectangle."""
        if len(corner1) < 2 or len(corner2) < 2:
            return {"success": False, "error": "Corners must have at least 2 coordinates"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.draw_rectangle(
            tuple(corner1), tuple(corner2), layer, color, lineweight
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_rectangle({corner1}, {corner2})"
            self.state.last_result = "success"
        return result

    def draw_text(
        self,
        position: list[float],
        text: str,
        height: float = 2.5,
        rotation: float = 0.0,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        """Draw text."""
        if len(position) < 2:
            return {"success": False, "error": "Position must have at least 2 coordinates"}
        
        if not text:
            return {"success": False, "error": "Text cannot be empty"}
        
        if height <= 0:
            return {"success": False, "error": "Height must be positive"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.draw_text(
            tuple(position), text, height, rotation, layer, color
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_text('{text}')"
            self.state.last_result = "success"
        return result

    def draw_hatch(
        self,
        boundary_points: list[list[float]],
        pattern_name: str = "SOLID",
        pattern_scale: float = 1.0,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        """Draw a hatch pattern."""
        if len(boundary_points) < 3:
            return {"success": False, "error": "Hatch requires at least 3 boundary points"}
        
        for i, pt in enumerate(boundary_points):
            if len(pt) < 2:
                return {"success": False, "error": f"Point {i} must have at least 2 coordinates"}
        
        if not pattern_name:
            return {"success": False, "error": "Pattern name cannot be empty"}
        
        if pattern_scale <= 0:
            return {"success": False, "error": "Pattern scale must be positive"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        tuple_points = [tuple(p) for p in boundary_points]
        result = self.controller.draw_hatch(
            tuple_points, pattern_name, pattern_scale, layer, color
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"draw_hatch(pattern={pattern_name})"
            self.state.last_result = "success"
        return result

    def add_dimension(
        self,
        start: list[float],
        end: list[float],
        text_position: list[float],
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        """Add a linear dimension."""
        if len(start) < 2 or len(end) < 2 or len(text_position) < 2:
            return {"success": False, "error": "All points must have at least 2 coordinates"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        if color is not None and (color < 0 or color > 255):
            return {"success": False, "error": "Color must be between 0 and 255"}

        result = self.controller.add_dimension(
            tuple(start), tuple(end), tuple(text_position), layer, color
        )
        if result["success"]:
            self.state.add_entity(result)
            self.state.last_command = f"add_dimension({start}, {end})"
            self.state.last_result = "success"
        return result

    def save_drawing(self, file_path: str) -> dict[str, Any]:
        """Save the drawing."""
        if not file_path:
            return {"success": False, "error": "File path cannot be empty"}
        
        if not file_path.strip():
            return {"success": False, "error": "File path cannot be whitespace"}
        
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        result = self.controller.save_drawing(file_path)
        if result["success"]:
            self.state.last_command = f"save_drawing('{file_path}')"
            self.state.last_result = "success"
        return result

    def list_entities(self, layer: str | None = None, entity_type: str | None = None) -> dict[str, Any]:
        """List entities recorded by this service session."""
        entities = []
        for index, entity in enumerate(self.state.entities):
            if layer and entity.get("layer") != layer:
                continue
            if entity_type and entity.get("type") != entity_type:
                continue
            entities.append({"index": index, **entity})

        return {
            "success": True,
            "count": len(entities),
            "entities": entities,
        }

    def get_entity_properties(self, index: int) -> dict[str, Any]:
        """Return one recorded entity by service-session index."""
        if index < 0 or index >= len(self.state.entities):
            return {
                "success": False,
                "error": f"Entity index {index} is out of range",
                "entity_count": len(self.state.entities),
            }

        return {
            "success": True,
            "index": index,
            "entity": self.state.entities[index],
        }

    def process_natural_language(self, command: str) -> dict[str, Any]:
        """Process a natural language command."""
        parsed = self.nlp.parse_command(command)
        self.state.last_command = command

        if not parsed.shape:
            return {
                "success": False,
                "error": f"Could not understand command: {command}",
                "parsed": {
                    "action": parsed.action,
                    "confidence": parsed.confidence,
                },
            }

        # Map shape to service method
        method_map = {
            "line": self._execute_line,
            "circle": self._execute_circle,
            "arc": self._execute_arc,
            "ellipse": self._execute_ellipse,
            "rectangle": self._execute_rectangle,
            "polyline": self._execute_polyline,
            "text": self._execute_text,
            "hatch": self._execute_hatch,
            "dimension": self._execute_dimension,
        }

        handler = method_map.get(parsed.shape)
        if handler:
            return handler(parsed.parameters)

        return {
            "success": False,
            "error": f"Unsupported shape: {parsed.shape}",
        }

    def _execute_line(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.draw_line(
            list(params.get("start", [0, 0])),
            list(params.get("end", [100, 100])),
            color=params.get("color"),
        )

    def _execute_circle(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.draw_circle(
            list(params.get("center", [0, 0])),
            params.get("radius", 50),
            color=params.get("color"),
        )

    def _execute_arc(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.draw_arc(
            list(params.get("center", [0, 0])),
            params.get("radius", 50),
            params.get("start_angle", 0),
            params.get("end_angle", 90),
            color=params.get("color"),
        )

    def _execute_ellipse(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.draw_ellipse(
            list(params.get("center", [0, 0])),
            params.get("major_axis", 100),
            params.get("minor_axis", 50),
            params.get("rotation", 0),
            color=params.get("color"),
        )

    def _execute_rectangle(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.draw_rectangle(
            list(params.get("corner1", [0, 0])),
            list(params.get("corner2", [100, 100])),
            color=params.get("color"),
        )

    def _execute_polyline(self, params: dict[str, Any]) -> dict[str, Any]:
        points = params.get("points", [[0, 0], [50, 50], [100, 0]])
        return self.draw_polyline(
            [list(p) for p in points],
            params.get("closed", False),
            color=params.get("color"),
        )

    def _execute_text(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.draw_text(
            list(params.get("position", [0, 0])),
            params.get("text", "Text"),
            params.get("height", 2.5),
            params.get("rotation", 0),
            color=params.get("color"),
        )

    def _execute_hatch(self, params: dict[str, Any]) -> dict[str, Any]:
        points = params.get("boundary_points", [[0, 0], [100, 0], [100, 100], [0, 100]])
        return self.draw_hatch(
            [list(p) for p in points],
            params.get("pattern_name", "SOLID"),
            params.get("pattern_scale", 1.0),
            color=params.get("color"),
        )

    def _execute_dimension(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.add_dimension(
            list(params.get("start", [0, 0])),
            list(params.get("end", [100, 0])),
            list(params.get("text_position", [50, 10])),
            color=params.get("color"),
        )

    def _validate_layer_name(self, layer_name: str) -> dict[str, Any]:
        """Validate a layer name against Roc4Design standards."""
        return validate_layer_name(
            layer_name,
            self.config.standards.allowed_layer_prefixes,
            self.config.standards.enforce_layer_prefixes,
        )

    def validate_layer_name(self, layer_name: str) -> dict[str, Any]:
        """Validate a layer name against Roc4Design standards."""
        return self._validate_layer_name(layer_name)

    def list_standard_layers(self) -> dict[str, Any]:
        """List all Roc4Design standard layers with their colors."""
        return {
            "success": True,
            "layers": ROC4T_STANDARD_LAYERS,
            "count": len(ROC4T_STANDARD_LAYERS),
            "prefixes": self.config.standards.allowed_layer_prefixes,
        }

    def insert_block(self, block_name: str, position: list[float], scale: float = 1.0, rotation: float = 0.0, layer: str | None = None) -> dict[str, Any]:
        """Insert a block from the Roc4Design block library."""
        if len(position) < 2:
            return {"success": False, "error": "Position must have at least 2 coordinates"}

        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        # Validate layer if provided
        if layer:
            validation = self._validate_layer_name(layer)
            if not validation["valid"]:
                return validation

        try:
            import math

            # Check if block exists in drawing
            doc = self.controller.doc
            model_space = self.controller.model_space
            if doc is None or model_space is None:
                return {"success": False, "error": "CAD not initialized"}

            blocks = doc.Blocks
            block_ref = None
            for i in range(blocks.Count):
                if blocks.Item(i).Name.upper() == block_name.upper():
                    block_ref = blocks.Item(i)
                    break

            if not block_ref:
                # Try to load from block library path
                lib_path = Path(self.config.standards.block_library_path) / f"{block_name}.dwg"
                if lib_path.exists():
                    # Insert block from external file using WBLOCK/INSERT
                    doc.SendCommand(f"-INSERT {lib_path} {position[0]},{position[1]} {scale} {rotation} \n")
                    return {
                        "success": True,
                        "type": "block_insert",
                        "block_name": block_name,
                        "position": position,
                        "scale": scale,
                        "rotation": rotation,
                        "source": str(lib_path),
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Block '{block_name}' not found in drawing or library",
                        "library_path": str(lib_path),
                    }

            # Insert block using COM
            position_3d = _ensure_3d_point(tuple(position))
            import win32com.client
            import pythoncom
            position_var = win32com.client.VARIANT(
                pythoncom.VT_ARRAY | pythoncom.VT_R8,
                list(position_3d)
            )
            insert = model_space.InsertBlock(position_var, block_name, scale, scale, scale, math.radians(rotation))
            if layer:
                insert.Layer = layer
            self.controller.refresh_view()
            return {
                "success": True,
                "type": "block_insert",
                "block_name": block_name,
                "position": position_3d,
                "scale": scale,
                "rotation": rotation,
            }
        except Exception as e:
            logger.error("Failed to insert block: %s", e)
            return {"success": False, "error": str(e)}

    def export_drawing(self, file_path: str, format: str = "dwg") -> dict[str, Any]:
        """Export the drawing to a specified format."""
        if not file_path:
            return {"success": False, "error": "File path cannot be empty"}

        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        format = format.upper()
        allowed = [f.upper() for f in self.config.output.export_formats]
        if format not in allowed:
            return {"success": False, "error": f"Format '{format}' not allowed. Allowed: {allowed}"}

        try:
            from pathlib import Path
            path = Path(file_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            if format == "DWG":
                self.controller.doc.SaveAs(str(path.absolute()))
                return {"success": True, "format": "DWG", "file_path": str(path.absolute())}
            elif format == "DXF":
                self.controller.doc.SaveAs(str(path.absolute()), 12)  # 12 = DXF format
                return {"success": True, "format": "DXF", "file_path": str(path.absolute())}
            elif format == "PDF":
                # Use AutoCAD plot to PDF
                layout = self.controller.doc.ActiveLayout
                old_plotter = layout.ConfigName
                layout.ConfigName = "DWG To PDF.pc3"
                layout.PlotWithLineweights = True
                layout.PlotViewportBorders = False
                self.controller.doc.Plot.PlotToFile(str(path.absolute()), "DWG To PDF.pc3")
                layout.ConfigName = old_plotter
                return {"success": True, "format": "PDF", "file_path": str(path.absolute())}
            elif format == "DWF":
                layout = self.controller.doc.ActiveLayout
                old_plotter = layout.ConfigName
                layout.ConfigName = "DWFx ePlot (XPS compatible).pc3"
                self.controller.doc.Plot.PlotToFile(str(path.absolute()), "DWFx ePlot (XPS compatible).pc3")
                layout.ConfigName = old_plotter
                return {"success": True, "format": "DWF", "file_path": str(path.absolute())}
            else:
                return {"success": False, "error": f"Export format '{format}' not yet implemented"}
        except Exception as e:
            logger.error("Failed to export drawing: %s", e)
            return {"success": False, "error": str(e)}

    def check_standards_compliance(self) -> dict[str, Any]:
        """Check the current drawing for Roc4Design standards compliance."""
        if not self.ensure_initialized():
            return {"success": False, "error": "CAD not initialized"}

        issues = []
        warnings_list = []

        try:
            # Check layers
            doc = self.controller.doc
            if doc is None:
                return {"success": False, "error": "CAD not initialized"}

            layers = doc.Layers
            for i in range(layers.Count):
                layer = layers.Item(i)
                layer_name = layer.Name
                layer_color = layer.Color

                # Skip system layers
                if layer_name.upper() in ("DEFPOINTS",):
                    continue

                # Check layer prefix
                if self.config.standards.enforce_layer_prefixes:
                    validation = self._validate_layer_name(layer_name)
                    if not validation.get("valid", True):
                        issues.append({
                            "type": "layer_prefix",
                            "severity": "error",
                            "layer": layer_name,
                            "message": validation.get("error", "Invalid layer name"),
                        })

                # Check for empty layers
                # Note: This is expensive, so we skip for now
                # Could be added later with entity iteration

            # Check text styles
            text_styles = doc.TextStyles
            style_names = [text_styles.Item(i).Name for i in range(text_styles.Count)]
            required_styles = ["Roc4Design_Standard", "Roc4Design_Title", "Roc4Design_Label", "Roc4Design_Dim", "Roc4Design_Note"]
            for style in required_styles:
                if style not in style_names:
                    warnings_list.append({
                        "type": "missing_text_style",
                        "severity": "warning",
                        "message": f"Required text style '{style}' not found",
                    })

            # Check dimension styles
            dim_styles = doc.DimStyles
            dim_style_names = [dim_styles.Item(i).Name for i in range(dim_styles.Count)]
            if self.config.standards.default_dim_style not in dim_style_names:
                warnings_list.append({
                    "type": "missing_dim_style",
                    "severity": "warning",
                    "message": f"Required dimension style '{self.config.standards.default_dim_style}' not found",
                })

            total_issues = len(issues)
            total_warnings = len(warnings_list)
            compliant = total_issues == 0

            return {
                "success": True,
                "compliant": compliant,
                "issues": issues,
                "warnings": warnings_list,
                "summary": {
                    "errors": total_issues,
                    "warnings": total_warnings,
                    "total_layers": layers.Count,
                    "text_styles": style_names,
                    "dim_styles": dim_style_names,
                },
            }
        except Exception as e:
            logger.error("Failed to check standards compliance: %s", e)
            return {"success": False, "error": str(e)}

    def plan_office_layout_2d(
        self,
        total_area_m2: float,
        occupancy: int,
        room_types: list[str] | None = None,
        project_id: str = "ROC4T-POC",
        min_room_width_m: float = 2.5,
        corridor_width_m: float = 1.2,
        window_wall: str = "unspecified",
        accessibility: bool = True,
        scale: str = "1:50",
    ) -> dict[str, Any]:
        """Plan a standardized 2D office layout without drawing it."""
        request = OfficeLayoutRequest(
            total_area_m2=total_area_m2,
            occupancy=occupancy,
            room_types=room_types or ["open_office"],
            project_id=project_id,
            min_room_width_m=min_room_width_m,
            corridor_width_m=corridor_width_m,
            window_wall=window_wall,  # type: ignore[arg-type]
            accessibility=accessibility,
            scale=scale,
        )
        return plan_office_layout(request)

    def generate_office_layout_2d(
        self,
        total_area_m2: float,
        occupancy: int,
        room_types: list[str] | None = None,
        project_id: str = "ROC4T-POC",
        min_room_width_m: float = 2.5,
        corridor_width_m: float = 1.2,
        window_wall: str = "unspecified",
        accessibility: bool = True,
        scale: str = "1:50",
    ) -> dict[str, Any]:
        """Generate a standardized 2D office layout in AutoCAD."""
        plan = self.plan_office_layout_2d(
            total_area_m2=total_area_m2,
            occupancy=occupancy,
            room_types=room_types,
            project_id=project_id,
            min_room_width_m=min_room_width_m,
            corridor_width_m=corridor_width_m,
            window_wall=window_wall,
            accessibility=accessibility,
            scale=scale,
        )
        if not plan.get("success"):
            return plan

        results = []
        failures = []
        for operation in plan["operations"]:
            tool = operation["tool"]
            if tool == "draw_rectangle":
                result = self.draw_rectangle(
                    operation["corner1"],
                    operation["corner2"],
                    operation.get("layer"),
                    operation.get("color"),
                    operation.get("lineweight"),
                )
            elif tool == "draw_line":
                result = self.draw_line(
                    operation["start"],
                    operation["end"],
                    operation.get("layer"),
                    operation.get("color"),
                    operation.get("lineweight"),
                )
            elif tool == "draw_text":
                result = self.draw_text(
                    operation["position"],
                    operation["text"],
                    operation.get("height", 2.5),
                    operation.get("rotation", 0),
                    operation.get("layer"),
                    operation.get("color"),
                )
            elif tool == "add_dimension":
                result = self.add_dimension(
                    operation["start"],
                    operation["end"],
                    operation["text_position"],
                    operation.get("layer"),
                    operation.get("color"),
                )
            else:
                result = {"success": False, "error": f"Unsupported layout operation: {tool}"}

            results.append({"operation": operation, "result": result})
            if not result.get("success"):
                failures.append({"operation": operation, "result": result})
                break

        return {
            "success": not failures,
            "metadata": plan["metadata"],
            "rooms": plan["rooms"],
            "operations_planned": len(plan["operations"]),
            "operations_executed": len(results),
            "failures": failures,
            "results": results,
        }

    def _execute_layout_operations(self, operations: list[dict[str, Any]]) -> dict[str, Any]:
        """Execute planner operations using existing CAD drawing methods."""
        results = []
        failures = []
        for operation in operations:
            tool = operation["tool"]
            if tool == "draw_rectangle":
                result = self.draw_rectangle(
                    operation["corner1"],
                    operation["corner2"],
                    operation.get("layer"),
                    operation.get("color"),
                    operation.get("lineweight"),
                )
            elif tool == "draw_line":
                result = self.draw_line(
                    operation["start"],
                    operation["end"],
                    operation.get("layer"),
                    operation.get("color"),
                    operation.get("lineweight"),
                )
            elif tool == "draw_text":
                result = self.draw_text(
                    operation["position"],
                    operation["text"],
                    operation.get("height", 2.5),
                    operation.get("rotation", 0),
                    operation.get("layer"),
                    operation.get("color"),
                )
            elif tool == "add_dimension":
                result = self.add_dimension(
                    operation["start"],
                    operation["end"],
                    operation["text_position"],
                    operation.get("layer"),
                    operation.get("color"),
                )
            else:
                result = {"success": False, "error": f"Unsupported layout operation: {tool}"}

            results.append({"operation": operation, "result": result})
            if not result.get("success"):
                failures.append({"operation": operation, "result": result})
                break

        return {
            "success": not failures,
            "operations_planned": len(operations),
            "operations_executed": len(results),
            "failures": failures,
            "results": results,
        }

    def plan_kitchen_layout_2d(
        self,
        room_length_m: float,
        room_width_m: float,
        aisle_width_m: float = 1.2,
        left_run_depth_m: float = 0.8,
        right_run_depth_m: float = 0.75,
        counter_height_m: float = 0.91,
        counter_depth_m: float = 0.76,
        hood_length_m: float = 1.8,
        hood_depth_m: float = 0.9,
        floor_tile_size_m: float = 0.305,
        project_id: str = "ROC4T-KITCHEN-001",
        has_extraction_hood: bool = True,
        floor_drains: int = 2,
        ceiling_grid: bool = True,
        photo_markers: int = 2,
        scale: str = "1:50",
    ) -> dict[str, Any]:
        """Plan a commercial kitchen existing-condition layout without drawing it."""
        request = KitchenLayoutRequest(
            room_length_m=room_length_m,
            room_width_m=room_width_m,
            aisle_width_m=aisle_width_m,
            left_run_depth_m=left_run_depth_m,
            right_run_depth_m=right_run_depth_m,
            counter_height_m=counter_height_m,
            counter_depth_m=counter_depth_m,
            hood_length_m=hood_length_m,
            hood_depth_m=hood_depth_m,
            floor_tile_size_m=floor_tile_size_m,
            project_id=project_id,
            has_extraction_hood=has_extraction_hood,
            floor_drains=floor_drains,
            ceiling_grid=ceiling_grid,
            photo_markers=photo_markers,
            scale=scale,
        )
        return plan_kitchen_layout(request)

    def generate_kitchen_layout_2d(
        self,
        room_length_m: float,
        room_width_m: float,
        aisle_width_m: float = 1.2,
        left_run_depth_m: float = 0.8,
        right_run_depth_m: float = 0.75,
        counter_height_m: float = 0.91,
        counter_depth_m: float = 0.76,
        hood_length_m: float = 1.8,
        hood_depth_m: float = 0.9,
        floor_tile_size_m: float = 0.305,
        project_id: str = "ROC4T-KITCHEN-001",
        has_extraction_hood: bool = True,
        floor_drains: int = 2,
        ceiling_grid: bool = True,
        photo_markers: int = 2,
        scale: str = "1:50",
    ) -> dict[str, Any]:
        """Generate a commercial kitchen existing-condition layout in AutoCAD."""
        plan = self.plan_kitchen_layout_2d(
            room_length_m=room_length_m,
            room_width_m=room_width_m,
            aisle_width_m=aisle_width_m,
            left_run_depth_m=left_run_depth_m,
            right_run_depth_m=right_run_depth_m,
            counter_height_m=counter_height_m,
            counter_depth_m=counter_depth_m,
            hood_length_m=hood_length_m,
            hood_depth_m=hood_depth_m,
            floor_tile_size_m=floor_tile_size_m,
            project_id=project_id,
            has_extraction_hood=has_extraction_hood,
            floor_drains=floor_drains,
            ceiling_grid=ceiling_grid,
            photo_markers=photo_markers,
            scale=scale,
        )
        if not plan.get("success"):
            return plan

        execution = self._execute_layout_operations(plan["operations"])
        return {
            "success": execution["success"],
            "metadata": plan["metadata"],
            "zones": plan["zones"],
            "operations_planned": execution["operations_planned"],
            "operations_executed": execution["operations_executed"],
            "failures": execution["failures"],
            "results": execution["results"],
        }

    def plan_high_end_kitchen_2d(self, project_id: str = "ROC4T-KITCHEN-HIGH-END-001") -> dict[str, Any]:
        """Plan the high-end 35ft x 45ft commercial kitchen brief."""
        return plan_kitchen_layout(high_end_kitchen_default_request(project_id))

    def generate_high_end_kitchen_2d(
        self,
        project_id: str = "ROC4T-KITCHEN-HIGH-END-001",
    ) -> dict[str, Any]:
        """Generate the canonical high-end 35ft x 45ft commercial kitchen in CAD."""
        plan = self.plan_high_end_kitchen_2d(project_id)
        if not plan.get("success"):
            return plan

        execution = self._execute_layout_operations(plan["operations"])
        return {
            "success": execution["success"],
            "metadata": plan["metadata"],
            "zones": plan["zones"],
            "equipment": plan["equipment"],
            "fixtures": plan["fixtures"],
            "operations_planned": execution["operations_planned"],
            "operations_executed": execution["operations_executed"],
            "failures": execution["failures"],
            "results": execution["results"],
        }

    def export_high_end_kitchen_viewer_spec(
        self,
        project_id: str = "ROC4T-KITCHEN-HIGH-END-001",
    ) -> dict[str, Any]:
        """Export the high-end kitchen brief as a 3D viewer payload."""
        plan = self.plan_high_end_kitchen_2d(project_id)
        return kitchen_layout_to_viewer_spec(plan)

    def audit_kitchen_layout_2d(
        self,
        project_id: str = "ROC4T-KITCHEN-HIGH-END-001",
    ) -> dict[str, Any]:
        """Audit the canonical high-end kitchen plan for coordination completeness."""
        plan = self.plan_high_end_kitchen_2d(project_id)
        return audit_kitchen_layout_plan(plan)

    def export_high_end_kitchen_ifc(
        self,
        file_path: str,
        project_id: str = "ROC4T-KITCHEN-HIGH-END-001",
    ) -> dict[str, Any]:
        """Export the canonical high-end kitchen plan to IFC."""
        if not file_path or not file_path.strip():
            return {"success": False, "error": "file_path is required"}
        plan = self.plan_high_end_kitchen_2d(project_id)
        return export_kitchen_plan_to_ifc(plan, file_path)

    def query_kitchen_ifc(self, file_path: str, category: str | None = None) -> dict[str, Any]:
        """Query a kitchen IFC for generated proxy elements."""
        if not file_path or not file_path.strip():
            return {"success": False, "error": "file_path is required"}
        return query_kitchen_ifc(file_path, category)

    def export_high_end_kitchen_dxf(
        self,
        output_path: str,
        project_id: str = "ROC4T-KITCHEN-HIGH-END-001",
    ) -> dict[str, Any]:
        """Export the high-end kitchen brief straight to a DXF file. No CAD application or license required."""
        plan = self.plan_high_end_kitchen_2d(project_id)
        if not plan.get("success"):
            return plan

        result = write_operations_to_dxf(plan["operations"], output_path)
        return {
            **result,
            "metadata": plan["metadata"],
            "zones": plan["zones"],
            "equipment": plan["equipment"],
            "fixtures": plan["fixtures"],
        }


# Tool definitions
TOOLS: list[Tool] = [
    Tool(
        name="draw_line",
        description="Draw a straight line between two points in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "start": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Start point coordinates [x, y] or [x, y, z]",
                },
                "end": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "End point coordinates [x, y] or [x, y, z]",
                },
                "layer": {
                    "type": "string",
                    "description": "Layer name (optional)",
                },
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
                "lineweight": {
                    "type": "integer",
                    "description": "Line weight in hundredths of mm (optional)",
                },
            },
            "required": ["start", "end"],
        },
    ),
    Tool(
        name="draw_circle",
        description="Draw a circle with specified center and radius in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "center": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Center point coordinates [x, y] or [x, y, z]",
                },
                "radius": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Circle radius",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
                "lineweight": {
                    "type": "integer",
                    "description": "Line weight in hundredths of mm (optional)",
                },
            },
            "required": ["center", "radius"],
        },
    ),
    Tool(
        name="draw_arc",
        description="Draw an arc with specified center, radius, and angles in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "center": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Center point coordinates [x, y] or [x, y, z]",
                },
                "radius": {"type": "number", "minimum": 0, "description": "Arc radius"},
                "start_angle": {
                    "type": "number",
                    "description": "Start angle in degrees",
                },
                "end_angle": {
                    "type": "number",
                    "description": "End angle in degrees",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
                "lineweight": {
                    "type": "integer",
                    "description": "Line weight in hundredths of mm (optional)",
                },
            },
            "required": ["center", "radius", "start_angle", "end_angle"],
        },
    ),
    Tool(
        name="draw_ellipse",
        description="Draw an ellipse with specified center, axes, and rotation in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "center": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Center point coordinates [x, y] or [x, y, z]",
                },
                "major_axis": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Length of major axis",
                },
                "minor_axis": {
                    "type": "number",
                    "minimum": 0,
                    "description": "Length of minor axis",
                },
                "rotation": {
                    "type": "number",
                    "default": 0,
                    "description": "Rotation angle in degrees (optional)",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
                "lineweight": {
                    "type": "integer",
                    "description": "Line weight in hundredths of mm (optional)",
                },
            },
            "required": ["center", "major_axis", "minor_axis"],
        },
    ),
    Tool(
        name="draw_polyline",
        description="Draw a polyline through multiple points in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "points": {
                    "type": "array",
                    "items": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 3,
                    },
                    "minItems": 2,
                    "description": "Array of points [[x1,y1], [x2,y2], ...]",
                },
                "closed": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether to close the polyline",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
                "lineweight": {
                    "type": "integer",
                    "description": "Line weight in hundredths of mm (optional)",
                },
            },
            "required": ["points"],
        },
    ),
    Tool(
        name="draw_rectangle",
        description="Draw a rectangle defined by two corner points in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "corner1": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "First corner coordinates [x, y] or [x, y, z]",
                },
                "corner2": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Opposite corner coordinates [x, y] or [x, y, z]",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
                "lineweight": {
                    "type": "integer",
                    "description": "Line weight in hundredths of mm (optional)",
                },
            },
            "required": ["corner1", "corner2"],
        },
    ),
    Tool(
        name="draw_text",
        description="Add text at a specified position in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "position": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Text insertion point [x, y] or [x, y, z]",
                },
                "text": {"type": "string", "description": "Text content"},
                "height": {
                    "type": "number",
                    "default": 2.5,
                    "minimum": 0,
                    "description": "Text height (optional)",
                },
                "rotation": {
                    "type": "number",
                    "default": 0,
                    "description": "Rotation angle in degrees (optional)",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
            },
            "required": ["position", "text"],
        },
    ),
    Tool(
        name="draw_hatch",
        description="Create a hatch pattern fill within a boundary in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "boundary_points": {
                    "type": "array",
                    "items": {
                        "type": "array",
                        "items": {"type": "number"},
                        "minItems": 2,
                        "maxItems": 3,
                    },
                    "minItems": 3,
                    "description": "Boundary points forming a closed area",
                },
                "pattern_name": {
                    "type": "string",
                    "default": "SOLID",
                    "description": "Hatch pattern name (e.g., SOLID, ANSI31)",
                },
                "pattern_scale": {
                    "type": "number",
                    "default": 1.0,
                    "minimum": 0,
                    "description": "Pattern scale factor",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
            },
            "required": ["boundary_points"],
        },
    ),
    Tool(
        name="add_dimension",
        description="Add a linear dimension annotation in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "start": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Start point of dimension [x, y] or [x, y, z]",
                },
                "end": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "End point of dimension [x, y] or [x, y, z]",
                },
                "text_position": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Position for dimension text [x, y] or [x, y, z]",
                },
                "layer": {"type": "string", "description": "Layer name (optional)"},
                "color": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 255,
                    "description": "Color index 0-255 (optional)",
                },
            },
            "required": ["start", "end", "text_position"],
        },
    ),
    Tool(
        name="save_drawing",
        description="Save the current drawing to a DWG file",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Full path for the saved file (e.g., C:/drawings/myfile.dwg)",
                },
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="process_command",
        description="Process a natural language command to control AutoCAD. Supports commands like 'draw a red circle at (100, 100) with radius 50'",
        inputSchema={
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Natural language command describing what to draw",
                },
            },
            "required": ["command"],
        },
    ),
    Tool(
        name="plan_office_layout_2d",
        description="Plan a standardized Roc4Design 2D office layout and return drawing operations without executing them in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "total_area_m2": {
                    "type": "number",
                    "minimum": 20,
                    "maximum": 500,
                    "description": "Requested total office area in square meters",
                },
                "occupancy": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                    "description": "Number of people/workstations",
                },
                "room_types": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": [
                            "open_office",
                            "meeting_room",
                            "kitchenette",
                            "reception",
                            "storage",
                            "wc",
                        ],
                    },
                    "default": ["open_office"],
                    "description": "Requested room types",
                },
                "project_id": {
                    "type": "string",
                    "default": "ROC4T-POC",
                    "description": "Project identifier for title metadata",
                },
                "min_room_width_m": {
                    "type": "number",
                    "default": 2.5,
                    "description": "Minimum room width in meters",
                },
                "corridor_width_m": {
                    "type": "number",
                    "default": 1.2,
                    "description": "Minimum circulation width in meters",
                },
                "window_wall": {
                    "type": "string",
                    "enum": ["north", "south", "east", "west", "unspecified"],
                    "default": "unspecified",
                    "description": "Preferred window wall",
                },
                "accessibility": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether accessibility rules apply",
                },
                "scale": {
                    "type": "string",
                    "default": "1:50",
                    "description": "Drawing scale label",
                },
            },
            "required": ["total_area_m2", "occupancy"],
        },
    ),
    Tool(
        name="generate_office_layout_2d",
        description="Generate a standardized Roc4Design 2D office layout directly in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "total_area_m2": {"type": "number", "minimum": 20, "maximum": 500},
                "occupancy": {"type": "integer", "minimum": 1, "maximum": 50},
                "room_types": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": [
                            "open_office",
                            "meeting_room",
                            "kitchenette",
                            "reception",
                            "storage",
                            "wc",
                        ],
                    },
                    "default": ["open_office"],
                },
                "project_id": {"type": "string", "default": "ROC4T-POC"},
                "min_room_width_m": {"type": "number", "default": 2.5},
                "corridor_width_m": {"type": "number", "default": 1.2},
                "window_wall": {
                    "type": "string",
                    "enum": ["north", "south", "east", "west", "unspecified"],
                    "default": "unspecified",
                },
                "accessibility": {"type": "boolean", "default": True},
                "scale": {"type": "string", "default": "1:50"},
            },
            "required": ["total_area_m2", "occupancy"],
        },
    ),
    Tool(
        name="plan_kitchen_layout_2d",
        description="Plan a measured-input commercial kitchen existing-condition layout without executing it in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "room_length_m": {"type": "number", "minimum": 2.0},
                "room_width_m": {"type": "number", "minimum": 2.0},
                "aisle_width_m": {"type": "number", "default": 1.2, "minimum": 0.9},
                "left_run_depth_m": {"type": "number", "default": 0.8, "minimum": 0},
                "right_run_depth_m": {"type": "number", "default": 0.75, "minimum": 0},
                "counter_height_m": {"type": "number", "default": 0.91, "minimum": 0},
                "counter_depth_m": {"type": "number", "default": 0.76, "minimum": 0},
                "hood_length_m": {"type": "number", "default": 1.8, "minimum": 0},
                "hood_depth_m": {"type": "number", "default": 0.9, "minimum": 0},
                "floor_tile_size_m": {"type": "number", "default": 0.305, "minimum": 0},
                "project_id": {"type": "string", "default": "ROC4T-KITCHEN-001"},
                "has_extraction_hood": {"type": "boolean", "default": True},
                "floor_drains": {"type": "integer", "default": 2, "minimum": 0},
                "ceiling_grid": {"type": "boolean", "default": True},
                "photo_markers": {"type": "integer", "default": 2, "minimum": 0},
                "scale": {"type": "string", "default": "1:50"},
            },
            "required": ["room_length_m", "room_width_m"],
        },
    ),
    Tool(
        name="generate_kitchen_layout_2d",
        description="Generate a measured-input commercial kitchen existing-condition layout directly in AutoCAD",
        inputSchema={
            "type": "object",
            "properties": {
                "room_length_m": {"type": "number", "minimum": 2.0},
                "room_width_m": {"type": "number", "minimum": 2.0},
                "aisle_width_m": {"type": "number", "default": 1.2, "minimum": 0.9},
                "left_run_depth_m": {"type": "number", "default": 0.8, "minimum": 0},
                "right_run_depth_m": {"type": "number", "default": 0.75, "minimum": 0},
                "counter_height_m": {"type": "number", "default": 0.91, "minimum": 0},
                "counter_depth_m": {"type": "number", "default": 0.76, "minimum": 0},
                "hood_length_m": {"type": "number", "default": 1.8, "minimum": 0},
                "hood_depth_m": {"type": "number", "default": 0.9, "minimum": 0},
                "floor_tile_size_m": {"type": "number", "default": 0.305, "minimum": 0},
                "project_id": {"type": "string", "default": "ROC4T-KITCHEN-001"},
                "has_extraction_hood": {"type": "boolean", "default": True},
                "floor_drains": {"type": "integer", "default": 2, "minimum": 0},
                "ceiling_grid": {"type": "boolean", "default": True},
                "photo_markers": {"type": "integer", "default": 2, "minimum": 0},
                "scale": {"type": "string", "default": "1:50"},
            },
            "required": ["room_length_m", "room_width_m"],
        },
    ),
    Tool(
        name="plan_high_end_kitchen_2d",
        description="Plan the high-end 35ft x 45ft commercial kitchen brief with stainless equipment, prep islands, warewashing, storage, and 3D review metadata",
        inputSchema={
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "default": "ROC4T-KITCHEN-HIGH-END-001",
                    "description": "Project identifier for the generated plan",
                },
            },
        },
    ),
    Tool(
        name="generate_high_end_kitchen_2d",
        description="Generate the canonical high-end 35ft x 45ft commercial kitchen brief directly in the configured CAD application",
        inputSchema={
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "default": "ROC4T-KITCHEN-HIGH-END-001",
                    "description": "Project identifier for the generated CAD plan",
                },
            },
        },
    ),
    Tool(
        name="export_high_end_kitchen_viewer_spec",
        description="Export the high-end commercial kitchen brief as a 3D viewer payload synchronized with the AutoCAD planner",
        inputSchema={
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "default": "ROC4T-KITCHEN-HIGH-END-001",
                    "description": "Project identifier for the generated viewer spec",
                },
            },
        },
    ),
    Tool(
        name="audit_kitchen_layout_2d",
        description="Audit the canonical high-end kitchen layout plan for required layers, zones, equipment, fixtures, and operation count",
        inputSchema={
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "default": "ROC4T-KITCHEN-HIGH-END-001",
                    "description": "Project identifier for the audited plan",
                },
            },
        },
    ),
    Tool(
        name="list_entities",
        description="List entities recorded in the current MCP service session, optionally filtered by layer or entity type",
        inputSchema={
            "type": "object",
            "properties": {
                "layer": {
                    "type": "string",
                    "description": "Optional layer filter",
                },
                "entity_type": {
                    "type": "string",
                    "description": "Optional entity type filter",
                },
            },
        },
    ),
    Tool(
        name="get_entity_properties",
        description="Return properties for one recorded entity by service-session index",
        inputSchema={
            "type": "object",
            "properties": {
                "index": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Entity index returned by list_entities",
                },
            },
            "required": ["index"],
        },
    ),
    Tool(
        name="export_high_end_kitchen_ifc",
        description="Export the canonical high-end kitchen plan to IFC using ifcopenshell",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Output IFC path",
                },
                "project_id": {
                    "type": "string",
                    "default": "ROC4T-KITCHEN-HIGH-END-001",
                    "description": "Project identifier for the exported plan",
                },
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="query_kitchen_ifc",
        description="Query a kitchen IFC for generated zone, equipment, fixture, or storage_shelving proxy elements",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Input IFC path",
                },
                "category": {
                    "type": "string",
                    "description": "Optional ObjectType filter, such as zone, equipment, fixture, sink, prep_island, or storage_shelving",
                },
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="validate_layer_name",
        description="Validate a layer name against Roc4Design standards. Checks that the layer uses ROC4T-* naming, such as ROC4T-WALL or ROC4T-FURN.",
        inputSchema={
            "type": "object",
            "properties": {
                "layer_name": {
                    "type": "string",
                    "description": "Layer name to validate",
                },
            },
            "required": ["layer_name"],
        },
    ),
    Tool(
        name="list_standard_layers",
        description="List all Roc4Design standard layers with their assigned colors and descriptions",
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
    Tool(
        name="insert_block",
        description="Insert a standard Roc4Design office layout block at a specified position",
        inputSchema={
            "type": "object",
            "properties": {
                "block_name": {
                    "type": "string",
                    "description": "Block name (e.g., ROC4T-WKSTN-01, ROC4T-MEET-TBL-01, ROC4T-DOOR-SW-01)",
                },
                "position": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 3,
                    "description": "Insertion point [x, y] or [x, y, z]",
                },
                "scale": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Scale factor (optional)",
                },
                "rotation": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Rotation angle in degrees (optional)",
                },
                "layer": {
                    "type": "string",
                    "description": "Layer name (optional, must be standards-compliant)",
                },
            },
            "required": ["block_name", "position"],
        },
    ),
    Tool(
        name="export_drawing",
        description="Export the current drawing to DWG, DXF, PDF, or DWF format",
        inputSchema={
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Full output file path (e.g., C:/output/drawing.pdf)",
                },
                "format": {
                    "type": "string",
                    "enum": ["dwg", "dxf", "pdf", "dwf"],
                    "default": "dwg",
                    "description": "Export format",
                },
            },
            "required": ["file_path"],
        },
    ),
    Tool(
        name="check_standards_compliance",
        description="Audit the current drawing for Roc4Design standards compliance (layer names, text styles, dimension styles)",
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
]


# Global service instance
cad_service: CADService | None = None


def get_cad_service() -> CADService:
    """Get or create the CAD service instance."""
    global cad_service
    if cad_service is None:
        cad_service = CADService()
    return cad_service


async def handle_tool_call(name: str, arguments: dict[str, Any]) -> str:
    """Handle a tool call and return the result as JSON string."""
    service = get_cad_service()

    try:
        if name == "draw_line":
            result = service.draw_line(
                arguments["start"],
                arguments["end"],
                arguments.get("layer"),
                arguments.get("color"),
                arguments.get("lineweight"),
            )
        elif name == "draw_circle":
            result = service.draw_circle(
                arguments["center"],
                arguments["radius"],
                arguments.get("layer"),
                arguments.get("color"),
                arguments.get("lineweight"),
            )
        elif name == "draw_arc":
            result = service.draw_arc(
                arguments["center"],
                arguments["radius"],
                arguments["start_angle"],
                arguments["end_angle"],
                arguments.get("layer"),
                arguments.get("color"),
                arguments.get("lineweight"),
            )
        elif name == "draw_ellipse":
            result = service.draw_ellipse(
                arguments["center"],
                arguments["major_axis"],
                arguments["minor_axis"],
                arguments.get("rotation", 0),
                arguments.get("layer"),
                arguments.get("color"),
                arguments.get("lineweight"),
            )
        elif name == "draw_polyline":
            result = service.draw_polyline(
                arguments["points"],
                arguments.get("closed", False),
                arguments.get("layer"),
                arguments.get("color"),
                arguments.get("lineweight"),
            )
        elif name == "draw_rectangle":
            result = service.draw_rectangle(
                arguments["corner1"],
                arguments["corner2"],
                arguments.get("layer"),
                arguments.get("color"),
                arguments.get("lineweight"),
            )
        elif name == "draw_text":
            result = service.draw_text(
                arguments["position"],
                arguments["text"],
                arguments.get("height", 2.5),
                arguments.get("rotation", 0),
                arguments.get("layer"),
                arguments.get("color"),
            )
        elif name == "draw_hatch":
            result = service.draw_hatch(
                arguments["boundary_points"],
                arguments.get("pattern_name", "SOLID"),
                arguments.get("pattern_scale", 1.0),
                arguments.get("layer"),
                arguments.get("color"),
            )
        elif name == "add_dimension":
            result = service.add_dimension(
                arguments["start"],
                arguments["end"],
                arguments["text_position"],
                arguments.get("layer"),
                arguments.get("color"),
            )
        elif name == "save_drawing":
            result = service.save_drawing(arguments["file_path"])
        elif name == "process_command":
            result = service.process_natural_language(arguments["command"])
        elif name == "plan_office_layout_2d":
            result = service.plan_office_layout_2d(
                arguments["total_area_m2"],
                arguments["occupancy"],
                arguments.get("room_types"),
                arguments.get("project_id", "ROC4T-POC"),
                arguments.get("min_room_width_m", 2.5),
                arguments.get("corridor_width_m", 1.2),
                arguments.get("window_wall", "unspecified"),
                arguments.get("accessibility", True),
                arguments.get("scale", "1:50"),
            )
        elif name == "generate_office_layout_2d":
            result = service.generate_office_layout_2d(
                arguments["total_area_m2"],
                arguments["occupancy"],
                arguments.get("room_types"),
                arguments.get("project_id", "ROC4T-POC"),
                arguments.get("min_room_width_m", 2.5),
                arguments.get("corridor_width_m", 1.2),
                arguments.get("window_wall", "unspecified"),
                arguments.get("accessibility", True),
                arguments.get("scale", "1:50"),
            )
        elif name == "plan_kitchen_layout_2d":
            result = service.plan_kitchen_layout_2d(
                arguments["room_length_m"],
                arguments["room_width_m"],
                arguments.get("aisle_width_m", 1.2),
                arguments.get("left_run_depth_m", 0.8),
                arguments.get("right_run_depth_m", 0.75),
                arguments.get("counter_height_m", 0.91),
                arguments.get("counter_depth_m", 0.76),
                arguments.get("hood_length_m", 1.8),
                arguments.get("hood_depth_m", 0.9),
                arguments.get("floor_tile_size_m", 0.305),
                arguments.get("project_id", "ROC4T-KITCHEN-001"),
                arguments.get("has_extraction_hood", True),
                arguments.get("floor_drains", 2),
                arguments.get("ceiling_grid", True),
                arguments.get("photo_markers", 2),
                arguments.get("scale", "1:50"),
            )
        elif name == "generate_kitchen_layout_2d":
            result = service.generate_kitchen_layout_2d(
                arguments["room_length_m"],
                arguments["room_width_m"],
                arguments.get("aisle_width_m", 1.2),
                arguments.get("left_run_depth_m", 0.8),
                arguments.get("right_run_depth_m", 0.75),
                arguments.get("counter_height_m", 0.91),
                arguments.get("counter_depth_m", 0.76),
                arguments.get("hood_length_m", 1.8),
                arguments.get("hood_depth_m", 0.9),
                arguments.get("floor_tile_size_m", 0.305),
                arguments.get("project_id", "ROC4T-KITCHEN-001"),
                arguments.get("has_extraction_hood", True),
                arguments.get("floor_drains", 2),
                arguments.get("ceiling_grid", True),
                arguments.get("photo_markers", 2),
                arguments.get("scale", "1:50"),
            )
        elif name == "plan_high_end_kitchen_2d":
            result = service.plan_high_end_kitchen_2d(
                arguments.get("project_id", "ROC4T-KITCHEN-HIGH-END-001")
            )
        elif name == "generate_high_end_kitchen_2d":
            result = service.generate_high_end_kitchen_2d(
                arguments.get("project_id", "ROC4T-KITCHEN-HIGH-END-001")
            )
        elif name == "export_high_end_kitchen_viewer_spec":
            result = service.export_high_end_kitchen_viewer_spec(
                arguments.get("project_id", "ROC4T-KITCHEN-HIGH-END-001")
            )
        elif name == "audit_kitchen_layout_2d":
            result = service.audit_kitchen_layout_2d(
                arguments.get("project_id", "ROC4T-KITCHEN-HIGH-END-001")
            )
        elif name == "list_entities":
            result = service.list_entities(
                arguments.get("layer"),
                arguments.get("entity_type"),
            )
        elif name == "get_entity_properties":
            result = service.get_entity_properties(arguments["index"])
        elif name == "export_high_end_kitchen_ifc":
            result = service.export_high_end_kitchen_ifc(
                arguments["file_path"],
                arguments.get("project_id", "ROC4T-KITCHEN-HIGH-END-001"),
            )
        elif name == "query_kitchen_ifc":
            result = service.query_kitchen_ifc(
                arguments["file_path"],
                arguments.get("category"),
            )
        elif name == "validate_layer_name":
            result = service.validate_layer_name(arguments["layer_name"])
        elif name == "list_standard_layers":
            result = service.list_standard_layers()
        elif name == "insert_block":
            result = service.insert_block(
                arguments["block_name"],
                arguments["position"],
                arguments.get("scale", 1.0),
                arguments.get("rotation", 0.0),
                arguments.get("layer"),
            )
        elif name == "export_drawing":
            result = service.export_drawing(
                arguments["file_path"],
                arguments.get("format", "dwg"),
            )
        elif name == "check_standards_compliance":
            result = service.check_standards_compliance()
        else:
            result = {"success": False, "error": f"Unknown tool: {name}"}

        return json.dumps(result, ensure_ascii=False, indent=2)

    except Exception as e:
        logger.exception("Error handling tool call %s", name)
        return json.dumps({"success": False, "error": str(e)})


def create_server() -> Server:
    """Create and configure the MCP server."""
    server = Server("roc4design-autocad-mcp")

    @server.list_resources()
    async def list_resources() -> list[Resource]:
        """List available resources."""
        return [
            Resource(
                uri="drawing://current",
                name="Current Drawing State",
                description="Current state of the AutoCAD drawing including all entities",
                mimeType="application/json",
            )
        ]

    @server.read_resource()
    async def read_resource(uri: str) -> str:
        """Read a resource by URI."""
        if uri == "drawing://current":
            service = get_cad_service()
            return json.dumps(service.state.to_dict(), ensure_ascii=False, indent=2)
        raise ValueError(f"Unknown resource: {uri}")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        """List available tools."""
        return TOOLS

    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        """Execute a tool call."""
        logger.info("Tool call: %s with args: %s", name, arguments)
        result = await handle_tool_call(name, arguments)
        return [TextContent(type="text", text=result)]

    @server.list_prompts()
    async def list_prompts() -> list[Prompt]:
        """List available prompts."""
        return [
            Prompt(
                name="cad-assistant",
                description="AutoCAD assistant system prompt for natural language CAD control",
                arguments=[
                    PromptArgument(
                        name="task",
                        description="The drawing task to accomplish",
                        required=False,
                    )
                ],
            )
        ]

    @server.get_prompt()
    async def get_prompt(name: str, arguments: dict[str, str] | None) -> GetPromptResult:
        """Get a specific prompt."""
        if name == "cad-assistant":
            task = arguments.get("task", "") if arguments else ""
            return GetPromptResult(
                description="AutoCAD assistant for natural language control",
                messages=[
                    PromptMessage(
                        role="user",
                        content=TextContent(
                            type="text",
                            text=f"""You are a Roc4Design AutoCAD assistant that helps users create CAD drawings through natural language commands, with strict adherence to Roc4Design standards.

You can:
- Draw basic shapes: lines, circles, arcs, ellipses, rectangles, polylines
- Add text and dimensions
- Create hatch patterns for fills
- Insert standard office layout blocks (workstations, meeting tables, chairs, doors, windows)
- Save and export drawings to DWG, DXF, PDF, or DWF
- Validate layer names against Roc4Design standards
- Check drawing compliance with Roc4Design standards

Roc4Design Layer Standards (MANDATORY):
All production layers must use the ROC4T-* standard names from Use Case 1:
- ROC4T-WALL for all walls
- ROC4T-WALL-EXT for external walls
- ROC4T-PARTITION for internal partitions
- ROC4T-DOOR for door swings and frames
- ROC4T-WINDOW for windows
- ROC4T-FURN for furniture blocks
- ROC4T-DIMS for dimensions
- ROC4T-TEXT for labels and notes
- ROC4T-HATCH for floor material hatches
- ROC4T-TITLE for title block content

When the user describes what they want to draw, ALWAYS use the appropriate ROC4T layer. For example:
- "draw a wall" -> use layer ROC4T-WALL
- "draw a workstation" -> use layer ROC4T-FURN
- "add dimensions" -> use layer ROC4T-DIMS

Coordinate system:
- Use (x, y) or (x, y, z) coordinates
- Positive X is right, positive Y is up
- Angles are in degrees, counter-clockwise from positive X axis

Colors (0-255 index):
- 1: Red, 2: Yellow, 3: Green, 4: Cyan, 5: Blue, 6: Magenta, 7: White/Black, 8: Gray

{f'Current task: {task}' if task else 'Waiting for drawing instructions...'}""",
                        ),
                    )
                ],
            )
        raise ValueError(f"Unknown prompt: {name}")

    return server


async def run_server() -> None:
    """Run the MCP server."""
    server = create_server()
    config = load_config()

    logger.info(
        "Starting %s v%s",
        config.server.name,
        config.server.version,
    )

    # Use stdio transport for Claude Desktop integration
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main() -> None:
    """Main entry point."""
    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.exception("Server error: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
