"""IFC export/query helpers for kitchen planner output."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _load_ifcopenshell() -> Any:
    try:
        import ifcopenshell
    except ImportError as exc:
        raise RuntimeError(
            "ifcopenshell is not installed. Install the BIM optional dependency to export/query IFC."
        ) from exc
    return ifcopenshell


def _new_guid(ifcopenshell: Any) -> str:
    return ifcopenshell.guid.new()


def _add_body_context(ifcopenshell: Any, ifc_file: Any) -> Any:
    """Create the IFC geometric representation context shared by every product's box shape."""
    import ifcopenshell.api.context

    model_context = ifcopenshell.api.context.add_context(ifc_file, context_type="Model")
    return ifcopenshell.api.context.add_context(
        ifc_file,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model_context,
    )


def _add_box_geometry(
    ifcopenshell: Any,
    ifc_file: Any,
    body_context: Any,
    product: Any,
    x: float,
    y: float,
    width: float,
    depth: float,
    height: float,
) -> None:
    """Give a product a real position and a simple extruded-box shape, using the same x/y/width/depth/height already in the plan."""
    import numpy as np
    import ifcopenshell.api.geometry

    profile = ifc_file.create_entity(
        "IfcRectangleProfileDef",
        ProfileType="AREA",
        XDim=float(width),
        YDim=float(depth),
    )
    # Default cardinal point (geometric centroid) keeps the profile centered at the local
    # origin, spanning +-XDim/2 / +-YDim/2 - unambiguous, unlike the cardinal_point enum's
    # left/right numbering (empirically verified to NOT mean what the names suggest).
    representation = ifcopenshell.api.geometry.add_profile_representation(
        ifc_file,
        context=body_context,
        profile=profile,
        depth=float(height),
    )
    ifcopenshell.api.geometry.assign_representation(ifc_file, product=product, representation=representation)

    matrix = np.eye(4)
    matrix[:3, 3] = [float(x) + float(width) / 2, float(y) + float(depth) / 2, 0.0]
    ifcopenshell.api.geometry.edit_object_placement(ifc_file, product=product, matrix=matrix)


def _add_proxy(
    ifcopenshell: Any,
    ifc_file: Any,
    owner_history: Any,
    body_context: Any,
    name: str,
    object_type: str,
    x: float,
    y: float,
    width: float,
    depth: float,
    height: float,
) -> Any:
    proxy = ifc_file.create_entity(
        "IfcBuildingElementProxy",
        GlobalId=_new_guid(ifcopenshell),
        OwnerHistory=owner_history,
        Name=name,
        ObjectType=object_type,
    )
    _add_box_geometry(ifcopenshell, ifc_file, body_context, proxy, x, y, width, depth, height)
    return proxy


ZONE_NOMINAL_HEIGHT_M = 0.05
"""Zones only carry a footprint (x/y/width/depth), not a height, in the planner output.
A thin slab makes the zone boundary visible in a BIM viewer without implying a real volume."""


