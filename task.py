# Task Definition and Motion Engine
# Structured, repeatable industrial tasks with state machine control

import numpy as np
from typing import List, Optional, Callable, Tuple
from enum import Enum


class TaskState(Enum):
    """Task execution states"""
    PICK = "PICK"
    MOVE = "MOVE"
    PLACE = "PLACE"
    WAIT = "WAIT"
    RETURN = "RETURN"
    IDLE = "IDLE"


class Waypoint:
    """Single waypoint in a trajectory"""
    
    def __init__(self, x: float, y: float, action: str = "MOVE", dwell_time: float = 0.0, label: str = ""):
        """
        Args:
            x, y: Position in scene coordinates (mm)
            action: "MOVE", "PICK", "PLACE", or "WAIT"
            dwell_time: Time to dwell at waypoint (seconds)
            label: Human-readable label (e.g., "Pick Station A")
        """
        self.x = float(x)
        self.y = float(y)
        self.action = action.upper()
        self.dwell_time = float(dwell_time)
        self.label = label
    
    def distance_to(self, other: 'Waypoint') -> float:
        """Euclidean distance to another waypoint"""
        dx = self.x - other.x
        dy = self.y - other.y
        return np.sqrt(dx * dx + dy * dy)
    
    def __repr__(self) -> str:
        return f"Waypoint({self.label or f'{self.x:.0f},{self.y:.0f}'}, {self.action})"


class Task:
    """Sequence of waypoints forming a repeatable task"""
    
    def __init__(self, name: str, waypoints: Optional[List[Waypoint]] = None):
        """
        Args:
            name: Task name (e.g., "Pick-Place", "Machine Tending")
            waypoints: List of waypoints in order
        """
        self.name = name
        self.waypoints = waypoints or []
        self.current_index = 0
        self.is_looping = True
        self.completed_cycles = 0
        self.start_time = 0.0
        self.last_transition_time = 0.0
    
    def get_current_waypoint(self) -> Optional[Waypoint]:
        """Get current waypoint in sequence"""
        if 0 <= self.current_index < len(self.waypoints):
            return self.waypoints[self.current_index]
        return None
    
    def advance(self) -> Optional[Waypoint]:
        """Advance to next waypoint. Returns next waypoint or None if looping."""
        self.current_index += 1
        if self.current_index >= len(self.waypoints):
            if self.is_looping:
                self.completed_cycles += 1
                self.current_index = 0
            else:
                return None
        return self.get_current_waypoint()
    
    def reset(self) -> None:
        """Reset task to start"""
        self.current_index = 0
        self.completed_cycles = 0
        self.start_time = 0.0
        self.last_transition_time = 0.0
    
    def add_waypoint(self, waypoint: Waypoint) -> None:
        """Add waypoint to task"""
        self.waypoints.append(waypoint)
    
    def remove_waypoint(self, index: int) -> None:
        """Remove waypoint by index"""
        if 0 <= index < len(self.waypoints):
            self.waypoints.pop(index)
            if self.current_index >= len(self.waypoints) and self.waypoints:
                self.current_index = len(self.waypoints) - 1
    
    def update_waypoint(self, index: int, x: float, y: float, dwell_time: float = None, label: str = None) -> None:
        """Update waypoint position/parameters"""
        if 0 <= index < len(self.waypoints):
            wp = self.waypoints[index]
            wp.x = float(x)
            wp.y = float(y)
            if dwell_time is not None:
                wp.dwell_time = float(dwell_time)
            if label is not None:
                wp.label = label
    
    def get_cycle_distance(self) -> float:
        """Total distance traveled in one cycle"""
        if len(self.waypoints) < 2:
            return 0.0
        total_dist = 0.0
        for i in range(len(self.waypoints)):
            current = self.waypoints[i]
            next_wp = self.waypoints[(i + 1) % len(self.waypoints)]
            total_dist += current.distance_to(next_wp)
        return total_dist
    
    def get_total_dwell_time(self) -> float:
        """Total dwell time in one cycle (seconds)"""
        return sum(wp.dwell_time for wp in self.waypoints)
    
    def __repr__(self) -> str:
        return f"Task({self.name}, {len(self.waypoints)} waypoints)"


