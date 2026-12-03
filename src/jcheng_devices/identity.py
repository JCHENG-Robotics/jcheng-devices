"""JCR ecosystem identity index: validation, coverage and alias resolution.

The index in ``registry/identity.yaml`` aligns the ecosystem identity (``JCR-*``)
with the device facts in ``registry/devices/*.yaml``. It is deliberately a view:
it adds no device, capability or runtime surface, and it never rewrites a vendor
or hardware name. Loading is offline and deterministic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import Issue, LoadError
from .loading import load_yaml
from .registry import Registry

IDENTITY_INDEX_PATH = Path("registry") / "identity.yaml"
IDENTITY_CATEGORIES = ("ARM", "MOB", "MMR", "TEL", "VIS", "EDGE", "STA", "EE", "SIM", "CTL")
ECOSYSTEM_ID_RE = re.compile(
    r"^JCR-(" + "|".join(IDENTITY_CATEGORIES) + r")-[0-9]{3}$"
)
# Which registered profile category can carry which ecosystem category. A
# device identity must point at a profile of the matching kind; anything else
# is either a composite platform (MMR/SIM) or an index-only asset (EDGE/STA/CTL).
CATEGORY_PROFILE = {
    "ARM": "arm",
    "MOB": "mobile_base",
    "EE": "end_effector",
    "VIS": "sensor",
    "TEL": "teleop_device",
}
PLATFORM_CATEGORIES = ("MMR", "SIM")
ASSET_CATEGORIES = ("EDGE", "STA", "CTL")
COMPONENT_KEYS = frozenset({"device_ref", "role", "count"})
ROLE_RE = re.compile(r"^[a-z][a-z0-9_]{0,15}$")
MAX_UNITS_PER_COMPONENT = 16
TOP_LEVEL_KEYS = frozenset(
    {"schema_version", "kind", "standard", "description", "notes", "identities"}
)
ENTRY_KEYS = frozenset(
    {
        "ecosystem_id",
        "kind",
        "category",
        "device_ref",
        "components",
        "source",
        "legacy_aliases",
        "notes",
    }
)


@dataclass(frozen=True)
class ComponentUnit:
    """One device unit inside a platform entry.

    ``role`` names the unit's function inside the assembly (``left``,
    ``gripper``, ``chassis``). It is a label within one platform, not an id: two
    units of the same profile (a twin-arm platform) stay one hardware identity
    and are told apart by role, so no permanent ``JCR-*`` id is invented for the
    second unit. ``count`` is the number of identical units with that role.
    """

    device_ref: str
    role: str | None = None
    count: int = 1

    def as_dict(self) -> dict[str, Any]:
        return {"device_ref": self.device_ref, "role": self.role, "count": self.count}


@dataclass(frozen=True)
class IdentityEntry:
    """One ecosystem identity and the registry data it points at."""

    ecosystem_id: str
    kind: str
    device_ref: str | None
    units: tuple[ComponentUnit, ...]
    legacy_aliases: tuple[str, ...]
    category: str | None = None
    source: str | None = None
    notes: str = ""

    @property
    def components(self) -> tuple[str, ...]:
        """The distinct device refs of a platform, in index order."""

        seen: list[str] = []
        for unit in self.units:
            if unit.device_ref not in seen:
                seen.append(unit.device_ref)
        return tuple(seen)

    @property
    def display_name(self) -> str:
        """Human-facing name: the upper-case ecosystem id."""

        return self.ecosystem_id

    @property
    def machine_id(self) -> str:
        """Machine-readable name: the lower-case ecosystem id."""

        return self.ecosystem_id.lower()

    def as_dict(self) -> dict[str, Any]:
        return {
            "ecosystem_id": self.ecosystem_id,
            "display_name": self.display_name,
            "machine_id": self.machine_id,
            "kind": self.kind,
            "category": self.category,
            "device_ref": self.device_ref,
            "components": list(self.components),
            "units": [unit.as_dict() for unit in self.units],
            "source": self.source,
            "legacy_aliases": list(self.legacy_aliases),
            "notes": self.notes,
        }


def _parse_source(raw: dict[str, Any], ecosystem_id: str, issues: list[Issue]) -> str | None:
    """Read the optional ``source`` provenance string of a non-device entry."""

    if "source" not in raw:
        return None
    source_raw = raw.get("source")
    if not isinstance(source_raw, str) or not source_raw.strip():
        issues.append(
            Issue("source", f"{ecosystem_id}: source must be a non-empty string", ecosystem_id)
        )
        return None
    return source_raw.strip()


def _parse_components(
    raw_components: list[Any],
    ecosystem_id: str,
    registry: Registry,
    issues: list[Issue],
) -> tuple[ComponentUnit, ...]:
    """Parse platform components: device refs, optionally with role and count.

    A plain string stays legal for a single unit. A mapping names a role so two
    units of the same profile can appear in one platform without either unit
    getting its own permanent id.
    """

    units: list[ComponentUnit] = []
    seen: dict[tuple[str, str | None], int] = {}
    ok = True

    for raw_component in raw_components:
        if isinstance(raw_component, str):
            device_ref = raw_component.strip()
            role: str | None = None
            count = 1
            if not device_ref:
                issues.append(Issue("components", f"{ecosystem_id}: empty component", ecosystem_id))
                ok = False
                continue
        elif isinstance(raw_component, dict):
            unknown = sorted(set(raw_component) - COMPONENT_KEYS)
            if unknown:
                issues.append(
                    Issue(
                        "schema",
                        f"{ecosystem_id}: unknown component key(s): {', '.join(unknown)}",
                        ecosystem_id,
                    )
                )
                ok = False
                continue
            device_ref = raw_component.get("device_ref")
            if not isinstance(device_ref, str) or not device_ref.strip():
                issues.append(
                    Issue("components", f"{ecosystem_id}: component needs device_ref", ecosystem_id)
                )
                ok = False
                continue
            device_ref = device_ref.strip()
            role = raw_component.get("role")
            if role is not None:
                if not isinstance(role, str) or not ROLE_RE.fullmatch(role):
                    issues.append(
                        Issue(
                            "role",
                            f"{ecosystem_id}: role {role!r} must match "
                            "[a-z][a-z0-9_]{0,15}",
                            ecosystem_id,
                        )
                    )
                    ok = False
                    continue
            count = raw_component.get("count", 1)
            if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= MAX_UNITS_PER_COMPONENT:
                issues.append(
                    Issue(
                        "components",
                        f"{ecosystem_id}: count must be an integer 1..{MAX_UNITS_PER_COMPONENT}",
                        ecosystem_id,
                    )
                )
                ok = False
                continue
        else:
            issues.append(
                Issue("components", f"{ecosystem_id}: a component must be a string or a mapping", ecosystem_id)
            )
            ok = False
            continue

        if device_ref not in registry.devices:
            issues.append(Issue("components", f"{ecosystem_id}: unknown component: {device_ref}", ecosystem_id))
            ok = False
            continue

        key = (device_ref, role)
        if key in seen:
            issues.append(
                Issue(
                    "duplicate",
                    f"{ecosystem_id}: component {device_ref} with role {role!r} appears twice; "
                    "use count for identical units or a distinct role",
                    ecosystem_id,
                )
            )
            ok = False
            continue
        seen[key] = count
        units.append(ComponentUnit(device_ref=device_ref, role=role, count=count))

    return tuple(units) if ok else ()


@dataclass
class IdentityIndex:
    """A validated view of ``registry/identity.yaml``."""

    root: Path
    entries: dict[str, IdentityEntry]
    issues: list[Issue] = field(default_factory=list)

    @classmethod
    def load(cls, registry: Registry) -> "IdentityIndex | None":
        """Load and validate the index, or return ``None`` when it is absent.

        Absence is allowed so a temporary registry (tests, fixtures) still
        validates. The repository gate requires the file to exist.
        """

        path = registry.root / IDENTITY_INDEX_PATH
        if not path.is_file():
            return None
        try:
            data = load_yaml(path)
        except LoadError as exc:
            return cls(registry.root, {}, [Issue("index", str(exc), str(path))])
        if not isinstance(data, dict):
            return cls(
                registry.root,
                {},
                [Issue("index", "identity.yaml must be a mapping", str(path))],
            )

        issues: list[Issue] = []
        if data.get("schema_version") != 1:
            issues.append(Issue("index", "identity.yaml schema_version must be 1", str(path)))
        if data.get("kind") != "identity-index":
            issues.append(Issue("index", "identity.yaml kind must be identity-index", str(path)))
        # Fail closed on a misspelled key: silently ignoring `legacy_alias`
        # (singular) would make aliases disappear without an error.
        for key in sorted(set(data) - TOP_LEVEL_KEYS):
            issues.append(Issue("schema", f"unknown top-level key: {key}", str(path)))

        raw_entries = data.get("identities")
        if not isinstance(raw_entries, list) or not raw_entries:
            issues.append(Issue("index", "identity.yaml identities must be a non-empty list", str(path)))
            return cls(registry.root, {}, issues)

        entries: dict[str, IdentityEntry] = {}
        seen_ids: set[str] = set()
        device_refs: dict[str, str] = {}
        alias_owners: dict[str, str] = {}

        for raw in raw_entries:
            if not isinstance(raw, dict):
                issues.append(Issue("index", "each identity entry must be a mapping", str(path)))
                continue
            for key in sorted(set(raw) - ENTRY_KEYS):
                issues.append(
                    Issue("schema", f"unknown identity key: {key}", str(raw.get("ecosystem_id", path)))
                )
            ecosystem_id = raw.get("ecosystem_id")
            if not isinstance(ecosystem_id, str) or not ECOSYSTEM_ID_RE.fullmatch(ecosystem_id):
                issues.append(
                    Issue(
                        "id",
                        f"invalid ecosystem_id: {ecosystem_id!r}; expected "
                        "JCR-<CATEGORY>-<NNN> upper case",
                        str(path),
                    )
                )
                continue
            if ecosystem_id in seen_ids:
                issues.append(Issue("duplicate", f"duplicate ecosystem_id: {ecosystem_id}", ecosystem_id))
                continue
            seen_ids.add(ecosystem_id)

            kind = raw.get("kind")
            if kind not in ("device", "platform", "asset"):
                issues.append(
                    Issue("kind", f"{ecosystem_id}: kind must be device, platform or asset", ecosystem_id)
                )
                continue

            category = ecosystem_id.split("-")[1]
            device_ref = raw.get("device_ref")
            components_raw = raw.get("components", [])
            aliases_raw = raw.get("legacy_aliases", [])
            source: str | None = None
            units: tuple[ComponentUnit, ...] = ()

            if kind == "device":
                if "source" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: device kind must not define source", ecosystem_id)
                    )
                if "components" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: device kind must not define components", ecosystem_id)
                    )
                if "category" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: the category comes from the id prefix", ecosystem_id)
                    )
                if category not in CATEGORY_PROFILE:
                    issues.append(
                        Issue(
                            "category",
                            f"{ecosystem_id}: JCR-{category} cannot be a device identity; "
                            "use kind: platform for MMR/SIM and kind: asset for EDGE/STA/CTL",
                            ecosystem_id,
                        )
                    )
                    continue
                if not isinstance(device_ref, str) or not device_ref:
                    issues.append(Issue("device_ref", f"{ecosystem_id}: device kind needs device_ref", ecosystem_id))
                    continue
                if device_ref not in registry.devices:
                    issues.append(
                        Issue("device_ref", f"{ecosystem_id}: unknown device_ref: {device_ref}", ecosystem_id)
                    )
                    continue
                expected = CATEGORY_PROFILE[category]
                actual = registry.devices[device_ref].profile.get("category")
                if actual != expected:
                    issues.append(
                        Issue(
                            "category",
                            f"{ecosystem_id}: JCR-{category} needs a {expected!r} profile, "
                            f"{device_ref} is {actual!r}",
                            ecosystem_id,
                        )
                    )
                    continue
                if device_ref in device_refs:
                    issues.append(
                        Issue(
                            "duplicate",
                            f"device {device_ref} is claimed by {device_refs[device_ref]} and {ecosystem_id}",
                            ecosystem_id,
                        )
                    )
                    continue
                device_refs[device_ref] = ecosystem_id
            elif kind == "platform":
                if category not in PLATFORM_CATEGORIES:
                    issues.append(
                        Issue(
                            "category",
                            f"{ecosystem_id}: a platform identity is JCR-MMR or JCR-SIM",
                            ecosystem_id,
                        )
                    )
                    continue
                if "device_ref" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: platform kind must not define device_ref", ecosystem_id)
                    )
                if "category" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: the category comes from the id prefix", ecosystem_id)
                    )
                source = _parse_source(raw, ecosystem_id, issues)
                if not isinstance(components_raw, list) or not components_raw:
                    issues.append(
                        Issue("components", f"{ecosystem_id}: platform kind needs a non-empty components list", ecosystem_id)
                    )
                    continue
                units = _parse_components(
                    components_raw, ecosystem_id, registry, issues
                )
                if not units:
                    continue
                device_ref = None
            else:  # asset: an index-only unit with no device profile
                if category not in ASSET_CATEGORIES:
                    issues.append(
                        Issue(
                            "category",
                            f"{ecosystem_id}: an asset identity is JCR-EDGE, JCR-STA or JCR-CTL",
                            ecosystem_id,
                        )
                    )
                    continue
                if "device_ref" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: asset kind must not define device_ref", ecosystem_id)
                    )
                if "components" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: asset kind must not define components", ecosystem_id)
                    )
                source = _parse_source(raw, ecosystem_id, issues)
                if source is None:
                    issues.append(
                        Issue(
                            "source",
                            f"{ecosystem_id}: asset kind needs a source; without one the unit "
                            "is an unverifiable claim",
                            ecosystem_id,
                        )
                    )
                if len(str(raw.get("notes", "")).strip()) < 10:
                    issues.append(
                        Issue(
                            "notes",
                            f"{ecosystem_id}: asset kind needs notes naming what the unit is "
                            "and why it has no device profile",
                            ecosystem_id,
                        )
                    )

            if not isinstance(aliases_raw, list):
                issues.append(Issue("alias", f"{ecosystem_id}: legacy_aliases must be a list", ecosystem_id))
                aliases: tuple[str, ...] = ()
            else:
                aliases_list: list[str] = []
                for alias in aliases_raw:
                    if not isinstance(alias, str) or not alias.strip():
                        issues.append(Issue("alias", f"{ecosystem_id}: empty alias", ecosystem_id))
                        continue
                    stored = alias.strip()
                    key = stored.lower()
                    if key in alias_owners:
                        owner = alias_owners[key]
                        message = (
                            f"duplicate alias within the entry: {stored!r}"
                            if owner == ecosystem_id
                            else f"alias {stored!r} resolves to both {owner} and {ecosystem_id}"
                        )
                        issues.append(Issue("alias", message, ecosystem_id))
                        continue
                    alias_owners[key] = ecosystem_id
                    aliases_list.append(stored)
                aliases = tuple(aliases_list)

            entries[ecosystem_id] = IdentityEntry(
                ecosystem_id=ecosystem_id,
                kind=kind,
                device_ref=device_ref,
                units=units,
                legacy_aliases=aliases,
                category=category,
                source=source,
                notes=str(raw.get("notes", "")),
            )

        # Coverage: every registered device has exactly one ecosystem identity.
        for device_id in sorted(registry.devices):
            if device_id not in device_refs:
                issues.append(
                    Issue(
                        "coverage",
                        f"registered device has no ecosystem identity: {device_id}",
                        device_id,
                    )
                )

        # An alias must not shadow an id: resolution gives ids precedence, so a
        # shadowing alias would be unreachable and the intent ambiguous.
        reserved = {ecosystem_id.lower() for ecosystem_id in entries}
        reserved.update(device_refs)
        for entry in entries.values():
            for alias in entry.legacy_aliases:
                if alias.lower() in reserved:
                    issues.append(
                        Issue(
                            "alias",
                            f"{entry.ecosystem_id}: alias {alias!r} shadows an "
                            "ecosystem id or device id",
                            entry.ecosystem_id,
                        )
                    )

        return cls(registry.root, entries, issues)

    @property
    def ok(self) -> bool:
        return not self.issues

    def resolve(self, name: str) -> IdentityEntry:
        """Resolve an ecosystem id, a registry device id or a legacy alias.

        Matching is case-insensitive and deterministic. A name that matches no
        entry raises ``KeyError``; it is never guessed.
        """

        if not isinstance(name, str) or not name.strip():
            raise KeyError("empty identity name")
        probe = name.strip().lower()

        for entry in self.entries.values():
            if entry.ecosystem_id.lower() == probe:
                return entry
        for entry in self.entries.values():
            if entry.device_ref is not None and entry.device_ref.lower() == probe:
                return entry
        for entry in self.entries.values():
            if any(alias.lower() == probe for alias in entry.legacy_aliases):
                return entry
        raise KeyError(f"unknown JCR identity: {name}")

    def identity_for_device(self, device_id: str) -> IdentityEntry | None:
        for entry in self.entries.values():
            if entry.device_ref == device_id:
                return entry
        return None

    def rows(self) -> list[dict[str, Any]]:
        return [self.entries[key].as_dict() for key in sorted(self.entries)]
