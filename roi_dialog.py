# ROI Configuration Dialog and Scenario Viewer for GUI
# Allows users to configure assumptions and view what-if scenarios

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QSpinBox,
    QPushButton, QTabWidget, QWidget, QGridLayout, QMessageBox, QTextEdit,
    QTableWidget, QTableWidgetItem, QComboBox, QGroupBox, QFormLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

# bring in currency symbol for labels
from roi_report import CURRENCY_SYMBOL

# optional plotting support
try:
    import matplotlib.pyplot as plt
except ImportError:
    plt = None


class ROIConfigDialog(QDialog):
    """Dialog for configuring ROI assumptions and viewing analysis"""
    
    def __init__(self, roi_engine, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ROI Configuration & Analysis")
        self.setGeometry(100, 100, 1000, 700)
        self._roi_engine = roi_engine
        self._current_result = None
        self._scenarios = {}
        
        layout = QVBoxLayout(self)
        
        # Create tabs
        tabs = QTabWidget()
        
        # Tab 1: Assumptions
        assumptions_tab = self._create_assumptions_tab()
        tabs.addTab(assumptions_tab, "Assumptions")
        
        # Tab 2: Analysis Results
        results_tab = self._create_results_tab()
        tabs.addTab(results_tab, "Feasibility Analysis")
        
        # Tab 3: Scenario Comparison
        scenario_tab = self._create_scenario_tab()
        tabs.addTab(scenario_tab, "Scenario Comparison")
        
        layout.addWidget(tabs)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        calculate_btn = QPushButton("Calculate ROI")
        calculate_btn.clicked.connect(self._on_calculate)
        
        scenarios_btn = QPushButton("Run Scenarios")
        scenarios_btn.clicked.connect(self._on_run_scenarios)
        
        export_btn = QPushButton("Export Report")
        export_btn.clicked.connect(self._on_export_report)
        
        chart_btn = QPushButton("Show Charts")
        chart_btn.clicked.connect(self._on_show_charts)
        
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        
        btn_layout.addWidget(calculate_btn)
        btn_layout.addWidget(scenarios_btn)
        btn_layout.addWidget(export_btn)
        btn_layout.addWidget(chart_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        
        layout.addLayout(btn_layout)
        
        # Initial calculation
        self._on_calculate()
    
    def _create_assumptions_tab(self) -> QWidget:
        """Create assumptions configuration tab"""
        widget = QWidget()
        layout = QGridLayout(widget)
        
        self._spinboxes = {}
        
        # Labor assumptions
        group1 = QGroupBox("Labor Assumptions")
        group1_layout = QFormLayout()
        
        wage_spin = QDoubleSpinBox()
        wage_spin.setRange(5, 100)
        wage_spin.setValue(self._roi_engine.assumptions.labor_hourly_wage)
        wage_spin.setSingleStep(1)
        wage_spin.setSuffix(" ₹/hour")
        self._spinboxes['labor_hourly_wage'] = wage_spin
        group1_layout.addRow("Hourly Wage:", wage_spin)
        
        burden_spin = QDoubleSpinBox()
        burden_spin.setRange(0, 100)
        burden_spin.setValue(self._roi_engine.assumptions.labor_burden_rate * 100)
        burden_spin.setSingleStep(1)
        burden_spin.setSuffix(" %")
        self._spinboxes['labor_burden_rate_pct'] = burden_spin
        group1_layout.addRow("Burden Rate (%):", burden_spin)
        
        group1.setLayout(group1_layout)
        layout.addWidget(group1, 0, 0, 1, 2)
        
        # Robot costs
        group2 = QGroupBox("Cobot Investment Costs")
        group2_layout = QFormLayout()
        
        purchase_spin = QDoubleSpinBox()
        purchase_spin.setRange(10000, 150000)
        purchase_spin.setValue(self._roi_engine.assumptions.robot_purchase_price)
        purchase_spin.setSingleStep(1000)
        purchase_spin.setSuffix(f" {CURRENCY_SYMBOL}")
        self._spinboxes['robot_purchase_price'] = purchase_spin
        group2_layout.addRow("Robot Price:", purchase_spin)
        
        install_spin = QDoubleSpinBox()
        install_spin.setRange(0, 50000)
        install_spin.setValue(self._roi_engine.assumptions.robot_installation_cost)
        install_spin.setSingleStep(500)
        install_spin.setSuffix(f" {CURRENCY_SYMBOL}")
        self._spinboxes['robot_installation_cost'] = install_spin
        group2_layout.addRow("Installation Cost:", install_spin)
        
        group2.setLayout(group2_layout)
        layout.addWidget(group2, 1, 0, 1, 2)
        
        # Operating costs
        group3 = QGroupBox("Operating Costs (Annual)")
        group3_layout = QFormLayout()
        
        maint_spin = QDoubleSpinBox()
        maint_spin.setRange(500, 10000)
        maint_spin.setValue(self._roi_engine.assumptions.robot_annual_maintenance)
        maint_spin.setSingleStep(100)
        maint_spin.setSuffix(f" {CURRENCY_SYMBOL}/year")
        self._spinboxes['robot_annual_maintenance'] = maint_spin
        group3_layout.addRow("Maintenance:", maint_spin)
        
        elec_spin = QDoubleSpinBox()
        elec_spin.setRange(500, 10000)
        elec_spin.setValue(self._roi_engine.assumptions.robot_annual_electricity)
        elec_spin.setSingleStep(100)
        elec_spin.setSuffix(f" {CURRENCY_SYMBOL}/year")
        self._spinboxes['robot_annual_electricity'] = elec_spin
        group3_layout.addRow("Electricity:", elec_spin)
        
        group3.setLayout(group3_layout)
        layout.addWidget(group3, 2, 0, 1, 2)
        
        # Operating schedule
        group4 = QGroupBox("Operating Schedule")
        group4_layout = QFormLayout()
        
        days_spin = QSpinBox()
        days_spin.setRange(200, 365)
        days_spin.setValue(self._roi_engine.assumptions.working_days_per_year)
        days_spin.setSuffix(" days/year")
        self._spinboxes['working_days_per_year'] = days_spin
        group4_layout.addRow("Working Days/Year:", days_spin)
        
        hours_spin = QSpinBox()
        hours_spin.setRange(4, 16)
        hours_spin.setValue(self._roi_engine.assumptions.working_hours_per_day)
        hours_spin.setSuffix(" hours/day")
        self._spinboxes['working_hours_per_day'] = hours_spin
        group4_layout.addRow("Hours/Day:", hours_spin)
        
        group4.setLayout(group4_layout)
        layout.addWidget(group4, 3, 0, 1, 2)
        
        # Safety impact
        group5 = QGroupBox("Safety Impact")
        group5_layout = QFormLayout()
        
        slowdown_spin = QDoubleSpinBox()
        slowdown_spin.setRange(0.3, 1.0)
        slowdown_spin.setValue(self._roi_engine.assumptions.avg_safety_slowdown)
        slowdown_spin.setSingleStep(0.05)
        self._spinboxes['avg_safety_slowdown'] = slowdown_spin
        group5_layout.addRow("Speed Factor (0.3-1.0):", slowdown_spin)
        
        group5.setLayout(group5_layout)
        layout.addWidget(group5, 4, 0, 1, 2)

        # DOF & performance assumptions
        group6 = QGroupBox("DOF & Performance")
        group6_layout = QFormLayout()

        dof_spin = QSpinBox()
        dof_spin.setRange(2, 6)
        dof_spin.setValue(self._roi_engine.assumptions.robot_dof)
        self._spinboxes['robot_dof'] = dof_spin
        group6_layout.addRow("Robot DOF (2-6):", dof_spin)

        markup_spin = QDoubleSpinBox()
        markup_spin.setRange(0.0, 0.50)
        markup_spin.setSingleStep(0.01)
        markup_spin.setValue(self._roi_engine.assumptions.dof_cost_markup_per_extra)
        markup_spin.setSuffix(" fractional")
        self._spinboxes['dof_cost_markup_per_extra'] = markup_spin
        group6_layout.addRow("Cost markup per extra DOF:", markup_spin)

        cycle_red_spin = QDoubleSpinBox()
        cycle_red_spin.setRange(0.0, 0.2)
        cycle_red_spin.setSingleStep(0.01)
        cycle_red_spin.setValue(self._roi_engine.assumptions.dof_cycle_reduction_per_extra)
        cycle_red_spin.setSuffix(" fractional")
        self._spinboxes['dof_cycle_reduction_per_extra'] = cycle_red_spin
        group6_layout.addRow("Cycle reduction per extra DOF:", cycle_red_spin)

        cycle_cap_spin = QDoubleSpinBox()
        cycle_cap_spin.setRange(0.0, 0.2)
        cycle_cap_spin.setSingleStep(0.01)
        cycle_cap_spin.setValue(self._roi_engine.assumptions.dof_cycle_reduction_cap)
        cycle_cap_spin.setSuffix(" fractional")
        self._spinboxes['dof_cycle_reduction_cap'] = cycle_cap_spin
        group6_layout.addRow("Max total cycle reduction:", cycle_cap_spin)

        group6.setLayout(group6_layout)
        layout.addWidget(group6, 5, 0, 1, 2)
        
        # push remaining space to bottom using row stretch (grid doesn't have addStretch)
        layout.setRowStretch(5, 1)
        return widget
    
    def _create_results_tab(self) -> QWidget:
        """Create results display tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self._results_text = QTextEdit()
        self._results_text.setReadOnly(True)
        self._results_text.setFont(QFont("Courier", 10))
        
        layout.addWidget(QLabel("Feasibility Analysis Results:"))
        layout.addWidget(self._results_text)
        
        return widget
    
    def _create_scenario_tab(self) -> QWidget:
        """Create scenario comparison tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self._scenario_table = QTableWidget()
        self._scenario_table.setColumnCount(5)
        self._scenario_table.setHorizontalHeaderLabels([
            "Scenario", "Payback (months)", f"5-Yr Savings ({CURRENCY_SYMBOL})", "ROI (%)", "Recommendation"
        ])
        self._scenario_table.horizontalHeader().setStretchLastSection(True)
        
        layout.addWidget(QLabel("Scenario Comparison:"))
        layout.addWidget(self._scenario_table)
        
        return widget
    
    def _on_calculate(self) -> None:
        """Recalculate ROI with current assumptions"""
        try:
            # Update engine assumptions from UI
            self._roi_engine.assumptions.labor_hourly_wage = self._spinboxes['labor_hourly_wage'].value()
            self._roi_engine.assumptions.labor_burden_rate = self._spinboxes['labor_burden_rate_pct'].value() / 100.0
            self._roi_engine.assumptions.robot_purchase_price = self._spinboxes['robot_purchase_price'].value()
            self._roi_engine.assumptions.robot_installation_cost = self._spinboxes['robot_installation_cost'].value()
            self._roi_engine.assumptions.robot_annual_maintenance = self._spinboxes['robot_annual_maintenance'].value()
            self._roi_engine.assumptions.robot_annual_electricity = self._spinboxes['robot_annual_electricity'].value()
            self._roi_engine.assumptions.working_days_per_year = self._spinboxes['working_days_per_year'].value()
            self._roi_engine.assumptions.working_hours_per_day = self._spinboxes['working_hours_per_day'].value()
            self._roi_engine.assumptions.avg_safety_slowdown = self._spinboxes['avg_safety_slowdown'].value()
            # DOF and DOF-related assumptions
            self._roi_engine.assumptions.robot_dof = int(self._spinboxes['robot_dof'].value())
            self._roi_engine.assumptions.dof_cost_markup_per_extra = float(self._spinboxes['dof_cost_markup_per_extra'].value())
            self._roi_engine.assumptions.dof_cycle_reduction_per_extra = float(self._spinboxes['dof_cycle_reduction_per_extra'].value())
            self._roi_engine.assumptions.dof_cycle_reduction_cap = float(self._spinboxes['dof_cycle_reduction_cap'].value())
            
            # Run analysis
            self._current_result = self._roi_engine.run_full_analysis(
                self._roi_engine.assumptions.avg_safety_slowdown
            )
            
            # Update results display
            from roi_report import ROIReportGenerator
            report_text = ROIReportGenerator.generate_full_report(
                self._current_result,
                self._roi_engine.assumptions
            )
            self._results_text.setText(report_text)
            
        except Exception as e:
            QMessageBox.critical(self, "Calculation Error", f"Error calculating ROI:\n{str(e)}")
    
    def _on_run_scenarios(self) -> None:
        """Run scenario analysis"""
        try:
            self._scenarios = self._roi_engine.scenario_analysis()
            self._update_scenario_table()
        except Exception as e:
            QMessageBox.critical(self, "Scenario Error", f"Error running scenarios:\n{str(e)}")
    
    def _update_scenario_table(self) -> None:
        """Update scenario comparison table"""
        self._scenario_table.setRowCount(len(self._scenarios))
        
        row = 0
        for scenario_name, result in self._scenarios.items():
            # Scenario name
            item = QTableWidgetItem(scenario_name)
            self._scenario_table.setItem(row, 0, item)
            
            # Payback
            if result.payback_months == float('inf'):
                payback_text = "No Payback"
            else:
                payback_text = f"{result.payback_months:.1f}"
            item = QTableWidgetItem(payback_text)
            self._scenario_table.setItem(row, 1, item)
            
            # 5-year savings
            item = QTableWidgetItem(f"{CURRENCY_SYMBOL}{result.five_year_net_savings:,.0f}")
            self._scenario_table.setItem(row, 2, item)
            
            # ROI %
            item = QTableWidgetItem(f"{result.five_year_roi_percentage:.1f}%")
            self._scenario_table.setItem(row, 3, item)
            
            # Recommendation
            item = QTableWidgetItem(result.feasibility.value)
            
            # Color code based on feasibility
            if result.feasibility.value == "Highly Recommended":
                item.setBackground(QColor(100, 200, 100))  # Green
            elif result.feasibility.value == "Recommended":
                item.setBackground(QColor(150, 200, 150))  # Light green
            elif result.feasibility.value == "Marginal / Borderline":
                item.setBackground(QColor(255, 220, 100))  # Yellow
            elif result.feasibility.value == "Not Recommended":
                item.setBackground(QColor(255, 150, 100))  # Orange
            else:
                item.setBackground(QColor(255, 100, 100))  # Red
            
            self._scenario_table.setItem(row, 4, item)
            row += 1
    
    def _on_export_report(self) -> None:
        """Export feasibility report to file"""
        if not self._current_result:
            QMessageBox.warning(self, "Export Error", "Please calculate ROI first")
            return
        
        try:
            from roi_report import ROIReportGenerator
            report_text = ROIReportGenerator.generate_full_report(
                self._current_result,
                self._roi_engine.assumptions,
                self._scenarios if self._scenarios else None
            )
            
            # Ask user where to save
            from PyQt6.QtWidgets import QFileDialog
            filepath, _ = QFileDialog.getSaveFileName(
                self,
                "Save Feasibility Report",
                "cobot_feasibility_report.txt",
                "Text Files (*.txt);;PDF Files (*.pdf);;All Files (*)"
            )
            
            if filepath:
                # Determine if user wants PDF or text by extension
                if filepath.lower().endswith('.pdf'):
                    # use ROIReportGenerator to export PDF
                    try:
                        from roi_report import ROIReportGenerator
                        ROIReportGenerator.export_report_pdf(
                            report_text,
                            self._scenarios if self._scenarios else None,
                            filepath
                        )
                        QMessageBox.information(self, "Export Successful", 
                                               f"PDF report saved to:\n{filepath}")
                    except Exception as pdf_exc:
                        QMessageBox.critical(self, "Export Error", 
                                              f"PDF export failed:\n{str(pdf_exc)}")
                else:
                    with open(filepath, 'w') as f:
                        f.write(report_text)
                    QMessageBox.information(self, "Export Successful", 
                                           f"Report saved to:\n{filepath}")
        
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Error exporting report:\n{str(e)}")

    def _on_show_charts(self) -> None:
        """Display charts for the current scenarios."""
        if not self._scenarios:
            QMessageBox.warning(self, "Charts", "Run scenarios first to generate charts.")
            return
        if plt is None:
            QMessageBox.critical(self, "Charts Error", "matplotlib is not available.")
            return
        try:
            from roi_report import ROIReportGenerator
            fig = ROIReportGenerator.create_scenario_chart(self._scenarios)
            fig.show()
        except Exception as e:
            QMessageBox.critical(self, "Charts Error", f"Error generating charts:\n{str(e)}")


class ScenarioComparerWidget(QWidget):
    """Widget for side-by-side scenario comparison"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels([
            "Scenario", "Payback (mo)", "Annual Savings", "5Yr Savings", "ROI %", "Recommendation"
        ])
        
        layout.addWidget(self._table)
        self.setLayout(layout)
    
    def set_scenarios(self, scenarios: dict) -> None:
        """Update table with scenario data"""
        self._table.setRowCount(len(scenarios))
        
        row = 0
        for name, result in scenarios.items():
            self._table.setItem(row, 0, QTableWidgetItem(name))
            
            payback_str = f"{result.payback_months:.1f}" if result.payback_months != float('inf') else "—"
            self._table.setItem(row, 1, QTableWidgetItem(payback_str))
            
            self._table.setItem(row, 2, QTableWidgetItem(f"{CURRENCY_SYMBOL}{result.annual_savings:,.0f}"))
            self._table.setItem(row, 3, QTableWidgetItem(f"{CURRENCY_SYMBOL}{result.five_year_net_savings:,.0f}"))
            self._table.setItem(row, 4, QTableWidgetItem(f"{result.five_year_roi_percentage:.1f}%"))
            
            rec_item = QTableWidgetItem(result.feasibility.value)
            self._table.setItem(row, 5, rec_item)
            
            row += 1
