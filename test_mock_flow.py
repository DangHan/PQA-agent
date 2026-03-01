#!/usr/bin/env python
"""
Quick diagnostic script for mock mode testing.
Run: python test_mock_flow.py
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_1_parse_input():
    """Test 1: Check if parse_input_to_spec works"""
    print("\n" + "="*60)
    print("TEST 1: Parse Input to Spec")
    print("="*60)
    
    from agent.llm.parsers import parse_input_to_spec
    
    test_cases = [
        "Dự án: PROJ1",
        "Dự án: PROJ2\nThời gian: 01/01/2026 - 30/06/2026",
        "Dự án: PROJ3\nThời gian: 01/01/2026 - 30/06/2026\nRelease 1 - Ngày: 02/03/2026\nSản phẩm: Detail Design, Source code",
    ]
    
    for i, text in enumerate(test_cases, 1):
        print(f"\nTest 1.{i}: {repr(text[:50])}")
        try:
            spec = parse_input_to_spec(text)
            print(f"✓ Project: {spec.project_name}")
            print(f"  Time range: {spec.time_range}")
            print(f"  Releases: {len(spec.releases)}")
            for j, rel in enumerate(spec.releases, 1):
                print(f"    - Release {j}: {rel.name} ({rel.release_date})")
                print(f"      Deliverables: {rel.deliverables}")
        except Exception as e:
            print(f"✗ Error: {e}")


def test_2_validation():
    """Test 2: Check if validation works"""
    print("\n" + "="*60)
    print("TEST 2: Validate Project Spec")
    print("="*60)
    
    from agent.llm.parsers import parse_input_to_spec
    from agent.validation.common import validate_project_spec
    
    test_cases = [
        ("Dự án: PROJ1", "Incomplete (no releases)"),
        ("Dự án: PROJ2\nRelease 1 (02/03): DD", "Has release but maybe missing other info"),
        ("Dự án: PROJ3\nThời gian: 01/01 - 30/06/2026\nRelease 1 - Ngày: 02/03/2026\nSản phẩm: DD, Source", "Complete"),
    ]
    
    for text, description in test_cases:
        print(f"\n{description}")
        print(f"Input: {repr(text[:50])}")
        try:
            spec = parse_input_to_spec(text)
            validation_result = validate_project_spec(spec)
            
            if validation_result:
                print(f"✓ REQUEST_MORE_INFO")
                print(f"  Missing fields: {validation_result.missing_fields}")
                print(f"  Prompt: {validation_result.prompt[:100]}...")
            else:
                print(f"✓ VALID - No more info needed")
        except Exception as e:
            print(f"✗ Error: {e}")


def test_3_mock_generation():
    """Test 3: Check if mock tree generation works"""
    print("\n" + "="*60)
    print("TEST 3: Mock Tree Generation")
    print("="*60)
    
    from agent.sharepoint.mock_client import _generate_mock_tree_from_spec
    
    # Test with spec
    spec = {
        "project_name": "TESTPROJ",
        "releases": [
            {
                "name": "Release_1",
                "release_date": "2026-03-02",
                "deliverables": ["Detail Design", "Source code"]
            },
            {
                "name": "Release_2",
                "release_date": "2026-06-30",
                "deliverables": ["IT Report"]
            }
        ]
    }
    
    print("\nTest 3.1: With ProjectSpec")
    print(f"Input spec: {spec['project_name']}, {len(spec['releases'])} releases")
    
    try:
        tree = _generate_mock_tree_from_spec("TESTPROJ", spec)
        print(f"✓ Generated mock tree")
        for key in sorted(tree.keys()):
            if tree[key]:
                print(f"  {key}: {len(tree[key])} items")
                for item in tree[key][:3]:
                    print(f"    - {item.get('name', item)}")
    except Exception as e:
        print(f"✗ Error: {e}")
    
    # Test without spec (fallback)
    print("\nTest 3.2: Without ProjectSpec (hash-based fallback)")
    try:
        tree = _generate_mock_tree_from_spec("TESTPROJ", None)
        print(f"✓ Generated hash-based mock tree")
        for key in sorted(tree.keys()):
            if tree[key]:
                print(f"  {key}: {len(tree[key])} items")
    except Exception as e:
        print(f"✗ Error: {e}")


def test_4_config():
    """Test 4: Check configuration"""
    print("\n" + "="*60)
    print("TEST 4: Configuration Check")
    print("="*60)
    
    try:
        from agent.config import get_settings
        settings = get_settings()
        
        print(f"\nUSE_MOCK_GRAPH: {settings.use_mock_graph}")
        print(f"SHAREPOINT_DRIVE_ID: {settings.sharepoint_drive_id or '(empty - will use mock)'}")
        print(f"AZURE_CLIENT_ID: {settings.azure_client_id or '(empty - will use mock)'}")
        print(f"LLM_MODEL: {settings.llm_model}")
        
        if settings.use_mock_graph:
            print("\n✓ Mock mode is ENABLED - good for testing")
        else:
            print("\n⚠ Mock mode is DISABLED - will try to use real SharePoint")
            
    except Exception as e:
        print(f"✗ Error loading config: {e}")


def test_5_workflow():
    """Test 5: Check workflow execution"""
    print("\n" + "="*60)
    print("TEST 5: Workflow Execution")
    print("="*60)
    
    from agent.graph.workflow import run_pqa_check
    
    test_cases = [
        ("Dự án: TESTPROJ", "Incomplete input"),
        (
            "Dự án: TESTPROJ\nThời gian: 01/01/2026 - 30/06/2026\nRelease 1 - Ngày: 02/03/2026\nSản phẩm: Detail Design, Source code",
            "Complete input"
        ),
    ]
    
    for text, description in test_cases:
        print(f"\n{description}")
        print(f"Input: {repr(text[:60])}")
        
        try:
            result = run_pqa_check(text)
            
            if isinstance(result, dict):
                if result.get("status") == "REQUEST_MORE_INFO":
                    print(f"✓ REQUEST_MORE_INFO received")
                    print(f"  Missing fields: {result.get('missing_fields', [])[:3]}")
                else:
                    print(f"✓ Response type: {type(result).__name__}")
                    print(f"  Status: {result.get('overall_status', 'N/A')}")
            else:
                print(f"✓ PQAReport received")
                print(f"  Status: {getattr(result, 'overall_status', 'N/A')}")
                
        except Exception as e:
            print(f"✗ Error: {e}")
            import traceback
            traceback.print_exc()


def main():
    """Run all tests"""
    print("\n🧪 MOCK MODE DIAGNOSTIC TEST")
    print("="*60)
    
    try:
        test_1_parse_input()
        test_2_validation()
        test_3_mock_generation()
        test_4_config()
        test_5_workflow()
        
        print("\n" + "="*60)
        print("✓ All diagnostics complete!")
        print("="*60)
        
    except Exception as e:
        print(f"\n✗ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
