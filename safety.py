# Enhanced Safety Module — Collision Detection & Human Safety Logic
# Features: Robot link collision, human zone monitoring, speed reduction, safety override

try:
    from shapely.geometry import Point, LineString
except ImportError:
    Point = None
    LineString = None
import math

# ============================================================================
# ZONE CONFIGURATION (mm)
# ============================================================================
OUTER_ZONE_RADIUS = 800   # YELLOW: Warning zone - reduce speed to 30%
INNER_ZONE_RADIUS = 400   # RED: Stop zone - full stop
HUMAN_RADIUS = 100        # Radius of human collision box
LINK_RADIUS = 50          # Radius of robot link for collision (conservative)
HYSTERESIS_DISTANCE = 50  # Distance hysteresis for zone transitions

# Export zone constants for GUI consistency
SAFE_ZONE_RADIUS = OUTER_ZONE_RADIUS
WARNING_ZONE_RADIUS = OUTER_ZONE_RADIUS
STOP_ZONE_RADIUS = INNER_ZONE_RADIUS

# ============================================================================
# SAFETY STATE MACHINE
# ============================================================================
SAFETY_NORMAL = "NORMAL"      # Distance > OUTER_ZONE_RADIUS → 100% speed
SAFETY_REDUCED = "REDUCED"    # INNER_ZONE_RADIUS < distance <= OUTER_ZONE_RADIUS → 30% speed
SAFETY_STOP = "STOP"          # Distance <= INNER_ZONE_RADIUS → 0% speed
SAFETY_COLLISION = "COLLISION"  # Direct contact detected → EMERGENCY STOP


class CollisionEvent:
    """Records a collision or intrusion event with detailed diagnostic info."""

    def __init__(self, 
                 event_type: str,
                 robot_pos: tuple[float, float],
                 human_pos: tuple[float, float],
                 distance: float,
                 link_index: int = -1,
                 zone_type: str = ""):
        """
        Args:
            event_type: "WARNING" (entering REDUCED), "INTRUSION" (entering STOP), 
                       "COLLISION" (direct contact)
            robot_pos: Robot position involved
            human_pos: Human position
            distance: Distance at event
            link_index: Which link (if link collision), -1 for base
            zone_type: "NORMAL", "REDUCED", "STOP", "COLLISION" for context
        """
        self.event_type = event_type
        self.robot_pos = robot_pos
        self.human_pos = human_pos
        self.distance = distance
        self.link_index = link_index
        self.zone_type = zone_type
        
    def __repr__(self):
        link_str = f"(Link {self.link_index})" if self.link_index >= 0 else "(Base)"
        return f"{self.event_type} {link_str} @ {self.distance:.1f}mm"


