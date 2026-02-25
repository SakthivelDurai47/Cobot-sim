# Enhanced ROI & Metrics Engine — Comprehensive feasibility analysis with configurable assumptions
# Strategic differentiator: Clear answer to "Should an SME buy this cobot?"

import json
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Tuple, Optional
from datetime import datetime


class FeasibilityRating(Enum):
    """Feasibility classification for cobot investment"""
    HIGHLY_RECOMMENDED = "Highly Recommended"
    RECOMMENDED = "Recommended"
    MARGINAL = "Marginal / Borderline"
    NOT_RECOMMENDED = "Not Recommended"
    UNFEASIBLE = "Not Feasible"


@dataclass
class AssumptionSet:
    """Configurable business assumptions for ROI calculation"""
    
    # Labor costs
    labor_hourly_wage: float = 25.0          # $/hour typical SME wage
    labor_burden_rate: float = 0.35          # 35% overhead (benefits, payroll tax, etc.)
    
    # Cobot costs
    robot_purchase_price: float = 45000.0    # $ upfront (includes gripper, etc.)
    robot_installation_cost: float = 5000.0  # $ integration, programming, training
    robot_annual_maintenance: float = 2000.0 # $/year (preventive maintenance, calibration)
    robot_annual_electricity: float = 1500.0 # $/year (power consumption)
    robot_replacement_year: Optional[int] = None  # Year to replace (None = never)
    
    # Operating assumptions
    working_days_per_year: int = 260         # Manufacturing calendar (excl. holidays, weekends)
    working_hours_per_day: int = 8           # Single shift hours
    shifts_per_day: int = 2                  # Human: 2 shifts; Robot can work 3
    efficiency_factor: float = 0.85           # Real-world efficiency (85% utilization)
    
    # Safety impact (from simulation)
    avg_safety_slowdown: float = 1.0         # Speed factor accounting for safety zones (0.5-1.0)
    
    # Task specifics
    manual_cycle_time_seconds: float = 7.0   # Human baseline cycle time (seconds)
    robot_cycle_time_seconds: float = 8.0    # Robot cycle time without safety (seconds)
    
    # Financial assumptions
    discount_rate: float = 0.10               # 10% NPV discount rate
    analysis_horizon_years: int = 5          # 5-year ROI analysis period
    
    def __post_init__(self):
        """Validate assumptions are reasonable"""
        assert self.labor_hourly_wage > 0, "Labor wage must be positive"
        assert 0 <= self.labor_burden_rate < 1.0, "Burden rate must be 0-100%"
        assert self.robot_purchase_price > 0, "Robot cost must be positive"
        assert 0 < self.working_days_per_year <= 365, "Working days invalid"
        assert 1 <= self.working_hours_per_day <= 24, "Working hours invalid"
        assert 0 < self.avg_safety_slowdown <= 1.0, "Safety slowdown must be 0-100%"
        assert self.manual_cycle_time_seconds > 0, "Cycle time must be positive"
        assert self.robot_cycle_time_seconds > 0, "Robot cycle time must be positive"


@dataclass
class MetricsSnapshot:
    """Snapshot of performance metrics at a point in time"""
    
    timestamp: float                 # Elapsed seconds in simulation
    robot_units_completed: int
    robot_uph: float                 # Units per hour
    robot_cost_per_part: float       # $/part
    robot_avg_safety_slowdown: float # Current speed factor
    
    manual_units_completed: int
    manual_uph: float
    manual_cost_per_part: float
    
    cycle_time_robot: float          # Actual measured cycle time
    cycle_time_manual: float
    
    def __repr__(self):
        return (f"MetricsSnapshot(t={self.timestamp:.1f}s, "
                f"robot_uph={self.robot_uph:.1f}, manual_uph={self.manual_uph:.1f})")


