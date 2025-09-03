from datetime import datetime
from typing import Optional, Dict, List, Any
from pydantic import BaseModel, Field
from enum import Enum

class ProcessingStatus(str, Enum):
    """处理状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"

class AudioFormat(str, Enum):
    """音频格式枚举"""
    MP3 = "mp3"
    WAV = "wav"
    FLAC = "flac"
    M4A = "m4a"
    OGG = "ogg"

class AudioType(str, Enum):
    """音频类型枚举"""
    ORIGINAL = "original"
    VOCALS = "vocals"
    BACKGROUND = "background"
    FILTERED = "filtered"

class AudioMetadata(BaseModel):
    """音频元数据模型"""
    # 基本信息
    file_id: str = Field(..., description="文件唯一标识符")
    original_filename: str = Field(..., description="原始文件名")
    file_hash: str = Field(..., description="文件哈希值")
    file_size: int = Field(..., description="文件大小（字节）")
    
    # 音频属性
    duration: Optional[float] = Field(None, description="音频时长（秒）")
    sample_rate: Optional[int] = Field(None, description="采样率")
    channels: Optional[int] = Field(None, description="声道数")
    format: AudioFormat = Field(..., description="音频格式")
    bitrate: Optional[int] = Field(None, description="比特率")
    
    # MinIO 存储信息
    minio_bucket: str = Field(..., description="MinIO存储桶")
    minio_object_name: str = Field(..., description="MinIO对象名称")
    audio_type: AudioType = Field(AudioType.ORIGINAL, description="音频类型")
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")
    
    # 处理状态
    processing_status: ProcessingStatus = Field(ProcessingStatus.PENDING, description="处理状态")
    
    # 关联信息
    parent_file_id: Optional[str] = Field(None, description="父文件ID（用于分离后的音频）")
    related_files: List[str] = Field(default_factory=list, description="相关文件ID列表")
    
    # 额外元数据
    metadata: Dict[str, Any] = Field(default_factory=dict, description="额外元数据")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class ProcessingResult(BaseModel):
    """处理结果模型"""
    result_id: str = Field(..., description="结果唯一标识符")
    file_id: str = Field(..., description="关联的文件ID")
    stage_name: str = Field(..., description="处理阶段名称")
    status: ProcessingStatus = Field(..., description="处理状态")
    
    # 处理时间
    started_at: Optional[datetime] = Field(None, description="开始时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
    processing_time_ms: Optional[int] = Field(None, description="处理耗时（毫秒）")
    
    # 结果数据
    result_data: Dict[str, Any] = Field(default_factory=dict, description="处理结果数据")
    error_message: Optional[str] = Field(None, description="错误信息")
    
    # 输出文件
    output_files: List[str] = Field(default_factory=list, description="输出文件ID列表")
    
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class ASRResult(BaseModel):
    """语音识别结果模型"""
    result_id: str = Field(..., description="结果唯一标识符")
    file_id: str = Field(..., description="关联的文件ID")
    
    # ASR 结果
    transcript: str = Field(..., description="识别文本")
    confidence_score: float = Field(..., description="置信度分数")
    language: Optional[str] = Field(None, description="识别语言")
    word_count: int = Field(..., description="词数")
    
    # 模型信息
    model_name: str = Field(..., description="使用的模型名称")
    model_version: Optional[str] = Field(None, description="模型版本")
    
    # 详细结果
    word_timestamps: List[Dict[str, Any]] = Field(default_factory=list, description="词级时间戳")
    segments: List[Dict[str, Any]] = Field(default_factory=list, description="句段信息")
    
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class VADResult(BaseModel):
    """语音活动检测结果模型"""
    result_id: str = Field(..., description="结果唯一标识符")
    file_id: str = Field(..., description="关联的文件ID")
    
    # VAD 结果
    speech_segments: List[Dict[str, float]] = Field(..., description="语音片段时间戳")
    total_speech_duration: float = Field(..., description="总语音时长")
    speech_ratio: float = Field(..., description="语音占比")
    
    # 模型信息
    model_name: str = Field(..., description="使用的模型名称")
    threshold: float = Field(..., description="检测阈值")
    
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class QualityAssessment(BaseModel):
    """音频质量评估结果模型"""
    result_id: str = Field(..., description="结果唯一标识符")
    file_id: str = Field(..., description="关联的文件ID")
    
    # 质量评分
    overall_score: float = Field(..., description="总体质量分数")
    snr_score: Optional[float] = Field(None, description="信噪比分数")
    clarity_score: Optional[float] = Field(None, description="清晰度分数")
    noise_level: Optional[float] = Field(None, description="噪声水平")
    
    # 详细指标
    detailed_metrics: Dict[str, float] = Field(default_factory=dict, description="详细质量指标")
    
    # 模型信息
    assessment_model: str = Field(..., description="评估模型名称")
    
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

class StorageStats(BaseModel):
    """存储统计信息模型"""
    total_files: int = Field(0, description="总文件数")
    total_size_bytes: int = Field(0, description="总存储大小")
    files_by_type: Dict[AudioType, int] = Field(default_factory=dict, description="按类型统计文件数")
    files_by_format: Dict[AudioFormat, int] = Field(default_factory=dict, description="按格式统计文件数")
    processing_stats: Dict[str, int] = Field(default_factory=dict, description="处理状态统计")
    
    last_updated: datetime = Field(default_factory=datetime.now, description="最后更新时间")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }