# File Sync Utility - Quick Start Guide

## Installation (30 seconds)

```bash
# Install the required library
pip install watchdog

# Or use requirements.txt
pip install -r requirements.txt
```

## Basic Usage

### 1. One-Time Sync
Copy files from source to destination (one time only):
```bash
python file_sync_utility.py /path/to/source /path/to/destination
```

### 2. Watch Mode (Auto-Sync)
Continuously watch and sync changes in real-time:
```bash
python file_sync_utility.py /path/to/source /path/to/destination --watch
```

### 3. With Deletion Sync
Also delete files from destination when deleted from source:
```bash
python file_sync_utility.py /path/to/source /path/to/destination --watch --sync-deletions
```

## Quick Examples

### Example 1: Backup Your Project
```bash
python file_sync_utility.py ~/my_project ~/backup/my_project --watch
```

### Example 2: Sync to External Drive
```bash
python file_sync_utility.py ~/Documents /mnt/external/Documents --watch --sync-deletions
```

### Example 3: Build Distribution
```bash
python file_sync_utility.py ./dist ./releases --conflict source
```

## Ignoring Files

Create a `.syncignore` file in your source directory:

```
# Ignore all log files
*.log

# But keep this one
!important.log

# Ignore directories
node_modules/
__pycache__/
.git/

# Ignore temporary files
*.tmp
temp/
```

## Testing the Utility

Run the included test suite:
```bash
python test_file_sync.py
```

This will:
- Create test directories
- Run 5 automated tests
- Show you how each feature works
- Clean up automatically

## Common Scenarios

### Scenario 1: Development Backup
"I want to automatically backup my code while I work"
```bash
python file_sync_utility.py ~/projects /mnt/backup/projects --watch --conflict newest
```

### Scenario 2: Cloud Staging
"I want to prepare files for cloud upload, excluding large files"
```bash
# Create .syncignore with:
# *.mp4
# *.iso
# large_files/

python file_sync_utility.py ~/Documents ~/CloudStaging
```

### Scenario 3: Multiple Backups
"I want to keep the same files in two backup locations"
```bash
# Terminal 1
python file_sync_utility.py ~/work /mnt/backup1/work --watch

# Terminal 2  
python file_sync_utility.py ~/work /mnt/backup2/work --watch
```

## Conflict Resolution

When the same file is modified in both locations:

- `--conflict source` → Always use source (overwrite destination)
- `--conflict destination` → Keep destination (don't overwrite)
- `--conflict newest` → Use file with latest modification time (default)
- `--conflict prompt` → Ask me each time

## Troubleshooting

### Files Not Syncing?
1. Check if the file is in `.syncignore`
2. Look at `file_sync.log` for errors
3. Verify destination directory is writable

### Too Many Syncs?
```bash
# Increase check interval (check every 5 seconds instead of 1)
python file_sync_utility.py source dest --watch --check-interval 5
```

### Stop Watching
Press `Ctrl+C` to stop the watch mode

## All Command-Line Options

```
python file_sync_utility.py SOURCE DESTINATION [OPTIONS]

Required:
  SOURCE              Source directory to watch
  DESTINATION         Destination directory for syncing

Options:
  -w, --watch         Watch for changes (real-time sync)
  -d, --sync-deletions  Delete files from dest when deleted from source
  -c, --conflict      Conflict strategy: source|destination|newest|prompt
  -i, --ignore-file   Path to ignore file (default: .syncignore)
  -nr, --no-recursive Don't sync subdirectories
  -t, --check-interval  Seconds between checks in watch mode (default: 1)
  -h, --help          Show help message
```

## What Gets Synced?

### ✅ Automatically Synced
- New files
- Modified files
- Moved/renamed files
- Nested directories (recursive)

### ⏭️ Automatically Skipped
- Files matching `.syncignore` patterns
- Files that haven't changed (delta updates)
- Metadata file (`.file_sync_metadata.json`)

### 🗑️ Optional (with `--sync-deletions`)
- Deleted files

## Performance Tips

1. **Use ignore patterns** to exclude unnecessary files
2. **Increase check interval** if CPU usage is high
3. **Don't sync to a subdirectory** of the source (infinite loop!)
4. **Do initial sync without watch** for large directories, then enable watch

## Safety Features

- ✅ Delta updates (only changed files)
- ✅ Conflict detection
- ✅ Metadata tracking
- ✅ Comprehensive logging
- ✅ Error recovery
- ✅ Debouncing (prevents rapid repeated syncs)

## Next Steps

1. Read `README.md` for detailed documentation
2. Check `PROJECT_OVERVIEW.md` for technical details
3. Look at `config_examples.json` for advanced setups
4. Run `test_file_sync.py` to see it in action

## Need Help?

Check the log file: `file_sync.log`

Run with `-h` for help:
```bash
python file_sync_utility.py -h
```

---

**That's it!** Start with a simple one-time sync, then try watch mode. The utility handles the complexity for you.
