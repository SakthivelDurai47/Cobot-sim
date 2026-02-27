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
    """Single waypoint in a trajectory.

    Waypoints no longer store fixed coordinates. Instead they reference a
    layout element by *target_id* and optionally specify an (x,y) offset from
    the element's centre.  The actual Cartesian position is looked up at
    runtime using the workspace layout state dictionary maintained by the GUI.

    For backwards compatibility the constructor will still accept two numeric
    arguments (x,y) and treat them as a legacy coordinate-based waypoint, but
    these are deprecated and will not work with dynamic layout changes.
    """
    
    def __init__(self, *args, action: str = "MOVE", dwell_time: float = 0.0,
                 label: str = "", offset: tuple[float, float] = (0.0, 0.0)):
        """
        Initialization is overloaded for compatibility:

        - ``Waypoint(target_id, action=..., dwell_time=..., label=..., offset=(dx,dy))``
        - ``Waypoint(x, y, action=..., dwell_time=..., label=...)`` (legacy)
        """
        self.action = action.upper()
        self.dwell_time = float(dwell_time)
        self.label = label
        self.offset = tuple(offset)

        # layout-based reference
        self.target_id: str | None = None
        # legacy fixed coordinates (kept for compatibility only)
        self.x: float | None = None
        self.y: float | None = None

        if len(args) >= 2 and isinstance(args[0], (int, float)) and isinstance(args[1], (int, float)):
            # legacy coordinate constructor
            self.x = float(args[0])
            self.y = float(args[1])
        elif len(args) >= 1 and isinstance(args[0], str):
            self.target_id = args[0]
        else:
            raise ValueError("Waypoint must be created with either (x,y) or target_id")
    
    def resolve_position(self, layout_state: dict) -> tuple[float, float]:
        """Return the current (x,y) position for this waypoint.

        ``layout_state`` is the dictionary maintained by :class:`MainWindow`.
        The returned coordinates include any configured offset.
        """
        if self.target_id is not None:
            info = layout_state.get(self.target_id)
            if info is None:
                raise KeyError(f"Layout element '{self.target_id}' not found")
            x = info.get("x", 0.0) + self.offset[0]
            y = info.get("y", 0.0) + self.offset[1]
            return x, y
        elif self.x is not None and self.y is not None:
            # legacy behaviour
            return self.x, self.y
        else:
            raise ValueError("Waypoint has no valid position source")
    
    def distance_to(self, other: 'Waypoint', layout_state: dict) -> float:
        """Euclidean distance to another waypoint using layout resolution"""
        x1, y1 = self.resolve_position(layout_state)
        x2, y2 = other.resolve_position(layout_state)
        dx = x1 - x2
        dy = y1 - y2
        return np.sqrt(dx * dx + dy * dy)
    
    def __repr__(self) -> str:
        if self.target_id:
            return f"Waypoint({self.target_id}, {self.action})"
        return f"Waypoint({self.x:.0f},{self.y:.0f}, {self.action})"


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
        """Add waypoint to task. ``waypoint`` should reference a layout element via
        ``target_id``; coordinates are resolved at runtime. Accepts legacy
        coordinate waypoints for backwards compatibility.
        """
        self.waypoints.append(waypoint)
    
    def remove_waypoint(self, index: int) -> None:
        """Remove waypoint by index"""
        if 0 <= index < len(self.waypoints):
            self.waypoints.pop(index)
            if self.current_index >= len(self.waypoints) and self.waypoints:
                self.current_index = len(self.waypoints) - 1
    
    def update_waypoint(self, index: int, target_id: str | None = None,
                        dwell_time: float | None = None, label: str | None = None,
                        offset: tuple[float, float] | None = None) -> None:
        """Update waypoint attributes.

        ``target_id`` may be supplied to change the referenced layout element.
        ``offset`` adjusts the resolved position relative to element center.
        """
        if 0 <= index < len(self.waypoints):
            wp = self.waypoints[index]
            if target_id is not None:
                wp.target_id = target_id
            if dwell_time is not None:
                wp.dwell_time = float(dwell_time)
            if label is not None:
                wp.label = label
            if offset is not None:
                wp.offset = tuple(offset)
    
    def get_cycle_distance(self, layout_state: dict) -> float:
        """Total distance traveled in one cycle, resolving positions from layout.

        ``layout_state`` must be provided; this makes the metric dependent on the
        current factory configuration.
        """
        if len(self.waypoints) < 2:
            return 0.0
        total_dist = 0.0
        for i in range(len(self.waypoints)):
            current = self.waypoints[i]
            next_wp = self.waypoints[(i + 1) % len(self.waypoints)]
            total_dist += current.distance_to(next_wp, layout_state)
        return total_dist
    
    def get_total_dwell_time(self) -> float:
        """Total dwell time in one cycle (seconds)"""
        return sum(wp.dwell_time for wp in self.waypoints)
    
    def __repr__(self) -> str:
        return f"Task({self.name}, {len(self.waypoints)} waypoints)"


