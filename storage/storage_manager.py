#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Storage Manager for Audio Processing System
Handles MinIO object storage and MongoDB metadata storage
"""

import os
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Any, Union
from urllib.parse import urlparse

import librosa
import soundfile as sf
from minio import Minio
from minio.error import S3Error
from loguru import logger
from pydantic import BaseModel, Field


class AudioMetadata(BaseModel):
    """Audio file metadata model"""
    file_id: str = Field(..., description="Unique file identifier")
    original_filename: str = Field(..., description="Original filename")
    file_size: int = Field(..., description="File size in bytes")
    file_hash: str = Field(..., description="SHA256 hash of file")
    duration: float = Field(..., description="Audio duration in seconds")
    sample_rate: int = Field(..., description="Audio sample rate")
    channels: int = Field(..., description="Number of audio channels")
    format: str = Field(..., description="Audio format (wav, mp3, etc.)")
    upload_time: datetime = Field(default_factory=datetime.now, description="Upload timestamp")
    minio_bucket: str = Field(..., description="MinIO bucket name")
    minio_object_name: str = Field(..., description="MinIO object name")
    tags: List[str] = Field(default_factory=list, description="File tags")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class StorageConfig(BaseModel):
    """Storage system configuration"""
    # MinIO Configuration
    minio_endpoint: str = Field(default="localhost:9000", description="MinIO endpoint")
    minio_access_key: str = Field(default="minioadmin", description="MinIO access key")
    minio_secret_key: str = Field(default="minioadmin123", description="MinIO secret key")
    minio_secure: bool = Field(default=False, description="Use HTTPS for MinIO")
    minio_bucket: str = Field(default="audio-files", description="Default MinIO bucket")
    
    # MongoDB Configuration (optional)
    mongodb_uri: str = Field(default="mongodb://localhost:27017", description="MongoDB URI")
    mongodb_database: str = Field(default="audio_storage", description="MongoDB database name")
    mongodb_collection: str = Field(default="audio_metadata", description="MongoDB collection name")
    
    # General Configuration
    temp_dir: str = Field(default="./temp", description="Temporary directory for processing")
    max_file_size: int = Field(default=100*1024*1024, description="Maximum file size (100MB)")


class StorageManager:
    """Unified storage manager for audio files and metadata"""
    
    def __init__(self, config: Optional[StorageConfig] = None):
        """Initialize storage manager
        
        Args:
            config: Storage configuration. If None, uses default config.
        """
        self.config = config or StorageConfig()
        self.minio_client = None
        self.mongodb_client = None
        self.mongodb_db = None
        self.mongodb_collection = None
        
        # Initialize MinIO
        self._init_minio()
        
        # Initialize MongoDB (optional)
        try:
            self._init_mongodb()
        except Exception as e:
            logger.warning(f"MongoDB initialization failed: {e}")
            logger.info("Continuing with MinIO-only mode")
    
    def _init_minio(self):
        """Initialize MinIO client"""
        try:
            self.minio_client = Minio(
                self.config.minio_endpoint,
                access_key=self.config.minio_access_key,
                secret_key=self.config.minio_secret_key,
                secure=self.config.minio_secure
            )
            
            # Test connection
            self.minio_client.list_buckets()
            logger.info(f"MinIO client initialized: {self.config.minio_endpoint}")
            
            # Ensure bucket exists
            self._ensure_bucket_exists(self.config.minio_bucket)
            
        except Exception as e:
            logger.error(f"Failed to initialize MinIO client: {e}")
            raise
    
    def _init_mongodb(self):
        """Initialize MongoDB client (optional)"""
        try:
            from pymongo import MongoClient
            
            self.mongodb_client = MongoClient(self.config.mongodb_uri)
            self.mongodb_db = self.mongodb_client[self.config.mongodb_database]
            self.mongodb_collection = self.mongodb_db[self.config.mongodb_collection]
            
            # Test connection
            self.mongodb_client.admin.command('ping')
            logger.info(f"MongoDB client initialized: {self.config.mongodb_uri}")
            
            # Create indexes
            self._create_mongodb_indexes()
            
        except ImportError:
            logger.warning("pymongo not available, MongoDB features disabled")
        except Exception as e:
            logger.error(f"Failed to initialize MongoDB client: {e}")
            raise
    
    def _ensure_bucket_exists(self, bucket_name: str):
        """Ensure MinIO bucket exists"""
        try:
            if not self.minio_client.bucket_exists(bucket_name):
                self.minio_client.make_bucket(bucket_name)
                logger.info(f"Created MinIO bucket: {bucket_name}")
            else:
                logger.debug(f"MinIO bucket exists: {bucket_name}")
        except S3Error as e:
            logger.error(f"Failed to create/check bucket {bucket_name}: {e}")
            raise
    
    def _create_mongodb_indexes(self):
        """Create MongoDB indexes for efficient querying"""
        if not self.mongodb_collection:
            return
        
        try:
            # Create indexes
            self.mongodb_collection.create_index("file_id", unique=True)
            self.mongodb_collection.create_index("file_hash")
            self.mongodb_collection.create_index("original_filename")
            self.mongodb_collection.create_index("upload_time")
            self.mongodb_collection.create_index("tags")
            logger.debug("MongoDB indexes created")
        except Exception as e:
            logger.warning(f"Failed to create MongoDB indexes: {e}")
    
    def _calculate_file_hash(self, file_path: Union[str, Path]) -> str:
        """Calculate SHA256 hash of file"""
        hash_sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()
    
    def _extract_audio_metadata(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """Extract audio metadata using librosa"""
        try:
            # Load audio file
            y, sr = librosa.load(file_path, sr=None)
            
            # Get basic info
            duration = librosa.get_duration(y=y, sr=sr)
            
            # Get file info using soundfile
            info = sf.info(file_path)
            
            return {
                "duration": duration,
                "sample_rate": sr,
                "channels": info.channels,
                "format": info.format.lower(),
                "frames": len(y)
            }
        except Exception as e:
            logger.error(f"Failed to extract audio metadata from {file_path}: {e}")
            # Return basic info
            file_stat = os.stat(file_path)
            return {
                "duration": 0.0,
                "sample_rate": 0,
                "channels": 0,
                "format": Path(file_path).suffix.lower().lstrip('.'),
                "frames": 0
            }
    
    def upload_audio_file(self, 
                         file_path: Union[str, Path], 
                         bucket_name: Optional[str] = None,
                         object_name: Optional[str] = None,
                         tags: Optional[List[str]] = None,
                         metadata: Optional[Dict[str, Any]] = None) -> AudioMetadata:
        """Upload audio file to MinIO and store metadata
        
        Args:
            file_path: Path to audio file
            bucket_name: MinIO bucket name (uses default if None)
            object_name: MinIO object name (uses filename if None)
            tags: File tags
            metadata: Additional metadata
            
        Returns:
            AudioMetadata object with file information
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Check file size
        file_size = file_path.stat().st_size
        if file_size > self.config.max_file_size:
            raise ValueError(f"File too large: {file_size} bytes (max: {self.config.max_file_size})")
        
        # Set defaults
        bucket_name = bucket_name or self.config.minio_bucket
        object_name = object_name or file_path.name
        tags = tags or []
        metadata = metadata or {}
        
        # Ensure bucket exists
        self._ensure_bucket_exists(bucket_name)
        
        # Calculate file hash
        file_hash = self._calculate_file_hash(file_path)
        
        # Extract audio metadata
        audio_info = self._extract_audio_metadata(file_path)
        
        # Generate unique file ID
        file_id = f"{file_hash[:16]}_{int(datetime.now().timestamp())}"
        
        try:
            # Upload to MinIO
            self.minio_client.fput_object(
                bucket_name=bucket_name,
                object_name=object_name,
                file_path=str(file_path),
                metadata={
                    "file-id": file_id,
                    "original-filename": file_path.name,
                    "file-hash": file_hash,
                    **{f"custom-{k}": str(v) for k, v in metadata.items()}
                }
            )
            
            logger.info(f"Uploaded file to MinIO: {bucket_name}/{object_name}")
            
            # Create metadata object
            audio_metadata = AudioMetadata(
                file_id=file_id,
                original_filename=file_path.name,
                file_size=file_size,
                file_hash=file_hash,
                duration=audio_info["duration"],
                sample_rate=audio_info["sample_rate"],
                channels=audio_info["channels"],
                format=audio_info["format"],
                minio_bucket=bucket_name,
                minio_object_name=object_name,
                tags=tags,
                metadata=metadata
            )
            
            # Store metadata in MongoDB (if available)
            if self.mongodb_collection is not None:
                try:
                    self.mongodb_collection.insert_one(audio_metadata.model_dump())
                    logger.debug(f"Stored metadata in MongoDB: {file_id}")
                except Exception as e:
                    logger.warning(f"Failed to store metadata in MongoDB: {e}")
            
            return audio_metadata
            
        except S3Error as e:
            logger.error(f"Failed to upload file to MinIO: {e}")
            raise
    
    def download_audio_file(self, 
                           file_id: str, 
                           download_path: Union[str, Path],
                           bucket_name: Optional[str] = None) -> Path:
        """Download audio file from MinIO
        
        Args:
            file_id: Unique file identifier
            download_path: Local path to save file
            bucket_name: MinIO bucket name (uses default if None)
            
        Returns:
            Path to downloaded file
        """
        # Get metadata
        metadata = self.get_audio_metadata(file_id)
        if not metadata:
            raise FileNotFoundError(f"File not found: {file_id}")
        
        bucket_name = bucket_name or metadata.minio_bucket
        download_path = Path(download_path)
        
        try:
            # Download from MinIO
            self.minio_client.fget_object(
                bucket_name=bucket_name,
                object_name=metadata.minio_object_name,
                file_path=str(download_path)
            )
            
            logger.info(f"Downloaded file from MinIO: {bucket_name}/{metadata.minio_object_name}")
            return download_path
            
        except S3Error as e:
            logger.error(f"Failed to download file from MinIO: {e}")
            raise
    
    def get_audio_metadata(self, file_id: str) -> Optional[AudioMetadata]:
        """Get audio metadata by file ID
        
        Args:
            file_id: Unique file identifier
            
        Returns:
            AudioMetadata object or None if not found
        """
        if self.mongodb_collection is not None:
            try:
                doc = self.mongodb_collection.find_one({"file_id": file_id})
                if doc:
                    doc.pop("_id", None)  # Remove MongoDB _id field
                    return AudioMetadata(**doc)
            except Exception as e:
                logger.warning(f"Failed to get metadata from MongoDB: {e}")
        
        # Fallback: search MinIO objects (less efficient)
        logger.warning("Falling back to MinIO object search (consider using MongoDB)")
        return None
    
    def list_audio_files(self, 
                        bucket_name: Optional[str] = None,
                        tags: Optional[List[str]] = None,
                        limit: int = 100) -> List[AudioMetadata]:
        """List audio files with optional filtering
        
        Args:
            bucket_name: MinIO bucket name (uses default if None)
            tags: Filter by tags (if MongoDB available)
            limit: Maximum number of results
            
        Returns:
            List of AudioMetadata objects
        """
        if self.mongodb_collection is not None:
            try:
                query = {}
                if tags:
                    query["tags"] = {"$in": tags}
                
                cursor = self.mongodb_collection.find(query).limit(limit)
                results = []
                for doc in cursor:
                    doc.pop("_id", None)  # Remove MongoDB _id field
                    results.append(AudioMetadata(**doc))
                return results
            except Exception as e:
                logger.warning(f"Failed to list files from MongoDB: {e}")
        
        # Fallback: list MinIO objects (basic info only)
        logger.warning("Falling back to MinIO object listing (limited metadata)")
        bucket_name = bucket_name or self.config.minio_bucket
        
        try:
            objects = self.minio_client.list_objects(bucket_name)
            results = []
            for obj in objects:
                if len(results) >= limit:
                    break
                # Create basic metadata from MinIO object
                results.append(AudioMetadata(
                    file_id=obj.object_name,
                    original_filename=obj.object_name,
                    file_size=obj.size or 0,
                    file_hash="unknown",
                    duration=0.0,
                    sample_rate=0,
                    channels=0,
                    format="unknown",
                    upload_time=obj.last_modified or datetime.now(),
                    minio_bucket=bucket_name,
                    minio_object_name=obj.object_name
                ))
            return results
        except S3Error as e:
            logger.error(f"Failed to list MinIO objects: {e}")
            return []
    
    def delete_audio_file(self, file_id: str, bucket_name: Optional[str] = None) -> bool:
        """Delete audio file and metadata
        
        Args:
            file_id: Unique file identifier
            bucket_name: MinIO bucket name (uses default if None)
            
        Returns:
            True if successful, False otherwise
        """
        # Get metadata
        metadata = self.get_audio_metadata(file_id)
        if not metadata:
            logger.warning(f"File not found: {file_id}")
            return False
        
        bucket_name = bucket_name or metadata.minio_bucket
        
        try:
            # Delete from MinIO
            self.minio_client.remove_object(
                bucket_name=bucket_name,
                object_name=metadata.minio_object_name
            )
            logger.info(f"Deleted file from MinIO: {bucket_name}/{metadata.minio_object_name}")
            
            # Delete metadata from MongoDB (if available)
            if self.mongodb_collection is not None:
                try:
                    self.mongodb_collection.delete_one({"file_id": file_id})
                    logger.debug(f"Deleted metadata from MongoDB: {file_id}")
                except Exception as e:
                    logger.warning(f"Failed to delete metadata from MongoDB: {e}")
            
            return True
            
        except S3Error as e:
            logger.error(f"Failed to delete file from MinIO: {e}")
            return False
    
    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage system statistics
        
        Returns:
            Dictionary with storage statistics
        """
        stats = {
            "minio_connected": self.minio_client is not None,
            "mongodb_connected": self.mongodb_collection is not None,
            "total_files": 0,
            "total_size": 0,
            "buckets": []
        }
        
        try:
            # Get MinIO stats
            buckets = self.minio_client.list_buckets()
            for bucket in buckets:
                bucket_info = {
                    "name": bucket.name,
                    "creation_date": bucket.creation_date,
                    "objects": 0,
                    "size": 0
                }
                
                # Count objects in bucket
                try:
                    objects = self.minio_client.list_objects(bucket.name)
                    for obj in objects:
                        bucket_info["objects"] += 1
                        bucket_info["size"] += obj.size or 0
                except Exception as e:
                    logger.warning(f"Failed to get bucket stats for {bucket.name}: {e}")
                
                stats["buckets"].append(bucket_info)
                stats["total_files"] += bucket_info["objects"]
                stats["total_size"] += bucket_info["size"]
                
        except Exception as e:
            logger.error(f"Failed to get storage stats: {e}")
        
        return stats
    
    def close(self):
        """Close connections"""
        if self.mongodb_client:
            self.mongodb_client.close()
            logger.debug("MongoDB connection closed")


# Example usage
if __name__ == "__main__":
    # Initialize storage manager
    config = StorageConfig(
        minio_endpoint="localhost:9000",
        minio_access_key="minioadmin",
        minio_secret_key="minioadmin123"
    )
    
    storage = StorageManager(config)
    
    # Example: Upload a file
    # metadata = storage.upload_audio_file(
    #     file_path="./test_audio.wav",
    #     tags=["test", "demo"],
    #     metadata={"source": "microphone", "quality": "high"}
    # )
    # print(f"Uploaded: {metadata.file_id}")
    
    # Get storage stats
    stats = storage.get_storage_stats()
    print(f"Storage stats: {json.dumps(stats, indent=2, default=str)}")
    
    # Close connections
    storage.close()