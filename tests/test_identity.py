"""JCR identity index: uniqueness, coverage, alias resolution and CLI."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from jcheng_devices import IdentityIndex, Registry

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "jcheng_devices", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _tmp_registry(tmp_path: Path) -> Path:
    """A full copy of the real registry so profiles stay schema-valid."""

    shutil.copytree(ROOT / "registry", tmp_path / "registry")
    (tmp_path / "registry" / "identity.yaml").unlink()
    return tmp_path


def _write_identity(root: Path, identities: list[dict]) -> None:
    (root / "registry" / "identity.yaml").write_text(
        yaml.safe_dump(
            {"schema_version": 1, "kind": "identity-index", "identities": identities},
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def _index(root: Path) -> IdentityIndex:
    return IdentityIndex.load(Registry.load(root))


def _real_entry(device_ref: str) -> dict:
    for entry in _index(ROOT).rows():
        if entry["device_ref"] == device_ref:
            return {
                "ecosystem_id": entry["ecosystem_id"],
                "kind": "device",
                "device_ref": device_ref,
                "legacy_aliases": list(entry["legacy_aliases"]),
            }
    raise AssertionError(device_ref)


# -- positive -------------------------------------------------------------


def test_the_repository_index_is_valid_and_covers_every_device():
    registry = Registry.load(ROOT)
    index = IdentityIndex.load(registry)
    assert index is not None
    assert index.ok, [issue.render() for issue in index.issues]
    assert len(index.entries) == 15
    for device_id in registry.devices:
        assert index.identity_for_device(device_id) is not None


def test_resolve_accepts_ecosystem_id_machine_id_device_id_and_alias():
    index = IdentityIndex.load(Registry.load(ROOT))
    assert index.resolve("JCR-ARM-001").ecosystem_id == "JCR-ARM-001"
    assert index.resolve("jcr-arm-001").ecosystem_id == "JCR-ARM-001"
    assert index.resolve("hiwonder.armpi-ultra").ecosystem_id == "JCR-ARM-001"
    assert index.resolve("ArmPi Ultra arm").ecosystem_id == "JCR-ARM-001"
    assert index.resolve("ARMPI_ULTRA").ecosystem_id == "JCR-MMR-001"
    assert index.resolve("PiPER X").ecosystem_id == "JCR-ARM-002"
    assert index.resolve("K27").ecosystem_id == "JCR-MMR-002"
    assert index.resolve("k27-control").ecosystem_id == "JCR-MMR-002"
    assert index.resolve("k27_dual_arm").ecosystem_id == "JCR-MMR-002"
    assert index.resolve("jcr-mmr-002").ecosystem_id == "JCR-MMR-002"


def test_the_piper_x_platform_keeps_two_units_of_one_profile():
    """A twin-arm platform must not need a second permanent id for the twin."""

    entry = IdentityIndex.load(Registry.load(ROOT)).resolve("bi_piper_follower")
    assert entry.kind == "platform"
    assert entry.components == ("agilex.piper-x", "agilex.agx-gripper")
    arms = [unit for unit in entry.units if unit.device_ref == "agilex.piper-x"]
    assert [(unit.role, unit.count) for unit in arms] == [("left", 1), ("right", 1)]
    grippers = [unit for unit in entry.units if unit.device_ref == "agilex.agx-gripper"]
    assert [(unit.role, unit.count) for unit in grippers] == [("gripper", 2)]


def test_an_asset_identity_has_no_device_profile():
    entry = IdentityIndex.load(Registry.load(ROOT)).resolve("Jetson Thor")
    assert entry.kind == "asset"
    assert entry.device_ref is None
    assert entry.components == ()
    assert entry.category == "EDGE"
    assert entry.source is not None


def test_the_k27_platform_records_its_source_and_components():
    entry = IdentityIndex.load(Registry.load(ROOT)).resolve("K27")
    assert entry.kind == "platform"
    assert entry.components == ("rokae.ar5l", "rokae.ar5r")
    assert entry.source is not None and "k27-control" in entry.source


def test_display_and_machine_ids_follow_the_standard():
    entry = IdentityIndex.load(Registry.load(ROOT)).resolve("JCR-VIS-001")
    assert entry.display_name == "JCR-VIS-001"
    assert entry.machine_id == "jcr-vis-001"


def test_unknown_name_is_not_guessed():
    index = IdentityIndex.load(Registry.load(ROOT))
    with pytest.raises(KeyError):
        index.resolve("armpi")
    with pytest.raises(KeyError):
        index.resolve("")


# -- negative -------------------------------------------------------------


def test_duplicate_ecosystem_id_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra")
    _write_identity(
        root,
        [entry, {**entry, "device_ref": "intel.realsense-d435i"}],
    )
    result = _index(root)
    assert any(issue.code == "duplicate" for issue in result.issues)


def test_unknown_device_ref_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [{"ecosystem_id": "JCR-ARM-001", "kind": "device", "device_ref": "nobody.arm"}],
    )
    result = _index(root)
    assert any(issue.code == "device_ref" for issue in result.issues)


def test_a_device_cannot_have_two_identities(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra")
    _write_identity(
        root,
        [
            entry,
            {
                "ecosystem_id": "JCR-ARM-099",
                "kind": "device",
                "device_ref": "hiwonder.armpi-ultra",
            },
        ],
    )
    result = _index(root)
    assert any(issue.code == "duplicate" for issue in result.issues)


def test_missing_coverage_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [_real_entry("hiwonder.armpi-ultra")],
    )
    result = _index(root)
    coverage = [issue for issue in result.issues if issue.code == "coverage"]
    assert len(coverage) == 9


def test_an_alias_may_not_resolve_to_two_identities(tmp_path):
    root = _tmp_registry(tmp_path)
    first = _real_entry("hiwonder.armpi-ultra")
    second = _real_entry("agilex.piper-x")
    first["legacy_aliases"] = ["shared alias"]
    second["legacy_aliases"] = ["Shared Alias"]
    _write_identity(root, [first, second])
    result = _index(root)
    assert any(issue.code == "alias" for issue in result.issues)


def test_invalid_ecosystem_id_format_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [{"ecosystem_id": "JCR-arm-1", "kind": "device", "device_ref": "hiwonder.armpi-ultra"}],
    )
    result = _index(root)
    assert any(issue.code == "id" for issue in result.issues)


def test_a_non_mapping_identity_file_is_rejected_not_crashed(tmp_path):
    root = _tmp_registry(tmp_path)
    (root / "registry" / "identity.yaml").write_text("- not\n- a mapping\n", encoding="utf-8")
    result = _index(root)
    assert any(issue.code == "index" for issue in result.issues)


def test_an_alias_that_shadows_an_id_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    arm = _real_entry("hiwonder.armpi-ultra")
    piper = _real_entry("agilex.piper-x")
    arm["legacy_aliases"] = ["jcr-arm-002"]
    _write_identity(root, [arm, piper])
    result = _index(root)
    assert any(issue.code == "alias" for issue in result.issues)


def test_an_unknown_or_misspelled_key_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra")
    del entry["legacy_aliases"]
    entry["legacy_alias"] = ["ArmPi Ultra arm"]  # singular typo
    _write_identity(root, [entry])
    result = _index(root)
    assert any(issue.code == "schema" for issue in result.issues)


def test_kind_specific_fields_are_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            {
                "ecosystem_id": "JCR-MMR-001",
                "kind": "platform",
                "device_ref": "hiwonder.armpi-ultra",
                "components": ["hiwonder.armpi-ultra"],
            },
            {
                "ecosystem_id": "JCR-ARM-001",
                "kind": "device",
                "device_ref": "hiwonder.armpi-ultra",
                "components": ["nobody.arm"],
                "source": "somewhere",
            },
        ],
    )
    result = _index(root)
    assert sum(issue.code == "kind" for issue in result.issues) == 3


def test_a_padded_alias_is_stored_trimmed_and_resolves(tmp_path):
    root = _tmp_registry(tmp_path)
    entries = [_real_entry(device) for device in Registry.load(ROOT).devices]
    target = next(e for e in entries if e["device_ref"] == "hiwonder.armpi-ultra")
    target["legacy_aliases"] = ["  ArmPi Ultra arm  "]
    _write_identity(root, entries)
    result = _index(root)
    assert result.ok, [issue.render() for issue in result.issues]
    assert result.resolve("ArmPi Ultra arm").ecosystem_id == "JCR-ARM-001"


def test_duplicate_alias_within_one_entry_has_a_clear_message(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra")
    entry["legacy_aliases"] = ["ArmPi Ultra arm", "armpi ultra arm"]
    _write_identity(root, [entry])
    result = _index(root)
    alias_issues = [issue for issue in result.issues if issue.code == "alias"]
    assert alias_issues
    assert "duplicate alias within the entry" in alias_issues[0].message


def test_cli_refuses_to_resolve_from_a_broken_index(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [{"ecosystem_id": "BAD", "kind": "device", "device_ref": "hiwonder.armpi-ultra"}],
    )
    resolved = _run("--root", str(root), "identity", "resolve", "hiwonder.armpi-ultra")
    assert resolved.returncode == 1
    assert "refusing to resolve" in resolved.stderr
    listed = _run("--root", str(root), "identity", "list")
    assert listed.returncode == 1
    checked = _run("--root", str(root), "identity", "check")
    assert checked.returncode == 1
    validated = _run("--root", str(root), "validate", "--json")
    assert validated.returncode == 1
    assert json.loads(validated.stdout)["ok"] is False


def test_an_invalid_platform_source_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            {
                "ecosystem_id": "JCR-MMR-002",
                "kind": "platform",
                "components": ["hiwonder.armpi-ultra"],
                "source": "",
            }
        ],
    )
    result = _index(root)
    assert any(issue.code == "source" for issue in result.issues)


def test_unknown_platform_component_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            {
                "ecosystem_id": "JCR-MMR-001",
                "kind": "platform",
                "components": ["nobody.arm"],
            }
        ],
    )
    result = _index(root)
    assert any(issue.code == "components" for issue in result.issues)


# -- CLI ------------------------------------------------------------------


def test_cli_identity_check_passes():
    result = _run("identity", "check", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["identities"] == 15


def test_cli_identity_resolve_prints_the_ecosystem_id():
    result = _run("identity", "resolve", "armpi_ultra")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "JCR-MMR-001"


def test_cli_identity_resolve_unknown_exits_2():
    result = _run("identity", "resolve", "does-not-exist")
    assert result.returncode == 2
    assert "unknown JCR identity" in result.stderr


def test_cli_validate_reports_the_identity_count():
    result = _run("validate", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["identities"] == 15


# -- component units, asset kind and category mapping ---------------------


def _platform_entry(components: list, ecosystem_id: str = "JCR-MMR-009") -> dict:
    return {
        "ecosystem_id": ecosystem_id,
        "kind": "platform",
        "components": components,
        "source": "unit test",
    }


def test_two_units_of_one_profile_with_distinct_roles_are_accepted(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            _real_entry("hiwonder.armpi-ultra"),
            _real_entry("hiwonder.armpi-ultra-gripper"),
            _real_entry("hiwonder.armpi-ultra-chassis"),
            _platform_entry(
                [
                    {"device_ref": "hiwonder.armpi-ultra", "role": "left"},
                    {"device_ref": "hiwonder.armpi-ultra", "role": "right"},
                ]
            ),
        ],
    )
    result = _index(root)
    assert not [issue for issue in result.issues if issue.code in ("components", "role", "duplicate")]
    entry = result.entries["JCR-MMR-009"]
    assert entry.components == ("hiwonder.armpi-ultra",)
    assert [unit.role for unit in entry.units] == ["left", "right"]


def test_the_same_component_and_role_twice_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            _real_entry("hiwonder.armpi-ultra"),
            _real_entry("hiwonder.armpi-ultra-gripper"),
            _real_entry("hiwonder.armpi-ultra-chassis"),
            _platform_entry(
                [
                    {"device_ref": "hiwonder.armpi-ultra", "role": "left"},
                    {"device_ref": "hiwonder.armpi-ultra", "role": "left"},
                ]
            ),
        ],
    )
    result = _index(root)
    assert any(issue.code == "duplicate" for issue in result.issues)


def test_an_unknown_component_key_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            _real_entry("hiwonder.armpi-ultra"),
            _real_entry("hiwonder.armpi-ultra-gripper"),
            _real_entry("hiwonder.armpi-ultra-chassis"),
            _platform_entry(
                [{"device_ref": "hiwonder.armpi-ultra", "side": "left"}]
            ),
        ],
    )
    assert any(issue.code == "schema" for issue in _index(root).issues)


def test_a_bad_role_or_count_is_rejected(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            _real_entry("hiwonder.armpi-ultra"),
            _real_entry("hiwonder.armpi-ultra-gripper"),
            _real_entry("hiwonder.armpi-ultra-chassis"),
            _platform_entry([{"device_ref": "hiwonder.armpi-ultra", "role": "Left Arm"}]),
        ],
    )
    assert any(issue.code == "role" for issue in _index(root).issues)

    _write_identity(
        root,
        [
            _real_entry("hiwonder.armpi-ultra"),
            _real_entry("hiwonder.armpi-ultra-gripper"),
            _real_entry("hiwonder.armpi-ultra-chassis"),
            _platform_entry([{"device_ref": "hiwonder.armpi-ultra", "count": 0}]),
        ],
    )
    assert any(issue.code == "components" for issue in _index(root).issues)


def test_a_device_category_must_match_the_profile_category(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra-chassis")
    entry["ecosystem_id"] = "JCR-ARM-009"
    _write_identity(root, [entry])
    issues = _index(root).issues
    assert any(issue.code == "category" for issue in issues)


def test_a_platform_or_asset_id_cannot_be_a_device(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra")
    entry["ecosystem_id"] = "JCR-EDGE-009"
    _write_identity(root, [entry])
    assert any(issue.code == "category" for issue in _index(root).issues)


def test_an_asset_needs_a_source_and_notes(tmp_path):
    root = _tmp_registry(tmp_path)
    _write_identity(
        root,
        [
            {"ecosystem_id": "JCR-EDGE-009", "kind": "asset"},
        ],
    )
    codes = {issue.code for issue in _index(root).issues}
    assert "source" in codes
    assert "notes" in codes


def test_an_asset_may_not_carry_a_device_ref(tmp_path):
    root = _tmp_registry(tmp_path)
    entry = _real_entry("hiwonder.armpi-ultra")
    entry["ecosystem_id"] = "JCR-EDGE-009"
    entry["kind"] = "asset"
    entry["source"] = "unit test"
    entry["notes"] = "a compute unit with no profile"
    _write_identity(root, [entry])
    assert any(issue.code == "kind" for issue in _index(root).issues)