class TemplateWaypoint:
    """Waypoint used within a template description.

    Storing ``element_type`` rather than a concrete identifier allows the
    template to be bound to whatever elements are actually present in the
    layout when the task is instantiated.
    """
    def __init__(self, element_type: str, action: str = "MOVE",
                 dwell_time: float = 0.0, label: str = "",
                 offset: tuple[float, float] = (0.0, 0.0)):
        self.element_type = element_type
        self.action = action.upper()
        self.dwell_time = float(dwell_time)
        self.label = label
        self.offset = tuple(offset)

    def __repr__(self) -> str:
        return f"TemplateWaypoint({self.element_type}, {self.action})"


class TaskTemplate:
    """Predefined task template"""
    
    def __init__(self, name: str, description: str, waypoints: List[TemplateWaypoint]):
        self.name = name
        self.description = description
        self.waypoints = waypoints
    
    def instantiate(self, layout_state: dict, robot_base: tuple[float, float] = (0.0, 0.0)) -> Task:
        """Create a new Task instance bound to a particular layout.

        Args:
            layout_state: current dictionary of placed elements (id -> info)
            robot_base: used to choose nearest element when multiples exist
        Raises:
            ValueError if a needed element type is missing from the layout.
        """
        new_task = Task(self.name)
        for twp in self.waypoints:
            # find all elements of requested type
            candidates = [eid for eid, info in layout_state.items() if info.get("type") == twp.element_type]
            if not candidates:
                raise ValueError(f"Task template '{self.name}' references {twp.element_type} but none exist in layout.")
            # choose nearest to robot_base by default
            if len(candidates) > 1:
                best = None
                best_dist = float('inf')
                for eid in candidates:
                    info = layout_state[eid]
                    dx = info.get("x", 0.0) - robot_base[0]
                    dy = info.get("y", 0.0) - robot_base[1]
                    d = np.hypot(dx, dy)
                    if d < best_dist:
                        best_dist = d
                        best = eid
                chosen_id = best
            else:
                chosen_id = candidates[0]
            wp = Waypoint(chosen_id, action=twp.action, dwell_time=twp.dwell_time,
                          label=twp.label, offset=twp.offset)
            new_task.add_waypoint(wp)
        return new_task


