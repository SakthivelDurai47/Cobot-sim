#!/usr/bin/env python3
"""
Test suite: Layout Builder Feature Validation
Verifies:
- Empty grid initialization
- Drag-to-place mechanics
- Single-element-per-type constraint
- Previous implementations still work
"""

from PyQt6.QtWidgets import QApplication
from gui import MainWindow
import sys

def test_empty_initialization():
    """TEST 1: Grid starts empty (no default layout items)."""
    print("\n" + "="*70)
    print("TEST 1: EMPTY GRID INITIALIZATION")
    print("="*70)
    
    try:
        app = QApplication([])
        window = MainWindow(test_mode=True)
        window.show()
        QApplication.processEvents()
        
        # Check all elements are None
        assert window._worktable is None, "Worktable should be None initially"
        assert window._conveyor is None, "Conveyor should be None initially"
        assert window._cnc is None, "CNC should be None initially"
        assert window._human_zone is None, "Human zone should be None initially"
        
        # Check placement dict is empty
        assert len(window._placed_elements) == 0, "Placed elements dict should be empty"
        print("  ✓ Grid initialized empty")
        print("  ✓ All layout element references are None")
        print("  ✓ Placement tracking dict is empty")
        
        return True
    except Exception as e:
        print(f"  ✗ FAILED: {e}")
        return False

def test_drop_single_element():
    """TEST 2: Can drop and place an element."""
    print("\n" + "="*70)
    print("TEST 2: DROP ELEMENT ONTO SCENE")
    print("="*70)
    
    try:
        app = QApplication([])
        window = MainWindow(test_mode=True)
        window.show()
        QApplication.processEvents()
        
        # Simulate dropping a worktable at (0, 0)
        window._on_element_dropped_on_scene("WORKTABLE", 0.0, 0.0)
        QApplication.processEvents()
        
        # Verify element was added
        assert "WORKTABLE" in window._placed_elements, "WORKTABLE should be in placed_elements"
        assert window._worktable is not None, "Worktable item should be created"
        print("  ✓ WORKTABLE dropped and added")
        print("  ✓ Element tracked in placement dict")
        print(f"  ✓ Status: {window._layout_status_label.text()}")
        
        return True
    except Exception as e:
        print(f"  ✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_single_element_constraint():
    """TEST 3: Only one element of each type can exist."""
    print("\n" + "="*70)
    print("TEST 3: SINGLE-ELEMENT-PER-TYPE CONSTRAINT")
    print("="*70)
    
    try:
        app = QApplication([])
        window = MainWindow(test_mode=True)
        window.show()
        QApplication.processEvents()
        
        # Drop first worktable
        window._on_element_dropped_on_scene("WORKTABLE", 0.0, 0.0)
        QApplication.processEvents()
        assert len(window._placed_elements) == 1, "Should have 1 element"
        
        # Drop multiple elements of different types
        window._on_element_dropped_on_scene("CONVEYOR", 100.0, 100.0)
        QApplication.processEvents()
        assert len(window._placed_elements) == 2, "Should have 2 elements"
        
        window._on_element_dropped_on_scene("CNC", 200.0, 200.0)
        QApplication.processEvents()
        assert len(window._placed_elements) == 3, "Should have 3 elements"
        
        print("  ✓ Dropped 3 different element types")
        
        # Try to drop another worktable (should be rejected)
        # Note: This would show a warning dialog in real UI, but we're just checking constraint
        initial_count = len(window._placed_elements)
        window._on_element_dropped_on_scene("WORKTABLE", 50.0, 50.0)
        QApplication.processEvents()
        
        # Count shouldn't change (constraint enforced)
        assert len(window._placed_elements) == initial_count, "Duplicate element type should be rejected"
        print("  ✓ Duplicate WORKTABLE rejected (constraint enforced)")
        print(f"  ✓ Placement dict has: {', '.join(window._placed_elements.keys())}")
        
        return True
    except Exception as e:
        print(f"  ✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_element_removal():
    """TEST 4: Can remove placed elements."""
    print("\n" + "="*70)
    print("TEST 4: ELEMENT REMOVAL")
    print("="*70)
    
    try:
        app = QApplication([])
        window = MainWindow(test_mode=True)
        window.show()
        QApplication.processEvents()
        
        # Place elements
        window._on_element_dropped_on_scene("WORKTABLE", 0.0, 0.0)
        window._on_element_dropped_on_scene("CONVEYOR", 100.0, 100.0)
        QApplication.processEvents()
        assert len(window._placed_elements) == 2, "Should have 2 elements"
        
        # Remove one
        window._remove_element("WORKTABLE")
        assert len(window._placed_elements) == 1, "Should have 1 element after removal"
        assert window._worktable is None, "Worktable reference should be cleared"
        assert "WORKTABLE" not in window._placed_elements, "WORKTABLE not in dict"
        print("  ✓ Removed WORKTABLE successfully")
        
        # Remove another
        window._remove_element("CONVEYOR")
        assert len(window._placed_elements) == 0, "Should be empty"
        assert window._conveyor is None, "Conveyor reference should be cleared"
        print("  ✓ Removed CONVEYOR successfully")
        print(f"  ✓ Final status: {window._layout_status_label.text()}")
        
        return True
    except Exception as e:
        print(f"  ✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_previous_implementations():
    """TEST 5: Verify previous features still work."""
    print("\n" + "="*70)
    print("TEST 5: BACKWARD COMPATIBILITY - PREVIOUS FEATURES")
    print("="*70)
    
    try:
        app = QApplication([])
        window = MainWindow(test_mode=True)
        window.show()
        QApplication.processEvents()
        
        # Test robot motion via IK
        window.set_robot_target(100, 100)
        QApplication.processEvents()
        print("  ✓ set_robot_target() works")
        
        # Test human proxy exists and is draggable
        assert window._human_proxy is not None, "Human proxy should exist"
        print("  ✓ Human proxy initialized")
        
        # Test robot base exists
        assert window._robot_base_item is not None, "Robot base should exist"
        print("  ✓ Robot base initialized")
        
        # Test safety zones exist
        assert window._zone_green is not None, "Green zone should exist"
        assert window._zone_yellow is not None, "Yellow zone should exist"
        assert window._zone_red is not None, "Red zone should exist"
        print("  ✓ Safety zones initialized")
        
        # Test simulation timer running
        assert window._simulation_timer.isActive(), "Simulation timer should be running"
        print("  ✓ Simulation timer active")
        
        return True
    except Exception as e:
        print(f"  ✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all layout builder tests."""
    print("\n" + "="*70)
    print("LAYOUT BUILDER FEATURE TEST SUITE")
    print("="*70)
    
    results = []
    results.append(("Empty Grid Init", test_empty_initialization()))
    results.append(("Drop Element", test_drop_single_element()))
    results.append(("Single-Type Constraint", test_single_element_constraint()))
    results.append(("Element Removal", test_element_removal()))
    results.append(("Backward Compat", test_previous_implementations()))
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {status}: {name}")
    
    print(f"\nResults: {passed}/{total} passed")
    
    if passed == total:
        print("\n✅ ALL TESTS PASSED — Layout Builder ready!")
        return 0
    else:
        print(f"\n❌ TESTS FAILED — {total - passed} failures")
        return 1

if __name__ == "__main__":
    sys.exit(main())
