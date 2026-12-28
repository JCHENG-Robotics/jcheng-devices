"""Fact checks for the reference and candidate devices.

These tests pin the facts that were actually read from the workspace and from
the cited official device sources. They do not upgrade any verification
status: the ArmPi Ultra profile remains partially verified and the PiPER X,
NERO, AGX Gripper, AR5 family and AR5L/AR5R profiles remain unverified.
"""

from __future__ import annotations

from pathlib import Path

from jcheng_devices import Registry

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = Registry.load(ROOT)


def _profile(profile_id: str) -> dict:
    return REGISTRY.devices[profile_id].profile


def test_armpi_ultra_is_the_reference_arm():
    profile = _profile("hiwonder.armpi-ultra")
    assert profile["category"] == "arm"
    assert profile["status"] == "reference"
    assert profile["verification"]["status"] == "partially_verified"
    kinematics = profile["kinematics"]
    assert kinematics["dof"] == 5
    assert [joint["name"] for joint in kinematics["joints"]] == [
        "joint1",
        "joint2",
        "joint3",
        "joint4",
        "joint5",
    ]
    assert set(profile["capabilities"]) == {
        "arm.position_control",
        "arm.joint_feedback",
    }


def test_armpi_ultra_joint_limits_match_the_learning_adapter():
    joints = _profile("hiwonder.armpi-ultra")["kinematics"]["joints"]
    expected = {
        "joint1": (-103.2, 103.2),
        "joint2": (-37.9, 66.0),
        "joint3": (-103.2, 0.0),
        "joint4": (-91.2, 91.2),
        "joint5": (-91.2, 88.8),
    }
    for joint in joints:
        low, high = expected[joint["name"]]
        assert joint["limits"]["min_deg"] == low
        assert joint["limits"]["max_deg"] == high
        assert joint["verified"] is False


def test_armpi_profile_defers_runtime_authority_to_the_system_profile():
    profile = _profile("hiwonder.armpi-ultra")
    for joint in profile["kinematics"]["joints"]:
        assert "system robot profile" in joint["source"].lower()
    assert "runtime authority" in profile["verification"]["notes"].lower()
    assert any(
        "configs/robots/armpi_ultra/profile.yaml" in link
        for link in profile["verification"]["evidence"]
    )


def test_piper_profile_cites_the_official_sources():
    profile = _profile("agilex.piper-x")
    assert profile["data_status"] == "partial"
    assert profile["profile_version"] == "0.3.0"
    assert "kb.agilex.ai" in profile["vendor"]["source"]
    assert "agx_arm_urdf" in profile["vendor"]["source"]
    assert any(
        "kb.agilex.ai" in link for link in profile["verification"]["evidence"]
    )
    assert any(
        "agx_arm_urdf" in link for link in profile["verification"]["evidence"]
    )
    assert "runtime authority" in profile["notes"].lower()


def test_armpi_bus_ids_are_recorded_without_a_pulse_contract():
    profile = _profile("hiwonder.armpi-ultra")
    assert "1-6" in profile["hardware"]["bus"]
    assert "radians" in profile["notes"]
    assert "pulse" in profile["notes"].lower()


def test_gripper_range_and_nominal_pulses_are_separated():
    profile = _profile("hiwonder.armpi-ultra-gripper")
    assert profile["category"] == "end_effector"
    assert profile["end_effector"]["canonical_range_rad"] == [0.0, 2.22]
    assert profile["end_effector"]["pulse_range"] == {"min": 170, "max": 700}
    assert profile["end_effector"]["verified"] is False
    assert "183-645" in profile["verification"]["notes"]


def test_chassis_limit_is_an_intent_limit_not_a_measurement():
    profile = _profile("hiwonder.armpi-ultra-chassis")
    assert profile["category"] == "mobile_base"
    assert profile["chassis"]["drive_type"] == "mecanum"
    assert profile["chassis"]["wheel_count"] == 4
    assert profile["chassis"]["max_linear_mps"] == 0.20
    assert profile["chassis"]["verified"] is False
    assert profile["verification"]["status"] == "unverified"


def test_d435i_records_the_split_deployment_caveat():
    profile = _profile("intel.realsense-d435i")
    assert profile["sensor"]["sensor_type"] == "rgbd_camera"
    assert profile["sensor"]["interface"] == "usb"
    assert profile["sensor"]["rate_hz"] == 8.0
    notes = profile["notes"] + profile["verification"]["notes"]
    assert "aligned colour and depth" in notes
    assert profile["verification"]["status"] == "partially_verified"


