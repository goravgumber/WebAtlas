"""JSON Schema & Pydantic validation utilities for WebAtlas outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
from referencing import Registry, Resource

DEFAULT_SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas"


def _build_registry(schema_dir: Path) -> Registry:
    registry = Registry()
    for schema_file in schema_dir.glob("*.schema.json"):
        data = json.loads(schema_file.read_text(encoding="utf-8"))
        resource = Resource.from_contents(data)
        registry = registry.with_resource(schema_file.name, resource)
        if "$id" in data:
            registry = registry.with_resource(data["$id"], resource)
    return registry


def validate_json_against_schema(
    data: Any,
    schema_name: str,
    schema_dir: Path = DEFAULT_SCHEMA_DIR,
) -> list[str]:
    """Validate a Python dict/list against a named schema in schemas/. Returns error messages."""
    schema_path = schema_dir / schema_name
    if not schema_path.exists():
        return [f"Schema not found: {schema_path}"]

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    registry = _build_registry(schema_dir)
    validator = jsonschema.Draft202012Validator(schema, registry=registry)
    errors: list[str] = []
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{loc}: {err.message}")
    return errors


def validate_output_directory(
    output_dir: Path,
    schema_dir: Path = DEFAULT_SCHEMA_DIR,
) -> dict[str, list[str]]:
    """Validate generated JSON files in a WebAtlas output directory."""
    report: dict[str, list[str]] = {}

    blueprint_file = output_dir / "website-blueprint.json"
    if blueprint_file.exists():
        data = json.loads(blueprint_file.read_text(encoding="utf-8"))
        report[str(blueprint_file)] = validate_json_against_schema(
            data, "website-blueprint.schema.json", schema_dir
        )

    routes_file = output_dir / "discovery" / "routes.json"
    if routes_file.exists():
        routes = json.loads(routes_file.read_text(encoding="utf-8"))
        route_errs: list[str] = []
        for idx, r in enumerate(routes):
            for e in validate_json_against_schema(r, "route.schema.json", schema_dir):
                route_errs.append(f"[{idx}] {e}")
        report[str(routes_file)] = route_errs

    pages_dir = output_dir / "pages"
    if pages_dir.exists():
        for pf in sorted(pages_dir.glob("*.json")):
            pdata = json.loads(pf.read_text(encoding="utf-8"))
            report[str(pf)] = validate_json_against_schema(
                pdata, "page.schema.json", schema_dir
            )

    interactions_file = output_dir / "functionality" / "interactions.json"
    if interactions_file.exists():
        interactions = json.loads(interactions_file.read_text(encoding="utf-8"))
        int_errs: list[str] = []
        for idx, item in enumerate(interactions):
            for e in validate_json_against_schema(
                item, "interaction.schema.json", schema_dir
            ):
                int_errs.append(f"[{idx}] {e}")
        report[str(interactions_file)] = int_errs

    return report
