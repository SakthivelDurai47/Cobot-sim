# Manual worker baseline — time-based simulation for human performance comparison.
# No FSM, no kinematics, no safety interaction. Pure time accumulation.

import numpy as np


class ManualWorker:
    """
    Simulates manual worker performance (time-based, no kinematics).
    Useful for baseline comparison: human vs. cobot.
    
    Independent from robot systems. Not affected by safety zones.
    """

    def __init__(self, base_cycle_time: float = 7.0):
        """
        Initialize manual worker.
        
        Args:
            base_cycle_time: Time (seconds) to complete one pick-and-place cycle.
                           Typical human: 7-8 seconds.
        """
        self.base_cycle_time = float(base_cycle_time)
        self.current_cycle_time = float(base_cycle_time)
        self.time_accumulator = 0.0
        self.completed_units = 0
        self.total_time = 0.0
        self.fatigue_counter = 0

    def update(self, dt: float) -> None:
        """
        Step the worker forward in time. Accumulate and complete units.
        
        Args:
            dt: Time delta (seconds). Typically 0.016 for 60 FPS simulation.
        """
        self.total_time += dt
        self.time_accumulator += dt

        # Check if a cycle is complete
        if self.time_accumulator >= self.current_cycle_time:
            self.completed_units += 1
            self.time_accumulator = 0.0
            self.fatigue_counter += 1
            self.apply_fatigue()

    def apply_fatigue(self) -> None:
        """
        Apply fatigue penalty every 10 units (simulates human fatigue).
        Cycle time increases by 1% every 10 units completed.
        """
        if self.fatigue_counter % 10 == 0:
            # 1% slowdown per 10 units
            self.current_cycle_time *= 1.01

    def units_per_hour(self) -> float:
        """
        Calculate units per hour (UPH).
        
        Returns:
            Units per hour. Returns 0 if no time has elapsed.
        """
        if self.total_time <= 0:
            return 0.0
        return (self.completed_units / self.total_time) * 3600.0

    def reset(self) -> None:
        """Reset worker to initial state (for repeated simulations)."""
        self.current_cycle_time = self.base_cycle_time
        self.time_accumulator = 0.0
        self.completed_units = 0
        self.total_time = 0.0
        self.fatigue_counter = 0

    def get_state(self) -> dict:
        """
        Return current state as dictionary (for debugging/logging).
        
        Returns:
            Dictionary with all worker metrics.
        """
        return {
            "base_cycle_time": self.base_cycle_time,
            "current_cycle_time": self.current_cycle_time,
            "time_accumulator": self.time_accumulator,
            "completed_units": self.completed_units,
            "total_time": self.total_time,
            "fatigue_counter": self.fatigue_counter,
            "units_per_hour": self.units_per_hour(),
        }
