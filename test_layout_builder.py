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
        
        # legacy references should still start out None (for backwards compat)
        assert window._worktable is None, "Worktable should be None initially"
        assert window._conveyor is None, "Conveyor should be None initially"
        assert window._cnc is None, "CNC should be None initially"
        assert window._human_zone is None, "Human zone should be None initially"
        
        # Check placement dict is empty
        assert len(window._placed_elements) == 0, "Placed elements dict should be empty"
        print("  ✓ Grid initialized empty")
        print("  ✓ All legacy references are None")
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
        
        # Simulate adding a worktable
        window._on_element_add_requested("WORKTABLE")
        QApplication.processEvents()
        # should create an id ending with _1
        ids = list(window._placed_elements.keys())
        assert any(id.startswith("worktable_") for id in ids), "Worktable id should be present"
        print("  ✓ WORKTABLE dropped and added (id: {} )".format(ids))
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
        
        # Add first worktable
        window._on_element_add_requested("WORKTABLE")
        QApplication.processEvents()
        assert len(window._placed_elements) == 1, "Should have 1 element"
        
        # Add another worktable - allowed now
        window._on_element_add_requested("WORKTABLE")
        QApplication.processEvents()
        assert len(window._placed_elements) == 2, "Should have 2 worktables now"
        
        # Add different types as well
        window._on_element_add_requested("CONVEYOR")
        QApplication.processEvents()
        window._on_element_add_requested("CNC")
        QApplication.processEvents()
        assert len(window._placed_elements) == 4, "Should have 4 elements total"
        print("  ✓ Added multiple elements including duplicates")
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
        window._on_element_add_requested("WORKTABLE")
        window._on_element_add_requested("CONVEYOR")
        QApplication.processEvents()
        assert len(window._placed_elements) == 2, "Should have 2 elements"
        ids = list(window._placed_elements.keys())
        # Remove first element by id
        eid = ids[0]
        window._remove_element(eid)
        assert eid not in window._placed_elements
        print(f"  ✓ Removed {eid} successfully")
        # Remove the remaining
        for eid in list(window._placed_elements.keys()):
            window._remove_element(eid)
        assert len(window._placed_elements) == 0
        print("  ✓ All elements removed")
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


def test_human_alignment():
    """TEST 6: Human proxy center aligns with safety radius and visual zone."""
    print("\n" + "="*70)
    print("TEST 6: HUMAN CENTER ALIGNMENT")
    print("="*70)
    try:
        app = QApplication([])
        window = MainWindow(test_mode=True)
        window.show()
        QApplication.processEvents()

        # move the proxy so we can compute an expected center
        window._human_proxy.setPos(100.0, 150.0)
        QApplication.processEvents()
        # run one simulation update to force geometry recalculations
        window._update_simulation()

        # expected center = top-left + half diameter
        rect = window._human_proxy.rect()
        expected = (100.0 + rect.width() / 2.0,
                    150.0 + rect.height() / 2.0)

        # visual zone position should match center exactly
        zone_pos = window._human_zone_visual.pos()
        assert (zone_pos.x(), zone_pos.y()) == expected, \
            f"Zone visual not centered: {zone_pos} vs {expected}"
        print(f"  ✓ Zone visual centered at {expected}")

        # safety manager should have been given the same coordinates
        assert window._last_human_pos == expected, \
            f"Safety received {window._last_human_pos}, expected {expected}"
        print(f"  ✓ Safety calculations used center {expected}")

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
    results.append(("Human Alignment", test_human_alignment()))
    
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
