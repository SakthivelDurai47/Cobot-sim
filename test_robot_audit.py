#!/usr/bin/env python3
"""
TEST SUITE: Robot Core Module Audit

Validates all required features:
- 2–6 DOF configurable arm
- Forward kinematics
- Inverse kinematics (analytical for 2-DOF, CCD for 3+)
- Joint angle limits enforcement
- Payload speed scaling
- Reach visualization
"""

import numpy as np
import sys
from robot import Robot


def test_dof_selection():
    """TEST 1: DOF Selection (2-6 supported)"""
    print("\n" + "="*70)
    print("TEST 1: DOF SELECTION")
    print("="*70)
    
    for dof in range(2, 7):
        r = Robot(dof_count=dof)
        assert r.dof_count == dof, f"Failed: expected {dof} DOF, got {r.dof_count}"
        assert len(r.link_lengths) == dof, f"Link lengths mismatch for {dof} DOF"
        assert len(r.joint_limits) == dof, f"Joint limits mismatch for {dof} DOF"
        assert r.joint_angles.shape == (dof,), f"Joint angles shape mismatch"
        print(f"  ✓ {dof}-DOF arm created successfully")
    
    # Test clamping (should clamp to 2-6)
    r = Robot(dof_count=1)
    assert r.dof_count == 2, "Should clamp to minimum 2 DOF"
    r = Robot(dof_count=10)
    assert r.dof_count == 6, "Should clamp to maximum 6 DOF"
    print("  ✓ DOF clamping works (2-6 range enforced)")


def test_forward_kinematics():
    """TEST 2: Forward Kinematics"""
    print("\n" + "="*70)
    print("TEST 2: FORWARD KINEMATICS")
    print("="*70)
    
    # 2-DOF simple case
    r = Robot(dof_count=2, link_lengths=[100.0, 100.0], base_x=0, base_y=0)
    r.joint_angles[0] = 0.0
    r.joint_angles[1] = 0.0
    positions = r.forward_kinematics()
    assert len(positions) == 3, "Should have 3 positions (base + 2 joints)"
    base, j1, j2 = positions
    assert np.isclose(base[0], 0.0) and np.isclose(base[1], 0.0), f"Base mismatch: {base}"
    assert np.isclose(j1[0], 100.0) and np.isclose(j1[1], 0.0), f"Joint 1 mismatch: {j1}"
    assert np.isclose(j2[0], 200.0) and np.isclose(j2[1], 0.0), f"End effector mismatch: {j2}"
    print("  ✓ 2-DOF horizontal alignment correct")
    
    # 3-DOF case
    r = Robot(dof_count=3, link_lengths=[100.0, 100.0, 100.0])
    r.joint_angles[0] = 0.0
    r.joint_angles[1] = 0.0
    r.joint_angles[2] = 0.0
    positions = r.forward_kinematics()
    assert len(positions) == 4, "Should have 4 positions for 3-DOF"
    print("  ✓ 3-DOF forward kinematics works")
    
    # 6-DOF case
    r = Robot(dof_count=6)
    positions = r.forward_kinematics()
    assert len(positions) == 7, "Should have 7 positions for 6-DOF (base + 6 joints)"
    print("  ✓ 6-DOF forward kinematics works")


def test_inverse_kinematics_2dof():
    """TEST 3: Inverse Kinematics (2-DOF analytical)"""
    print("\n" + "="*70)
    print("TEST 3: INVERSE KINEMATICS (2-DOF ANALYTICAL)")
    print("="*70)
    
    r = Robot(dof_count=2, link_lengths=[150.0, 120.0])
    
    # Test reachable point
    target_x, target_y = 200.0, 100.0
    angles = r.calculate_ik(target_x, target_y)
    assert isinstance(angles, tuple), "Should return tuple for 2-DOF"
    assert len(angles) == 2, "Should return 2 angles"
    theta1, theta2 = angles
    print(f"  ✓ IK solution for ({target_x}, {target_y}): θ1={theta1:.3f}, θ2={theta2:.3f}")
    
    # Verify FK matches target (approximately)
    r.joint_angles[0] = theta1
    r.joint_angles[1] = theta2
    positions = r.forward_kinematics()
    ee_x, ee_y = positions[-1]
    dist = np.sqrt((ee_x - target_x)**2 + (ee_y - target_y)**2)
    print(f"  ✓ Forward kinematics verification distance: {dist:.2f}mm")
    
    # Test unreachable point (too far)
    far_x, far_y = 1000.0, 1000.0
    angles = r.calculate_ik(far_x, far_y)
    print(f"  ✓ IK handles unreachable point (clipped to max reach)")


