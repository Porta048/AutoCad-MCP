"""AutoCAD MCP Server: drives AutoCAD/GstarCAD/ZWCAD over COM."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from autocad_mcp.cad_controller import CADController
from autocad_mcp.config import load_config

# stderr only: stdout is the MCP channel, and Claude Desktop already captures stderr to its logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

INSTRUCTIONS = """Draws entities in the running AutoCAD (or GstarCAD/ZWCAD) drawing.
Coordinates are [x, y] or [x, y, z] (z defaults to 0); +X is right, +Y is up.
Angles are degrees, counter-clockwise from +X.
Colors are AutoCAD Color Index: 1 red, 2 yellow, 3 green, 4 cyan, 5 blue, 6 magenta, 7 white/black.
If AutoCAD is not open, the first call starts it and waits for it to load."""

Point = Annotated[list[float], Field(min_length=2, max_length=3, description="[x, y] or [x, y, z]")]
Points = Annotated[list[Point], Field(min_length=2)]
Layer = Annotated[str | None, Field(description="Layer name; created if missing")]
Color = Annotated[int | None, Field(ge=0, le=255, description="AutoCAD Color Index 0-255")]
Lineweight = Annotated[int | None, Field(description="Lineweight in hundredths of mm, e.g. 25 = 0.25 mm")]

DRAW = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False)
READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
SAVE = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False)

config = load_config()
controller = CADController(config.cad)
# COM objects are bound to the thread that created them: every CAD call goes through this one thread
com_thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="com")

mcp = MCPServer("autocad", instructions=INSTRUCTIONS, version=config.server.version)


def _run(method: Callable[..., dict[str, Any]], *args: Any) -> dict[str, Any]:
    if not controller.is_running() and not controller.start():
        raise ToolError(
            f"Could not connect to {config.cad.type}. Open it manually and retry, "
            "or raise cad.startup_wait_time in config.json if it is slow to start."
        )
    result = method(*args)
    if not result["success"]:
        raise ToolError(result["error"])
    del result["success"]
    result.pop("entity", None)  # COM reference, not serializable
    return result


async def _cad(method: Callable[..., dict[str, Any]], *args: Any) -> dict[str, Any]:
    return await asyncio.get_running_loop().run_in_executor(com_thread, _run, method, *args)


@mcp.tool(name="autocad_draw_line", annotations=DRAW)
async def draw_line(
    start: Point, end: Point, layer: Layer = None, color: Color = None, lineweight: Lineweight = None
) -> dict[str, Any]:
    """Draw a straight line between two points."""
    return await _cad(controller.draw_line, tuple(start), tuple(end), layer, color, lineweight)


@mcp.tool(name="autocad_draw_circle", annotations=DRAW)
async def draw_circle(
    center: Point,
    radius: Annotated[float, Field(gt=0)],
    layer: Layer = None,
    color: Color = None,
    lineweight: Lineweight = None,
) -> dict[str, Any]:
    """Draw a circle from its center and radius."""
    return await _cad(controller.draw_circle, tuple(center), radius, layer, color, lineweight)


@mcp.tool(name="autocad_draw_arc", annotations=DRAW)
async def draw_arc(
    center: Point,
    radius: Annotated[float, Field(gt=0)],
    start_angle: Annotated[float, Field(description="Degrees")],
    end_angle: Annotated[float, Field(description="Degrees; the arc runs counter-clockwise from start_angle")],
    layer: Layer = None,
    color: Color = None,
    lineweight: Lineweight = None,
) -> dict[str, Any]:
    """Draw a circular arc from its center, radius, and start/end angles."""
    return await _cad(
        controller.draw_arc, tuple(center), radius, start_angle, end_angle, layer, color, lineweight
    )


@mcp.tool(name="autocad_draw_ellipse", annotations=DRAW)
async def draw_ellipse(
    center: Point,
    major_axis: Annotated[float, Field(gt=0, description="Full length of the major axis")],
    minor_axis: Annotated[float, Field(gt=0, description="Full length of the minor axis")],
    rotation: Annotated[float, Field(description="Degrees of the major axis from +X")] = 0.0,
    layer: Layer = None,
    color: Color = None,
    lineweight: Lineweight = None,
) -> dict[str, Any]:
    """Draw an ellipse from its center, axis lengths, and rotation."""
    return await _cad(
        controller.draw_ellipse, tuple(center), major_axis, minor_axis, rotation, layer, color, lineweight
    )


@mcp.tool(name="autocad_draw_polyline", annotations=DRAW)
async def draw_polyline(
    points: Points,
    closed: bool = False,
    layer: Layer = None,
    color: Color = None,
    lineweight: Lineweight = None,
) -> dict[str, Any]:
    """Draw a polyline through the given points; closed=True joins the last point to the first."""
    return await _cad(
        controller.draw_polyline, [tuple(p) for p in points], closed, layer, color, lineweight
    )


@mcp.tool(name="autocad_draw_rectangle", annotations=DRAW)
async def draw_rectangle(
    corner1: Point, corner2: Point, layer: Layer = None, color: Color = None, lineweight: Lineweight = None
) -> dict[str, Any]:
    """Draw an axis-aligned rectangle from two opposite corners."""
    return await _cad(controller.draw_rectangle, tuple(corner1), tuple(corner2), layer, color, lineweight)


@mcp.tool(name="autocad_draw_text", annotations=DRAW)
async def draw_text(
    position: Point,
    text: Annotated[str, Field(min_length=1)],
    height: Annotated[float, Field(gt=0)] = 2.5,
    rotation: Annotated[float, Field(description="Degrees")] = 0.0,
    layer: Layer = None,
    color: Color = None,
) -> dict[str, Any]:
    """Place single-line text with its insertion point at position."""
    return await _cad(controller.draw_text, tuple(position), text, height, rotation, layer, color)


@mcp.tool(name="autocad_draw_hatch", annotations=DRAW)
async def draw_hatch(
    boundary_points: Annotated[list[Point], Field(min_length=3, description="Vertices of the closed boundary")],
    pattern_name: Annotated[str, Field(min_length=1, description="e.g. SOLID, ANSI31, BRICK")] = "SOLID",
    pattern_scale: Annotated[float, Field(gt=0)] = 1.0,
    layer: Layer = None,
    color: Color = None,
) -> dict[str, Any]:
    """Fill a closed boundary with a hatch pattern."""
    return await _cad(
        controller.draw_hatch, [tuple(p) for p in boundary_points], pattern_name, pattern_scale, layer, color
    )


@mcp.tool(name="autocad_add_dimension", annotations=DRAW)
async def add_dimension(
    start: Point,
    end: Point,
    text_position: Annotated[list[float], Field(min_length=2, max_length=3, description="Where the measurement text sits")],
    layer: Layer = None,
    color: Color = None,
) -> dict[str, Any]:
    """Add an aligned dimension measuring the distance from start to end."""
    return await _cad(controller.add_dimension, tuple(start), tuple(end), tuple(text_position), layer, color)


@mcp.tool(name="autocad_save_drawing", annotations=SAVE)
async def save_drawing(
    file_path: Annotated[str, Field(pattern=r"\S", description="Full path, e.g. C:/drawings/plan.dwg")],
) -> dict[str, Any]:
    """Save the active drawing to a DWG file, overwriting it if it exists."""
    return await _cad(controller.save_drawing, file_path)


@mcp.tool(name="autocad_list_entities", annotations=READ)
async def list_entities(
    entity_type: Annotated[
        str | None, Field(description="Filter by type without the AcDb prefix, e.g. Line, Circle, Polyline, MText")
    ] = None,
    layer: Annotated[str | None, Field(description="Filter by layer name")] = None,
    limit: Annotated[int, Field(ge=1, le=500)] = 50,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict[str, Any]:
    """List entities in the drawing's model space with handle, type, layer, color and bounding box.

    Results are paginated: when has_more is true, call again with offset += count.
    Color 256 means ByLayer.
    """
    return await _cad(controller.list_entities, offset, limit, entity_type, layer)


@mcp.tool(name="autocad_list_layers", annotations=READ)
async def list_layers() -> dict[str, Any]:
    """List the drawing's layers (name, color, on/frozen/locked) and the active layer."""
    return await _cad(controller.list_layers)


def main() -> None:
    logger.info("Starting %s v%s", config.server.name, config.server.version)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
