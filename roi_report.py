# PDF and report generation for cobot feasibility analysis
# Creates professional export-ready reports

from datetime import datetime
from typing import Optional, Dict, List
import json

# optional plotting for visual summaries
try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
except ImportError:
    plt = None
    PdfPages = None

# currency symbol used throughout the reports (changeable in one place)
CURRENCY_SYMBOL = "₹"  # Indian rupee symbol


class FeasibilityReport:
    """Generate text and structured reports for ROI analysis"""
    
    def __init__(self, title: str = "Cobot Feasibility Analysis Report"):
        self.title = title
        self.timestamp = datetime.now()
        self.sections: List[tuple[str, str]] = []
    
    def add_section(self, heading: str, content: str) -> None:
        """Add a section to the report"""
        self.sections.append((heading, content))
    
    def add_metric(self, label: str, value: float, unit: str = "", 
                   format_spec: str = ".2f") -> str:
        """Format a metric for display"""
        if isinstance(value, float):
            formatted = f"{value:{format_spec}}"
        else:
            formatted = str(value)
        return f"  {label:.<50} {formatted} {unit}"
    
    def generate_text_report(self) -> str:
        """Generate plain text report"""
        lines = []
        lines.append("=" * 80)
        lines.append(self.title.center(80))
        lines.append("=" * 80)
        lines.append(f"\nGenerated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        
        for heading, content in self.sections:
            lines.append("\n" + heading)
            lines.append("-" * len(heading))
            lines.append(content)
        
        lines.append("\n" + "=" * 80)
        return "\n".join(lines)
    
    def generate_markdown_report(self) -> str:
        """Generate Markdown report"""
        lines = []
        lines.append(f"# {self.title}")
        lines.append(f"\n_Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}_\n")
        
        for heading, content in self.sections:
            lines.append(f"## {heading}")
            lines.append("")
            lines.append(content)
            lines.append("")
        
        return "\n".join(lines)
    
    def generate_json_report(self, data: Dict) -> str:
        """Generate JSON report"""
        report_data = {
            "title": self.title,
            "timestamp": self.timestamp.isoformat(),
            "sections": dict(self.sections),
            "data": data
        }
        return json.dumps(report_data, indent=2)


class ROIReportGenerator:
    """Generate comprehensive ROI feasibility reports"""
    
    @staticmethod
    def generate_executive_summary(roi_result) -> str:
        """Generate executive summary section"""
        lines = []
        lines.append(f"\n**Recommendation: {roi_result.feasibility.value}**")
        lines.append(f"Confidence: {roi_result.confidence_score:.0f}%\n")
        lines.append(roi_result.decision_rationale)
        return "\n".join(lines)
    
    @staticmethod
    def generate_financial_metrics(roi_result) -> str:
        """Generate financial metrics section"""
        report = FeasibilityReport()
        lines = []
        
        lines.append(report.add_metric("Annual Manual Labor Cost", 
                                      roi_result.annual_manual_labor_cost, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Annual Robot Operating Cost", 
                                      roi_result.annual_robot_total_cost, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Annual Net Savings", 
                                      roi_result.annual_savings, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Annual Savings %", 
                                      roi_result.annual_savings_percentage, "%", ".1f"))
        
        return "\n".join(lines)
    
    @staticmethod
    def generate_payback_analysis(roi_result) -> str:
        """Generate payback period analysis"""
        report = FeasibilityReport()
        lines = []
        
        if roi_result.payback_months == float('inf'):
            lines.append(report.add_metric("Payback Period", 
                                          9999.0, "months (NO PAYBACK)", ".0f"))
        else:
            lines.append(report.add_metric("Payback Period", 
                                          roi_result.payback_months, "months", ".1f"))
            lines.append(report.add_metric("Payback Period", 
                                          roi_result.payback_years_float, "years", ".2f"))
        
        return "\n".join(lines)
    
    @staticmethod
    def generate_long_term_roi(roi_result) -> str:
        """Generate 5-year ROI analysis"""
        report = FeasibilityReport()
        lines = []
        
        lines.append(report.add_metric("5-Year Total Investment", 
                                      45000.0 + 5000.0, CURRENCY_SYMBOL, ".0f"))
        lines.append(report.add_metric("5-Year Total Savings", 
                                      roi_result.annual_savings * 5, CURRENCY_SYMBOL, ".0f"))
        lines.append(report.add_metric("5-Year Net Savings", 
                                      roi_result.five_year_net_savings, CURRENCY_SYMBOL, ".0f"))
        lines.append(report.add_metric("5-Year ROI %", 
                                      roi_result.five_year_roi_percentage, "%", ".1f"))
        lines.append(report.add_metric("NPV @ 10% Discount", 
                                      roi_result.npv_five_year, CURRENCY_SYMBOL, ".0f"))
        
        return "\n".join(lines)
    
    @staticmethod
    def generate_per_unit_economics(roi_result) -> str:
        """Generate cost per unit analysis"""
        report = FeasibilityReport()
        lines = []
        
        lines.append(report.add_metric("Manual Cost per Part", 
                                      roi_result.cost_per_part_manual, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Robot Cost per Part", 
                                      roi_result.cost_per_part_robot, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Savings per Part", 
                                      roi_result.cost_savings_per_part, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Cost Improvement %", 
                                      roi_result.cost_improvement_percentage, "%", ".1f"))
        
        return "\n".join(lines)
    
    @staticmethod
    def generate_production_metrics(roi_result) -> str:
        """Generate production volume analysis"""
        report = FeasibilityReport()
        lines = []
        
        lines.append(report.add_metric("Annual Units (Manual)", 
                                      roi_result.annual_units_manual, "units", ".0f"))
        lines.append(report.add_metric("Annual Units (Robot - Ideal)", 
                                      roi_result.annual_units_robot_ideal, "units", ".0f"))
        lines.append(report.add_metric("Annual Units (Robot - Actual)", 
                                      roi_result.annual_units_robot_actual, "units", ".0f"))
        
        # Throughput improvement
        if roi_result.annual_units_manual > 0:
            improvement = ((roi_result.annual_units_robot_actual - roi_result.annual_units_manual) 
                          / roi_result.annual_units_manual) * 100
            lines.append(report.add_metric("Production Improvement %", 
                                          improvement, "%", ".1f"))
        
        return "\n".join(lines)
    
    @staticmethod
    def generate_scenario_comparison(scenarios: Dict[str, 'ROIResult']) -> str:
        """Generate scenario comparison table"""
        lines = []
        lines.append("\nSCENARIO COMPARISON TABLE")
        lines.append("-" * 120)
        
        # Header
        header = f"{'Scenario':<25} {'Payback (mo)':<15} {'5Yr Savings':<20} {'ROI %':<12} {'Feasibility':<25}"
        lines.append(header)
        lines.append("-" * 120)
        
        # Rows
        for scenario_name, result in scenarios.items():
            payback_str = f"{result.payback_months:.1f}" if result.payback_months != float('inf') else "No Payback"
            feasibility_str = result.feasibility.value
            
            row = (f"{scenario_name:<25} {payback_str:<15} "
                  f"{CURRENCY_SYMBOL}{result.five_year_net_savings:>15,.0f}    {result.five_year_roi_percentage:>8.1f}%   "
                  f"{feasibility_str:<25}")
            lines.append(row)
        
        lines.append("-" * 120)
        return "\n".join(lines)

    @staticmethod
    def create_scenario_chart(scenarios: Dict[str, 'ROIResult']) -> 'plt.Figure':
        """Return a matplotlib figure summarizing scenario payback and savings."""
        if plt is None:
            raise RuntimeError("matplotlib is required for chart generation")

        names = list(scenarios.keys())
        paybacks = [scenarios[n].payback_months for n in names]
        savings = [scenarios[n].five_year_net_savings for n in names]

        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(10, 4))
        ax1, ax2 = axes

        # Payback bar chart
        ax1.bar(names, paybacks, color='skyblue')
        ax1.set_title('Payback Period (months)')
        ax1.set_ylabel('Months')
        ax1.set_xticklabels(names, rotation=45, horizontalalignment='right')

        # 5-year savings bar chart
        ax2.bar(names, savings, color='lightgreen')
        ax2.set_title(f'5-Year Net Savings ({CURRENCY_SYMBOL})')
        ax2.set_ylabel('INR')
        ax2.set_xticklabels(names, rotation=45, horizontalalignment='right')

        fig.tight_layout()
        return fig

    @staticmethod
    def export_report_pdf(report_text: str, scenarios: Optional[Dict[str, 'ROIResult']], filepath: str) -> None:
        """Export the text report and optional charts to a PDF file."""
        if PdfPages is None:
            raise RuntimeError("PDF export requires matplotlib")

        with PdfPages(filepath) as pdf:
            # First page: write text
            fig_text = plt.figure(figsize=(8.5, 11))
            fig_text.clf()
            fig_text.text(0.01, 0.99, report_text, va='top', ha='left', fontsize=8, family='monospace')
            pdf.savefig(fig_text)
            plt.close(fig_text)

            # If scenarios provided, add chart page
            if scenarios:
                fig_chart = ROIReportGenerator.create_scenario_chart(scenarios)
                pdf.savefig(fig_chart)
                plt.close(fig_chart)
    
    @staticmethod
    def generate_full_report(roi_result, assumptions, scenarios: Optional[Dict] = None) -> str:
        """Generate complete feasibility report"""
        lines = []
        
        lines.append("=" * 100)
        lines.append("COBOT FEASIBILITY ANALYSIS - EXECUTIVE SUMMARY".center(100))
        lines.append("=" * 100)
        lines.append(f"\nAnalysis Date: {datetime.now().strftime('%B %d, %Y')}\n")
        
        # Executive Summary
        lines.append("\n📊 FEASIBILITY RATING")
        lines.append("-" * 100)
        lines.append(f"\n{roi_result.decision_rationale}\n")
        
        # Key Metrics
        lines.append("\n💰 KEY FINANCIAL METRICS")
        lines.append("-" * 100)
        lines.append(ROIReportGenerator.generate_financial_metrics(roi_result))
        
        # Payback
        lines.append("\n\n⏱️  PAYBACK ANALYSIS")
        lines.append("-" * 100)
        lines.append(ROIReportGenerator.generate_payback_analysis(roi_result))
        
        # Long-term ROI
        lines.append("\n\n📈 LONG-TERM RETURN ON INVESTMENT (5-YEAR HORIZON)")
        lines.append("-" * 100)
        lines.append(ROIReportGenerator.generate_long_term_roi(roi_result))
        
        # Unit economics
        lines.append("\n\n🏭 PER-UNIT ECONOMICS")
        lines.append("-" * 100)
        lines.append(ROIReportGenerator.generate_per_unit_economics(roi_result))
        
        # Production metrics
        lines.append("\n\n📦 PRODUCTION METRICS")
        lines.append("-" * 100)
        lines.append(ROIReportGenerator.generate_production_metrics(roi_result))
        
        # Assumptions
        lines.append("\n\n⚙️  KEY ASSUMPTIONS")
        lines.append("-" * 100)
        report = FeasibilityReport()
        lines.append(report.add_metric("Labor Hourly Wage", 
                                      assumptions.labor_hourly_wage, CURRENCY_SYMBOL, ".2f"))
        lines.append(report.add_metric("Labor Burden Rate", 
                                      assumptions.labor_burden_rate * 100, "%", ".1f"))
        lines.append(report.add_metric("Robot Purchase Price", 
                                      assumptions.robot_purchase_price, CURRENCY_SYMBOL, ".0f"))
        lines.append(report.add_metric("Robot Installation Cost", 
                                      assumptions.robot_installation_cost, CURRENCY_SYMBOL, ".0f"))
        lines.append(report.add_metric("Annual Maintenance", 
                                      assumptions.robot_annual_maintenance, CURRENCY_SYMBOL, ".0f"))
        lines.append(report.add_metric("Working Days/Year", 
                                      assumptions.working_days_per_year, "days", ".0f"))
        lines.append(report.add_metric("Safety Slowdown Factor", 
                                      assumptions.avg_safety_slowdown, "", ".2f"))
        
        # Scenarios (if provided)
        if scenarios:
            lines.append("\n\n" + ROIReportGenerator.generate_scenario_comparison(scenarios))
        
        # Recommendation box
        lines.append("\n\n" + "=" * 100)
        lines.append("RECOMMENDATION".center(100))
        lines.append("=" * 100)
        
        recommendation_text = ""
        if roi_result.feasibility.value == "Highly Recommended":
            recommendation_text = "✅ INVEST IN COBOT - Strong financial case with <12 month payback"
        elif roi_result.feasibility.value == "Recommended":
            recommendation_text = "✅ INVEST IN COBOT - Sound financial case with 12-24 month payback"
        elif roi_result.feasibility.value == "Marginal / Borderline":
            recommendation_text = "⚠️  EVALUATE CAREFULLY - Borderline case; review assumptions and non-financial benefits"
        elif roi_result.feasibility.value == "Not Recommended":
            recommendation_text = "❌ DO NOT INVEST - Weak financial case; improve task suitability first"
        else:
            recommendation_text = "❌ DO NOT INVEST - Current assumptions do not support cobot deployment"
        
        lines.append(f"\n{recommendation_text}\n")
        lines.append("=" * 100)
        
        return "\n".join(lines)


# Example usage
if __name__ == "__main__":
    from roi_engine import ROIEngine, AssumptionSet
    
    assumptions = AssumptionSet()
    engine = ROIEngine(assumptions)
    roi_result = engine.run_full_analysis(0.8)
    scenarios = engine.scenario_analysis()
    
    report = ROIReportGenerator.generate_full_report(roi_result, assumptions, scenarios)
    print(report)
