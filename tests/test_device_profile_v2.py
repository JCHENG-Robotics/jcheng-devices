"""device-profile.v2 schema, conditional servo_id and mixed-version loading."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from jcheng_devices.loading import load_yaml
from jcheng_devices.registry import Registry
from jcheng_devices.validation import (
    DEVICE_SCHEMA_V1,
    DEVICE_SCHEMA_V2,
    device_schema_name,
    load_schema,
)

ROOT = Path(__file__).resolve().parents[1]


def _errors(data: dict, schema_name: str) -> list[str]:
    validator = Draft202012Validator(load_schema(schema_name))
    return [error.message for error in validator.iter_errors(data)]


def _profile(name: str) -> dict:
    return copy.deepcopy(load_yaml(ROOT / "registry" / "devices" / f"{name}.yaml"))


def test_v2_schema_accepts_a_migrated_profile() -> None:
    profile = _profile("agilex.piper-x")
    assert profile["schema_version"] == 2
    assert _errors(profile, DEVICE_SCHEMA_V2) == []


def test_v2_optional_blocks_validate() -> None:
    profile = _profile("agilex.piper-x")
    profile["node_map"] = [
        {
            "name": "joints",
            "node_id": 0x155,
            "role": "joint",
            "unit": "can_2_0b",
            "source": "protocol manual",
            "verified": False,
        }
    ]
    profile["mount"] = {
        "frame": "base_link",
        "parent_frame": "world",
        "xyz_m": [0.0, 0.0, 0.0],
        "rpy_rad": [0.0, 0.0, 0.0],
        "source": "fixture",
        "verified": False,
    }
    profile["attachment"] = {
        "parent_id": "agilex.piper-x",
        "interface": "flange",
        "source": "fixture",
        "verified": False,
    }
    assert _errors(profile, DEVICE_SCHEMA_V2) == []


def test_servo_id_addressing_requires_a_servo_id_per_joint() -> None:
    profile = _profile("hiwonder.armpi-ultra")
    assert profile["protocol"]["addressing"] == "servo_id"
    del profile["kinematics"]["joints"][2]["servo_id"]

    messages = _errors(profile, DEVICE_SCHEMA_V2)
    assert any("servo_id" in message for message in messages)


def test_joint_index_addressing_does_not_require_servo_id() -> None:
    profile = _profile("agilex.piper-x")
    assert profile["protocol"]["addressing"] == "joint_index"
    assert all("servo_id" not in joint for joint in profile["kinematics"]["joints"])
    assert _errors(profile, DEVICE_SCHEMA_V2) == []


def test_v1_profiles_still_validate_under_the_v1_schema() -> None:
    profile = _profile("hiwonder.armpi-ultra-chassis")
    assert profile["schema_version"] == 1
    assert _errors(profile, DEVICE_SCHEMA_V1) == []
    # A v1 profile must not silently gain v2-only blocks.
    profile["protocol"] = {
        "transport": "serial",
        "addressing": "device_id",
        "source": "fixture",
        "verified": False,
    }
    assert _errors(profile, DEVICE_SCHEMA_V1)


def test_v2_rejects_unknown_transport_and_bad_attachment() -> None:
    profile = _profile("agilex.piper-x")
    profile["protocol"]["transport"] = "canopen"
    assert _errors(profile, DEVICE_SCHEMA_V2)

    profile = _profile("agilex.agx-gripper")
    profile["attachment"]["parent_id"] = "not a device id"
    assert _errors(profile, DEVICE_SCHEMA_V2)


def test_servo_id_range_is_enforced() -> None:
    profile = _profile("hiwonder.armpi-ultra")
    profile["kinematics"]["joints"][0]["servo_id"] = 256
    assert _errors(profile, DEVICE_SCHEMA_V2)


def test_registry_dispatches_mixed_v1_and_v2_profiles() -> None:
    registry = Registry.load(ROOT)
    assert registry.ok, "\n".join(issue.render() for issue in registry.issues)
    versions = {
        entry.profile["schema_version"] for entry in registry.devices.values()
    }
    assert versions == {1, 2}
    assert device_schema_name({"schema_version": 1}) == DEVICE_SCHEMA_V1
    assert device_schema_name({"schema_version": 2}) == DEVICE_SCHEMA_V2
    assert device_schema_name({"schema_version": 99}) == DEVICE_SCHEMA_V1


def test_registry_reports_a_v2_schema_violation(tmp_path: Path) -> None:
    # Copy the registry shape, break one v2 profile, and confirm the issue is
    # attributed to that device rather than silently accepting the file.
    root = tmp_path / "repo"
    for rel in ("registry", "src/jcheng_devices/schemas"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
    import shutil

    shutil.copytree(ROOT / "registry", root / "registry")
    shutil.copytree(ROOT / "src" / "jcheng_devices" / "schemas", root / "src" / "jcheng_devices" / "schemas")
    import yaml

    piper_path = root / "registry" / "devices" / "agilex.piper-x.yaml"
    data = yaml.safe_load(piper_path.read_text())
    data["protocol"]["transport"] = "canopen"
    piper_path.write_text(yaml.safe_dump(data, sort_keys=False))

    registry = Registry.load(root)
    assert not registry.ok
    assert any(issue.path.startswith("agilex.piper-x") for issue in registry.issues)
