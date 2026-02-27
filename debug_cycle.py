#!/usr/bin/env python3
"""Debug cycle completion issue"""

from robot import Robot
from task import Task, TaskEngine, Waypoint

robot = Robot(dof_count=2, link_lengths=[150, 150])
task_engine = TaskEngine()

# use simple fake layout so the template can bind to element ids
fake_layout = {
    "worktable_1": {"type": "WORKTABLE", "x": 0.0, "y": 0.0},
    "conveyor_1": {"type": "CONVEYOR", "x": 100.0, "y": 0.0},
}
current_task = task_engine.load_template('pick_and_place', layout_state=fake_layout, robot_base=(0,0))
robot.load_task_mode(current_task, fake_layout)

print(f"Current task waypoints: {[wp.target_id for wp in current_task.waypoints]}")
print(f"Initial state: {robot.state}")
print(f"Initial position: theta1={robot.theta1:.3f}, theta2={robot.theta2:.3f}")
# target will be resolved at runtime from layout
print(f"Target id: {current_task.waypoints[0].target_id}")

# Step a few times to see what happens
dt = 1.0 / 60.0
for i in range(100):
    robot.step_task_mode(dt)
    if i % 20 == 0:
        print(f"Step {i}: state={robot.state}, theta1={robot.theta1:.3f}, theta2={robot.theta2:.3f}, timer={robot.wait_timer:.3f}, at_target={robot._at_target()}")

print(f"\nAfter 100 steps:")
print(f"  State: {robot.state}")
print(f"  Position: theta1={robot.theta1:.3f}, theta2={robot.theta2:.3f}")
print(f"  Target: {robot.target_theta1:.3f}, {robot.target_theta2:.3f}")
print(f"  At target: {robot._at_target()}")
print(f"  Dwell time: {robot.dwell_time}")
print(f"  Wait timer: {robot.wait_timer}")