def test_m10_is_planned_and_explicitly_unverified():
    profile = _profile("lslidar.m10")
    assert profile["status"] == "planned"
    assert profile["verification"]["status"] == "unverified"
    assert profile["verification"]["evidence"] == []
    assert profile["verification"]["date"] == ""
    assert profile["sensor"]["range_m"] == [0.05, 12.0]
    assert profile["sensor"]["rate_hz"] == 10.0
    assert profile["sensor"]["fov_deg"] == 360
    assert profile["sensor"]["verified"] is False


def test_piper_x_is_a_candidate_with_six_joints():
    profile = _profile("agilex.piper-x")
    assert profile["category"] == "arm"
    assert profile["status"] == "candidate"
    assert profile["data_status"] == "partial"
    assert profile["verification"]["status"] == "unverified"
    kinematics = profile["kinematics"]
    assert kinematics["dof"] == 6
    assert set(kinematics["control_modes"]) == {"position", "mixed"}
    limits = {
        joint["name"]: (joint["limits"]["min_deg"], joint["limits"]["max_deg"])
        for joint in kinematics["joints"]
    }
    assert limits == {
        "joint1": (-150.0, 150.0),
        "joint2": (0.0, 180.0),
        "joint3": (-170.0, 0.0),
        "joint4": (-89.0, 89.0),
        "joint5": (-89.0, 89.0),
        "joint6": (-165.0, 165.0),
    }
    velocities = {
        joint["name"]: joint["max_velocity_deg_s"]
        for joint in kinematics["joints"]
    }
    assert velocities == {
        "joint1": 180.0,
        "joint2": 195.0,
        "joint3": 180.0,
        "joint4": 225.0,
        "joint5": 225.0,
        "joint6": 225.0,
    }
    assert all(joint["verified"] is False for joint in kinematics["joints"])
    notes = profile["notes"] + profile["verification"]["notes"]
    assert "\u00b1154" in notes and "\u00b1150" in notes
    assert "S-V1.8-9" in notes
    assert "669.59" in kinematics["workspace"]["description"]


def test_nero_is_an_unverified_candidate_with_seven_joints():
    profile = _profile("agilex.nero")
    assert profile["category"] == "arm"
    assert profile["status"] == "candidate"
    assert profile["data_status"] == "partial"
    assert profile["verification"]["status"] == "unverified"
    kinematics = profile["kinematics"]
    assert kinematics["dof"] == 7
    limits = {
        joint["name"]: (joint["limits"]["min_deg"], joint["limits"]["max_deg"])
        for joint in kinematics["joints"]
    }
    assert limits == {
        "joint1": (-155.0, 155.0),
        "joint2": (-99.6, 99.6),
        "joint3": (-157.5, 157.5),
        "joint4": (-57.8, 122.6),
        "joint5": (-157.5, 157.5),
        "joint6": (-42.0, 50.0),
        "joint7": (-90.0, 90.0),
    }
    assert [joint["max_velocity_deg_s"] for joint in kinematics["joints"]] == [
        180.0, 180.0, 180.0, 180.0, 225.0, 225.0, 225.0,
    ]
    assert all(joint["verified"] is False for joint in kinematics["joints"])
    # The manual's joint 2 range uses another zero and must stay visible.
    assert "-15" in profile["verification"]["notes"]
    assert (ROOT / profile["verification"]["evidence"][0]).is_file()


def test_piper_x_gripper_is_a_separate_end_effector():
    profile = _profile("agilex.agx-gripper")
    assert profile["category"] == "end_effector"
    assert profile["status"] == "candidate"
    assert profile["data_status"] == "partial"
    assert profile["verification"]["status"] == "unverified"
    assert profile["end_effector"]["kind"] == "parallel_gripper"
    assert profile["end_effector"]["stroke_mm"] == 100.0
    assert profile["end_effector"]["verified"] is False
    assert profile["capabilities"] == ["end_effector.position_control"]
    notes = profile["notes"] + profile["verification"]["notes"]
    assert "40 N" in notes and "[0.0, 3.0] N" in notes