# Predefined task templates
TASK_TEMPLATES = {
    "pick_and_place": TaskTemplate(
        "Pick & Place",
        "Simple pick from worktable and place on conveyor",
        [
            TemplateWaypoint("WORKTABLE", "PICK", 0.5, "Pick (Worktable)"),
            TemplateWaypoint("CONVEYOR", "PLACE", 0.5, "Place (Conveyor)"),
        ]
    ),
    "machine_tending": TaskTemplate(
        "Machine Tending",
        "Unload CNC, queue output on conveyor, load blank from worktable",
        [
            TemplateWaypoint("CNC", "PICK", 0.5, "Unload (CNC)"),
            TemplateWaypoint("CONVEYOR", "PLACE", 0.3, "Queue (Output)"),
            TemplateWaypoint("WORKTABLE", "PICK", 0.5, "Load (Blank Input)"),
            TemplateWaypoint("CNC", "PLACE", 0.3, "Insert (CNC)"),
        ]
    ),
    "assembly": TaskTemplate(
        "Assembly",
        "Pick component from conveyor, assemble on worktable, return to conveyor",
        [
            TemplateWaypoint("CONVEYOR", "PICK", 0.5, "Pick (Conveyor)"),
            TemplateWaypoint("WORKTABLE", "MOVE", 0.2, "Transport"),
            TemplateWaypoint("WORKTABLE", "PLACE", 1.0, "Insert (Assembly)"),
            TemplateWaypoint("CONVEYOR", "MOVE", 0.0, "Return to Conveyor"),
        ]
    ),
    "packing": TaskTemplate(
        "Packing",
        "Pick finished part from worktable, place on conveyor, wait if needed",
        [
            TemplateWaypoint("WORKTABLE", "PICK", 0.3, "Pick (Worktable)"),
            TemplateWaypoint("CONVEYOR", "PLACE", 0.5, "Pack (Conveyor)"),
            TemplateWaypoint("CONVEYOR", "WAIT", 2.0, "Hold (Wait for next)"),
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
    
    def estimate_cycle_time(self, link_length: float, layout_state: dict) -> float:
        """
        Estimate cycle time based on distance and dwell times using the current
        layout.
        
        Args:
            link_length: Total robot reach (mm)
            layout_state: layout dictionary required for distance computation
        
        Returns:
            Estimated cycle time (seconds)
        """
        distance = self.task.get_cycle_distance(layout_state)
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
    
    def calculate_utilization(
        self,
        actual_cycle_time: float,
        target_cycle_time: float,
        layout_state: dict | None = None,
    ) -> float:
        """
        Utilization as percentage of theoretical max.

        ``layout_state`` is currently unused but left for API compatibility; it
        could be used in the future to compute a more accurate target cycle
        time based on layout.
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
    
    def load_task(self, task: Task, layout_state: dict | None = None) -> None:
        """Load a task for execution.

        If ``layout_state`` is supplied we perform a sanity check to ensure every
        waypoint has a valid element reference.  This also allows upstream
        callers (e.g. GUI) to pass the latest layout so that tasks remain
        dynamically tied to the workspace.
        """
        if layout_state is not None:
            for wp in task.waypoints:
                if wp.target_id and wp.target_id not in layout_state:
                    raise ValueError(
                        f"Task references {wp.target_id} but it does not exist in layout."
                    )
        self.current_task = task
        self.current_task.reset()
        self.session_start_time = 0.0
        self.cycle_times = []
        self.completed_tasks = 0
    
    def load_template(
        self,
        template_name: str,
        layout_state: dict | None = None,
        robot_base: tuple[float, float] = (0.0, 0.0),
    ) -> Optional[Task]:
        """Instantiate a predefined task template and load it.

        When ``layout_state`` is provided the template will be bound to actual
        element identifiers.  ``robot_base`` is used to choose the nearest
        candidate when multiple elements of the same type exist.
        """
        if template_name in TASK_TEMPLATES:
            if layout_state is None:
                raise ValueError("layout_state must be provided when loading templates")
            task = TASK_TEMPLATES[template_name].instantiate(layout_state, robot_base)
            self.load_task(task, layout_state)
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
    
    def get_utilization(self, safety_factor: float = 1.0, layout_state: dict | None = None) -> float:
        """
        Robot utilization percentage.
        Utilization = (motion_time + dwell_time) / total_cycle_time * safety_factor
        
        ``layout_state`` is required if the current task contains layout-aware
        waypoints, since distance computations depend on it.
        """
        if not self.current_task or not self.cycle_times:
            return 0.0
        avg_cycle = self.get_avg_cycle_time()
        if avg_cycle <= 0:
            return 0.0
        
        dwell = self.current_task.get_total_dwell_time()
        if layout_state is not None:
            distance = self.current_task.get_cycle_distance(layout_state)
        else:
            # best‐effort fallback; may be zero if no layout provided
            distance = 0.0
        
        # Estimate motion time (rough)
        estimated_motion = max(0.5, distance / 10.0)  # ~10mm per second baseline
        productive_time = estimated_motion + dwell
        
        util = min(100.0, (productive_time / avg_cycle) * 100.0 * safety_factor)
        return util


# Example: Create a custom task
def create_custom_task(
    name: str,
    waypoints_data: List[Tuple[str, str, float, str, tuple[float, float]]]
) -> Task:
    """
    Helper to create a custom task from waypoint data.

    Args:
        name: Task name
        waypoints_data: List of (target_id, action, dwell, label, offset) tuples
    
    Returns:
        New Task instance
    """
    task = Task(name)
    for target_id, action, dwell, label, offset in waypoints_data:
        task.add_waypoint(Waypoint(target_id, action, dwell, label, offset))
    return task
