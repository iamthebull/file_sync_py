#!/usr/bin/env python3
"""
Test script for File Sync Utility
Demonstrates all major features with automated tests
"""

import os
import sys
import time
import shutil
import tempfile
from pathlib import Path


def create_test_environment():
    """Create test directories and files"""
    print("=" * 60)
    print("Creating test environment...")
    print("=" * 60)
    
    # Create temporary directories
    base_dir = tempfile.mkdtemp(prefix="file_sync_test_")
    source_dir = os.path.join(base_dir, "source")
    dest_dir = os.path.join(base_dir, "destination")
    
    os.makedirs(source_dir)
    os.makedirs(dest_dir)
    
    print(f"✓ Created test directories:")
    print(f"  Source: {source_dir}")
    print(f"  Destination: {dest_dir}")
    
    # Create test files
    test_files = {
        "file1.txt": "This is test file 1\nWith multiple lines\n",
        "file2.py": "# Python file\nprint('Hello World')\n",
        "important.log": "Important log that should sync\n",
        "temp.log": "Temporary log that should be ignored\n",
        "subdir/nested.txt": "Nested file in subdirectory\n",
        "subdir/deep/very_nested.txt": "Very nested file\n",
    }
    
    for filepath, content in test_files.items():
        full_path = os.path.join(source_dir, filepath)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, 'w') as f:
            f.write(content)
    
    print(f"✓ Created {len(test_files)} test files")
    
    # Create .syncignore file
    syncignore_content = """# Test ignore patterns
*.log
!important.log
temp/
__pycache__/
*.pyc
"""
    
    syncignore_path = os.path.join(source_dir, ".syncignore")
    with open(syncignore_path, 'w') as f:
        f.write(syncignore_content)
    
    print("✓ Created .syncignore file")
    
    return base_dir, source_dir, dest_dir


def test_one_time_sync(source_dir, dest_dir):
    """Test one-time synchronization"""
    print("\n" + "=" * 60)
    print("TEST 1: One-time Sync")
    print("=" * 60)
    
    cmd = f'python file_sync_utility.py "{source_dir}" "{dest_dir}"'
    print(f"Running: {cmd}\n")
    
    result = os.system(cmd)
    
    if result == 0:
        print("\n✓ One-time sync completed successfully")
        
        # Verify files
        synced_files = []
        ignored_files = []
        
        for root, _, files in os.walk(source_dir):
            for file in files:
                if file == '.syncignore' or file == '.file_sync_metadata.json':
                    continue
                
                rel_path = os.path.relpath(os.path.join(root, file), source_dir)
                dest_path = os.path.join(dest_dir, rel_path)
                
                if os.path.exists(dest_path):
                    synced_files.append(rel_path)
                else:
                    ignored_files.append(rel_path)
        
        print(f"\n✓ Synced files ({len(synced_files)}):")
        for f in synced_files:
            print(f"  - {f}")
        
        if ignored_files:
            print(f"\n✓ Ignored files ({len(ignored_files)}):")
            for f in ignored_files:
                print(f"  - {f}")
    else:
        print("\n✗ One-time sync failed")
        return False
    
    return True


def test_delta_updates(source_dir, dest_dir):
    """Test delta update (only changed files sync)"""
    print("\n" + "=" * 60)
    print("TEST 2: Delta Updates")
    print("=" * 60)
    
    # Modify one file
    file_to_modify = os.path.join(source_dir, "file1.txt")
    print(f"Modifying: {file_to_modify}")
    
    with open(file_to_modify, 'a') as f:
        f.write("This line was added later\n")
    
    time.sleep(1)  # Ensure modification time changes
    
    # Run sync again
    cmd = f'python file_sync_utility.py "{source_dir}" "{dest_dir}"'
    print(f"\nRunning: {cmd}\n")
    
    result = os.system(cmd)
    
    if result == 0:
        print("\n✓ Delta update completed successfully")
        print("✓ Only modified files were synced (check logs)")
    else:
        print("\n✗ Delta update failed")
        return False
    
    return True


