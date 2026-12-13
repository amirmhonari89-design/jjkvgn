#!/usr/bin/env python3
"""Emit an observed-environment runtime SBOM and exact version inventory.

This is NOT a lockfile: it reports the installed runtime dependency closure
from the environment in which the release build was performed.
"""
from __future__ import annotations
import json
import re
import tomllib
from collections import deque
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
ENV = dict(__import__("packaging.markers", fromlist=["default_environment"]).default_environment())


def distribution_for(name: str):
    try:
        return metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return None


def _license_from_bundled_file(dist):
    """Best-effort SPDX identification from a distribution's bundled license text."""
    candidates = []
    for item in dist.files or []:
        lowered = str(item).lower()
        # Only package-level dist-info license files are eligible here. Some
        # distributions (notably SymPy) ship licenses for bundled submodules;
        # those must never be attributed to the whole distribution.
        if ".dist-info/" not in lowered:
            continue
        base = lowered.rsplit("/", 1)[-1]
        if "license" in base or "copying" in base or "notice" in base:
            if lowered.endswith(('.txt', '/license', '.md')):
                candidates.append(item)
    candidates.sort(key=lambda item: (0 if "/licenses/license" in str(item).lower() else 1, str(item).lower()))
    for item in candidates:
        try:
            body = dist.locate_file(item).read_text(encoding="utf-8", errors="replace")[:12000]
        except Exception:
            continue
        low = body.lower()
        if "apache license" in low and "version 2.0" in low:
            return "Apache-2.0", str(item)
        # Prefer the distribution's primary BSD notice before checking for
        # bundled submodule notices that may mention MIT later in the same file.
        if "redistribution and use in source and binary forms" in low and "neither the name of the copyright holder" in low and "endorse" in low:
            return "BSD-3-Clause", str(item)
        if "redistribution and use in source and binary forms" in low and "neither the name of sympy" in low and "endorse" in low:
            return "BSD-3-Clause", str(item)
        if "mit license" in low or "permission is hereby granted, free of charge" in low:
            return "MIT", str(item)
        if "mozilla public license" in low:
            return "MPL-2.0", str(item)
    return None, None


def metadata_component(dist, direct: bool):
    md = dist.metadata
    name = canonicalize_name(md.get("Name", dist.name))
    version = dist.version
    licenses = []
    license_evidence = None
    expr = md.get("License-Expression")
    if expr:
        licenses.append({"license": {"id": expr}})
        license_evidence = "core_metadata_license_expression"
    elif md.get("License") and md.get("License").strip().lower() not in {"unknown", "n/a"}:
        license_text = md.get("License")
        if license_text.strip().lower() in {"bsd", "bsd license"}:
            bundled_id, bundled_file = _license_from_bundled_file(dist)
            if bundled_id:
                licenses.append({"license": {"id": bundled_id}})
                license_evidence = f"bundled_license_file:{bundled_file}"
            else:
                licenses.append({"license": {"name": license_text}})
                license_evidence = "core_metadata_license_name"
        else:
            licenses.append({"license": {"name": license_text}})
            license_evidence = "core_metadata_license_name"
    else:
        bundled_id, bundled_file = _license_from_bundled_file(dist)
        if bundled_id:
            licenses.append({"license": {"id": bundled_id}})
            license_evidence = f"bundled_license_file:{bundled_file}"
    urls = md.get_all("Project-URL") or []
    homepage = None
    for item in urls:
        if item.lower().startswith(("homepage,", "source,")):
            homepage = item.split(",", 1)[1].strip()
            break
    purl = f"pkg:pypi/{name}@{version}"
    props = [{"name": "observed_environment", "value": "current_build_interpreter"},
             {"name": "direct_dependency", "value": str(bool(direct)).lower()}]
    if license_evidence:
        props.append({"name": "license_evidence", "value": license_evidence})
    if not licenses:
        props.append({"name": "license_status", "value": "UNKNOWN_FROM_INSTALLED_METADATA_AND_BUNDLED_TEXT"})
    return {
        "type": "library", "bom-ref": purl, "name": name, "version": version,
        "purl": purl, "licenses": licenses, "description": md.get("Summary", ""),
        "externalReferences": ([{"type": "website", "url": homepage}] if homepage else []),
        "properties": props,
    }

roots = []
root_extras: dict[str, set[str]] = {}
for raw in PROJECT.get("dependencies", []):
    req = Requirement(raw)
    roots.append(req)
    root_extras.setdefault(canonicalize_name(req.name), set()).update(req.extras)

