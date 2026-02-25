# Analytics module — session metrics (units, units/hour, cost).

import time

# Cost constants (dollars per hour)
HUMAN_HOURLY_WAGE = 25.0
ROBOT_OPERATIONAL_COST = 5.0


def cost_per_part(hourly_rate: float, units_per_hour: float) -> float:
    """
    Calculate cost per part (unit).
    
    Args:
        hourly_rate: Cost per hour (dollars/hour).
        units_per_hour: Production rate (units/hour).
    
    Returns:
        Cost per part (dollars/part). Returns 0 if UPH is 0.
    """
    if units_per_hour == 0:
        return 0.0
    return hourly_rate / units_per_hour


class SessionAnalytics:
    """Tracks completed units and computes units per hour. Not part of robot logic."""

    def __init__(self):
        self.start_time: float | None = None
        self.completed_units: int = 0

    def start_session(self) -> None:
        """Start a new session (reset clock and count)."""
        self.start_time = time.monotonic()
        self.completed_units = 0

    def increment_unit(self) -> None:
        """Call when robot completes PLACE dwell (one unit)."""
        self.completed_units += 1

    def get_units_per_hour(self) -> float:
        """Units per hour = completed_units / elapsed_hours. Returns 0 if no elapsed time."""
        if self.start_time is None:
            return 0.0
        elapsed = time.monotonic() - self.start_time
        if elapsed <= 0:
            return 0.0
        return self.completed_units / (elapsed / 3600.0)


class FinancialModel:
    """Calculate ROI, payback period, and long-term savings for cobot deployment."""

    def __init__(self):
        self.robot_investment_cost = 45000.0  # Total upfront investment
        self.working_days_per_year = 260       # Typical manufacturing calendar
        self.shifts_per_day = 2                # Standard shifts

    def annual_manual_cost(
        self,
        manual_cost_per_part: float,
        manual_units_per_hour: float,
    ) -> float:
        """
        Calculate annual cost of manual labor.

        Args:
            manual_cost_per_part: Labor cost per unit (dollars/unit).
            manual_units_per_hour: Production rate (units/hour).

        Returns:
            Total annual labor cost (dollars).
        """
        if manual_units_per_hour == 0:
            return 0.0
        # 8 hours/day × 2 shifts × 260 working days
        annual_units = manual_units_per_hour * 8 * self.shifts_per_day * self.working_days_per_year
        return manual_cost_per_part * annual_units

    def annual_robot_cost(
        self,
        robot_cost_per_part: float,
        robot_units_per_hour: float,
        safety_factor: float = 1.0,
    ) -> float:
        """
        Calculate annual cost of robot operation (includes impact of safety slowdown).

        Args:
            robot_cost_per_part: Robot operational cost per unit (dollars/unit).
            robot_units_per_hour: Production rate without slowdown (units/hour).
            safety_factor: Multiplier for actual vs. ideal UPH (0 ≤ factor ≤ 1).
                          1.0 = ideal (no slowdown), 0.5 = 50% slowdown.

        Returns:
            Total annual robot cost (dollars).
        """
        if robot_units_per_hour == 0:
            return 0.0
        # Robot can run 24/7, approximate as 3 shifts × 8 hours
        adjusted_uph = robot_units_per_hour * safety_factor
        annual_units = adjusted_uph * 8 * 3 * self.working_days_per_year
        return robot_cost_per_part * annual_units

    def calculate_payback_months(
        self,
        manual_cost_per_year: float,
        robot_cost_per_year: float,
    ) -> float:
        """
        Calculate how many months to recover robot investment.

        Args:
            manual_cost_per_year: Annual manual cost (dollars).
            robot_cost_per_year: Annual robot cost (dollars).

        Returns:
            Payback period in months. Returns inf if no savings.
        """
        annual_savings = manual_cost_per_year - robot_cost_per_year
        if annual_savings <= 0:
            return float("inf")
        return (self.robot_investment_cost / annual_savings) * 12

    def five_year_savings(self, annual_savings: float) -> float:
        """
        Calculate net savings after 5 years (minus initial investment).

        Args:
            annual_savings: Yearly savings (annual_manual_cost - annual_robot_cost).

        Returns:
            Net 5-year savings (dollars).
        """
        return annual_savings * 5 - self.robot_investment_cost