@dataclass
class ROIResult:
    """Comprehensive ROI analysis result"""
    
    # Annual costs
    annual_manual_labor_cost: float
    annual_robot_total_cost: float  # Purchase + maintenance + electricity
    annual_savings: float
    annual_savings_percentage: float  # vs. manual labor
    
    # Payback analysis
    payback_months: float             # How many months to break even
    payback_years_float: float
    
    # Long-term ROI
    five_year_net_savings: float      # Total savings minus robot investment
    five_year_roi_percentage: float
    npv_five_year: float              # Net present value
    
    # Per-unit economics
    cost_per_part_manual: float
    cost_per_part_robot: float
    cost_savings_per_part: float
    cost_improvement_percentage: float
    
    # Production metrics
    annual_units_manual: float
    annual_units_robot_ideal: float
    annual_units_robot_actual: float  # Accounting for safety slowdown
    
    # Feasibility classification
    feasibility: FeasibilityRating
    confidence_score: float           # 0-100: How confident in this assessment
    decision_rationale: str
    
    def __repr__(self):
        return (f"ROIResult(payback={self.payback_months:.1f}mo, "
                f"5yr_savings=${self.five_year_net_savings:,.0f}, "
                f"feasibility={self.feasibility.value})")


class ROIEngine:
    """Main engine for ROI calculation and scenario analysis"""
    
    def __init__(self, assumptions: Optional[AssumptionSet] = None):
        """
        Initialize ROI engine with default or custom assumptions.
        
        Args:
            assumptions: AssumptionSet or None for defaults
        """
        self.assumptions = assumptions or AssumptionSet()
        self.metrics_history: List[MetricsSnapshot] = []
        
    def update_assumptions(self, **kwargs) -> None:
        """Update specific assumptions and recalculate"""
        for key, value in kwargs.items():
            if hasattr(self.assumptions, key):
                setattr(self.assumptions, key, value)
    
    def calculate_annual_manual_cost(self) -> float:
        """
        Calculate annual cost of manual labor.
        
        Formula: labor_cost × (hourly_wage × burden_rate) × hours_per_year × efficiency
        """
        hourly_loaded_cost = (self.assumptions.labor_hourly_wage * 
                              (1.0 + self.assumptions.labor_burden_rate))
        annual_hours = (self.assumptions.working_hours_per_day * 
                       self.assumptions.working_days_per_year * 
                       self.assumptions.shifts_per_day)
        effective_hours = annual_hours * self.assumptions.efficiency_factor
        return hourly_loaded_cost * effective_hours
    
    def calculate_annual_robot_cost(self, safety_slowdown: float = 1.0) -> float:
        """
        Calculate annual cost of robot operation.
        
        Includes:
        - Capital depreciation (amortized over 5 years)
        - Maintenance
        - Electricity
        - Reduced output due to safety slowdown
        
        Args:
            safety_slowdown: Speed factor (0.5 = 50% slowdown, 1.0 = no slowdown)
        
        Returns:
            Total annual cost in dollars
        """
        # Initial investment (amortized over analysis horizon)
        upfront_cost = (self.assumptions.robot_purchase_price + 
                       self.assumptions.robot_installation_cost)
        annual_amortization = upfront_cost / self.assumptions.analysis_horizon_years
        
        # Operating costs
        annual_operating_cost = (self.assumptions.robot_annual_maintenance + 
                                self.assumptions.robot_annual_electricity)
        
        # Calculate effective annual operating hours
        # Robot can work 3 shifts (24/7 capable) vs. human 2 shifts
        robot_shifts = 3
        annual_hours = (self.assumptions.working_hours_per_day * 
                       self.assumptions.working_days_per_year * 
                       robot_shifts)
        effective_hours = annual_hours * self.assumptions.efficiency_factor
        
        # Effective speed reduces available production time
        effective_hours *= safety_slowdown
        
        efficiency_hours = effective_hours * self.assumptions.efficiency_factor
        
        return annual_amortization + annual_operating_cost
    
    def calculate_production_metrics(self, safety_slowdown: float = 1.0) -> Tuple[float, float, float]:
        """
        Calculate annual production volumes.
        
        Returns:
            (annual_units_manual, annual_units_robot_ideal, annual_units_robot_actual)
        """
        # Manual worker production
        manual_cycle_hours = self.assumptions.manual_cycle_time_seconds / 3600.0
        manual_annual_hours = (self.assumptions.working_hours_per_day *
                              self.assumptions.working_days_per_year *
                              self.assumptions.shifts_per_day)
        effective_manual_hours = manual_annual_hours * self.assumptions.efficiency_factor
        annual_units_manual = effective_manual_hours / manual_cycle_hours
        
        # Robot production (ideal - no safety impact)
        robot_cycle_hours = self.assumptions.robot_cycle_time_seconds / 3600.0
        robot_annual_hours = (self.assumptions.working_hours_per_day *
                             self.assumptions.working_days_per_year * 3)  # 3 shifts
        effective_robot_hours_ideal = robot_annual_hours * self.assumptions.efficiency_factor
        annual_units_robot_ideal = effective_robot_hours_ideal / robot_cycle_hours
        
        # Robot production (actual - accounting for safety slowdown)
        effective_robot_hours_actual = effective_robot_hours_ideal * safety_slowdown
        annual_units_robot_actual = effective_robot_hours_actual / robot_cycle_hours
        
        return annual_units_manual, annual_units_robot_ideal, annual_units_robot_actual
    
    def calculate_cost_per_part(self, annual_cost: float, annual_units: float) -> float:
        """Calculate cost per unit produced"""
        if annual_units == 0:
            return 0.0
        return annual_cost / annual_units
    
    def calculate_payback_period(self, annual_savings: float) -> float:
        """
        Calculate payback period in months.
        
        Args:
            annual_savings: Yearly savings (annual_manual - annual_robot)
        
        Returns:
            Payback period in months (or inf if no savings)
        """
        if annual_savings <= 0:
            return float('inf')
        
        total_investment = (self.assumptions.robot_purchase_price + 
                           self.assumptions.robot_installation_cost)
        months = (total_investment / annual_savings) * 12
        return months
    
    def calculate_npv(self, annual_savings: List[float], 
                     discount_rate: float = 0.10) -> float:
        """
        Calculate Net Present Value over analysis horizon.
        
        Args:
            annual_savings: List of annual savings for each year
            discount_rate: Discount rate (e.g., 0.10 for 10%)
        
        Returns:
            NPV in dollars
        """
        # Initial investment (negative cash flow)
        initial_investment = (self.assumptions.robot_purchase_price + 
                             self.assumptions.robot_installation_cost)
        npv = -initial_investment
        
        # Add discounted future savings
        for year, savings in enumerate(annual_savings, 1):
            npv += savings / ((1 + discount_rate) ** year)
        
        return npv
    
    def calculate_feasibility_rating(self, roi_result: 'ROIResult') -> Tuple[FeasibilityRating, float]:
        """
        Determine feasibility rating based on ROI metrics.

        Primary classification is driven by **payback period** in months,
        aligned with the simulator's feasibility bands:

        - < 12 months  → HIGHLY_RECOMMENDED
        - 12–36 months → RECOMMENDED (moderate feasibility)
        - ≥ 36 months  → NOT_RECOMMENDED or UNFEASIBLE (high risk)

        Negative savings or infinite payback are always treated as UNFEASIBLE.

        Args:
            roi_result: ROIResult object with calculated metrics

        Returns:
            (FeasibilityRating, confidence_score)
        """
        payback_months = roi_result.payback_months
        five_year_savings = roi_result.five_year_net_savings

        # No payback or negative overall savings: not feasible
        if payback_months == float('inf') or five_year_savings <= 0:
            return FeasibilityRating.UNFEASIBLE, 10.0

        # Highly feasible: pays back within a year
        if payback_months < 12:
            return FeasibilityRating.HIGHLY_RECOMMENDED, 95.0

        # Moderate feasibility: pays back in 1–3 years
        if payback_months < 36:
            return FeasibilityRating.RECOMMENDED, 80.0

        # High-risk: pays back after 3+ years but still positive over 5 years
        return FeasibilityRating.NOT_RECOMMENDED, 40.0
    
    def calculate_rationale(self, roi_result: 'ROIResult') -> str:
        """Generate human-readable decision rationale"""
        lines = []
        
        if roi_result.feasibility == FeasibilityRating.HIGHLY_RECOMMENDED:
            lines.append("✅ INVESTMENT RECOMMENDED WITH HIGH CONFIDENCE")
            lines.append(f"   • Payback period only {roi_result.payback_months:.1f} months")
            lines.append(f"   • Save ${roi_result.five_year_net_savings:,.0f} over 5 years")
            lines.append(f"   • {roi_result.five_year_roi_percentage:.0f}% ROI")
        
        elif roi_result.feasibility == FeasibilityRating.RECOMMENDED:
            lines.append("✅ INVESTMENT RECOMMENDED")
            lines.append(f"   • Payback in {roi_result.payback_months:.1f} months")
            lines.append(f"   • Expected profit: ${roi_result.five_year_net_savings:,.0f}")
            lines.append(f"   • Strong business case at {roi_result.five_year_roi_percentage:.0f}% ROI")
        
        elif roi_result.feasibility == FeasibilityRating.MARGINAL:
            lines.append("⚠️  MARGINAL CASE - Requires careful evaluation")
            lines.append(f"   • Break-even in {roi_result.payback_months:.1f} months")
            lines.append(f"   • Limited profit margin: ${roi_result.five_year_net_savings:,.0f}")
            lines.append(f"   • Consider non-financial factors (safety, quality, flexibility)")
        
        elif roi_result.feasibility == FeasibilityRating.NOT_RECOMMENDED:
            lines.append("❌ FINANCIAL CASE WEAK - Additional factors may justify")
            lines.append(f"   • Payback extends to {roi_result.payback_months:.1f} months")
            lines.append(f"   • Marginal or negative 5-year return")
            lines.append(f"   • Evaluate for safety, quality, or strategic benefits")
        
        else:  # UNFEASIBLE
            lines.append("❌ NOT FINANCIALLY FEASIBLE")
            if roi_result.payback_months == float('inf'):
                lines.append("   • No payback within analysis horizon")
            else:
                lines.append(f"   • Payback period: {roi_result.payback_months:.0f}+ months")
            lines.append(f"   • Negative 5-year return: -${abs(roi_result.five_year_net_savings):,.0f}")
            lines.append("   • Reexamine task suitability or assumptions")
        
        # Add per-part economics insight
        if roi_result.cost_savings_per_part > 0:
            lines.append(f"   • Cost reduction: ${roi_result.cost_savings_per_part:.2f}/part ({roi_result.cost_improvement_percentage:.1f}%)")
        
        return "\n".join(lines)
    
    def run_full_analysis(self, safety_slowdown: float = 1.0) -> ROIResult:
        """
        Run complete ROI analysis with current assumptions.
        
        Args:
            safety_slowdown: Speed reduction factor from safety zones (0.5-1.0)
        
        Returns:
            ROIResult with all calculated metrics
        """
        # Calculate costs
        annual_manual_cost = self.calculate_annual_manual_cost()
        annual_robot_cost = self.calculate_annual_robot_cost(safety_slowdown)
        annual_savings = annual_manual_cost - annual_robot_cost
        
        # Calculate production volumes
        annual_units_manual, annual_units_ideal, annual_units_actual = \
            self.calculate_production_metrics(safety_slowdown)
        
        # Calculate costs per unit
        cost_per_unit_manual = self.calculate_cost_per_part(annual_manual_cost, annual_units_manual)
        cost_per_unit_robot = self.calculate_cost_per_part(annual_robot_cost, annual_units_actual)
        cost_savings_per_part = cost_per_unit_manual - cost_per_unit_robot
        
        # Calculate payback
        payback_months = self.calculate_payback_period(annual_savings)
        payback_years = payback_months / 12.0 if payback_months != float('inf') else float('inf')
        
        # Calculate long-term returns
        annual_savings_list = [annual_savings] * self.assumptions.analysis_horizon_years
        five_year_savings = sum(annual_savings_list) - (self.assumptions.robot_purchase_price + 
                                                         self.assumptions.robot_installation_cost)
        five_year_roi_pct = (five_year_savings / (self.assumptions.robot_purchase_price + 
                                                   self.assumptions.robot_installation_cost)) * 100
        npv = self.calculate_npv(annual_savings_list, self.assumptions.discount_rate)
        
        # Calculate feasibility
        feasibility, confidence = self.calculate_feasibility_rating(
            ROIResult(
                annual_manual_labor_cost=annual_manual_cost,
                annual_robot_total_cost=annual_robot_cost,
                annual_savings=annual_savings,
                annual_savings_percentage=(annual_savings / annual_manual_cost * 100) if annual_manual_cost > 0 else 0,
                payback_months=payback_months,
                payback_years_float=payback_years,
                five_year_net_savings=five_year_savings,
                five_year_roi_percentage=five_year_roi_pct,
                npv_five_year=npv,
                cost_per_part_manual=cost_per_unit_manual,
                cost_per_part_robot=cost_per_unit_robot,
                cost_savings_per_part=cost_savings_per_part,
                cost_improvement_percentage=(cost_savings_per_part / cost_per_unit_manual * 100) 
                                           if cost_per_unit_manual > 0 else 0,
                annual_units_manual=annual_units_manual,
                annual_units_robot_ideal=annual_units_ideal,
                annual_units_robot_actual=annual_units_actual,
                feasibility=FeasibilityRating.MARGINAL,  # Placeholder
                confidence_score=0.0,  # Placeholder
                decision_rationale=""  # Placeholder
            )
        )
        
        # Construct final result
        result = ROIResult(
            annual_manual_labor_cost=annual_manual_cost,
            annual_robot_total_cost=annual_robot_cost,
            annual_savings=annual_savings,
            annual_savings_percentage=(annual_savings / annual_manual_cost * 100) if annual_manual_cost > 0 else 0,
            payback_months=payback_months,
            payback_years_float=payback_years,
            five_year_net_savings=five_year_savings,
            five_year_roi_percentage=five_year_roi_pct,
            npv_five_year=npv,
            cost_per_part_manual=cost_per_unit_manual,
            cost_per_part_robot=cost_per_unit_robot,
            cost_savings_per_part=cost_savings_per_part,
            cost_improvement_percentage=(cost_savings_per_part / cost_per_unit_manual * 100) 
                                       if cost_per_unit_manual > 0 else 0,
            annual_units_manual=annual_units_manual,
            annual_units_robot_ideal=annual_units_ideal,
            annual_units_robot_actual=annual_units_actual,
            feasibility=feasibility,
            confidence_score=confidence,
            decision_rationale=self.calculate_rationale(
                ROIResult(
                    annual_manual_labor_cost=annual_manual_cost,
                    annual_robot_total_cost=annual_robot_cost,
                    annual_savings=annual_savings,
                    annual_savings_percentage=(annual_savings / annual_manual_cost * 100) if annual_manual_cost > 0 else 0,
                    payback_months=payback_months,
                    payback_years_float=payback_years,
                    five_year_net_savings=five_year_savings,
                    five_year_roi_percentage=five_year_roi_pct,
                    npv_five_year=npv,
                    cost_per_part_manual=cost_per_unit_manual,
                    cost_per_part_robot=cost_per_unit_robot,
                    cost_savings_per_part=cost_savings_per_part,
                    cost_improvement_percentage=(cost_savings_per_part / cost_per_unit_manual * 100) 
                                               if cost_per_unit_manual > 0 else 0,
                    annual_units_manual=annual_units_manual,
                    annual_units_robot_ideal=annual_units_ideal,
                    annual_units_robot_actual=annual_units_actual,
                    feasibility=feasibility,
                    confidence_score=confidence,
                    decision_rationale=""
                )
            )
        )
        
        return result
    
    def scenario_analysis(self) -> Dict[str, ROIResult]:
        """
        Run multiple scenarios: base case, conservative, optimistic.
        
        Returns:
            Dictionary mapping scenario name to ROIResult
        """
        scenarios = {}
        
        # Conservative case: 50% safety slowdown, higher costs
        conservative_assumptions = AssumptionSet(**self.assumptions.__dict__)
        conservative_assumptions.avg_safety_slowdown = 0.5
        conservative_assumptions.robot_annual_maintenance = 3000.0
        conservative_assumptions.manual_cycle_time_seconds = 6.0  # Faster humans
        conservative_engine = ROIEngine(conservative_assumptions)
        scenarios["Conservative (High Risk)"] = conservative_engine.run_full_analysis(0.5)
        
        # Base case: current assumptions
        scenarios["Base Case"] = self.run_full_analysis(self.assumptions.avg_safety_slowdown)
        
        # Optimistic case: minimal safety slowdown, efficiency gains
        optimistic_assumptions = AssumptionSet(**self.assumptions.__dict__)
        optimistic_assumptions.avg_safety_slowdown = 0.9
        optimistic_assumptions.robot_annual_maintenance = 1500.0
        optimistic_assumptions.manual_cycle_time_seconds = 8.0  # Slower humans
        optimistic_assumptions.efficiency_factor = 0.95
        optimistic_engine = ROIEngine(optimistic_assumptions)
        scenarios["Optimistic (Low Risk)"] = optimistic_engine.run_full_analysis(0.9)
        
        return scenarios
    
    def export_json(self, roi_result: ROIResult) -> str:
        """Export ROI result as JSON"""
        data = {
            "timestamp": datetime.now().isoformat(),
            "assumptions": {
                "labor_hourly_wage": self.assumptions.labor_hourly_wage,
                "labor_burden_rate": self.assumptions.labor_burden_rate,
                "robot_purchase_price": self.assumptions.robot_purchase_price,
                "robot_installation_cost": self.assumptions.robot_installation_cost,
                "robot_annual_maintenance": self.assumptions.robot_annual_maintenance,
                "working_days_per_year": self.assumptions.working_days_per_year,
                "avg_safety_slowdown": self.assumptions.avg_safety_slowdown,
            },
            "results": {
                "annual_manual_labor_cost": roi_result.annual_manual_labor_cost,
                "annual_robot_total_cost": roi_result.annual_robot_total_cost,
                "annual_savings": roi_result.annual_savings,
                "payback_months": roi_result.payback_months,
                "five_year_net_savings": roi_result.five_year_net_savings,
                "five_year_roi_percentage": roi_result.five_year_roi_percentage,
                "feasibility": roi_result.feasibility.value,
                "confidence_score": roi_result.confidence_score,
            }
        }
        return json.dumps(data, indent=2)