class SafetyManager:
    """
    Comprehensive safety manager with collision detection between robot links 
    and human zone. Monitors 3 zones and provides speed scaling override.
    """

    def __init__(self):
        self.current_state = SAFETY_NORMAL
        self.last_state = SAFETY_NORMAL
        self.collision_events: list[CollisionEvent] = []
        self.min_distance = float('inf')  # Minimum detected distance this frame
        self.colliding_link = -1  # Index of links in collision (-1 for base)
        self.human_in_warning_zone = False
        self.human_in_stop_zone = False
        self.zone_entry_time = None  # Timestamp when current zone was entered (for UI pulsing)
        self.last_event_time = None  # Timestamp of last event (for visual feedback priority)
        self.active_event_type = None  # Type of most recent event for UI alerts

    def check_collision_point_to_segment(self,
                                         point: tuple[float, float],
                                         seg_start: tuple[float, float],
                                         seg_end: tuple[float, float],
                                         point_radius: float = 0,
                                         segment_radius: float = 0) -> tuple[bool, float]:
        """
        Check if two line segments (with radii) collide.
        Returns (collision_detected, min_distance).
        
        Conservative approach: treats segments as capsules (cylinder + hemisphere ends).
        """
        x0, y0 = point
        x1, y1 = seg_start
        x2, y2 = seg_end

        # Vector from seg_start to seg_end
        dx = x2 - x1
        dy = y2 - y1
        
        # Length of segment
        length_sq = dx * dx + dy * dy
        if length_sq < 1e-6:  # Degenerate segment (nearly a point)
            dist = math.sqrt((x0 - x1)**2 + (y0 - y1)**2)
            min_dist = max(0, dist - point_radius - segment_radius)
            return (min_dist <= 0, dist)
        
        # Project point onto line
        t = max(0, min(1, ((x0 - x1) * dx + (y0 - y1) * dy) / length_sq))
        
        # Closest point on segment
        cx = x1 + t * dx
        cy = y1 + t * dy
        
        # Distance from point to closest point on segment
        dist = math.sqrt((x0 - cx)**2 + (y0 - cy)**2)
        combined_radius = point_radius + segment_radius
        
        collision = dist <= combined_radius
        min_dist = max(0, dist - combined_radius)
        
        return (collision, dist)

    def check_link_collision(self,
                            link_start: tuple[float, float],
                            link_end: tuple[float, float],
                            human_pos: tuple[float, float]) -> tuple[bool, float]:
        """
        Check collision between robot link (as capsule) and human (as circle).
        Returns (collision_detected, distance_to_intrusion).
        """
        return self.check_collision_point_to_segment(
            human_pos,
            link_start,
            link_end,
            point_radius=HUMAN_RADIUS,
            segment_radius=LINK_RADIUS
        )

    def detect_collisions(self,
                         robot_positions: list[tuple[float, float]],
                         human_pos: tuple[float, float]) -> tuple[bool, float, int]:
        """
        Perform full collision detection between all robot links and human zone.
        
        Args:
            robot_positions: List of (x, y) from forward kinematics (includes base as first element)
            human_pos: Current human position (x, y)
        
        Returns:
            (collision_detected, min_distance, colliding_link_index)
        """
        min_distance = float('inf')
        colliding_link = -1
        collision_detected = False

        # Check base (position 0) collision
        base_pos = robot_positions[0] if robot_positions else (0, 0)
        if robot_positions:
            dist_to_base = math.sqrt((human_pos[0] - base_pos[0])**2 + 
                                     (human_pos[1] - base_pos[1])**2)
            combined_radius = HUMAN_RADIUS + LINK_RADIUS
            if dist_to_base <= combined_radius:
                collision_detected = True
                colliding_link = -1  # Base
            min_distance = min(min_distance, max(0, dist_to_base - combined_radius))

        # Check all links (segments between consecutive positions)
        for i in range(len(robot_positions) - 1):
            link_start = robot_positions[i]
            link_end = robot_positions[i + 1]
            
            collided, dist = self.check_link_collision(link_start, link_end, human_pos)
            
            if collided:
                collision_detected = True
                colliding_link = i
            
            min_distance = min(min_distance, dist)

        self.min_distance = min_distance if min_distance != float('inf') else 1000
        self.colliding_link = colliding_link
        
        return collision_detected, min_distance, colliding_link

    def get_safety_state(self,
                        robot_positions: list[tuple[float, float]],
                        human_pos: tuple[float, float],
                        robot_base: tuple[float, float]) -> str:
        """
        Compute safety state based on:
        1. Direct collision between links and human
        2. Distance-based zones (outer warning, inner stop)
        
        Applies hysteresis for state transitions.
        
        Args:
            robot_positions: List of joint positions from forward kinematics
            human_pos: Current human position (x, y)
            robot_base: Robot base position for distance calculation
        
        Returns:
            Safety state: "NORMAL", "REDUCED", "STOP", or "COLLISION"
        """
        # Detect direct collisions with links
        collision_detected, _, _ = self.detect_collisions(robot_positions, human_pos)
        
        if collision_detected:
            self.current_state = SAFETY_COLLISION
            self.last_state = SAFETY_COLLISION
            return SAFETY_COLLISION
        
        # Otherwise use distance-based zones (base to human distance)
        if Point is None:
            # shapely not installed – compute distance manually
            dx = robot_base[0] - human_pos[0]
            dy = robot_base[1] - human_pos[1]
            distance = math.hypot(dx, dy)
        else:
            robot_pt = Point(robot_base[0], robot_base[1])
            human_pt = Point(human_pos[0], human_pos[1])
            distance = float(robot_pt.distance(human_pt))
        
        # State machine with hysteresis
        next_state = self.current_state
        
        # Handle exiting COLLISION state explicitly so robot can resume
        if self.current_state == SAFETY_COLLISION:
            # once direct contact is gone, fall back to STOP/REDUCED/NORMAL based on distance
            if distance <= (INNER_ZONE_RADIUS - HYSTERESIS_DISTANCE):
                next_state = SAFETY_STOP
            elif distance <= (OUTER_ZONE_RADIUS - HYSTERESIS_DISTANCE):
                next_state = SAFETY_REDUCED
            else:
                next_state = SAFETY_NORMAL
            # clear collision flag
            self.colliding_link = -1
        
        if self.current_state == SAFETY_NORMAL:
            # Normal → Reduced when entering outer zone
            if distance <= (OUTER_ZONE_RADIUS - HYSTERESIS_DISTANCE):
                next_state = SAFETY_REDUCED
                self.human_in_warning_zone = True
        
        elif self.current_state == SAFETY_REDUCED:
            # Reduced → Stop when entering inner zone
            if distance <= (INNER_ZONE_RADIUS - HYSTERESIS_DISTANCE):
                next_state = SAFETY_STOP
                self.human_in_stop_zone = True
            # Reduced → Normal when exiting outer zone (with hysteresis)
            elif distance > (OUTER_ZONE_RADIUS + HYSTERESIS_DISTANCE):
                next_state = SAFETY_NORMAL
                self.human_in_warning_zone = False
        
        elif self.current_state == SAFETY_STOP:
            # Stop → Reduced when human leaves inner zone (with hysteresis)
            if distance > (INNER_ZONE_RADIUS + HYSTERESIS_DISTANCE):
                next_state = SAFETY_REDUCED
                self.human_in_stop_zone = False
       
        # Record state transitions as events
        if next_state != self.last_state:
            # if leaving a collision state, remove past collision events so UI stops showing marker
            if self.last_state == SAFETY_COLLISION and next_state != SAFETY_COLLISION:
                self.collision_events = [e for e in self.collision_events if e.event_type != "COLLISION"]

            if next_state == SAFETY_REDUCED:
                event = CollisionEvent("WARNING", robot_base, human_pos, distance, zone_type=next_state)
                self.collision_events.append(event)
                self.active_event_type = "WARNING"
                self.zone_entry_time = 0  # Will be incremented by GUI timer
            elif next_state == SAFETY_STOP:
                event = CollisionEvent("INTRUSION", robot_base, human_pos, distance, zone_type=next_state)
                self.collision_events.append(event)
                self.active_event_type = "INTRUSION"
                self.zone_entry_time = 0
            elif next_state == SAFETY_COLLISION:
                event = CollisionEvent("COLLISION", robot_positions[-1], human_pos, 0, self.colliding_link, zone_type=next_state)
                self.collision_events.append(event)
                self.active_event_type = "COLLISION"

        self.last_state = self.current_state
        self.current_state = next_state
        self.last_event_time = 0  # Reset timer for visual feedback
        
        return self.current_state

    def get_speed_scale(self) -> float:
        """
        Return speed scaling factor based on current safety state.
        
        Safety ALWAYS overrides task logic:
        - NORMAL: 100% speed (normal operation)
        - REDUCED: 30% speed (warning zone)
        - STOP: 0% speed (inner zone)
        - COLLISION: 0% speed (emergency stop)
        """
        if self.current_state == SAFETY_NORMAL:
            return 1.0
        elif self.current_state == SAFETY_REDUCED:
            return 0.3
        else:  # STOP or COLLISION
            return 0.0

    def get_safety_color(self) -> tuple[int, int, int]:
        """Return RGB color for UI feedback based on safety state."""
        if self.current_state == SAFETY_NORMAL:
            return (0, 180, 0)      # Green
        elif self.current_state == SAFETY_REDUCED:
            return (220, 180, 0)    # Yellow/Orange
        elif self.current_state == SAFETY_STOP:
            return (220, 0, 0)      # Red
        else:  # COLLISION
            return (120, 0, 0)      # Dark Red (emergency)

    def get_zone_visibility(self) -> dict:
        """Return which zones should be visible/opaque for visual feedback."""
        return {
            'green': self.current_state in [SAFETY_NORMAL],
            'yellow': self.current_state in [SAFETY_REDUCED, SAFETY_STOP],
            'red': self.current_state in [SAFETY_STOP, SAFETY_COLLISION]
        }

    def clear_events(self):
        """Clear collision event log."""
        self.collision_events = []

    def get_latest_event(self) -> CollisionEvent | None:
        """Get most recent collision event."""
        return self.collision_events[-1] if self.collision_events else None
