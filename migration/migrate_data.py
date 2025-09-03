#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Data Migration Script
Migrates audio files from local storage/data directory to MinIO storage system
"""

import os
import sys
import shutil
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

import yaml
from tqdm import tqdm
from loguru import logger

# Add current directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))
sys.path.append(str(Path(__file__).parent.parent / "storage"))

from storage.storage_manager import StorageManager, StorageConfig, AudioMetadata


class DataMigrator:
    """Handles migration of audio files to MinIO storage"""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize data migrator
        
        Args:
            config_path: Path to configuration file
        """
        self.config_path = config_path or "config.yaml"
        self.config = self._load_config()
        self.storage_manager = None
        self.migration_log = []
        
        # Setup logging
        self._setup_logging()
        
        # Initialize storage manager
        self._init_storage_manager()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        config_path = Path(self.config_path)
        if not config_path.exists():
            logger.error(f"Configuration file not found: {config_path}")
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            logger.info(f"Configuration loaded from: {config_path}")
            return config
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            raise
    
    def _setup_logging(self):
        """Setup logging configuration"""
        log_config = self.config.get('logging', {})
        
        # Remove default logger
        logger.remove()
        
        # Add console logger
        logger.add(
            sys.stdout,
            level=log_config.get('level', 'INFO'),
            format=log_config.get('format', '{time} | {level} | {message}')
        )
        
        # Add file logger
        log_file = log_config.get('file', 'migration.log')
        logger.add(
            log_file,
            level=log_config.get('level', 'INFO'),
            format=log_config.get('format', '{time} | {level} | {message}'),
            rotation=log_config.get('rotation', '10 MB'),
            retention=log_config.get('retention', '30 days')
        )
    
    def _init_storage_manager(self):
        """Initialize storage manager with configuration"""
        try:
            minio_config = self.config.get('minio', {})
            mongodb_config = self.config.get('mongodb', {})
            storage_config = self.config.get('storage', {})
            
            config = StorageConfig(
                minio_endpoint=minio_config.get('endpoint', 'localhost:9000'),
                minio_access_key=minio_config.get('access_key', 'minioadmin'),
                minio_secret_key=minio_config.get('secret_key', 'minioadmin123'),
                minio_secure=minio_config.get('secure', False),
                minio_bucket=minio_config.get('default_bucket', 'audio-files'),
                mongodb_uri=mongodb_config.get('uri', 'mongodb://localhost:27017'),
                mongodb_database=mongodb_config.get('database', 'audio_storage'),
                mongodb_collection=mongodb_config.get('collection', 'audio_metadata'),
                temp_dir=storage_config.get('temp_dir', './temp'),
                max_file_size=storage_config.get('max_file_size', 104857600)
            )
            
            self.storage_manager = StorageManager(config)
            logger.info("Storage manager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize storage manager: {e}")
            raise
    
    def _get_supported_extensions(self) -> List[str]:
        """Get list of supported audio file extensions"""
        return self.config.get('storage', {}).get('supported_formats', [
            '.wav', '.mp3', '.flac', '.m4a', '.ogg', '.aac'
        ])
    
    def _find_audio_files(self, source_dir: Path) -> List[Path]:
        """Find all audio files in source directory
        
        Args:
            source_dir: Source directory to search
            
        Returns:
            List of audio file paths
        """
        supported_extensions = self._get_supported_extensions()
        audio_files = []
        
        logger.info(f"Scanning for audio files in: {source_dir}")
        
        for ext in supported_extensions:
            pattern = f"**/*{ext}"
            files = list(source_dir.glob(pattern))
            audio_files.extend(files)
            logger.debug(f"Found {len(files)} {ext} files")
        
        # Remove duplicates and sort
        audio_files = sorted(list(set(audio_files)))
        logger.info(f"Total audio files found: {len(audio_files)}")
        
        return audio_files
    
    def _create_backup(self, source_dir: Path) -> Optional[Path]:
        """Create backup of source directory
        
        Args:
            source_dir: Source directory to backup
            
        Returns:
            Path to backup directory or None if backup failed
        """
        migration_config = self.config.get('migration', {})
        
        if not migration_config.get('create_backup', True):
            logger.info("Backup creation disabled")
            return None
        
        backup_dir = Path(migration_config.get('backup_directory', './backup'))
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = backup_dir / f"storage_backup_{timestamp}"
        
        try:
            logger.info(f"Creating backup: {backup_path}")
            shutil.copytree(source_dir, backup_path)
            logger.info(f"Backup created successfully: {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"Failed to create backup: {e}")
            return None
    
    def _migrate_file(self, file_path: Path, preserve_structure: bool = True) -> Optional[AudioMetadata]:
        """Migrate a single audio file
        
        Args:
            file_path: Path to audio file
            preserve_structure: Whether to preserve directory structure
            
        Returns:
            AudioMetadata if successful, None otherwise
        """
        try:
            # Determine object name
            if preserve_structure:
                # Preserve relative path structure
                source_dir = Path(self.config.get('migration', {}).get('source_directory', '../storage/data'))
                relative_path = file_path.relative_to(source_dir.resolve())
                object_name = str(relative_path).replace('\\', '/')
            else:
                # Use just filename
                object_name = file_path.name
            
            # Extract tags from directory structure
            tags = []
            if preserve_structure:
                # Use parent directories as tags
                parts = file_path.parts[:-1]  # Exclude filename
                tags = [part for part in parts if part not in ['.', '..', 'storage', 'data']]
            
            # Additional metadata
            metadata = {
                'migration_date': datetime.now().isoformat(),
                'original_path': str(file_path),
                'migration_tool': 'data_migrator_v1.0'
            }
            
            # Upload file
            audio_metadata = self.storage_manager.upload_audio_file(
                file_path=file_path,
                object_name=object_name,
                tags=tags,
                metadata=metadata
            )
            
            # Log migration
            migration_entry = {
                'timestamp': datetime.now().isoformat(),
                'source_path': str(file_path),
                'object_name': object_name,
                'file_id': audio_metadata.file_id,
                'file_size': audio_metadata.file_size,
                'status': 'success'
            }
            self.migration_log.append(migration_entry)
            
            logger.debug(f"Migrated: {file_path} -> {object_name}")
            return audio_metadata
            
        except Exception as e:
            logger.error(f"Failed to migrate {file_path}: {e}")
            
            # Log failed migration
            migration_entry = {
                'timestamp': datetime.now().isoformat(),
                'source_path': str(file_path),
                'object_name': object_name if 'object_name' in locals() else 'unknown',
                'file_id': None,
                'file_size': 0,
                'status': 'failed',
                'error': str(e)
            }
            self.migration_log.append(migration_entry)
            
            return None
    
    def migrate_directory(self, source_dir: Optional[str] = None) -> Dict[str, Any]:
        """Migrate all audio files from source directory
        
        Args:
            source_dir: Source directory path (uses config default if None)
            
        Returns:
            Migration summary
        """
        # Get source directory
        if source_dir is None:
            source_dir = self.config.get('migration', {}).get('source_directory', '../storage/data')
        
        source_path = Path(source_dir).resolve()
        
        if not source_path.exists():
            logger.error(f"Source directory not found: {source_path}")
            raise FileNotFoundError(f"Source directory not found: {source_path}")
        
        logger.info(f"Starting migration from: {source_path}")
        
        # Create backup if enabled
        backup_path = self._create_backup(source_path)
        
        # Find audio files
        audio_files = self._find_audio_files(source_path)
        
        if not audio_files:
            logger.warning("No audio files found to migrate")
            return {
                'total_files': 0,
                'successful': 0,
                'failed': 0,
                'backup_path': str(backup_path) if backup_path else None
            }
        
        # Migration settings
        migration_config = self.config.get('migration', {})
        preserve_structure = migration_config.get('preserve_structure', True)
        batch_size = migration_config.get('batch_size', 10)
        
        # Migrate files
        successful = 0
        failed = 0
        
        logger.info(f"Migrating {len(audio_files)} files...")
        
        with tqdm(total=len(audio_files), desc="Migrating files") as pbar:
            for i, file_path in enumerate(audio_files):
                result = self._migrate_file(file_path, preserve_structure)
                
                if result:
                    successful += 1
                else:
                    failed += 1
                
                pbar.update(1)
                pbar.set_postfix({
                    'Success': successful,
                    'Failed': failed
                })
                
                # Process in batches to avoid overwhelming the system
                if (i + 1) % batch_size == 0:
                    logger.debug(f"Processed batch: {i + 1}/{len(audio_files)}")
        
        # Save migration log
        self._save_migration_log()
        
        # Summary
        summary = {
            'total_files': len(audio_files),
            'successful': successful,
            'failed': failed,
            'success_rate': (successful / len(audio_files)) * 100 if audio_files else 0,
            'backup_path': str(backup_path) if backup_path else None,
            'migration_log_path': 'migration_log.json'
        }
        
        logger.info(f"Migration completed: {successful}/{len(audio_files)} files successful")
        logger.info(f"Success rate: {summary['success_rate']:.1f}%")
        
        return summary
    
    def _save_migration_log(self):
        """Save migration log to JSON file"""
        log_path = Path('migration_log.json')
        
        try:
            with open(log_path, 'w', encoding='utf-8') as f:
                json.dump(self.migration_log, f, indent=2, ensure_ascii=False)
            logger.info(f"Migration log saved: {log_path}")
        except Exception as e:
            logger.error(f"Failed to save migration log: {e}")
    
    def verify_migration(self) -> Dict[str, Any]:
        """Verify migration by checking uploaded files
        
        Returns:
            Verification summary
        """
        logger.info("Verifying migration...")
        
        try:
            # Get storage stats
            stats = self.storage_manager.get_storage_stats()
            
            # Count successful migrations from log
            successful_migrations = len([entry for entry in self.migration_log if entry['status'] == 'success'])
            
            # List files in storage
            stored_files = self.storage_manager.list_audio_files(limit=1000)
            
            verification = {
                'migration_log_entries': len(self.migration_log),
                'successful_migrations': successful_migrations,
                'files_in_storage': len(stored_files),
                'storage_stats': stats,
                'verification_passed': successful_migrations == len(stored_files)
            }
            
            if verification['verification_passed']:
                logger.info("Migration verification PASSED")
            else:
                logger.warning("Migration verification FAILED - count mismatch")
            
            return verification
            
        except Exception as e:
            logger.error(f"Migration verification failed: {e}")
            return {
                'verification_passed': False,
                'error': str(e)
            }
    
    def cleanup_source(self, source_dir: Optional[str] = None, confirm: bool = False):
        """Clean up source directory after successful migration
        
        Args:
            source_dir: Source directory path (uses config default if None)
            confirm: Confirmation flag for safety
        """
        if not confirm:
            logger.warning("Cleanup requires explicit confirmation (confirm=True)")
            return
        
        # Get source directory
        if source_dir is None:
            source_dir = self.config.get('migration', {}).get('source_directory', '../storage/data')
        
        source_path = Path(source_dir).resolve()
        
        if not source_path.exists():
            logger.warning(f"Source directory not found: {source_path}")
            return
        
        # Verify migration first
        verification = self.verify_migration()
        if not verification.get('verification_passed', False):
            logger.error("Migration verification failed - aborting cleanup")
            return
        
        try:
            logger.info(f"Cleaning up source directory: {source_path}")
            
            # Remove audio files (keep directory structure)
            audio_files = self._find_audio_files(source_path)
            for file_path in audio_files:
                file_path.unlink()
                logger.debug(f"Removed: {file_path}")
            
            # Remove empty directories
            for root, dirs, files in os.walk(source_path, topdown=False):
                for dir_name in dirs:
                    dir_path = Path(root) / dir_name
                    try:
                        if not any(dir_path.iterdir()):
                            dir_path.rmdir()
                            logger.debug(f"Removed empty directory: {dir_path}")
                    except OSError:
                        pass  # Directory not empty
            
            logger.info("Source cleanup completed")
            
        except Exception as e:
            logger.error(f"Failed to cleanup source directory: {e}")
    
    def close(self):
        """Close storage manager connections"""
        if self.storage_manager:
            self.storage_manager.close()


def main():
    """Main migration function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Migrate audio files to MinIO storage')
    parser.add_argument('--config', '-c', help='Configuration file path', default='config.yaml')
    parser.add_argument('--source', '-s', help='Source directory path')
    parser.add_argument('--verify', '-v', action='store_true', help='Verify migration after completion')
    parser.add_argument('--cleanup', action='store_true', help='Clean up source directory after migration')
    parser.add_argument('--force-cleanup', action='store_true', help='Force cleanup without confirmation')
    
    args = parser.parse_args()
    
    try:
        # Initialize migrator
        migrator = DataMigrator(args.config)
        
        # Run migration
        summary = migrator.migrate_directory(args.source)
        
        print("\n=== Migration Summary ===")
        print(f"Total files: {summary['total_files']}")
        print(f"Successful: {summary['successful']}")
        print(f"Failed: {summary['failed']}")
        print(f"Success rate: {summary['success_rate']:.1f}%")
        if summary['backup_path']:
            print(f"Backup created: {summary['backup_path']}")
        
        # Verify migration if requested
        if args.verify:
            print("\n=== Verification ===")
            verification = migrator.verify_migration()
            if verification['verification_passed']:
                print("✓ Migration verification PASSED")
            else:
                print("✗ Migration verification FAILED")
                print(f"Error: {verification.get('error', 'Count mismatch')}")
        
        # Cleanup if requested
        if args.cleanup or args.force_cleanup:
            print("\n=== Cleanup ===")
            migrator.cleanup_source(args.source, confirm=True)
        
        # Close connections
        migrator.close()
        
        print("\nMigration completed successfully!")
        
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()