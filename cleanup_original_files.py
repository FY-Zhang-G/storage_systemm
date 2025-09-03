#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cleanup Original Files
Removes original audio files after successful migration to MinIO
"""

import os
import sys
from pathlib import Path

def cleanup_original_files(source_dir: str, confirm: bool = True):
    """Clean up original files after migration
    
    Args:
        source_dir: Source directory to clean
        confirm: Whether to ask for confirmation
    """
    source_path = Path(source_dir)
    
    if not source_path.exists():
        print(f"Source directory does not exist: {source_dir}")
        return
    
    # Find audio files
    audio_extensions = {'.mp3', '.wav', '.flac', '.m4a', '.aac', '.ogg'}
    audio_files = []
    
    for file_path in source_path.rglob('*'):
        if file_path.is_file() and file_path.suffix.lower() in audio_extensions:
            audio_files.append(file_path)
    
    if not audio_files:
        print("No audio files found to clean up.")
        return
    
    print(f"Found {len(audio_files)} audio files to clean up:")
    for file_path in audio_files:
        print(f"  - {file_path.name} ({file_path.stat().st_size:,} bytes)")
    
    if confirm:
        response = input("\nDo you want to delete these files? (yes/no): ").lower().strip()
        if response not in ['yes', 'y']:
            print("Cleanup cancelled.")
            return
    
    # Delete files
    deleted_count = 0
    for file_path in audio_files:
        try:
            file_path.unlink()
            print(f"Deleted: {file_path.name}")
            deleted_count += 1
        except Exception as e:
            print(f"Failed to delete {file_path.name}: {e}")
    
    print(f"\nCleanup completed. Deleted {deleted_count}/{len(audio_files)} files.")
    
    # Remove empty directories
    try:
        if source_path.is_dir() and not any(source_path.iterdir()):
            source_path.rmdir()
            print(f"Removed empty directory: {source_path}")
    except Exception as e:
        print(f"Could not remove directory {source_path}: {e}")

def main():
    """Main cleanup function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Clean up original audio files after migration')
    parser.add_argument('--source', '-s', required=True, help='Source directory to clean')
    parser.add_argument('--force', '-f', action='store_true', help='Skip confirmation prompt')
    
    args = parser.parse_args()
    
    try:
        cleanup_original_files(args.source, confirm=not args.force)
    except Exception as e:
        print(f"Cleanup failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()