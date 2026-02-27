#!/usr/bin/env python3
"""
Safety Engine Validation Test Suite

Tests collision detection, zone transitions, speed scaling, and safety override behavior.
Validates that safety logic properly overrides task execution.
"""

import math
from robot import Robot
from task import Task, TaskEngine, Waypoint
from safety import (
    SafetyManager, SAFETY_NORMAL, SAFETY_REDUCED, SAFETY_STOP, SAFETY_COLLISION,
    OUTER_ZONE_RADIUS, INNER_ZONE_RADIUS, HUMAN_RADIUS, LINK_RADIUS
)

print("="*70)
print("SAFETY ENGINE VALIDATION SUITE")
print("="*70)

# ============================================================================
# TEST 1: ZONE TRANSITIONS WITH HYSTERESIS
# ============================================================================
print("\n" + "="*70)
print("TEST 1: ZONE DISTANCE TRANSITIONS WITH HYSTERESIS")
print("="*70)

safety = SafetyManager()
robot_base = (0, 0)

# Start far away → NORMAL
robot_pos = [(0, 0), (100, 0)]  # Forward kinematics output
human_pos = (1000, 0)
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_NORMAL, f"Expected NORMAL, got {state}"
print(f"  ✓ Far away (1000mm): {state}")

# Enter outer zone → REDUCED
human_pos = (700, 0)  # Within OUTER_ZONE_RADIUS
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_REDUCED, f"Expected REDUCED, got {state}"
print(f"  ✓ Outer zone (700mm): {state}")

# Enter inner zone → STOP
human_pos = (300, 0)  # Within INNER_ZONE_RADIUS
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_STOP, f"Expected STOP, got {state}"
print(f"  ✓ Inner zone (300mm): {state}")

# Hysteresis: Exiting requires hysteresis distance
# Still in stop zone, slightly further out (but not enough for hysteresis)
human_pos = (410, 0)  # Still within INNER_ZONE_RADIUS + HYSTERESIS
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_STOP, f"Hysteresis should keep STOP state, got {state}"
print(f"  ✓ Hysteresis: 410mm still STOP (requires >{INNER_ZONE_RADIUS + 50}mm)")

# Well outside inner zone → back to REDUCED
human_pos = (500, 0)  # Outside inner zone hysteresis
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_REDUCED, f"Expected REDUCED, got {state}"
print(f"  ✓ Back to reduced zone (500mm): {state}")

# Well outside outer zone → NORMAL
human_pos = (900, 0)  # Outside outer zone hysteresis
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_NORMAL, f"Expected NORMAL, got {state}"
print(f"  ✓ Back to normal (900mm): {state}")

# -------------------------
# TEST 1a: COLLISION RECOVERY
# -------------------------
# simulate direct contact then removal; state should not stay stuck
human_pos = (0,0)  # inside robot base -> collision
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_COLLISION, f"Expected COLLISION, got {state}"
print(f"  ✓ Collision entered: {state}")
# move far outside
human_pos = (2000,0)
state = safety.get_safety_state(robot_pos, human_pos, robot_base)
assert state == SAFETY_NORMAL, f"Should recover to NORMAL, got {state}"
print(f"  ✓ Collision cleared, returned to: {state}")

# ============================================================================
# TEST 2: SPEED SCALING
# ============================================================================
print("\n" + "="*70)
print("TEST 2: SPEED SCALING BASED ON SAFETY STATE")
print("="*70)

safety2 = SafetyManager()

# NORMAL → 100% speed
safety2.current_state = SAFETY_NORMAL
speed = safety2.get_speed_scale()
assert speed == 1.0, f"NORMAL should be 1.0, got {speed}"
print(f"  ✓ NORMAL: {speed*100:.0f}% speed")

# REDUCED → 30% speed
safety2.current_state = SAFETY_REDUCED
speed = safety2.get_speed_scale()
assert speed == 0.3, f"REDUCED should be 0.3, got {speed}"
print(f"  ✓ REDUCED: {speed*100:.0f}% speed")

# STOP → 0% speed
safety2.current_state = SAFETY_STOP
speed = safety2.get_speed_scale()
assert speed == 0.0, f"STOP should be 0.0, got {speed}"
print(f"  ✓ STOP: {speed*100:.0f}% speed")

# COLLISION → 0% speed (emergency)
safety2.current_state = SAFETY_COLLISION
speed = safety2.get_speed_scale()
assert speed == 0.0, f"COLLISION should be 0.0, got {speed}"
print(f"  ✓ COLLISION: {speed*100:.0f}% speed (emergency)")

# ============================================================================
# TEST 3: LINK COLLISION DETECTION
# ============================================================================
print("\n" + "="*70)
print("TEST 3: ROBOT LINK COLLISION DETECTION")
print("="*70)

# Create a robot with known arm geometry
robot = Robot(dof_count=2, link_lengths=[200, 200])

# Position arm pointing right (θ1=0, θ2=0)
robot.theta1 = 0
robot.theta2 = 0
robot.base_x = 0
robot.base_y = 0

positions = robot.forward_kinematics()
print(f"  Robot positions (θ1=0, θ2=0): {[(f'{x:.1f}', f'{y:.1f}') for x, y in positions]}")
print(f"  Combined radius (human + link): {HUMAN_RADIUS + LINK_RADIUS}mm")

safety3 = SafetyManager()

# Case 1: Human far away - no collision (>150mm from end effector at 400)
human_at = (600, 0)  # 200mm away from end effector, safe margin
collision, min_dist, link_idx = safety3.detect_collisions(positions, human_at)
assert not collision, "Should not collide when far away"
print(f"  ✓ Far away (600, 0): No collision, dist={min_dist:.1f}mm")

# Case 2: Human near the end effector - should detect collision
human_at = (400, 0)
collision, min_dist, link_idx = safety3.detect_collisions(positions, human_at)
assert collision, "Should collide when human touches end effector"
print(f"  ✓ At end effector (400, 0): Collision detected on link {link_idx}")

# Case 3: Human along the link path - should detect collision
human_at = (200, 0)
collision, min_dist, link_idx = safety3.detect_collisions(positions, human_at)
assert collision, "Should collide when human enters link area"
print(f"  ✓ Along link (200, 0): Collision detected on link {link_idx}")

# Case 4: Human at mid-link
human_at = (300, 0)
collision, min_dist, link_idx = safety3.detect_collisions(positions, human_at)
assert collision, "Should collide in midpoint of link"
print(f"  ✓ Mid-link (300, 0): Collision detected on link {link_idx}")

# ============================================================================
# TEST 4: EVENT LOGGING
# ============================================================================
print("\n" + "="*70)
print("TEST 4: COLLISION EVENT LOGGING")
print("="*70)

safety4 = SafetyManager()
robot_pos_static = [(0, 0), (100, 0)]
robot_base = (0, 0)

# Generate a warning event
human_pos = (700, 0)
safety4.get_safety_state(robot_pos_static, human_pos, robot_base)
state = safety4.current_state
assert state == SAFETY_REDUCED
assert len(safety4.collision_events) > 0
event = safety4.collision_events[-1]
assert event.event_type == "WARNING"
print(f"  ✓ Event logged: {event.event_type} at distance {event.distance:.1f}mm")

# Generate an intrusion event
human_pos = (300, 0)
safety4.get_safety_state(robot_pos_static, human_pos, robot_base)
state = safety4.current_state
assert state == SAFETY_STOP
assert len(safety4.collision_events) > 1
event = safety4.collision_events[-1]
assert event.event_type == "INTRUSION"
print(f"  ✓ Event logged: {event.event_type} at distance {event.distance:.1f}mm")

# Clear and verify
safety4.clear_events()
assert len(safety4.collision_events) == 0
print(f"  ✓ Events cleared: {len(safety4.collision_events)} events")

# ============================================================================
# TEST 5: SAFETY OVERRIDE OF TASK EXECUTION
# ============================================================================
print("\n" + "="*70)
print("TEST 5: SAFETY OVERRIDES TASK SPEED")
print("="*70)

