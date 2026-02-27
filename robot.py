# Robot module — Configurable 2–6 DOF planar robot arm. Math only; no PyQt.

import numpy as np
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from task import Task, Waypoint


class Robot:
    """
    Configurable planar robot arm: 2–6 DOF.
    
    - Forward kinematics for any DOF count
    - Inverse kinematics using CCD (Cyclic Coordinate Descent)
    - Joint angle limits enforced at all times
    - Payload affects max speed
    - All angles in radians
    """

    ANGLE_TOLERANCE = 1e-3
    IK_MAX_ITERATIONS = 20
    IK_POSITION_TOLERANCE = 5.0  # mm

    def __init__(
        self,
        dof_count: int = 2,
        link_lengths: Optional[list[float]] = None,
        joint_limits: Optional[list[tuple[float, float]]] = None,
        base_x: float = 0.0,
        base_y: float = 0.0,
        max_angular_speed: float = 2.0,
        payload_kg: float = 0.0,
        max_payload_kg: float = 3.0,
    ):
        """
        Initialize a configurable robot arm.
        
        Args:
            dof_count: Number of DOF (2-6). Default 2.
            link_lengths: List of link lengths. If None, defaults evenly spaced.
            joint_limits: List of (min_rad, max_rad) per joint. If None, defaults to ±π.
            base_x, base_y: Base position in scene coordinates.
            max_angular_speed: Base max angular speed (rad/s).
            payload_kg: Current payload in kg.
            max_payload_kg: Maximum payload capacity (for speed reduction).
        """
        self.dof_count = min(max(dof_count, 2), 6)  # Clamp 2-6
        
        # Link lengths (default: evenly distributed)
        if link_lengths is None:
            total_reach = 400.0
            self.link_lengths = [total_reach / self.dof_count] * self.dof_count
        else:
            self.link_lengths = list(link_lengths[:self.dof_count])
        
        # Joint limits (default: ±π per joint)
        if joint_limits is None:
            self.joint_limits = [(-np.pi, np.pi) for _ in range(self.dof_count)]
        else:
            self.joint_limits = list(joint_limits[:self.dof_count])
        
        # Joint angles and targets
        self.joint_angles = np.zeros(self.dof_count, dtype=float)
        self.target_joint_angles = np.zeros(self.dof_count, dtype=float)
        
        # Base position
        self.base_x = float(base_x)
        self.base_y = float(base_y)
        
        # Kinematics & payload
        self.max_angular_speed = float(max_angular_speed)
        self.payload_kg = float(payload_kg)
        self.max_payload_kg = float(max_payload_kg)
        self.current_speed_scale = 1.0
        
        # Mission state machine
        self.task_queue: list[tuple[float, float]] = []
        self.current_task_index = 0
        self.state = "IDLE"
        self.dwell_time = 1.0
        self.wait_timer = 0.0
        self.is_looping = True
        self.carrying_part = False
        self._state_before_pause: str | None = None
        self.on_unit_completed: callable | None = None
        # callback for unreachable target
        self.on_unreachable: callable | None = None
        self._cycle_start_time = 0.0
        self._last_cycle_time = 0.0
        # latest layout state (element_id -> info)
        self.layout_state: dict = {}
        
        # Backward compatibility: expose as theta1, theta2 if 2-DOF
        if self.dof_count == 2:
            self._setup_legacy_accessors()
    
    def _setup_legacy_accessors(self):
        """Setup theta1/theta2 properties for backward compatibility with 2-DOF."""
        # These will be accessed as properties dynamically
        pass
    
    @property
    def theta1(self) -> float:
        """Legacy accessor for 2-DOF."""
        return float(self.joint_angles[0])
    
    @theta1.setter
    def theta1(self, value: float):
        self.joint_angles[0] = float(value)
    
    @property
    def theta2(self) -> float:
        """Legacy accessor for 2-DOF."""
        return float(self.joint_angles[1]) if self.dof_count >= 2 else 0.0
    
    @theta2.setter
    def theta2(self, value: float):
        if self.dof_count >= 2:
            self.joint_angles[1] = float(value)
    
    @property
    def target_theta1(self) -> float:
        """Legacy accessor."""
        return float(self.target_joint_angles[0])
    
    @target_theta1.setter
    def target_theta1(self, value: float):
        self.target_joint_angles[0] = float(value)
    
    @property
    def target_theta2(self) -> float:
        """Legacy accessor."""
        return float(self.target_joint_angles[1]) if self.dof_count >= 2 else 0.0
    
    @target_theta2.setter
    def target_theta2(self, value: float):
        if self.dof_count >= 2:
            self.target_joint_angles[1] = float(value)
    
    def set_payload(self, payload_kg: float) -> None:
        """Set current payload in kg. Affects max speed."""
        self.payload_kg = max(0.0, min(float(payload_kg), self.max_payload_kg))
    
    def get_payload_speed_factor(self) -> float:
        """
        Return speed reduction factor due to payload.
        Reduces from 1.0 (no load) to ~0.5 (max load).
        """
        if self.max_payload_kg <= 0:
            return 1.0
        ratio = self.payload_kg / self.max_payload_kg
        # Linear reduction from 1.0 to 0.5 over payload range
        return max(0.5, 1.0 - 0.5 * ratio)

    def enforce_joint_limits(self) -> None:
        """Clamp all joint angles to their limits."""
        for i in range(self.dof_count):
            min_angle, max_angle = self.joint_limits[i]
            self.joint_angles[i] = np.clip(self.joint_angles[i], min_angle, max_angle)
    
    def forward_kinematics(self) -> list[tuple[float, float]]:
        """
        Forward kinematics: compute all link positions.
        
        Returns list of (x, y) positions:
        - [0]: base
        - [1..dof_count]: joint positions (including end effector at [dof_count])
        """
        positions = [(self.base_x, self.base_y)]
        x, y = self.base_x, self.base_y
        cumulative_angle = 0.0
        
        for i in range(self.dof_count):
            cumulative_angle += self.joint_angles[i]
            x += self.link_lengths[i] * np.cos(cumulative_angle)
            y += self.link_lengths[i] * np.sin(cumulative_angle)
            positions.append((float(x), float(y)))
        
        return positions
    
    def get_joint_positions(self) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
        """
        Legacy: Forward kinematics for 2-link. Returns base, elbow, end_effector.
        Used by GUI for backward compatibility.
        """
        positions = self.forward_kinematics()
        base = positions[0]
        elbow = positions[1] if len(positions) > 1 else base
        end_effector = positions[-1] if len(positions) > 1 else base
        return base, elbow, end_effector

    def calculate_ik(self, target_x: float, target_y: float) -> tuple | np.ndarray:
        """
        Inverse kinematics using CCD (Cyclic Coordinate Descent).
        
        Works stably for any DOF. Returns joint angles as array (or tuple for 2-DOF legacy).
        Respects joint limits automatically.
        Avoids singularities via:
        - Clamping angles to joint limits
        - Multiple iterations of CCD
        """
        target_x = float(target_x)
        target_y = float(target_y)
        
        # For 2-DOF, use faster analytical solution
        if self.dof_count == 2:
            return self._ik_2link(target_x, target_y)
        
        # For 3+ DOF, use CCD
        max_reach = sum(self.link_lengths)
        min_reach = abs(self.link_lengths[0] - sum(self.link_lengths[1:]))
        
        # Distance from base to target
        dx = target_x - self.base_x
        dy = target_y - self.base_y
        d = np.sqrt(dx * dx + dy * dy)
        
        # Clip target to reachable workspace
        if d > max_reach:
            scale = max_reach / max(d, 1e-10)
            target_x = self.base_x + dx * scale
            target_y = self.base_y + dy * scale
        elif d < min_reach:
            scale = min_reach / max(d, 1e-10)
            target_x = self.base_x + dx * scale
            target_y = self.base_y + dy * scale
        
        # Start from current angles
        angles = np.array(self.joint_angles, dtype=float)
        
        # CCD iterations
        for iteration in range(self.IK_MAX_ITERATIONS):
            positions = self._compute_positions(angles)
            ee_pos = positions[-1]
            ee_x, ee_y = ee_pos
            
            # Check convergence
            err_dist = np.sqrt((ee_x - target_x) ** 2 + (ee_y - target_y) ** 2)
            if err_dist < self.IK_POSITION_TOLERANCE:
                break
            
            # Iterate joints in reverse (closest to EE first)
            for joint_idx in range(self.dof_count - 1, -1, -1):
                # Position of this joint and end effector
                joint_pos = positions[joint_idx]
                jx, jy = joint_pos
                
                # Vector from joint to end effector
                to_ee_x = ee_x - jx
                to_ee_y = ee_y - jy
                
                # Vector from joint to target
                to_target_x = target_x - jx
                to_target_y = target_y - jy
                
                # Angle to EE and target from joint frame
                angle_to_ee = np.arctan2(to_ee_y, to_ee_x)
                angle_to_target = np.arctan2(to_target_y, to_target_x)
                
                # Angle of link before this joint (cumulative angle of all previous)
                if joint_idx == 0:
                    current_link_angle = 0.0
                else:
                    current_link_angle = np.sum(angles[:joint_idx])
                
                # Desired rotation
                delta_angle = angle_to_target - angle_to_ee
                # Normalize to [-π, π]
                delta_angle = (delta_angle + np.pi) % (2 * np.pi) - np.pi
                
                # Apply rotation (clamped to limits)
                new_angle = angles[joint_idx] + delta_angle
                min_limit, max_limit = self.joint_limits[joint_idx]
                angles[joint_idx] = np.clip(new_angle, min_limit, max_limit)
                
                # Update positions for next iteration
                positions = self._compute_positions(angles)
                ee_x, ee_y = positions[-1]
        
        # Enforce all limits one more time
        for i in range(self.dof_count):
            min_limit, max_limit = self.joint_limits[i]
            angles[i] = np.clip(angles[i], min_limit, max_limit)
        
        # Return as tuple for legacy 2-DOF, array otherwise
        if self.dof_count == 2:
            return (float(angles[0]), float(angles[1]))
        return angles
    
    def _ik_2link(self, target_x: float, target_y: float) -> tuple[float, float]:
        """
        Fast analytical IK for 2-link arm using law of cosines.
        Clamps unreachable targets and respects joint limits.
        """
        tx = target_x - self.base_x
        ty = target_y - self.base_y
        l1 = self.link_lengths[0]
        l2 = self.link_lengths[1]
        max_reach = l1 + l2
        min_reach = abs(l1 - l2)

        d = np.sqrt(tx * tx + ty * ty)
        if d <= 1e-10:
            d = min_reach
            tx, ty = min_reach, 0.0
        else:
            tx, ty = float(tx), float(ty)
            if d > max_reach:
                scale = max_reach / d
                tx *= scale
                ty *= scale
                d = max_reach
            elif d < min_reach:
                scale = min_reach / d
                tx *= scale
                ty *= scale
                d = min_reach

        cos2 = (d * d - l1 * l1 - l2 * l2) / (2.0 * l1 * l2)
        cos2 = np.clip(cos2, -1.0, 1.0)
        theta2 = np.arccos(cos2)

        cos_alpha = (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)
        cos_alpha = np.clip(cos_alpha, -1.0, 1.0)
        alpha = np.arccos(cos_alpha)
        phi = np.arctan2(ty, tx)
        theta1 = phi - alpha

        # Clamp to joint limits
        min1, max1 = self.joint_limits[0]
        min2, max2 = self.joint_limits[1]
        theta1 = np.clip(theta1, min1, max1)
        theta2 = np.clip(theta2, min2, max2)

        return (float(theta1), float(theta2))
    
    def _compute_positions(self, angles: np.ndarray) -> list[tuple[float, float]]:
        """Compute joint positions for given angles."""
        positions = [(self.base_x, self.base_y)]
        x, y = self.base_x, self.base_y
        cumulative_angle = 0.0
        
        for i in range(len(angles)):
            cumulative_angle += angles[i]
            x += self.link_lengths[i] * np.cos(cumulative_angle)
            y += self.link_lengths[i] * np.sin(cumulative_angle)
            positions.append((x, y))
        
        return positions

    def is_reachable(self, x: float, y: float) -> bool:
        """Return ``True`` if the point (x,y) lies within the robot's reachable envelope.

        This uses a simple circular envelope based on the sum of link lengths and
        the minimum reach (difference between first link and the rest).  It does
        **not** run the inverse kinematics solver so it can be used for quick
        validation before attempting motion.
        """
        dx = x - self.base_x
        dy = y - self.base_y
        d = np.hypot(dx, dy)
        max_reach = sum(self.link_lengths)
        if self.dof_count >= 2:
            min_reach = abs(self.link_lengths[0] - sum(self.link_lengths[1:]))
        else:
            min_reach = 0.0
        return (min_reach <= d <= max_reach)

    def start_mission(self, task_queue: list[tuple[float, float]]) -> None:
        """Assign queue, reset index, set state MOVING, set first IK target."""
        self.task_queue = list(task_queue)
        self.current_task_index = 0
        self.carrying_part = False
        if not self.task_queue:
            self.state = "IDLE"
            return
        self.state = "MOVING"
        tx, ty = self.task_queue[0]
        # For 2-DOF, unpack tuple; for 3+ DOF, use array
        result = self.calculate_ik(tx, ty)
        if isinstance(result, tuple):
            self.target_theta1, self.target_theta2 = result
        else:
            self.target_joint_angles = result

    def stop_mission(self) -> None:
        """Set state to IDLE."""
        self.state = "IDLE"

    def _step_joints(self, dt: float) -> None:
        """Velocity-based joint stepping toward targets with payload speed scaling."""
        tol = self.ANGLE_TOLERANCE
        # Apply payload speed reduction
        payload_factor = self.get_payload_speed_factor()
        effective_speed = self.max_angular_speed * self.current_speed_scale * payload_factor
        max_step = effective_speed * dt
        
        for i in range(self.dof_count):
            current = self.joint_angles[i]
            target = self.target_joint_angles[i]
            difference = target - current
            difference = (difference + np.pi) % (2.0 * np.pi) - np.pi
            
            if abs(difference) <= tol:
                self.joint_angles[i] = target
            elif abs(difference) <= max_step:
                self.joint_angles[i] = target
            else:
                step_val = max_step if difference > 0 else -max_step
                new_angle = current + step_val
                new_angle = (new_angle + np.pi) % (2.0 * np.pi) - np.pi
                self.joint_angles[i] = float(new_angle)
        
        self.enforce_joint_limits()

    def _at_target(self) -> bool:
        """Check if all joints are at target."""
        tol = self.ANGLE_TOLERANCE
        for i in range(self.dof_count):
            if abs(self.joint_angles[i] - self.target_joint_angles[i]) > tol:
                return False
        return True

    def step(self, dt: float) -> None:
        """
        Mission state machine + velocity stepping. Safety STOP pauses motion and dwell.
        """
        # 1. Safety STOP: pause motion and dwell, do not reset progress
        if self.current_speed_scale == 0:
            if self.state != "PAUSED_BY_SAFETY":
                self._state_before_pause = self.state
                self.state = "PAUSED_BY_SAFETY"
            return

        # 2. Resume from safety pause
        if self.state == "PAUSED_BY_SAFETY":
            self.state = self._state_before_pause if self._state_before_pause else "IDLE"
            self._state_before_pause = None

        # 3. MOVING: step joints; when at target -> DWELLING
        if self.state == "MOVING":
            self._step_joints(dt)
            if self._at_target():
                self.state = "DWELLING"
                self.wait_timer = 0.0
            return

        # 4. DWELLING: wait then advance to next task
        if self.state == "DWELLING":
            self.wait_timer += dt
            if self.wait_timer < self.dwell_time:
                return
            # Advance to next point
            leaving_index = self.current_task_index
            self.current_task_index += 1
            if self.current_task_index >= len(self.task_queue):
                if self.is_looping:
                    self.current_task_index = 0
                else:
                    self.state = "IDLE"
                    if leaving_index == 1 and callable(self.on_unit_completed):
                        self.on_unit_completed()
                    return
            if leaving_index == 1 and callable(self.on_unit_completed):
                self.on_unit_completed()
            # Toggle carrying: leaving PICK (0) -> True, leaving PLACE (1) -> False
            self.carrying_part = leaving_index == 0
            tx, ty = self.task_queue[self.current_task_index]
            result = self.calculate_ik(tx, ty)
            if isinstance(result, tuple):
                self.target_theta1, self.target_theta2 = result
            else:
                self.target_joint_angles = result
            self.state = "MOVING"
            self.wait_timer = 0.0
            return

        # IDLE or other: allow manual motion via click-to-target
        if self.state not in ("PAUSED_BY_SAFETY", "MOVING", "DWELLING"):
            self._step_joints(dt)


