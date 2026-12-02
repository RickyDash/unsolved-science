"""Universal Verifier Plugin Registry covering all 6 scientific domains."""
from __future__ import annotations

from verifiers.base import DomainVerifier
from verifiers.bio_cellgemma import BioCellGemmaVerifier
from verifiers.chem_materials import ChemMaterialsVerifier
from verifiers.climate_earth import ClimateEarthVerifier
from verifiers.cs_algorithms import CSAlgorithmsVerifier
from verifiers.math_lean import MathLeanVerifier
from verifiers.physics_quantum import PhysicsQuantumVerifier

PLUGINS: dict[str, DomainVerifier] = {
    "math_lean": MathLeanVerifier(),
    "bio_cellgemma": BioCellGemmaVerifier(),
    "chem_materials": ChemMaterialsVerifier(),
    "physics_quantum": PhysicsQuantumVerifier(),
    "cs_algorithms": CSAlgorithmsVerifier(),
    "climate_earth": ClimateEarthVerifier(),
}

PREFIX_TO_PLUGIN: dict[str, str] = {
    "MATH": "math_lean",
    "FORM": "math_lean",
    "ARXM": "math_lean",
    "BIO": "bio_cellgemma",
    "HLTH": "bio_cellgemma",
    "MED": "bio_cellgemma",
    "PHARM": "bio_cellgemma",
    "PROT": "bio_cellgemma",
    "NEURO": "bio_cellgemma",
    "CHEM": "chem_materials",
    "MAT": "chem_materials",
    "PHYS": "physics_quantum",
    "ASTR": "physics_quantum",
    "ARXP": "physics_quantum",
    "CS": "cs_algorithms",
    "INFO": "cs_algorithms",
    "ARXC": "cs_algorithms",
    "GEO": "climate_earth",
    "CLIM": "climate_earth",
    "ENV": "climate_earth",
}


def resolve_plugin(problem_id: str, plugin_override: str | None = None) -> DomainVerifier:
    if plugin_override:
        key = plugin_override.strip().lower()
        if key not in PLUGINS:
            raise KeyError(f"Unknown verifier plugin {key!r}. Available: {sorted(PLUGINS)}")
        return PLUGINS[key]
    prefix = problem_id.upper().split("-", 1)[0]
    key = PREFIX_TO_PLUGIN.get(prefix, "math_lean")
    return PLUGINS[key]