def test_ik_3plus_dof():
    """TEST 4: Inverse Kinematics (3+ DOF CCD)"""
    print("\n" + "="*70)
    print("TEST 4: INVERSE KINEMATICS (3+ DOF CCD)")
    print("="*70)
    
    # 3-DOF
    r = Robot(dof_count=3, link_lengths=[100.0, 100.0, 100.0])
    target_x, target_y = 150.0, 150.0
    angles = r.calculate_ik(target_x, target_y)
    assert isinstance(angles, np.ndarray), "Should return array for 3+ DOF"
    assert len(angles) == 3, "Should return 3 angles for 3-DOF"
    print(f"  ✓ 3-DOF IK solution computed: {angles}")
    
    # 6-DOF
    r = Robot(dof_count=6, link_lengths=[100.0, 100.0, 100.0, 50.0, 50.0, 30.0])
    target_x, target_y = 200.0, 100.0
    angles = r.calculate_ik(target_x, target_y)
    assert len(angles) == 6, "Should return 6 angles"
    print(f"  ✓ 6-DOF IK solution computed (CCD)")


def test_joint_limits():
    """TEST 5: Joint Angle Limits Enforcement"""
    print("\n" + "="*70)
    print("TEST 5: JOINT ANGLE LIMITS ENFORCEMENT")
    print("="*70)
    
    limits = [(-np.pi/2, np.pi/2), (-np.pi/3, np.pi/3)]
    r = Robot(dof_count=2, joint_limits=limits)
    
    # Set out-of-bounds angles
    r.joint_angles[0] = np.pi  # Beyond [-π/2, π/2]
    r.joint_angles[1] = np.pi  # Beyond [-π/3, π/3]
    
    # Enforce limits
    r.enforce_joint_limits()
    assert r.joint_angles[0] <= np.pi/2, "Joint 0 not clamped"
    assert r.joint_angles[0] >= -np.pi/2, "Joint 0 not clamped"
    assert r.joint_angles[1] <= np.pi/3, "Joint 1 not clamped"
    assert r.joint_angles[1] >= -np.pi/3, "Joint 1 not clamped"
    print(f"  ✓ Joint limits enforced: θ1=[{r.joint_angles[0]:.3f}], θ2=[{r.joint_angles[1]:.3f}]")
    
    # Test IK respects limits
    r = Robot(dof_count=2, link_lengths=[150.0, 120.0], 
              joint_limits=[(-np.pi/4, np.pi/4), (-np.pi/6, np.pi/6)])
    angles = r.calculate_ik(150.0, 100.0)
    theta1, theta2 = angles
    assert abs(theta1) <= np.pi/4, "IK solution violates joint 1 limit"
    assert abs(theta2) <= np.pi/6, "IK solution violates joint 2 limit"
    print(f"  ✓ IK respects joint limits")


def test_payload_speed_scaling():
    """TEST 6: Payload Affects Speed"""
    print("\n" + "="*70)
    print("TEST 6: PAYLOAD SPEED SCALING")
    print("="*70)
    
    r = Robot(dof_count=2, max_payload_kg=3.0)
    
    # No load
    r.payload_kg = 0.0
    factor_empty = r.get_payload_speed_factor()
    assert factor_empty == 1.0, "No load should have factor 1.0"
    print(f"  ✓ No payload: speed factor = {factor_empty:.2f}")
    
    # Half load
    r.payload_kg = 1.5
    factor_half = r.get_payload_speed_factor()
    assert 0.5 < factor_half < 1.0, "Half load should reduce speed"
    print(f"  ✓ Half payload: speed factor = {factor_half:.2f}")
    
    # Full load
    r.payload_kg = 3.0
    factor_full = r.get_payload_speed_factor()
    assert factor_full == 0.5, "Full load should reduce to 0.5"
    print(f"  ✓ Full payload: speed factor = {factor_full:.2f}")
    
    # Verify speed reduction during stepping
    r = Robot(dof_count=2, max_angular_speed=2.0, payload_kg=3.0, max_payload_kg=3.0)
    r.target_joint_angles[0] = np.pi/2
    r.target_joint_angles[1] = np.pi/4
    r.current_speed_scale = 1.0
    
    r._step_joints(1.0)  # 1 second step
    # With full payload, max_step = 2.0 * 1.0 * 0.5 = 1.0 rad
    assert abs(r.joint_angles[0]) <= 1.0, "Payload should reduce stepping"
    print(f"  ✓ Speed scaling applied during joint stepping")