# Test/example usage
if __name__ == "__main__":
    engine = ROIEngine()
    result = engine.run_full_analysis(safety_slowdown=0.8)
    
    print("=" * 70)
    print("COBOT FEASIBILITY ANALYSIS REPORT")
    print("=" * 70)
    print(f"\nFeasibility Rating: {result.feasibility.value}")
    print(f"Confidence Score: {result.confidence_score:.0f}%")
    print(f"\n{result.decision_rationale}")
    print(f"\nAnnual Manual Cost: ${result.annual_manual_labor_cost:,.2f}")
    print(f"Annual Robot Cost: ${result.annual_robot_total_cost:,.2f}")
    print(f"Annual Savings: ${result.annual_savings:,.2f}")
    print(f"Payback Period: {result.payback_months:.1f} months ({result.payback_years_float:.2f} years)")
    print(f"\n5-Year Net Savings: ${result.five_year_net_savings:,.2f}")
    print(f"5-Year ROI: {result.five_year_roi_percentage:.1f}%")
    print(f"NPV (5 years, 10% discount): ${result.npv_five_year:,.2f}")
    print(f"\nCost per Part: ${result.cost_per_part_manual:.2f} (manual) → ${result.cost_per_part_robot:.2f} (robot)")
    print(f"Savings per Part: ${result.cost_savings_per_part:.2f} ({result.cost_improvement_percentage:.1f}%)")
    print(f"\nAnnual Production:")
    print(f"  Manual: {result.annual_units_manual:,.0f} units/year")
    print(f"  Robot (ideal): {result.annual_units_robot_ideal:,.0f} units/year")
    print(f"  Robot (actual, with safety): {result.annual_units_robot_actual:,.0f} units/year")
    print("=" * 70)