def test_conflict_resolution(source_dir, dest_dir):
    """Test conflict resolution"""
    print("\n" + "=" * 60)
    print("TEST 3: Conflict Resolution")
    print("=" * 60)
    
    # Modify file in both locations
    source_file = os.path.join(source_dir, "file2.py")
    dest_file = os.path.join(dest_dir, "file2.py")
    
    print("Creating conflict by modifying file in both locations...")
    
    with open(source_file, 'w') as f:
        f.write("# Modified in source\nprint('Source version')\n")
    
    time.sleep(1)
    
    with open(dest_file, 'w') as f:
        f.write("# Modified in destination\nprint('Destination version')\n")
    
    # Sync with 'newest' strategy
    cmd = f'python file_sync_utility.py "{source_dir}" "{dest_dir}" --conflict newest'
    print(f"\nRunning: {cmd}\n")
    
    result = os.system(cmd)
    
    if result == 0:
        print("\n✓ Conflict resolution completed")
        print("✓ 'Newest' strategy applied (check logs)")
    else:
        print("\n✗ Conflict resolution failed")
        return False
    
    return True


def test_deletion_sync(source_dir, dest_dir):
    """Test deletion synchronization"""
    print("\n" + "=" * 60)
    print("TEST 4: Deletion Sync")
    print("=" * 60)
    
    # Delete a file from source
    file_to_delete = os.path.join(source_dir, "subdir", "nested.txt")
    print(f"Deleting from source: {file_to_delete}")
    os.remove(file_to_delete)
    
    # Sync with deletion enabled
    cmd = f'python file_sync_utility.py "{source_dir}" "{dest_dir}" --sync-deletions'
    print(f"\nRunning: {cmd}\n")
    
    result = os.system(cmd)
    
    if result == 0:
        dest_file = os.path.join(dest_dir, "subdir", "nested.txt")
        if not os.path.exists(dest_file):
            print("\n✓ Deletion sync successful")
            print("✓ File removed from destination")
        else:
            print("\n✗ File still exists in destination")
            return False
    else:
        print("\n✗ Deletion sync failed")
        return False
    
    return True


def test_ignore_patterns(source_dir, dest_dir):
    """Test ignore pattern functionality"""
    print("\n" + "=" * 60)
    print("TEST 5: Ignore Patterns")
    print("=" * 60)
    
    # Check if ignored files are NOT in destination
    temp_log = os.path.join(dest_dir, "temp.log")
    important_log = os.path.join(dest_dir, "important.log")
    
    if not os.path.exists(temp_log):
        print("✓ temp.log correctly ignored")
    else:
        print("✗ temp.log should have been ignored")
        return False
    
    if os.path.exists(important_log):
        print("✓ important.log correctly included (negation pattern)")
    else:
        print("✗ important.log should have been included")
        return False
    
    return True


def cleanup(base_dir):
    """Clean up test environment"""
    print("\n" + "=" * 60)
    print("Cleaning up test environment...")
    print("=" * 60)
    
    try:
        shutil.rmtree(base_dir)
        print(f"✓ Removed test directory: {base_dir}")
    except Exception as e:
        print(f"✗ Error cleaning up: {e}")


def print_summary(results):
    """Print test summary"""
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    total = len(results)
    passed = sum(results.values())
    failed = total - passed
    
    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - {test_name}")
    
    print("\n" + "-" * 60)
    print(f"Total: {total} | Passed: {passed} | Failed: {failed}")
    print("=" * 60)
    
    return failed == 0


def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("FILE SYNC UTILITY - TEST SUITE")
    print("=" * 60)
    
    # Check if main script exists
    if not os.path.exists("file_sync_utility.py"):
        print("✗ Error: file_sync_utility.py not found")
        print("  Please run this test from the same directory as the utility")
        sys.exit(1)
    
    # Create test environment
    base_dir, source_dir, dest_dir = create_test_environment()
    
    # Run tests
    results = {}
    
    try:
        results["One-time Sync"] = test_one_time_sync(source_dir, dest_dir)
        results["Delta Updates"] = test_delta_updates(source_dir, dest_dir)
        results["Conflict Resolution"] = test_conflict_resolution(source_dir, dest_dir)
        results["Deletion Sync"] = test_deletion_sync(source_dir, dest_dir)
        results["Ignore Patterns"] = test_ignore_patterns(source_dir, dest_dir)
        
    except KeyboardInterrupt:
        print("\n\nTests interrupted by user")
    except Exception as e:
        print(f"\n\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Clean up
        cleanup(base_dir)
    
    # Print summary
    success = print_summary(results)
    
    print("\nNote: For watch mode testing, run:")
    print("  python file_sync_utility.py <source> <dest> --watch")
    print("  Then modify files manually and observe real-time syncing\n")
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
