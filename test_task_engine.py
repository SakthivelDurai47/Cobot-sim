#!/usr/bin/env python3
"""
TEST SUITE: Task Definition and Motion Engine

Validates structured task definition, state machine, and metrics calculation.
"""

import sys
import numpy as np
from task import (
    Waypoint, Task, TaskTemplate, MotionProfile, TaskEngine,
    TASK_TEMPLATES, create_custom_task
)


def test_waypoint_creation():
    """TEST 1: Waypoint Creation and Properties"""
    print("\n" + "="*70)
    print("TEST 1: WAYPOINT CREATION")
    print("="*70)
    
    # create a minimal layout_state for geometry resolution
    layout = {
        "A": {"type": "WORKTABLE", "x": 100.0, "y": 200.0},
        "B": {"type": "CONVEYOR", "x": 100.0, "y": 300.0},
    }
    wp1 = Waypoint("A", "PICK", 0.5, "Pick Station")
    assert wp1.target_id == "A"
    assert wp1.action == "PICK"
    assert wp1.dwell_time == 0.5
    assert wp1.label == "Pick Station"
    print(f"  ✓ Waypoint created: {wp1}")
    
    # Test distance calculation using layout_state
    wp2 = Waypoint("B", "PLACE", 0.5)
    dist = wp1.distance_to(wp2, layout)
    assert np.isclose(dist, 100.0), f"Distance should be 100, got {dist}"
    print(f"  ✓ Distance calculation: {dist:.1f}mm")


def test_task_creation():
    """TEST 2: Task Creation and Waypoint Management"""
    print("\n" + "="*70)
    print("TEST 2: TASK CREATION")
    print("="*70)
    
    task = Task("Test Task")
    assert task.name == "Test Task"
    assert len(task.waypoints) == 0
    print(f"  ✓ Empty task created")
    
    # Add waypoints referencing placeholder IDs
    task.add_waypoint(Waypoint("A", "PICK", 0.5, "Start"))
    task.add_waypoint(Waypoint("B", "MOVE", 0.0, "Move"))
    task.add_waypoint(Waypoint("C", "PLACE", 0.5, "End"))
    
    assert len(task.waypoints) == 3
    print(f"  ✓ 3 waypoints added")
    
    # Test navigation
    wp = task.get_current_waypoint()
    assert wp.label == "Start"
    print(f"  ✓ Current waypoint: {wp.label}")
    
    # Advance
    wp = task.advance()
    assert wp.label == "Move"
    print(f"  ✓ Advanced to: {wp.label}")


def test_task_editing():
    """TEST 3: Task Editing (Add/Remove/Update)"""
    print("\n" + "="*70)
    print("TEST 3: TASK EDITING")
    print("="*70)
    
    task = Task("Editable Task")
    task.add_waypoint(Waypoint("A", "PICK", 0.5, "A"))
    task.add_waypoint(Waypoint("B", "PLACE", 0.5, "B"))
    assert len(task.waypoints) == 2
    print(f"  ✓ 2 waypoints added")
    
    # Update waypoint
    task.update_waypoint(0, target_id="Z", dwell_time=0.8, label="A Modified")
    wp = task.waypoints[0]
    assert wp.target_id == "Z" and wp.dwell_time == 0.8
    print(f"  ✓ Waypoint updated: target={wp.target_id}, dwell={wp.dwell_time}s")
    
    # Remove waypoint
    task.remove_waypoint(1)
    assert len(task.waypoints) == 1
    print(f"  ✓ Waypoint removed, {len(task.waypoints)} remaining")
    
    # Insert waypoint using a new target id
    task.add_waypoint(Waypoint("C", "PLACE", 0.3, "C"))
    assert len(task.waypoints) == 2
    print(f"  ✓ Waypoint inserted: 2 total")


def test_task_cycling():
    """TEST 4: Task Looping and Cycle Tracking"""
    print("\n" + "="*70)
    print("TEST 4: TASK CYCLING")
    print("="*70)
    
    task = Task("Loop Task")
    task.add_waypoint(Waypoint("A", "PICK", 0.5, "A"))
    task.add_waypoint(Waypoint("B", "PLACE", 0.5, "B"))
    task.is_looping = True
    
    # Traverse full cycle
    for i in range(4):  # Go through more than one cycle
        task.advance()
    
    assert task.completed_cycles == 2, f"Expected 2 cycles, got {task.completed_cycles}"
    print(f"  ✓ Cycle tracking: {task.completed_cycles} complete cycles")
    
    # Test non-looping
    task.is_looping = False
    task.reset()
    for i in range(10):
        wp = task.advance()
        if wp is None:
            break
    assert task.current_index >= len(task.waypoints)
    print(f"  ✓ Non-looping task stops at end")


