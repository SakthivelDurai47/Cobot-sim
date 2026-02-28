"""ROI Engine — DOF-aware financial and production model

This module centralizes financial calculations so DOF impacts capital,
cycle-time efficiency, commissioning cost and ROI metrics in a configurable,
non-duplicated way.

Key business decisions encoded as configurable assumptions in `AssumptionSet`:
- `robot_dof`: integer 2-6
- `dof_cost_markup_per_extra`: fractional markup per DOF above 2 (e.g. 0.15)
- `dof_cycle_reduction_per_extra`: fractional cycle-time reduction per extra DOF
- `dof_cycle_reduction_cap`: maximum total fractional reduction (e.g. 0.08)

All formulas are documented and kept in helper methods so the logic is
maintainable and testable.
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Tuple, Optional, Dict
from datetime import datetime
import json


class FeasibilityRating(Enum):
    HIGHLY_RECOMMENDED = "Highly Recommended"
    RECOMMENDED = "Recommended"
    MARGINAL = "Marginal / Borderline"
    NOT_RECOMMENDED = "Not Recommended"
    UNFEASIBLE = "Not Feasible"


@dataclass
class AssumptionSet:
    """Configurable business assumptions for ROI calculation.

    Fields added to support DOF impact are documented and configurable so
    there are no hardcoded values spread throughout the codebase.
    """

    # Labor
    labor_hourly_wage: float = 25.0
    labor_burden_rate: float = 0.35

    # Robot base costs (base_cost is the 2-DOF price)
    robot_purchase_price: float = 45000.0
    robot_installation_cost: float = 5000.0
    robot_annual_maintenance: float = 2000.0
    robot_annual_electricity: float = 1500.0

    # Commissioning
    base_commissioning_days: int = 5
    daily_engineer_rate: float = 2000.0

    # Schedule / utilization
    working_days_per_year: int = 260
    working_hours_per_day: int = 8
    shifts_per_day: int = 2
    efficiency_factor: float = 0.85

    # Safety slowdown (0.3 - 1.0)
    avg_safety_slowdown: float = 1.0

    # Cycle times (seconds)
    manual_cycle_time_seconds: float = 7.0
    robot_cycle_time_seconds: float = 8.0

    # DOF-related configurable parameters
    robot_dof: int = 2
    dof_cost_markup_per_extra: float = 0.15
    dof_cycle_reduction_per_extra: float = 0.02
    dof_cycle_reduction_cap: float = 0.08

    # Financial
    discount_rate: float = 0.10
    analysis_horizon_years: int = 5

    def __post_init__(self):
        # Basic validation and clamp DOF to supported range
        if self.labor_hourly_wage <= 0:
            raise ValueError("labor_hourly_wage must be positive")
        self.robot_dof = int(min(max(self.robot_dof, 2), 6))


@dataclass
class ROIResult:
    # Annual costs
    annual_manual_labor_cost: float
    annual_robot_total_cost: float
    annual_savings: float
    annual_savings_percentage: float

    # Payback
    payback_months: float
    payback_years_float: float

    # Long-term
    five_year_net_savings: float
    five_year_roi_percentage: float
    npv_five_year: float

    # Per-unit
    cost_per_part_manual: float
    cost_per_part_robot: float
    cost_savings_per_part: float
    cost_improvement_percentage: float

    # Production
    annual_units_manual: float
    annual_units_robot_ideal: float
    annual_units_robot_actual: float

    # Feasibility
    feasibility: FeasibilityRating
    confidence_score: float
    decision_rationale: str


class ROIEngine:
    """Engine that performs DOF-aware ROI calculations.

    All DOF-related financial logic is centralized here to avoid duplication.
    """

    def __init__(self, assumptions: Optional[AssumptionSet] = None):
        self.assumptions = assumptions or AssumptionSet()

    # -------------------- DOF-aware helpers --------------------
    def get_scaled_robot_purchase_price(self) -> float:
        """Scale the base (2-DOF) robot price by DOF.

        Formula (configurable):
            scaled = base * (1 + markup * (robot_dof - 2))
        """
        base = float(self.assumptions.robot_purchase_price)
        dof = int(min(max(self.assumptions.robot_dof, 2), 6))
        extra = max(0, dof - 2)
        markup = float(self.assumptions.dof_cost_markup_per_extra)
        return max(0.0, base * (1.0 + markup * extra))

    def get_commissioning_days_and_cost(self) -> Tuple[int, float]:
        """Commissioning days (adds one day per extra DOF) and total cost."""
        dof = int(min(max(self.assumptions.robot_dof, 2), 6))
        days = int(max(0, self.assumptions.base_commissioning_days)) + max(0, dof - 2)
        rate = float(max(0.0, self.assumptions.daily_engineer_rate))
        return days, days * rate

    def get_adjusted_robot_cycle_time(self) -> float:
        """Compute robot cycle time adjusted by DOF-driven efficiency gains.

        Reduction per extra DOF is configurable and the total reduction is
        clamped by `dof_cycle_reduction_cap` to avoid unrealistic boosts.
        """
        base = float(self.assumptions.robot_cycle_time_seconds)
        dof = int(min(max(self.assumptions.robot_dof, 2), 6))
        extra = max(0, dof - 2)
        per_extra = float(self.assumptions.dof_cycle_reduction_per_extra)
        cap = float(self.assumptions.dof_cycle_reduction_cap)
        total_reduction = min(cap, per_extra * extra)
        multiplier = 1.0 - total_reduction
        adjusted = base * multiplier
        # Physical lower bound: do not allow < 50% of base cycle time
        return max(base * 0.5, adjusted)

    # -------------------- Core cost & production calculations --------------------
    def calculate_annual_manual_cost(self) -> float:
        hourly_loaded = self.assumptions.labor_hourly_wage * (1.0 + self.assumptions.labor_burden_rate)
        annual_hours = (self.assumptions.working_hours_per_day * self.assumptions.working_days_per_year * self.assumptions.shifts_per_day)
        effective_hours = annual_hours * self.assumptions.efficiency_factor
        return hourly_loaded * effective_hours

    def calculate_annual_robot_cost(self, safety_slowdown: float = 1.0) -> float:
        """Calculate annual robot cost including amortized capital and OPEX.

        The upfront investment uses the DOF-scaled purchase price and commissioning
        cost so capital reflects robot complexity.
        """
        scaled_price = self.get_scaled_robot_purchase_price()
        commissioning_days, commissioning_cost = self.get_commissioning_days_and_cost()
        upfront = scaled_price + float(self.assumptions.robot_installation_cost) + commissioning_cost
        amort = upfront / max(1, int(self.assumptions.analysis_horizon_years))
        op = float(self.assumptions.robot_annual_maintenance) + float(self.assumptions.robot_annual_electricity)
        return amort + op

    def calculate_production_metrics(self, safety_slowdown: float = 1.0) -> Tuple[float, float, float]:
        # Manual
        manual_cycle_hours = self.assumptions.manual_cycle_time_seconds / 3600.0
        man_annual_hours = self.assumptions.working_hours_per_day * self.assumptions.working_days_per_year * self.assumptions.shifts_per_day
        effective_man_hours = man_annual_hours * self.assumptions.efficiency_factor
        annual_units_manual = effective_man_hours / manual_cycle_hours if manual_cycle_hours > 0 else 0.0

        # Robot (uses DOF-adjusted cycle time)
        robot_cycle_seconds = self.get_adjusted_robot_cycle_time()
        robot_cycle_hours = robot_cycle_seconds / 3600.0
        robot_annual_hours = self.assumptions.working_hours_per_day * self.assumptions.working_days_per_year * 3
        effective_robot_hours = robot_annual_hours * self.assumptions.efficiency_factor
        annual_units_robot_ideal = effective_robot_hours / robot_cycle_hours if robot_cycle_hours > 0 else 0.0
        annual_units_robot_actual = annual_units_robot_ideal * safety_slowdown

        return annual_units_manual, annual_units_robot_ideal, annual_units_robot_actual

    def calculate_cost_per_part(self, annual_cost: float, annual_units: float) -> float:
        if annual_units <= 0:
            return 0.0
        return annual_cost / annual_units

    def calculate_payback_period(self, annual_savings: float) -> float:
        if annual_savings <= 0:
            return float('inf')
        scaled_price = self.get_scaled_robot_purchase_price()
        _, commissioning_cost = self.get_commissioning_days_and_cost()
        total_investment = scaled_price + float(self.assumptions.robot_installation_cost) + commissioning_cost
        return (total_investment / annual_savings) * 12.0

    def calculate_npv(self, annual_savings: List[float], discount_rate: float = 0.10) -> float:
        scaled_price = self.get_scaled_robot_purchase_price()
        _, commissioning_cost = self.get_commissioning_days_and_cost()
        initial_investment = scaled_price + float(self.assumptions.robot_installation_cost) + commissioning_cost
        npv = -initial_investment
        for year, s in enumerate(annual_savings, 1):
            npv += s / ((1.0 + discount_rate) ** year)
        return npv

    # -------------------- Feasibility / rationale --------------------
    def calculate_feasibility_rating(self, roi_result: ROIResult) -> Tuple[FeasibilityRating, float]:
        if roi_result.payback_months == float('inf') or roi_result.five_year_net_savings <= 0:
            return FeasibilityRating.UNFEASIBLE, 10.0
        if roi_result.payback_months < 12:
            return FeasibilityRating.HIGHLY_RECOMMENDED, 95.0
        if roi_result.payback_months < 36:
            return FeasibilityRating.RECOMMENDED, 80.0
        return FeasibilityRating.NOT_RECOMMENDED, 40.0

    def calculate_rationale(self, roi_result: ROIResult) -> str:
        parts = []
        if roi_result.feasibility == FeasibilityRating.HIGHLY_RECOMMENDED:
            parts.append(f"✅ INVESTMENT RECOMMENDED — payback {roi_result.payback_months:.1f} months")
        elif roi_result.feasibility == FeasibilityRating.RECOMMENDED:
            parts.append(f"✅ RECOMMENDED — payback {roi_result.payback_months:.1f} months")
        elif roi_result.feasibility == FeasibilityRating.MARGINAL:
            parts.append(f"⚠️ MARGINAL — payback {roi_result.payback_months:.1f} months")
        elif roi_result.feasibility == FeasibilityRating.NOT_RECOMMENDED:
            parts.append(f"❌ NOT RECOMMENDED — payback {roi_result.payback_months:.1f} months")
        else:
            parts.append("❌ NOT FINANCIALLY FEASIBLE")

        if roi_result.cost_savings_per_part > 0:
            parts.append(f"Cost saving: ₹{roi_result.cost_savings_per_part:.2f}/part ({roi_result.cost_improvement_percentage:.1f}%)")
        return "\n".join(parts)

    # -------------------- Full analysis --------------------
    def run_full_analysis(self, safety_slowdown: float = 1.0) -> ROIResult:
        annual_manual = self.calculate_annual_manual_cost()
        annual_robot = self.calculate_annual_robot_cost(safety_slowdown)
        annual_savings = annual_manual - annual_robot

        units_manual, units_robot_ideal, units_robot_actual = self.calculate_production_metrics(safety_slowdown)

        cost_per_manual = self.calculate_cost_per_part(annual_manual, units_manual)
        cost_per_robot = self.calculate_cost_per_part(annual_robot, units_robot_actual)
        savings_per_part = cost_per_manual - cost_per_robot

        payback_months = self.calculate_payback_period(annual_savings)
        payback_years = payback_months / 12.0 if payback_months != float('inf') else float('inf')

        annual_savings_list = [annual_savings] * int(self.assumptions.analysis_horizon_years)
        scaled_price = self.get_scaled_robot_purchase_price()
        _, commissioning_cost = self.get_commissioning_days_and_cost()
        total_upfront = scaled_price + float(self.assumptions.robot_installation_cost) + commissioning_cost
        five_year_savings = sum(annual_savings_list) - total_upfront
        five_year_roi_pct = (five_year_savings / total_upfront * 100.0) if total_upfront > 0 else 0.0
        npv = self.calculate_npv(annual_savings_list, self.assumptions.discount_rate)

        improvement_pct = (savings_per_part / cost_per_manual * 100.0) if cost_per_manual > 0 else 0.0
        annual_savings_pct = (annual_savings / annual_manual * 100.0) if annual_manual > 0 else 0.0

        provisional = ROIResult(
            annual_manual_labor_cost=annual_manual,
            annual_robot_total_cost=annual_robot,
            annual_savings=annual_savings,
            annual_savings_percentage=annual_savings_pct,
            payback_months=payback_months,
            payback_years_float=payback_years,
            five_year_net_savings=five_year_savings,
            five_year_roi_percentage=five_year_roi_pct,
            npv_five_year=npv,
            cost_per_part_manual=cost_per_manual,
            cost_per_part_robot=cost_per_robot,
            cost_savings_per_part=savings_per_part,
            cost_improvement_percentage=improvement_pct,
            annual_units_manual=units_manual,
            annual_units_robot_ideal=units_robot_ideal,
            annual_units_robot_actual=units_robot_actual,
            feasibility=FeasibilityRating.MARGINAL,
            confidence_score=0.0,
            decision_rationale="",
        )

        rating, confidence = self.calculate_feasibility_rating(provisional)
        provisional.feasibility = rating
        provisional.confidence_score = confidence
        provisional.decision_rationale = self.calculate_rationale(provisional)

        return provisional

    def scenario_analysis(self) -> Dict[str, ROIResult]:
        scenarios: Dict[str, ROIResult] = {}
        conservative = AssumptionSet(**self.assumptions.__dict__)
        conservative.avg_safety_slowdown = 0.5
        conservative.robot_annual_maintenance = 3000.0
        conservative.manual_cycle_time_seconds = 6.0
        conservative_engine = ROIEngine(conservative)
        scenarios["Conservative (High Risk)"] = conservative_engine.run_full_analysis(0.5)

        scenarios["Base Case"] = self.run_full_analysis(self.assumptions.avg_safety_slowdown)

        optimistic = AssumptionSet(**self.assumptions.__dict__)
        optimistic.avg_safety_slowdown = 0.9
        optimistic.robot_annual_maintenance = 1500.0
        optimistic.efficiency_factor = 0.95
        optimistic_engine = ROIEngine(optimistic)
        scenarios["Optimistic (Low Risk)"] = optimistic_engine.run_full_analysis(0.9)

        return scenarios

    def export_json(self, roi_result: ROIResult) -> str:
        data = {
            "timestamp": datetime.now().isoformat(),
            "assumptions": self.assumptions.__dict__,
            "results": {
                "annual_manual_labor_cost": roi_result.annual_manual_labor_cost,
                "annual_robot_total_cost": roi_result.annual_robot_total_cost,
                "annual_savings": roi_result.annual_savings,
                "payback_months": roi_result.payback_months,
                "five_year_net_savings": roi_result.five_year_net_savings,
                "five_year_roi_percentage": roi_result.five_year_roi_percentage,
                "feasibility": roi_result.feasibility.value,
                "confidence_score": roi_result.confidence_score,
            },
        }
        return json.dumps(data, indent=2)




