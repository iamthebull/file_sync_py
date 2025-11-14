"""
File Sync Utility - Professional Directory Synchronization Tool
Watches directories and syncs changes to remote locations with delta updates,
conflict resolution, and .gitignore-style filtering.
"""

import os
import sys
import time
import json
import hashlib
import shutil
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass, asdict
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileSystemEvent
import argparse
import fnmatch


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('file_sync.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class FileMetadata:
    """Metadata for tracking file state"""
    path: str
    hash: str
    size: int
    modified_time: float
    is_directory: bool


@dataclass
class SyncConfig:
    """Configuration for sync operations"""
    source_dir: str
    destination_dir: str
    ignore_patterns: List[str]
    conflict_resolution: str  # 'source', 'destination', 'newest', 'prompt'
    sync_deletions: bool
    recursive: bool
    check_interval: int


class FileHasher:
    """Handles file hashing for delta detection"""
    
    @staticmethod
    def hash_file(file_path: str, algorithm: str = 'sha256') -> str:
        """
        Generate hash for a file using specified algorithm
        
        Args:
            file_path: Path to the file
            algorithm: Hash algorithm to use (default: sha256)
            
        Returns:
            Hexadecimal hash string
        """
        hash_func = hashlib.new(algorithm)
        
        try:
            with open(file_path, 'rb') as f:
                # Read file in chunks to handle large files efficiently
                for chunk in iter(lambda: f.read(4096), b''):
                    hash_func.update(chunk)
            return hash_func.hexdigest()
        except (IOError, OSError) as e:
            logger.error(f"Error hashing file {file_path}: {e}")
            return ""
    
    @staticmethod
    def hash_string(content: str, algorithm: str = 'sha256') -> str:
        """Generate hash for string content"""
        hash_func = hashlib.new(algorithm)
        hash_func.update(content.encode('utf-8'))
        return hash_func.hexdigest()


class IgnorePatternMatcher:
    """Handles .gitignore-style pattern matching"""
    
    def __init__(self, patterns: List[str]):
        """
        Initialize with ignore patterns
        
        Args:
            patterns: List of .gitignore-style patterns
        """
        self.patterns = patterns
        self._parse_patterns()
    
    def _parse_patterns(self):
        """Parse and normalize patterns"""
        self.include_patterns = []
        self.exclude_patterns = []
        
        for pattern in self.patterns:
            pattern = pattern.strip()
            if not pattern or pattern.startswith('#'):
                continue
            
            # Negation pattern (include)
            if pattern.startswith('!'):
                self.include_patterns.append(pattern[1:])
            else:
                self.exclude_patterns.append(pattern)
    
    def should_ignore(self, path: str, is_directory: bool = False) -> bool:
        """
        Check if path should be ignored
        
        Args:
            path: Relative path to check
            is_directory: Whether the path is a directory
            
        Returns:
            True if path should be ignored
        """
        # Normalize path separators
        path = path.replace('\\', '/')
        
        # Check exclude patterns
        ignored = False
        for pattern in self.exclude_patterns:
            if self._match_pattern(path, pattern, is_directory):
                ignored = True
                break
        
        # Check include patterns (negation)
        if ignored:
            for pattern in self.include_patterns:
                if self._match_pattern(path, pattern, is_directory):
                    ignored = False
                    break
        
        return ignored
    
    def _match_pattern(self, path: str, pattern: str, is_directory: bool) -> bool:
        """
        Match path against pattern using .gitignore rules
        
        Args:
            path: Path to match
            pattern: Pattern to match against
            is_directory: Whether path is a directory
            
        Returns:
            True if pattern matches
        """
        # Directory-only pattern
        if pattern.endswith('/'):
            if not is_directory:
                return False
            pattern = pattern[:-1]
        
        # Absolute path pattern (starts with /)
        if pattern.startswith('/'):
            pattern = pattern[1:]
            return fnmatch.fnmatch(path, pattern)
        
        # Match anywhere in path
        path_parts = path.split('/')
        
        # Check if pattern matches full path
        if fnmatch.fnmatch(path, pattern):
            return True
        
        # Check if pattern matches any component
        if '/' not in pattern:
            for part in path_parts:
                if fnmatch.fnmatch(part, pattern):
                    return True
        
        # Check if pattern matches from any directory level
        for i in range(len(path_parts)):
            subpath = '/'.join(path_parts[i:])
            if fnmatch.fnmatch(subpath, pattern):
                return True
        
        return False


class ConflictResolver:
    """Handles file conflict resolution strategies"""
    
    @staticmethod
    def resolve(source_path: str, dest_path: str, strategy: str) -> str:
        """
        Resolve conflict between source and destination files
        
        Args:
            source_path: Path to source file
            dest_path: Path to destination file
            strategy: Resolution strategy
            
        Returns:
            'source', 'destination', or 'skip'
        """
        if strategy == 'source':
            return 'source'
        elif strategy == 'destination':
            return 'destination'
        elif strategy == 'newest':
            return ConflictResolver._resolve_newest(source_path, dest_path)
        elif strategy == 'prompt':
            return ConflictResolver._resolve_prompt(source_path, dest_path)
        else:
            logger.warning(f"Unknown strategy '{strategy}', defaulting to source")
            return 'source'
    
    @staticmethod
    def _resolve_newest(source_path: str, dest_path: str) -> str:
        """Resolve by choosing newest file"""
        try:
            source_mtime = os.path.getmtime(source_path)
            dest_mtime = os.path.getmtime(dest_path)
            return 'source' if source_mtime > dest_mtime else 'destination'
        except OSError:
            return 'source'
    
    @staticmethod
    def _resolve_prompt(source_path: str, dest_path: str) -> str:
        """Prompt user for conflict resolution"""
        print(f"\nConflict detected:")
        print(f"Source: {source_path}")
        print(f"Destination: {dest_path}")
        
        try:
            source_mtime = datetime.fromtimestamp(os.path.getmtime(source_path))
            dest_mtime = datetime.fromtimestamp(os.path.getmtime(dest_path))
            print(f"Source modified: {source_mtime}")
            print(f"Destination modified: {dest_mtime}")
        except OSError:
            pass
        
        while True:
            choice = input("Choose: (s)ource, (d)estination, (k)eep both, s(i)kp: ").lower()
            if choice in ['s', 'source']:
                return 'source'
            elif choice in ['d', 'destination']:
                return 'destination'
            elif choice in ['i', 'skip']:
                return 'skip'
            elif choice in ['k', 'keep']:
                # Keep both by renaming destination
                return 'keep_both'


class MetadataStore:
    """Manages file metadata storage and retrieval"""
    
    def __init__(self, store_path: str):
        """Initialize metadata store"""
        self.store_path = store_path
        self.metadata: Dict[str, FileMetadata] = {}
        self.load()
    
    def load(self):
        """Load metadata from disk"""
        if os.path.exists(self.store_path):
            try:
                with open(self.store_path, 'r') as f:
                    data = json.load(f)
                    self.metadata = {
                        k: FileMetadata(**v) for k, v in data.items()
                    }
                logger.info(f"Loaded metadata for {len(self.metadata)} files")
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Error loading metadata: {e}")
                self.metadata = {}
    
    def save(self):
        """Save metadata to disk"""
        try:
            with open(self.store_path, 'w') as f:
                data = {k: asdict(v) for k, v in self.metadata.items()}
                json.dump(data, f, indent=2)
        except IOError as e:
            logger.error(f"Error saving metadata: {e}")
    
    def update(self, path: str, metadata: FileMetadata):
        """Update metadata for a file"""
        self.metadata[path] = metadata
    
    def remove(self, path: str):
        """Remove metadata for a file"""
        if path in self.metadata:
            del self.metadata[path]
    
    def get(self, path: str) -> Optional[FileMetadata]:
        """Get metadata for a file"""
        return self.metadata.get(path)
    
    def has_changed(self, path: str, current_hash: str) -> bool:
        """Check if file has changed since last sync"""
        metadata = self.get(path)
        if metadata is None:
            return True
        return metadata.hash != current_hash


class FileSyncEngine:
    """Core file synchronization engine"""
    
    def __init__(self, config: SyncConfig):
        """Initialize sync engine with configuration"""
        self.config = config
        self.hasher = FileHasher()
        self.ignore_matcher = IgnorePatternMatcher(config.ignore_patterns)
        self.resolver = ConflictResolver()
        
        # Initialize metadata store
        metadata_path = os.path.join(
            config.source_dir, '.file_sync_metadata.json'
        )
        self.metadata_store = MetadataStore(metadata_path)
        
        self.stats = {
            'synced': 0,
            'skipped': 0,
            'conflicts': 0,
            'errors': 0
        }
    
    def sync_all(self):
        """Perform full synchronization"""
        logger.info("Starting full synchronization...")
        logger.info(f"Source: {self.config.source_dir}")
        logger.info(f"Destination: {self.config.destination_dir}")
        
        # Ensure destination exists
        os.makedirs(self.config.destination_dir, exist_ok=True)
        
        # Get all files in source
        source_files = self._scan_directory(self.config.source_dir)
        
        # Sync each file
        for rel_path in source_files:
            self._sync_file(rel_path)
        
        # Handle deletions if enabled
        if self.config.sync_deletions:
            self._sync_deletions(source_files)
        
        # Save metadata
        self.metadata_store.save()
        
        logger.info("Synchronization complete!")
        logger.info(f"Stats: {self.stats}")
    
    def sync_file(self, file_path: str):
        """Sync a single file"""
        rel_path = os.path.relpath(file_path, self.config.source_dir)
        self._sync_file(rel_path)
        self.metadata_store.save()
    
    def _scan_directory(self, directory: str) -> Set[str]:
        """Scan directory and return set of relative paths"""
        files = set()
        
        for root, dirs, filenames in os.walk(directory):
            # Filter directories based on ignore patterns
            dirs[:] = [
                d for d in dirs
                if not self.ignore_matcher.should_ignore(
                    os.path.relpath(os.path.join(root, d), directory),
                    is_directory=True
                )
            ]
            
            for filename in filenames:
                full_path = os.path.join(root, filename)
                rel_path = os.path.relpath(full_path, directory)
                
                if not self.ignore_matcher.should_ignore(rel_path, is_directory=False):
                    files.add(rel_path)
        
        return files
    
    def _sync_file(self, rel_path: str):
        """Sync a single file from source to destination"""
        source_path = os.path.join(self.config.source_dir, rel_path)
        dest_path = os.path.join(self.config.destination_dir, rel_path)
        
        # Check if source exists
        if not os.path.exists(source_path):
            logger.warning(f"Source file not found: {source_path}")
            return
        
        # Check if should ignore
        if self.ignore_matcher.should_ignore(rel_path):
            logger.debug(f"Ignoring: {rel_path}")
            self.stats['skipped'] += 1
            return
        
        try:
            # Calculate source hash
            source_hash = self.hasher.hash_file(source_path)
            
            # Check if file needs syncing (delta update)
            if not self.metadata_store.has_changed(rel_path, source_hash):
                logger.debug(f"No changes: {rel_path}")
                self.stats['skipped'] += 1
                return
            
            # Handle conflicts
            if os.path.exists(dest_path):
                dest_hash = self.hasher.hash_file(dest_path)
                
                if dest_hash != source_hash:
                    # Conflict detected
                    self.stats['conflicts'] += 1
                    resolution = self.resolver.resolve(
                        source_path, dest_path, self.config.conflict_resolution
                    )
                    
                    if resolution == 'destination':
                        logger.info(f"Keeping destination: {rel_path}")
                        self.stats['skipped'] += 1
                        return
                    elif resolution == 'skip':
                        logger.info(f"Skipping: {rel_path}")
                        self.stats['skipped'] += 1
                        return
                    elif resolution == 'keep_both':
                        # Rename destination
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        new_dest = f"{dest_path}.conflict.{timestamp}"
                        shutil.copy2(dest_path, new_dest)
                        logger.info(f"Kept both: {rel_path} (saved to {new_dest})")
            
            # Ensure destination directory exists
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            
            # Copy file
            shutil.copy2(source_path, dest_path)
            logger.info(f"Synced: {rel_path}")
            
            # Update metadata
            metadata = FileMetadata(
                path=rel_path,
                hash=source_hash,
                size=os.path.getsize(source_path),
                modified_time=os.path.getmtime(source_path),
                is_directory=False
            )
            self.metadata_store.update(rel_path, metadata)
            
            self.stats['synced'] += 1
            
        except (IOError, OSError) as e:
            logger.error(f"Error syncing {rel_path}: {e}")
            self.stats['errors'] += 1
    
    def _sync_deletions(self, source_files: Set[str]):
        """Remove files from destination that don't exist in source"""
        logger.info("Syncing deletions...")
        
        dest_files = self._scan_directory(self.config.destination_dir)
        
        for rel_path in dest_files:
            if rel_path not in source_files:
                dest_path = os.path.join(self.config.destination_dir, rel_path)
                try:
                    os.remove(dest_path)
                    logger.info(f"Deleted: {rel_path}")
                    self.metadata_store.remove(rel_path)
                except (IOError, OSError) as e:
                    logger.error(f"Error deleting {rel_path}: {e}")


class FileSyncEventHandler(FileSystemEventHandler):
    """Handles file system events for real-time syncing"""
    
    def __init__(self, sync_engine: FileSyncEngine):
        """Initialize event handler with sync engine"""
        self.sync_engine = sync_engine
        self.last_sync = {}
        self.debounce_time = 1.0  # seconds
    
    def _should_sync(self, path: str) -> bool:
        """Check if enough time has passed since last sync (debouncing)"""
        now = time.time()
        last = self.last_sync.get(path, 0)
        
        if now - last > self.debounce_time:
            self.last_sync[path] = now
            return True
        return False
    
    def on_modified(self, event: FileSystemEvent):
        """Handle file modification events"""
        if not event.is_directory and self._should_sync(event.src_path):
            logger.info(f"Detected modification: {event.src_path}")
            self.sync_engine.sync_file(event.src_path)
    
    def on_created(self, event: FileSystemEvent):
        """Handle file creation events"""
        if not event.is_directory and self._should_sync(event.src_path):
            logger.info(f"Detected creation: {event.src_path}")
            self.sync_engine.sync_file(event.src_path)
    
    def on_deleted(self, event: FileSystemEvent):
        """Handle file deletion events"""
        if not event.is_directory:
            logger.info(f"Detected deletion: {event.src_path}")
            # Handle deletion if sync_deletions is enabled
            if self.sync_engine.config.sync_deletions:
                rel_path = os.path.relpath(
                    event.src_path,
                    self.sync_engine.config.source_dir
                )
                dest_path = os.path.join(
                    self.sync_engine.config.destination_dir,
                    rel_path
                )
                try:
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                        logger.info(f"Deleted from destination: {rel_path}")
                        self.sync_engine.metadata_store.remove(rel_path)
                        self.sync_engine.metadata_store.save()
                except (IOError, OSError) as e:
                    logger.error(f"Error deleting {rel_path}: {e}")
    
    def on_moved(self, event: FileSystemEvent):
        """Handle file move/rename events"""
        if not event.is_directory:
            logger.info(f"Detected move: {event.src_path} -> {event.dest_path}")
            # Sync new location
            self.sync_engine.sync_file(event.dest_path)
            # Delete old location if sync_deletions enabled
            if self.sync_engine.config.sync_deletions:
                rel_path = os.path.relpath(
                    event.src_path,
                    self.sync_engine.config.source_dir
                )
                dest_path = os.path.join(
                    self.sync_engine.config.destination_dir,
                    rel_path
                )
                try:
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                        self.sync_engine.metadata_store.remove(rel_path)
                        self.sync_engine.metadata_store.save()
                except (IOError, OSError) as e:
                    logger.error(f"Error handling move: {e}")


class FileSyncUtility:
    """Main file sync utility class"""
    
    def __init__(self, config: SyncConfig):
        """Initialize file sync utility"""
        self.config = config
        self.sync_engine = FileSyncEngine(config)
        self.observer = None
    
    def start_watching(self):
        """Start watching for file changes"""
        logger.info("Starting file watcher...")
        
        # Perform initial full sync
        self.sync_engine.sync_all()
        
        # Set up observer
        event_handler = FileSyncEventHandler(self.sync_engine)
        self.observer = Observer()
        self.observer.schedule(
            event_handler,
            self.config.source_dir,
            recursive=self.config.recursive
        )
        self.observer.start()
        
        logger.info(f"Watching directory: {self.config.source_dir}")
        logger.info("Press Ctrl+C to stop")
        
        try:
            while True:
                time.sleep(self.config.check_interval)
        except KeyboardInterrupt:
            self.stop_watching()
    
    def stop_watching(self):
        """Stop watching for file changes"""
        if self.observer:
            logger.info("Stopping file watcher...")
            self.observer.stop()
            self.observer.join()
            logger.info("File watcher stopped")
    
    def sync_once(self):
        """Perform one-time synchronization"""
        self.sync_engine.sync_all()


def load_ignore_file(ignore_file_path: str) -> List[str]:
    """Load patterns from .syncignore file"""
    patterns = []
    
    if os.path.exists(ignore_file_path):
        try:
            with open(ignore_file_path, 'r') as f:
                patterns = [line.strip() for line in f if line.strip()]
            logger.info(f"Loaded {len(patterns)} ignore patterns from {ignore_file_path}")
        except IOError as e:
            logger.error(f"Error loading ignore file: {e}")
    
    return patterns


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='File Sync Utility - Watch and sync directories with delta updates',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Watch and sync directories
  python file_sync_utility.py /path/to/source /path/to/dest --watch

  # One-time sync
  python file_sync_utility.py /path/to/source /path/to/dest

  # Use custom ignore file
  python file_sync_utility.py /path/to/source /path/to/dest --ignore-file .mysyncignore

  # Sync deletions and use newest conflict resolution
  python file_sync_utility.py /path/to/source /path/to/dest --sync-deletions --conflict newest
        """
    )
    
    parser.add_argument('source', help='Source directory to watch')
    parser.add_argument('destination', help='Destination directory for syncing')
    parser.add_argument(
        '--watch', '-w',
        action='store_true',
        help='Watch for changes (default: one-time sync)'
    )
    parser.add_argument(
        '--ignore-file', '-i',
        default='.syncignore',
        help='Path to ignore patterns file (default: .syncignore in source dir)'
    )
    parser.add_argument(
        '--conflict', '-c',
        choices=['source', 'destination', 'newest', 'prompt'],
        default='newest',
        help='Conflict resolution strategy (default: newest)'
    )
    parser.add_argument(
        '--sync-deletions', '-d',
        action='store_true',
        help='Delete files from destination that don\'t exist in source'
    )
    parser.add_argument(
        '--no-recursive', '-nr',
        action='store_true',
        help='Don\'t sync subdirectories'
    )
    parser.add_argument(
        '--check-interval', '-t',
        type=int,
        default=1,
        help='Check interval in seconds for watch mode (default: 1)'
    )
    
    args = parser.parse_args()
    
    # Validate directories
    if not os.path.exists(args.source):
        logger.error(f"Source directory not found: {args.source}")
        sys.exit(1)
    
    if not os.path.isdir(args.source):
        logger.error(f"Source is not a directory: {args.source}")
        sys.exit(1)
    
    # Load ignore patterns
    ignore_file = args.ignore_file
    if not os.path.isabs(ignore_file):
        ignore_file = os.path.join(args.source, ignore_file)
    
    ignore_patterns = load_ignore_file(ignore_file)
    
    # Add default patterns
    default_patterns = [
        '.git/',
        '.svn/',
        '__pycache__/',
        '*.pyc',
        '.DS_Store',
        'Thumbs.db',
        '.file_sync_metadata.json'
    ]
    ignore_patterns.extend(default_patterns)
    
    # Create configuration
    config = SyncConfig(
        source_dir=os.path.abspath(args.source),
        destination_dir=os.path.abspath(args.destination),
        ignore_patterns=ignore_patterns,
        conflict_resolution=args.conflict,
        sync_deletions=args.sync_deletions,
        recursive=not args.no_recursive,
        check_interval=args.check_interval
    )
    
    # Create utility
    utility = FileSyncUtility(config)
    
    # Start syncing
    if args.watch:
        utility.start_watching()
    else:
        utility.sync_once()


if __name__ == '__main__':
    main()