class TaskTemplate:
    """Predefined task template"""
    
    def __init__(self, name: str, description: str, waypoints: List[Waypoint]):
        self.name = name
        self.description = description
        self.waypoints = waypoints
    
    def instantiate(self) -> Task:
        """Create a new Task instance from this template"""
        new_task = Task(self.name)
        for wp in self.waypoints:
            new_task.add_waypoint(Waypoint(wp.x, wp.y, wp.action, wp.dwell_time, wp.label))
        return new_task


# Predefined task templates
TASK_TEMPLATES = {
    "pick_and_place": TaskTemplate(
        "Pick & Place",
        "Simple pick from station A, place at station B",
        [
            Waypoint(-400, 200, "PICK", 0.5, "Pick (Station A)"),
            Waypoint(400, 200, "PLACE", 0.5, "Place (Station B)"),
        ]
    ),
    "machine_tending": TaskTemplate(
        "Machine Tending",
        "Unload machine, place part in queue, load new blank",
        [
            Waypoint(200, 150, "PICK", 0.5, "Unload (Machine)"),
            Waypoint(-300, 0, "PLACE", 0.3, "Queue (Output)"),
            Waypoint(-400, 0, "PICK", 0.5, "Load (Blank Input)"),
            Waypoint(200, 150, "PLACE", 0.3, "Insert (Machine)"),
        ]
    ),
    "assembly": TaskTemplate(
        "Assembly",
        "Pick component, move to assembly station, insert, return",
        [
            Waypoint(-500, 100, "PICK", 0.5, "Pick (Parts Bin)"),
            Waypoint(0, 0, "MOVE", 0.2, "Transport"),
            Waypoint(300, 100, "PLACE", 1.0, "Insert (Assembly)"),
            Waypoint(-500, 100, "MOVE", 0.0, "Return to Bin"),
        ]
    ),
    "packing": TaskTemplate(
        "Packing",
        "Pick finished part, place in box, move box when full",
        [
            Waypoint(100, 300, "PICK", 0.3, "Pick (Conveyor)"),
            Waypoint(-100, 250, "PLACE", 0.5, "Pack (Box)"),
            Waypoint(-200, 200, "WAIT", 2.0, "Hold (Wait for next)"),
        ]
    ),
}


class MotionProfile:
    """Calculates motion metrics"""
    
    def __init__(self, task: Task, max_speed: float = 2.0):
        """
        Args:
            task: Task to analyze
            max_speed: Max joint speed (rad/s); used to estimate travel time
        """
        self.task = task
        self.max_speed = max_speed
    
    def estimate_cycle_time(self, link_length: float) -> float:
        """
        Estimate cycle time based on distance and dwell times.
        
        Simplified: assumes max reach = link_length; motion time is distance / reach_per_second.
        reach_per_second ~ max_speed * link_length (rough approximation)
        
        Args:
            link_length: Total robot reach (mm)
        
        Returns:
            Estimated cycle time (seconds)
        """
        distance = self.task.get_cycle_distance()
        dwell = self.task.get_total_dwell_time()
        
        # Simple linear estimate: time = distance / reach_per_speed
        # reach_per_speed = max_speed * link_length (rough)
        if link_length > 0:
            motion_time = distance / (self.max_speed * link_length)
        else:
            motion_time = 0.0
        
        return motion_time + dwell
    
    def calculate_throughput(self, cycle_time: float) -> float:
        """
        Calculate parts per hour given cycle time.
        
        Args:
            cycle_time: Time to complete one cycle (seconds)
        
        Returns:
            Units per hour
        """
        if cycle_time <= 0:
            return 0.0
        return 3600.0 / cycle_time
    
    def calculate_utilization(self, actual_cycle_time: float, target_cycle_time: float) -> float:
        """
        Utilization as percentage of theoretical max.
        
        Args:
            actual_cycle_time: Observed cycle time (seconds)
            target_cycle_time: Theoretical minimum (seconds)
        
        Returns:
            Utilization percentage (0-100)
        """
        if target_cycle_time <= 0:
            return 0.0
        return min(100.0, (target_cycle_time / actual_cycle_time) * 100.0)