def export_kitchen_plan_to_ifc(plan: dict[str, Any], output_path: str) -> dict[str, Any]:
    """Export a kitchen layout plan to an IFC file using ifcopenshell."""
    if not plan.get("success"):
        return {"success": False, "error": "Kitchen plan was not successful"}

    try:
        ifcopenshell = _load_ifcopenshell()
    except RuntimeError as exc:
        return {"success": False, "error": str(exc)}

    try:
        ifc_file = ifcopenshell.file(schema="IFC4")

        person = ifc_file.create_entity("IfcPerson", Identification="Roc4Design")
        org = ifc_file.create_entity("IfcOrganization", Name="Roc4Design")
        person_org = ifc_file.create_entity("IfcPersonAndOrganization", ThePerson=person, TheOrganization=org)
        app = ifc_file.create_entity(
            "IfcApplication",
            ApplicationDeveloper=org,
            Version="1.0",
            ApplicationFullName="Roc4Design Kitchen Planner",
            ApplicationIdentifier="ROC4T-KITCHEN",
        )
        owner_history = ifc_file.create_entity("IfcOwnerHistory", OwningUser=person_org, OwningApplication=app)

        project = ifc_file.create_entity(
            "IfcProject",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            Name=plan["metadata"]["project_id"],
        )
        site = ifc_file.create_entity("IfcSite", GlobalId=_new_guid(ifcopenshell), OwnerHistory=owner_history, Name="Site")
        building = ifc_file.create_entity(
            "IfcBuilding",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            Name="High-End Commercial Kitchen",
        )
        storey = ifc_file.create_entity(
            "IfcBuildingStorey",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            Name="Kitchen Level",
        )

        body_context = _add_body_context(ifcopenshell, ifc_file)

        products = []
        for zone in plan["zones"]:
            products.append(
                _add_proxy(
                    ifcopenshell,
                    ifc_file,
                    owner_history,
                    body_context,
                    zone["name"],
                    "zone",
                    zone["x"],
                    zone["y"],
                    zone["width"],
                    zone["depth"],
                    ZONE_NOMINAL_HEIGHT_M,
                )
            )
        for item in plan["equipment"]:
            products.append(
                _add_proxy(
                    ifcopenshell,
                    ifc_file,
                    owner_history,
                    body_context,
                    item["tag"],
                    "equipment",
                    item["x"],
                    item["y"],
                    item["width_m"],
                    item["depth_m"],
                    item["height_m"],
                )
            )
        for item in plan["fixtures"]:
            products.append(
                _add_proxy(
                    ifcopenshell,
                    ifc_file,
                    owner_history,
                    body_context,
                    item["tag"],
                    item.get("kind", "fixture"),
                    item["x"],
                    item["y"],
                    item["width_m"],
                    item["depth_m"],
                    item["height_m"],
                )
            )

        ifc_file.create_entity(
            "IfcRelAggregates",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            RelatingObject=project,
            RelatedObjects=[site],
        )
        ifc_file.create_entity(
            "IfcRelAggregates",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            RelatingObject=site,
            RelatedObjects=[building],
        )
        ifc_file.create_entity(
            "IfcRelAggregates",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            RelatingObject=building,
            RelatedObjects=[storey],
        )
        ifc_file.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId=_new_guid(ifcopenshell),
            OwnerHistory=owner_history,
            RelatingStructure=storey,
            RelatedElements=products,
        )

        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        ifc_file.write(str(output))

        return {
            "success": True,
            "output_path": str(output),
            "zones": len(plan["zones"]),
            "equipment": len(plan["equipment"]),
            "fixtures": len(plan["fixtures"]),
            "products": len(products),
        }
    except Exception as exc:  # noqa: BLE001 - surface exporter failures to MCP callers
        return {"success": False, "error": str(exc)}


def query_kitchen_ifc(path: str, category: str | None = None) -> dict[str, Any]:
    """Query a generated kitchen IFC for element names grouped by ObjectType."""
    try:
        ifcopenshell = _load_ifcopenshell()
    except RuntimeError as exc:
        return {"success": False, "error": str(exc)}

    file_path = Path(path)
    if not file_path.exists():
        return {"success": False, "error": f"IFC file does not exist: {file_path}"}

    try:
        ifc_file = ifcopenshell.open(str(file_path))
        elements = []
        for element in ifc_file.by_type("IfcBuildingElementProxy"):
            object_type = getattr(element, "ObjectType", None)
            if category and object_type != category:
                continue
            elements.append(
                {
                    "global_id": getattr(element, "GlobalId", None),
                    "name": getattr(element, "Name", None),
                    "category": object_type,
                }
            )
        return {
            "success": True,
            "file": str(file_path),
            "category": category,
            "count": len(elements),
            "elements": elements,
        }
    except Exception as exc:  # noqa: BLE001 - surface query failures to MCP callers
        return {"success": False, "error": str(exc)}