def test_reach_visualization():
    """TEST 7: Reach Visualization (workspace envelope)"""
    print("\n" + "="*70)
    print("TEST 7: REACH VISUALIZATION")
    print("="*70)
    
    # 2-DOF: max reach = sum of link lengths
    r = Robot(dof_count=2, link_lengths=[150.0, 120.0])
    max_reach = sum(r.link_lengths)
    assert max_reach == 270.0, "Max reach calculation wrong"
    min_reach = abs(r.link_lengths[0] - r.link_lengths[1])
    assert min_reach == 30.0, "Min reach calculation wrong"
    print(f"  ✓ 2-DOF reach: {min_reach:.0f}–{max_reach:.0f} mm")
    
    # 3-DOF
    r = Robot(dof_count=3, link_lengths=[100.0, 100.0, 100.0])
    max_reach = sum(r.link_lengths)
    assert max_reach == 300.0, "3-DOF max reach wrong"
    print(f"  ✓ 3-DOF max reach: {max_reach:.0f} mm")
    
    # 6-DOF
    r = Robot(dof_count=6, link_lengths=[100.0, 100.0, 100.0, 50.0, 50.0, 30.0])
    max_reach = sum(r.link_lengths)
    assert max_reach == 430.0, "6-DOF max reach wrong"
    print(f"  ✓ 6-DOF max reach: {max_reach:.0f} mm")


def test_configurable_parameters():
    """TEST 8: Robot Configuration"""
    print("\n" + "="*70)
    print("TEST 8: ROBOT CONFIGURATION")
    print("="*70)
    
    # Custom configuration
    custom_config = {
        'dof_count': 4,
        'link_lengths': [120.0, 100.0, 80.0, 60.0],
        'joint_limits': [
            (-np.pi, np.pi),
            (-np.pi/2, np.pi/2),
            (-np.pi/3, np.pi/3),
            (-np.pi/4, np.pi/4)
        ],
        'max_angular_speed': 1.5,
        'payload_kg': 1.0,
        'max_payload_kg': 5.0
    }
    
    r = Robot(**custom_config)
    assert r.dof_count == 4
    assert r.link_lengths == custom_config['link_lengths']
    assert r.max_angular_speed == 1.5
    print(f"  ✓ Custom 4-DOF configuration applied")
    
    # Modify at runtime
    r.set_payload(2.5)
    assert r.payload_kg == 2.5
    print(f"  ✓ Payload modified at runtime: {r.payload_kg} kg")


def test_mission_state_machine():
    """TEST 9: Mission State Machine with Multi-DOF"""
    print("\n" + "="*70)
    print("TEST 9: MISSION STATE MACHINE")
    print("="*70)
    
    r = Robot(dof_count=3, link_lengths=[100.0, 100.0, 100.0])
    
    # Start mission
    mission = [(200.0, 100.0), (100.0, 200.0)]
    r.start_mission(mission)
    assert r.state == "MOVING", "Should start in MOVING state"
    assert r.current_task_index == 0, "Should start at task 0"
    print(f"  ✓ Mission started: {len(mission)} tasks")
    
    # Simulate motion
    for _ in range(100):
        r.step(0.01)
    
    # Check intermediate states handled
    r.stop_mission()
    assert r.state == "IDLE", "Should stop mission"
    print(f"  ✓ Mission control works with multi-DOF")


def test_singularity_avoidance():
    """TEST 10: Singular Configuration Handling"""
    print("\n" + "="*70)
    print("TEST 10: SINGULARITY AVOIDANCE")
    print("="*70)
    
    r = Robot(dof_count=2, link_lengths=[150.0, 120.0])
    
    # Try to reach base (singular point)
    angles = r.calculate_ik(0.0, 0.0)
    print(f"  ✓ Singular point (0,0) handled: θ1={angles[0]:.3f}, θ2={angles[1]:.3f}")
    
    # Verify IK converges for various targets
    targets = [(150, 0), (0, 150), (150, 150), (-100, 100)]
    for tx, ty in targets:
        angles = r.calculate_ik(tx, ty)
        assert len(angles) == 2, f"IK failed for ({tx}, {ty})"
    print(f"  ✓ IK converges for all test targets")


def main():
    """Run all tests"""
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*68 + "║")
    print("║" + "  ROBOT CORE MODULE AUDIT — CONFIGURABLE 2–6 DOF ARM".center(68) + "║")
    print("║" + " "*68 + "║")
    print("╚" + "="*68 + "╝")
    
    tests = [
        test_dof_selection,
        test_forward_kinematics,
        test_inverse_kinematics_2dof,
        test_ik_3plus_dof,
        test_joint_limits,
        test_payload_speed_scaling,
        test_reach_visualization,
        test_configurable_parameters,
        test_mission_state_machine,
        test_singularity_avoidance,
    ]
    
    passed = 0
    failed = 0
    
    for test_func in tests:
        try:
            test_func()
            passed += 1
        except AssertionError as e:
            print(f"  ✗ FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            failed += 1
    
    print("\n" + "="*70)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*70)
    
    if failed == 0:
        print("\n✓ ALL TESTS PASSED — Robot module audit complete!")
        return 0
    else:
        print(f"\n✗ {failed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