# ============================================================================
# TASK-BASED MOTION (Integration with task.py)
# ============================================================================

    def load_task_mode(self, task: 'Task', layout_state: dict | None = None) -> None:
        """
        Load a task for execution (from task.py Task object).

        ``layout_state`` should be passed if waypoints reference layout elements.
        The method will validate identifiers and prepare the robot to resolve
        positions dynamically during execution.
        """
        if not hasattr(task, 'waypoints') or not task.waypoints:
            self.state = "IDLE"
            return

        # Validate referenced ids against provided layout
        if layout_state is not None:
            for wp in task.waypoints:
                if wp.target_id and wp.target_id not in layout_state:
                    raise ValueError(f"Task references {wp.target_id} but it is missing from layout.")
            # keep a live reference
            self.layout_state = layout_state

        self.current_task_index = 0
        self.carrying_part = False
        self._cycle_start_time = 0.0

        # Store reference to task for later use
        self._current_task = task
        self._task_dwell_times = [wp.dwell_time for wp in task.waypoints]
        self._task_actions = [wp.action for wp in task.waypoints]

        # Start mission by resolving first waypoint
        self.state = "MOVING"
        self._set_target_from_waypoint(0)

    def _set_target_from_waypoint(self, index: int) -> None:
        """Helper: resolve the n'th waypoint to coordinates and set IK target.

        If the waypoint is outside the reachable workspace the robot will
        transition to ``UNREACHABLE_TARGET`` and the optional ``on_unreachable``
        callback will be invoked.
        """
        if not self._current_task or index < 0 or index >= len(self._current_task.waypoints):
            return
        wp = self._current_task.waypoints[index]
        try:
            tx, ty = wp.resolve_position(self.layout_state)
        except Exception as e:
            # propagate missing layout element or other resolution error
            self.state = "UNREACHABLE_TARGET"
            if callable(self.on_unreachable):
                self.on_unreachable(str(e))
            return
        # check reachability
        if not self.is_reachable(tx, ty):
            self.state = "UNREACHABLE_TARGET"
            msg = f"Target {wp.target_id} is outside reachable workspace."
            if callable(self.on_unreachable):
                self.on_unreachable(msg)
            return
        # compute IK normally
        result = self.calculate_ik(tx, ty)
        if isinstance(result, tuple):
            self.target_theta1, self.target_theta2 = result
        else:
            self.target_joint_angles = result
    
    def step_task_mode(self, dt: float) -> None:
        """
        Step the task state machine with task-specific behavior.
        
        Integrates dwell times and action logic from task waypoints.
        """
        # Check for safety pause
        if self.current_speed_scale == 0:
            if self.state != "PAUSED_BY_SAFETY":
                self._state_before_pause = self.state
                self.state = "PAUSED_BY_SAFETY"
            return
        
        # Resume from safety pause
        if self.state == "PAUSED_BY_SAFETY":
            self.state = self._state_before_pause if self._state_before_pause else "IDLE"
            self._state_before_pause = None
        
        # Track cycle time
        if self.state in ("MOVING", "DWELLING"):
            self._cycle_start_time += dt
        
        # MOVING: step toward target.  recompute IK each tick so that if the
        # layout element that defines the target moves, the arm follows it
        if self.state == "MOVING":
            # refresh IK target based on possibly-changed layout position
            self._set_target_from_waypoint(self.current_task_index)
            self._step_joints(dt)
            if self._at_target():
                # Use task-specific dwell time if available
                if hasattr(self, '_task_dwell_times') and self.current_task_index < len(self._task_dwell_times):
                    self.dwell_time = self._task_dwell_times[self.current_task_index]
                self.state = "DWELLING"
                self.wait_timer = 0.0
            return
        
        # DWELLING: wait at waypoint
        if self.state == "DWELLING":
            self.wait_timer += dt
            if self.wait_timer < self.dwell_time:
                return
            
            leaving_index = self.current_task_index
            
            # Update carrying_part based on task action
            if hasattr(self, '_task_actions') and leaving_index < len(self._task_actions):
                action = self._task_actions[leaving_index]
                if action == "PICK":
                    self.carrying_part = True
                elif action == "PLACE":
                    self.carrying_part = False
            
            # Advance to next waypoint
            self.current_task_index += 1
            cycle_completed = False
            
            if self.current_task_index >= len(self.task_queue):
                # Cycle complete - save timing
                self._last_cycle_time = self._cycle_start_time
                cycle_completed = True
                
                if hasattr(self, '_current_task') and self._current_task:
                    self._current_task.completed_cycles += 1
                    
                if self.is_looping:
                    self.current_task_index = 0
                else:
                    self.state = "IDLE"
            
            # Signal cycle completion (once)
            if cycle_completed and callable(self.on_unit_completed):
                self.on_unit_completed()
                self._cycle_start_time = 0.0
            
            # Move to next waypoint (if not IDLE)
            if self.state != "IDLE" and self.current_task_index < len(self.task_queue):
                tx, ty = self.task_queue[self.current_task_index]
                result = self.calculate_ik(tx, ty)
                if isinstance(result, tuple):
                    self.target_theta1, self.target_theta2 = result
                else:
                    self.target_joint_angles = result
                self.state = "MOVING"
                self.wait_timer = 0.0
            return
        
        # IDLE or other
        if self.state not in ("PAUSED_BY_SAFETY", "MOVING", "DWELLING"):
            self._step_joints(dt)