class TaskEngine:
    """
    High-level task execution engine.
    Coordinates task sequencing, metrics, and reporting.
    """
    
    def __init__(self):
        self.current_task: Optional[Task] = None
        self.completed_tasks = 0
        self.cycle_times: List[float] = []
        self.session_start_time = 0.0
        self.current_cycle_start_time = 0.0
        self.on_waypoint_reached: Optional[Callable] = None
        self.on_cycle_complete: Optional[Callable] = None
    
    def load_task(self, task: Task) -> None:
        """Load a task for execution"""
        self.current_task = task
        self.current_task.reset()
        self.session_start_time = 0.0
        self.cycle_times = []
        self.completed_tasks = 0
    
    def load_template(self, template_name: str) -> Optional[Task]:
        """Load a predefined task template"""
        if template_name in TASK_TEMPLATES:
            task = TASK_TEMPLATES[template_name].instantiate()
            self.load_task(task)
            return task
        return None
    
    def get_available_templates(self) -> List[str]:
        """Get list of available template names"""
        return list(TASK_TEMPLATES.keys())
    
    def record_cycle_time(self, elapsed_seconds: float) -> None:
        """Record completion of one task cycle"""
        if self.current_task:
            self.cycle_times.append(elapsed_seconds)
            self.current_task.completed_cycles += 1
            self.completed_tasks += 1
            if callable(self.on_cycle_complete):
                self.on_cycle_complete(self.current_task, elapsed_seconds)
    
    def get_avg_cycle_time(self) -> float:
        """Average cycle time (seconds)"""
        if not self.cycle_times:
            return 0.0
        return np.mean(self.cycle_times)
    
    def get_min_cycle_time(self) -> float:
        """Best cycle time (seconds)"""
        return min(self.cycle_times) if self.cycle_times else 0.0
    
    def get_max_cycle_time(self) -> float:
        """Worst cycle time (seconds)"""
        return max(self.cycle_times) if self.cycle_times else 0.0
    
    def get_throughput(self) -> float:
        """Average parts per hour"""
        avg = self.get_avg_cycle_time()
        if avg > 0:
            return 3600.0 / avg
        return 0.0
    
    def get_session_throughput(self, elapsed_seconds: float) -> float:
        """Parts per hour based on total elapsed time"""
        if elapsed_seconds <= 0:
            return 0.0
        return (self.completed_tasks / elapsed_seconds) * 3600.0
    
    def get_utilization(self, safety_factor: float = 1.0) -> float:
        """
        Robot utilization percentage.
        Utilization = (motion_time + dwell_time) / total_cycle_time * safety_factor
        
        Args:
            safety_factor: Reduces utilization due to safety constraints (0-1)
        
        Returns:
            Utilization percentage (0-100)
        """
        if not self.current_task or not self.cycle_times:
            return 0.0
        avg_cycle = self.get_avg_cycle_time()
        if avg_cycle <= 0:
            return 0.0
        
        dwell = self.current_task.get_total_dwell_time()
        distance = self.current_task.get_cycle_distance()
        
        # Estimate motion time (rough)
        estimated_motion = max(0.5, distance / 10.0)  # ~10mm per second baseline
        productive_time = estimated_motion + dwell
        
        util = min(100.0, (productive_time / avg_cycle) * 100.0 * safety_factor)
        return util


# Example: Create a custom task
def create_custom_task(
    name: str,
    waypoints_data: List[Tuple[float, float, str, float, str]]
) -> Task:
    """
    Helper to create a custom task from waypoint data.
    
    Args:
        name: Task name
        waypoints_data: List of (x, y, action, dwell, label) tuples
    
    Returns:
        New Task instance
    """
    task = Task(name)
    for x, y, action, dwell, label in waypoints_data:
        task.add_waypoint(Waypoint(x, y, action, dwell, label))
    return task
