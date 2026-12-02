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
TOP_LEVEL_KEYS = frozenset(
    {"schema_version", "kind", "standard", "description", "notes", "identities"}
)
ENTRY_KEYS = frozenset(
    {
        "ecosystem_id",
        "kind",
        "device_ref",
        "components",
        "source",
        "legacy_aliases",
        "notes",
    }
)


@dataclass(frozen=True)
class IdentityEntry:
    """One ecosystem identity and the registry data it points at."""

    ecosystem_id: str
    kind: str
    device_ref: str | None
    components: tuple[str, ...]
    legacy_aliases: tuple[str, ...]
    source: str | None = None
    notes: str = ""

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
            "device_ref": self.device_ref,
            "components": list(self.components),
            "source": self.source,
            "legacy_aliases": list(self.legacy_aliases),
            "notes": self.notes,
        }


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
            if kind not in ("device", "platform"):
                issues.append(Issue("kind", f"{ecosystem_id}: kind must be device or platform", ecosystem_id))
                continue

            device_ref = raw.get("device_ref")
            components_raw = raw.get("components", [])
            aliases_raw = raw.get("legacy_aliases", [])
            source: str | None = None

            if kind == "device":
                if "source" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: device kind must not define source", ecosystem_id)
                    )
                if "components" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: device kind must not define components", ecosystem_id)
                    )
                if not isinstance(device_ref, str) or not device_ref:
                    issues.append(Issue("device_ref", f"{ecosystem_id}: device kind needs device_ref", ecosystem_id))
                    continue
                if device_ref not in registry.devices:
                    issues.append(
                        Issue("device_ref", f"{ecosystem_id}: unknown device_ref: {device_ref}", ecosystem_id)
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
                components: tuple[str, ...] = ()
            else:  # platform
                if "device_ref" in raw:
                    issues.append(
                        Issue("kind", f"{ecosystem_id}: platform kind must not define device_ref", ecosystem_id)
                    )
                if "source" in raw:
                    source_raw = raw.get("source")
                    if not isinstance(source_raw, str) or not source_raw.strip():
                        issues.append(
                            Issue("source", f"{ecosystem_id}: source must be a non-empty string", ecosystem_id)
                        )
                    else:
                        source = source_raw.strip()
                if not isinstance(components_raw, list) or not components_raw:
                    issues.append(
                        Issue("components", f"{ecosystem_id}: platform kind needs a non-empty components list", ecosystem_id)
                    )
                    continue
                components = tuple(
                    component for component in components_raw if isinstance(component, str)
                )
                if len(components) != len(components_raw):
                    issues.append(
                        Issue("components", f"{ecosystem_id}: every component must be a string", ecosystem_id)
                    )
                for component in components:
                    if component not in registry.devices:
                        issues.append(
                            Issue("components", f"{ecosystem_id}: unknown component: {component}", ecosystem_id)
                        )
                device_ref = None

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
                components=components,
                legacy_aliases=aliases,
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