def test_task_metrics():
    """TEST 5: Task Metrics (Distance, Dwell Time)"""
    print("\n" + "="*70)
    print("TEST 5: TASK METRICS")
    print("="*70)
    
    task = Task("Metrics Task")
    task.add_waypoint(Waypoint("A", "PICK", 1.0, "A"))
    task.add_waypoint(Waypoint("B", "MOVE", 0.5, "B"))
    task.add_waypoint(Waypoint("C", "PLACE", 1.0, "C"))
    
    # Distance (use simple artificial layout for verification)
    layout = {
        "A": {"x": 0.0, "y": 0.0},
        "B": {"x": 100.0, "y": 0.0},
        "C": {"x": 100.0, "y": 100.0},
    }
    dist = task.get_cycle_distance(layout)
    expected_dist = 100.0 + 100.0 + np.sqrt(100**2 + 100**2)  # A->B + B->C + C->A
    assert np.isclose(dist, expected_dist)
    print(f"  ✓ Cycle distance: {dist:.1f}mm")
    
    # Dwell time
    dwell = task.get_total_dwell_time()
    assert np.isclose(dwell, 2.5), f"Expected 2.5s dwell, got {dwell}"
    print(f"  ✓ Total dwell time: {dwell}s")


def test_motion_profile():
    """TEST 6: Motion Profile and Cycle Time Estimation"""
    print("\n" + "="*70)
    print("TEST 6: MOTION PROFILE")
    print("="*70)
    
    task = Task("Profile Task")
    task.add_waypoint(Waypoint(0, 0, "PICK", 0.5, "Pick"))
    task.add_waypoint(Waypoint(200, 0, "PLACE", 0.5, "Place"))
    
    profile = MotionProfile(task, max_speed=2.0)
    
    # Estimate cycle time (needs layout_state)
    layout = {"A": {"x": 0.0, "y": 0.0}, "B": {"x": 200.0, "y": 0.0}}
    cycle_time = profile.estimate_cycle_time(200.0, layout_state=layout)  # 200mm reach
    print(f"  ✓ Estimated cycle time: {cycle_time:.2f}s")
    
    # Calculate throughput
    throughput = profile.calculate_throughput(cycle_time)
    print(f"  ✓ Estimated throughput: {throughput:.1f} parts/hour")
    
    # Calculate utilization
    util = profile.calculate_utilization(cycle_time, cycle_time * 0.8)
    assert 80 <= util <= 100, f"Utilization should be ~80-100%, got {util:.1f}%"
    print(f"  ✓ Utilization: {util:.1f}%")


def test_task_templates():
    """TEST 7: Predefined Task Templates"""
    print("\n" + "="*70)
    print("TEST 7: TASK TEMPLATES")
    print("="*70)
    
    # Check available templates
    templates = list(TASK_TEMPLATES.keys())
    assert len(templates) >= 4, f"Expected at least 4 templates, got {len(templates)}"
    print(f"  ✓ Available templates: {', '.join(templates)}")
    
    # Instantiate each template using a fake layout that contains at least one
    # element of each required type.  The actual ids don't matter.
    fake_layout = {
        "worktable_1": {"type": "WORKTABLE", "x": 0.0, "y": 0.0},
        "conveyor_1": {"type": "CONVEYOR", "x": 100.0, "y": 0.0},
        "cnc_1": {"type": "CNC", "x": 200.0, "y": 0.0},
    }
    for template_name in templates:
        template = TASK_TEMPLATES[template_name]
        task = template.instantiate(fake_layout, robot_base=(0, 0))
        assert task.name == template.name
        assert len(task.waypoints) == len(template.waypoints)
        print(f"  ✓ {task.name}: {len(task.waypoints)} waypoints")