queue = deque((r.name, root_extras.get(canonicalize_name(r.name), set()), True, str(r)) for r in roots)
seen: dict[str, dict] = {}
missing = []
version_mismatches = []
edges = set()
while queue:
    name, extras, direct, source_req = queue.popleft()
    canonical = canonicalize_name(name)
    dist = distribution_for(canonical)
    if dist is None:
        missing.append({"name": canonical, "required_by": source_req})
        continue
    version = Version(dist.version)
    if direct:
        req = next(r for r in roots if canonicalize_name(r.name) == canonical)
        if req.specifier and version not in req.specifier:
            version_mismatches.append({"name": canonical, "observed": str(version), "required": str(req.specifier)})
    if canonical not in seen:
        seen[canonical] = {"dist": dist, "direct": direct}
    elif direct:
        seen[canonical]["direct"] = True
    for raw_dep in dist.requires or []:
        try:
            dep = Requirement(raw_dep)
        except Exception:
            continue
        active = False
        if dep.marker is None:
            active = True
        else:
            marker_env = dict(ENV)
            marker_env["extra"] = ""
            active = dep.marker.evaluate(marker_env)
            if not active:
                for extra in extras:
                    marker_env["extra"] = extra
                    if dep.marker.evaluate(marker_env):
                        active = True
                        break
        if not active:
            continue
        target = canonicalize_name(dep.name)
        edges.add((canonical, target))
        if target not in seen:
            queue.append((dep.name, set(dep.extras), False, f"{canonical} {raw_dep}"))

components = [metadata_component(v["dist"], v["direct"]) for _, v in sorted(seen.items())]
component_refs = {c["name"]: c["bom-ref"] for c in components}
dependencies = []
for parent in sorted(seen):
    depends = sorted({component_refs[child] for a, child in edges if a == parent and child in component_refs})
    dependencies.append({"ref": component_refs[parent], "dependsOn": depends})

now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
bom = {
    "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
    "metadata": {
        "timestamp": now,
        "tools": [{"vendor": "OpenAI", "name": "emit_runtime_sbom.py", "version": "1.0"}],
        "component": {"type": "application", "name": PROJECT["name"], "version": PROJECT["version"]},
        "properties": [
            {"name": "generation_basis", "value": "installed environment dependency closure"},
            {"name": "not_a_lockfile", "value": "true"},
            {"name": "license_review", "value": "metadata-only; project license is not set"},
        ],
    },
    "components": components, "dependencies": dependencies,
}
reports = ROOT / "reports"
reports.mkdir(exist_ok=True)
(reports / "SBOM_RUNTIME_OBSERVED_v1.0.json").write_text(json.dumps(bom, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
lock_lines = [f"# OBSERVED ENVIRONMENT VERSION INVENTORY — NOT A PORTABLE LOCKFILE", f"# Built at {now}", f"# Project {PROJECT['name']} {PROJECT['version']}"]
for c in sorted(components, key=lambda x: x["name"]):
    lock_lines.append(f"{c['name']}=={c['version']}")
(reports / "RUNTIME_DEPENDENCY_VERSION_INVENTORY.txt").write_text("\n".join(lock_lines) + "\n", encoding="utf-8")
summary = {
    "status": "PARTIAL" if missing or version_mismatches or any(not c["licenses"] for c in components) else "PASS_WITHIN_SCOPE",
    "project": f"{PROJECT['name']} {PROJECT['version']}",
    "observed_component_count": len(components),
    "direct_dependencies": sorted(c["name"] for c in components if any(p["name"] == "direct_dependency" and p["value"] == "true" for p in c["properties"])),
    "components_without_license_metadata": sorted(c["name"] for c in components if not c["licenses"]),
    "missing_dependencies": missing,
    "direct_requirement_version_mismatches": version_mismatches,
    "lockfile_committed": False,
    "pip_audit_available": False,
    "project_license": "NOT_SET",
    "limitations": [
        "The SBOM reflects only the installed runtime dependency closure in the current build environment.",
        "It is not a universal lockfile and does not verify package signatures or repository provenance.",
        "Vulnerability database audit was not run because pip-audit is unavailable and network access is not authorized for dependency resolution here.",
        "License metadata is a starting inventory, not legal review of source, documentation, assets, or datasets."
    ]
}
(reports / "DEPENDENCY_AUDIT_v1.0.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