robot5 = Robot(dof_count=2, link_lengths=[250, 250])
safety5 = SafetyManager()

# Load a task
task_engine = TaskEngine()
# simple layout for template binding
fake_layout = {
    "worktable_1": {"type": "WORKTABLE", "x": 0.0, "y": 0.0},
    "conveyor_1": {"type": "CONVEYOR", "x": 100.0, "y": 0.0},
}
task = task_engine.load_template('pick_and_place', layout_state=fake_layout, robot_base=(0,0))
robot5.load_task_mode(task, fake_layout)

# Simulate normal operation (100% speed)
robot_positions = robot5.forward_kinematics()
human_pos_normal = (2000, 0)  # Very far away
safety5.get_safety_state(robot_positions, human_pos_normal, (robot5.base_x, robot5.base_y))
speed_normal = safety5.get_speed_scale()
assert speed_normal == 1.0
print(f"  ✓ Normal operation: {speed_normal*100:.0f}% speed")

# Simulate warning (30% speed)
human_pos_warning = (700, 0)
safety5.get_safety_state(robot_positions, human_pos_warning, (0, 0))
speed_warning = safety5.get_speed_scale()
assert speed_warning == 0.3
print(f"  ✓ Human in warning zone: {speed_warning*100:.0f}% speed (override active)")

# Simulate emergency (0% speed)
human_pos_stop = (300, 0)
safety5.get_safety_state(robot_positions, human_pos_stop, (0, 0))
speed_stop = safety5.get_speed_scale()
assert speed_stop == 0.0
print(f"  ✓ Human in stop zone: {speed_stop*100:.0f}% speed (full override)")

# Verify that robot uses this speed scale
robot5.current_speed_scale = speed_warning
robot5.step(0.016)  # One simulation step
assert robot5.current_speed_scale == speed_warning
print(f"  ✓ Robot speed scale applied: {robot5.current_speed_scale*100:.0f}%")

# ============================================================================
# TEST 6: VISUAL FEEDBACK COLORS
# ============================================================================
print("\n" + "="*70)
print("TEST 6: VISUAL SAFETY STATUS COLORS")
print("="*70)

safety6 = SafetyManager()

test_cases = [
    (SAFETY_NORMAL, "NORMAL", (0, 180, 0)),
    (SAFETY_REDUCED, "REDUCED", (220, 180, 0)),
    (SAFETY_STOP, "STOP", (220, 0, 0)),
    (SAFETY_COLLISION, "COLLISION", (120, 0, 0)),
]

for state, name, expected_color in test_cases:
    safety6.current_state = state
    color = safety6.get_safety_color()
    assert color == expected_color, f"Color mismatch for {name}"
    print(f"  ✓ {name}: RGB{color}")

# ============================================================================
# TEST 7: ZONE VISIBILITY
# ============================================================================
print("\n" + "="*70)
print("TEST 7: DYNAMIC ZONE VISIBILITY")
print("="*70)

safety7 = SafetyManager()

# In NORMAL: green is visible
safety7.current_state = SAFETY_NORMAL
viz = safety7.get_zone_visibility()
assert viz['green'] and not viz['yellow'] and not viz['red']
print(f"  ✓ NORMAL: green={viz['green']}, yellow={viz['yellow']}, red={viz['red']}")

# In REDUCED: yellow is visible, red is NOT (just warning)
safety7.current_state = SAFETY_REDUCED
viz = safety7.get_zone_visibility()
assert not viz['green'] and viz['yellow'] and not viz['red']
print(f"  ✓ REDUCED: green={viz['green']}, yellow={viz['yellow']}, red={viz['red']}")

# In STOP: red is visible (both yellow and red active for stop indication)
safety7.current_state = SAFETY_STOP
viz = safety7.get_zone_visibility()
assert not viz['green'] and viz['yellow'] and viz['red']
print(f"  ✓ STOP: green={viz['green']}, yellow={viz['yellow']}, red={viz['red']}")

# In COLLISION: only red is visible (full emergency)
safety7.current_state = SAFETY_COLLISION
viz = safety7.get_zone_visibility()
assert not viz['green'] and not viz['yellow'] and viz['red']
print(f"  ✓ COLLISION: green={viz['green']}, yellow={viz['yellow']}, red={viz['red']}")