def test_task_engine():
    """TEST 8: Task Engine (High-level Coordination)"""
    print("\n" + "="*70)
    print("TEST 8: TASK ENGINE")
    print("="*70)
    
    engine = TaskEngine()
    
    # Load a template with a fake layout so it can resolve element ids
    fake_layout = {
        "worktable_1": {"type": "WORKTABLE", "x": 0.0, "y": 0.0},
        "conveyor_1": {"type": "CONVEYOR", "x": 100.0, "y": 0.0},
    }
    task = engine.load_template("pick_and_place", layout_state=fake_layout, robot_base=(0, 0))
    assert task is not None
    assert engine.current_task == task
    print(f"  ✓ Loaded template: {task.name}")
    
    # Record cycle times
    engine.record_cycle_time(5.0)
    engine.record_cycle_time(5.2)
    engine.record_cycle_time(4.9)
    assert engine.completed_tasks == 3
    print(f"  ✓ Recorded 3 cycles")
    
    # Calculate metrics
    avg = engine.get_avg_cycle_time()
    assert np.isclose(avg, 5.0333, atol=0.05)
    print(f"  ✓ Avg cycle time: {avg:.2f}s")
    
    throughput = engine.get_throughput()
    print(f"  ✓ Throughput: {throughput:.1f} parts/hour")
    
    util = engine.get_utilization(safety_factor=0.9)
    print(f"  ✓ Utilization: {util:.1f}%")


def test_machine_tending_template():
    """TEST 9: Machine Tending Task Template"""
    print("\n" + "="*70)
    print("TEST 9: MACHINE TENDING TEMPLATE")
    print("="*70)
    
    template = TASK_TEMPLATES["machine_tending"]
    task = template.instantiate(fake_layout, robot_base=(0,0))
    
    assert len(task.waypoints) == 4, "Machine tending should have 4 waypoints"
    
    # Verify waypoint sequence
    expected_actions = ["PICK", "PLACE", "PICK", "PLACE"]
    actual_actions = [wp.action for wp in task.waypoints]
    assert actual_actions == expected_actions, f"Wrong action sequence: {actual_actions}"
    
    print(f"  ✓ 4-step sequence: {' -> '.join(expected_actions)}")
    
    # Calculate metrics
    profile = MotionProfile(task, max_speed=2.0)
    cycle_time = profile.estimate_cycle_time(270.0)
    throughput = profile.calculate_throughput(cycle_time)
    
    print(f"  ✓ Estimated cycle time: {cycle_time:.2f}s")
    print(f"  ✓ Estimated throughput: {throughput:.1f} parts/hour")


def test_custom_task_creation():
    """TEST 10: Custom Task Creation (layout-aware)"""
    print("\n" + "="*70)
    print("TEST 10: CUSTOM TASK CREATION")
    print("="*70)
    
    waypoints_data = [
        ("worktable_1", "PICK", 0.5, "Pick from A", (0, 0)),
        ("conveyor_1", "MOVE", 0.2, "Transport", (0, 0)),
        ("conveyor_1", "PLACE", 0.5, "Place at B", (0, 0)),
        ("worktable_1", "MOVE", 0.2, "Return", (0, 0)),
    ]
    
    task = create_custom_task("Custom Assembly", waypoints_data)
    
    assert task.name == "Custom Assembly"
    assert len(task.waypoints) == 4
    
    # Verify waypoints
    for i, (tid, action, dwell, label, offset) in enumerate(waypoints_data):
        wp = task.waypoints[i]
        assert wp.target_id == tid and wp.action == action
        assert wp.dwell_time == dwell and wp.label == label and wp.offset == offset
    
    print(f"  ✓ Custom task created: {task.name}")
    print(f"  ✓ {len(task.waypoints)} waypoints verified")


def main():
    """Run all tests"""
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*68 + "║")
    print("║" + "  TASK ENGINE AUDIT — Structured Industrial Tasks".center(68) + "║")
    print("║" + " "*68 + "║")
    print("╚" + "="*68 + "╝")
    
    tests = [
        test_waypoint_creation,
        test_task_creation,
        test_task_editing,
        test_task_cycling,
        test_task_metrics,
        test_motion_profile,
        test_task_templates,
        test_task_engine,
        test_machine_tending_template,
        test_custom_task_creation,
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
        print("\n✓ ALL TESTS PASSED — Task engine audit complete!")
        return 0
    else:
        print(f"\n✗ {failed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
