SME Cobot Feasibility Simulator – PyQt6
======================================

This project is an interactive **digital planning and ROI evaluation tool** for small and medium enterprises (SMEs) exploring collaborative robot (cobot) adoption.

The simulator combines:

- A 2D **factory layout workspace** with a draggable robot base, human operator, and equipment (worktable, conveyor, CNC/press)
- A configurable **planar cobot model** (2–6 DOF) with forward and inverse kinematics
- A **task and trajectory system** using waypoint-based templates (Pick & Place, Machine Tending, Assembly, Packing)
- A 3‑zone **safety and collision engine** that enforces NORMAL / REDUCED / STOP behavior and scales robot speed
- A real-time **performance dashboard** (units/hour, cycle time, utilization, cost per part)
- A strategic **ROI engine** with payback, 5‑year savings, NPV, and feasibility classification plus text/PDF report export

### Running the simulator

```bash
python main.py
```

Requirements are listed in `requirements.txt`. The application is built on **PyQt6**, **NumPy**, **Shapely**, and **Matplotlib**.

### High-level architecture

- `main.py` — application entrypoint; sets up `QApplication` and the main window
- `gui.py` — PyQt6 UI, 2D factory scene, safety visualization, task controls, ROI dashboard, layout builder
- `robot.py` — planar robot model (2–6 DOF), FK/IK, mission/task state machine, payload-aware speed
- `task.py` — waypoint tasks, templates, and `TaskEngine` for cycle time / throughput / utilization
- `safety.py` — 3‑zone safety logic, per-link collision detection vs human, speed scaling, zone events
- `analytics.py` — session analytics (units/hour) and a lightweight ROI helper model
- `worker.py` — manual worker performance model for comparison mode
- `roi_engine.py` — advanced ROI and feasibility engine (payback, NPV, 5‑year savings, scenario analysis)
- `roi_dialog.py` / `roi_report.py` — ROI configuration dialog and text/PDF report generation
- `layout_builder.py` — drag-and-drop palette for placing equipment in the workspace

### Intended use

The simulator is designed to help SMEs:

- Explore different cobot configurations and workstation layouts
- Understand how safety and human proximity impact cycle time and throughput
- Compare manual vs cobot production costs
- Quantify economic feasibility with clear **payback**, **5‑year savings**, and **feasibility verdicts**