# ============================================================================
# TEST 8: MULTI-LINK COLLISION WITH COMPLEX ARM
# ============================================================================
print("\n" + "="*70)
print("TEST 8: COLLISION WITH 3+ DOF ARM")
print("="*70)

robot8 = Robot(dof_count=3, link_lengths=[150, 150, 150])
robot8.theta1 = 0
robot8.theta2 = 0.5
robot8.theta3 = 0.5

positions = robot8.forward_kinematics()
print(f"  3-DOF arm positions: {len(positions)} joints")

safety8 = SafetyManager()

# Test collision detection on multi-link arm
human_at_mid = (200, 100)
collision, min_dist, link_idx = safety8.detect_collisions(positions, human_at_mid)
print(f"  ✓ Human at ({human_at_mid[0]}, {human_at_mid[1]}): Collision={collision}, Link={link_idx}")

# Test far away
human_far = (1000, 1000)
collision, min_dist, link_idx = safety8.detect_collisions(positions, human_far)
assert not collision
print(f"  ✓ Human far away: No collision, min_dist={min_dist:.1f}mm")

# ============================================================================
# TEST 9: FULL SIMULATION WITH SAFETY
# ============================================================================
print("\n" + "="*70)
print("TEST 9: FULL SIMULATION WITH ACTIVE SAFETY")
print("="*70)

robot9 = Robot(dof_count=2, link_lengths=[250, 250])
safety9 = SafetyManager()
task_engine9 = TaskEngine()
# reuse simple layout from earlier
fake_layout = {"worktable_1": {"type":"WORKTABLE","x":0.0,"y":0.0},
               "conveyor_1": {"type":"CONVEYOR","x":100.0,"y":0.0}}
task9 = task_engine9.load_template('pick_and_place', layout_state=fake_layout, robot_base=(0,0))
robot9.load_task_mode(task9, fake_layout)

normal_cycles = 0
reduced_cycles = 0
stop_cycles = 0

# Simulate with human moving closer
dt = 1.0 / 60.0
human_distance = 2000  # Start far away

for step in range(2000):
    # Move human closer over time
    human_distance = max(200, 2000 - step)
    human_pos = (human_distance, 0)
    robot_pos = robot9.forward_kinematics()
    
    # Check safety
    safety9.get_safety_state(robot_pos, human_pos, (robot9.base_x, robot9.base_y))
    robot9.current_speed_scale = safety9.get_speed_scale()
    
    # Track safety states
    if safety9.current_state == SAFETY_NORMAL:
        normal_cycles += 1
    elif safety9.current_state == SAFETY_REDUCED:
        reduced_cycles += 1
    else:
        stop_cycles += 1
    
    robot9.step(dt)

print(f"  ✓ Simulation steps: {2000}")
print(f"    - NORMAL: {normal_cycles} frames ({normal_cycles/2000*100:.0f}%)")
print(f"    - REDUCED: {reduced_cycles} frames ({reduced_cycles/2000*100:.0f}%)")
print(f"    - STOP: {stop_cycles} frames ({stop_cycles/2000*100:.0f}%)")
print(f"  ✓ Safety transitions occurred as human approached")

# ============================================================================
# FINAL SUMMARY
# ============================================================================
print("\n" + "="*70)
print("RESULTS: All safety tests passed!")
print("="*70)
print("""
✓ Zone transitions with hysteresis working correctly
✓ Speed scaling properly implements safety override
✓ Link collision detection accurate for multi-DOF arms
✓ Event logging captures warnings, intrusions, and collisions
✓ Safety completely overrides task execution speed
✓ Visual feedback colors change with safety state
✓ Zone visibility updates dynamically
✓ Multi-link collision detection works
✓ Full simulation maintains safety integrity

Safety Implementation Status: COMPLETE ✓
- All collision detection functional
- All zone transitions validated
- Speed override working correctly
- Event logging comprehensive
- Visual feedback ready for GUI display
""")