def test_every_reference_device_belongs_to_the_armpi_platform():
    reference_ids = {
        entry.id
        for entry in REGISTRY.devices.values()
        if entry.profile["status"] == "reference"
    }
    assert reference_ids == {
        "hiwonder.armpi-ultra",
        "hiwonder.armpi-ultra-gripper",
        "hiwonder.armpi-ultra-chassis",
        "intel.realsense-d435i",
    }


def test_no_payload_is_claimed_anywhere():
    for entry in REGISTRY.devices.values():
        assert "max_payload_kg" not in entry.profile
        assert "payload_kg" not in entry.profile


def test_rokae_ar5_records_verified_model_and_vendor_public_facts():
    profile = _profile("rokae.ar5")
    assert profile["status"] == "planned"
    assert profile["data_status"] == "partial"
    assert profile["verification"]["status"] == "unverified"
    assert profile["verification"]["evidence"] == [
        "https://www.rokae.com/en/product/show/595/"
    ]
    assert profile["vendor"]["product"] == "AR5"
    assert profile["vendor"]["url"] == "https://www.rokae.com/en/product/show/595/"
    assert profile["kinematics"]["dof"] == 7
    assert [joint["name"] for joint in profile["kinematics"]["joints"]] == [
        "axis1", "axis2", "axis3", "axis4", "axis5", "axis6", "axis7"
    ]
    assert profile["kinematics"]["workspace"]["verified"] is False
    assert profile["capabilities"] == ["arm.position_control"]
    assert "seven-axis" in profile["description"].lower()
    assert "EtherCAT" in profile["hardware"]["interfaces"][0]


def test_rokae_ar5_left_and_right_carry_official_unit_data():
    left = _profile("rokae.ar5l")
    right = _profile("rokae.ar5r")
    expected_limits = {
        "joint1": (-178.0, 178.0),
        "joint2": (-120.0, 120.0),
        "joint3": (-178.0, 178.0),
        "joint4": (-60.0, 145.0),
        "joint5": (-178.0, 178.0),
        "joint6": (-60.0, 60.0),
        "joint7": (-60.0, 60.0),
    }
    expected_velocity = {
        "joint1": 175.0,
        "joint2": 175.0,
        "joint3": 270.0,
        "joint4": 300.0,
        "joint5": 240.0,
        "joint6": 240.0,
        "joint7": 240.0,
    }
    for profile, product, model in (
        (left, "AR5L", "AR5-5_07L-W4C4A2"),
        (right, "AR5R", "AR5-5_07R-W4C4A2"),
    ):
        assert profile["status"] == "planned"
        assert profile["data_status"] == "partial"
        assert profile["profile_version"] == "0.3.0"
        assert profile["vendor"]["product"] == product
        assert model in profile["vendor"]["source"]
        assert "zh-Hans" in profile["vendor"]["url"]
        assert profile["verification"]["status"] == "unverified"
        assert any(
            "RokaeRobot/rokae_ros2" in link
            for link in profile["verification"]["evidence"]
        )
        kinematics = profile["kinematics"]
        assert kinematics["dof"] == 7
        joints = kinematics["joints"]
        assert [joint["name"] for joint in joints] == [
            f"joint{index}" for index in range(1, 8)
        ]
        for joint in joints:
            assert (
                joint["limits"]["min_deg"],
                joint["limits"]["max_deg"],
            ) == expected_limits[joint["name"]]
            assert joint["max_velocity_deg_s"] == expected_velocity[joint["name"]]
            assert joint["verified"] is False
        assert set(profile["capabilities"]) == {
            "arm.position_control",
            "arm.joint_feedback",
        }
        notes = profile["notes"] + profile["verification"]["notes"]
        assert "\u00b190" in notes and "\u00b160" in notes


def test_rokae_ar5_left_and_right_share_the_joint_catalog():
    left_joints = _profile("rokae.ar5l")["kinematics"]["joints"]
    right_joints = _profile("rokae.ar5r")["kinematics"]["joints"]
    assert len(left_joints) == len(right_joints)
    for left_joint, right_joint in zip(left_joints, right_joints):
        assert left_joint["name"] == right_joint["name"]
        assert left_joint["limits"] == right_joint["limits"]
        assert (
            left_joint["max_velocity_deg_s"]
            == right_joint["max_velocity_deg_s"]
        )
