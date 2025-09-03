#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Check Storage Status
Displays current storage statistics and file list
"""

import sys
from pathlib import Path

# Add storage module to path
sys.path.append(str(Path(__file__).parent / "storage"))

from storage.storage_manager import StorageManager

def main():
    """Check storage status"""
    try:
        # Initialize storage manager
        sm = StorageManager()
        
        # Get storage statistics
        stats = sm.get_storage_stats()
        print("=== Storage Statistics ===")
        print(f"Total files: {stats['total_files']}")
        print(f"Total size: {stats['total_size'] / (1024*1024):.2f} MB")
        print(f"MinIO connected: {stats['minio_connected']}")
        print(f"MongoDB connected: {stats['mongodb_connected']}")
        print(f"Buckets: {len(stats['buckets'])}")
        for bucket in stats['buckets']:
            print(f"  - {bucket['name']}: {bucket['objects']} files, {bucket['size'] / (1024*1024):.2f} MB")
        
        # List stored files
        files = sm.list_audio_files()
        print(f"\n=== Stored Files ({len(files)}) ===")
        
        if files:
            for i, file_info in enumerate(files[:10], 1):
                print(f"{i:2d}. {file_info.original_filename}")
                print(f"    Size: {file_info.file_size:,} bytes")
                print(f"    Duration: {getattr(file_info, 'duration', 'N/A')} seconds")
                print(f"    Format: {getattr(file_info, 'format', 'N/A')}")
                print()
            
            if len(files) > 10:
                print(f"... and {len(files) - 10} more files")
        else:
            print("No files found in storage")
        
        # Close connections
        sm.close()
        
    except Exception as e:
        print(f"Error checking storage: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()