#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pipeline集成模块
将MinIO+MongoDB存储系统集成到现有的音频处理pipeline中
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
from loguru import logger

# 添加项目路径
sys.path.append(str(Path(__file__).parent.parent))
sys.path.append(str(Path(__file__).parent.parent.parent))

from storage.storage_manager import StorageManager
from models.audio_models import (
    AudioType, ProcessingStatus, ProcessingResult, 
    ASRResult, VADResult, QualityAssessment
)

class PipelineStorageAdapter:
    """Pipeline存储适配器
    
    将现有的pipeline与新的存储系统连接
    """
    
    def __init__(self, config_path: str):
        """初始化适配器
        
        Args:
            config_path: 存储配置文件路径
        """
        self.storage_manager = StorageManager(config_path)
        self.file_cache = {}  # 文件ID缓存
        
        logger.info("Pipeline存储适配器初始化完成")
    
    def register_input_file(self, file_path: str) -> str:
        """注册输入文件到存储系统
        
        Args:
            file_path: 输入文件路径
            
        Returns:
            文件ID
        """
        try:
            # 上传原始音频文件
            file_id = self.storage_manager.upload_audio_file(
                file_path=file_path,
                audio_type=AudioType.ORIGINAL
            )
            
            # 更新状态为处理中
            self.storage_manager.update_processing_status(
                file_id=file_id,
                status=ProcessingStatus.PROCESSING
            )
            
            # 缓存文件路径到ID的映射
            self.file_cache[file_path] = file_id
            
            logger.info(f"输入文件已注册: {file_path} -> {file_id}")
            return file_id
            
        except Exception as e:
            logger.error(f"注册输入文件失败 {file_path}: {e}")
            raise
    
    def register_separated_file(self, file_path: str, audio_type: AudioType, 
                               parent_file_id: str) -> str:
        """注册分离后的音频文件
        
        Args:
            file_path: 分离后的文件路径
            audio_type: 音频类型（VOCAL或INSTRUMENTAL）
            parent_file_id: 父文件ID
            
        Returns:
            文件ID
        """
        try:
            file_id = self.storage_manager.upload_audio_file(
                file_path=file_path,
                audio_type=audio_type,
                parent_file_id=parent_file_id
            )
            
            # 缓存文件路径到ID的映射
            self.file_cache[file_path] = file_id
            
            logger.info(f"分离文件已注册: {file_path} -> {file_id} (类型: {audio_type.value})")
            return file_id
            
        except Exception as e:
            logger.error(f"注册分离文件失败 {file_path}: {e}")
            raise
    
    def get_file_id(self, file_path: str) -> Optional[str]:
        """获取文件ID
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件ID，如果不存在则返回None
        """
        return self.file_cache.get(file_path)
    
    def save_stage_result(self, file_id: str, stage_name: str, 
                         success: bool, processing_time: float,
                         error_message: Optional[str] = None,
                         output_data: Optional[Dict[str, Any]] = None) -> bool:
        """保存处理阶段结果
        
        Args:
            file_id: 文件ID
            stage_name: 阶段名称
            success: 是否成功
            processing_time: 处理时间（秒）
            error_message: 错误信息
            output_data: 输出数据
            
        Returns:
            是否保存成功
        """
        try:
            result = ProcessingResult(
                file_id=file_id,
                stage_name=stage_name,
                status=ProcessingStatus.COMPLETED if success else ProcessingStatus.FAILED,
                processing_time=processing_time,
                error_message=error_message,
                output_data=output_data or {},
                created_at=datetime.now()
            )
            
            return self.storage_manager.save_processing_result(result)
            
        except Exception as e:
            logger.error(f"保存阶段结果失败 {file_id}/{stage_name}: {e}")
            return False
    
    def save_asr_result(self, file_id: str, transcript: str, 
                       confidence_score: float, language: str = "zh",
                       word_timestamps: Optional[List[Dict]] = None) -> bool:
        """保存ASR结果
        
        Args:
            file_id: 文件ID
            transcript: 转录文本
            confidence_score: 置信度分数
            language: 语言代码
            word_timestamps: 词级时间戳
            
        Returns:
            是否保存成功
        """
        try:
            result = ASRResult(
                file_id=file_id,
                transcript=transcript,
                confidence_score=confidence_score,
                language=language,
                word_timestamps=word_timestamps or [],
                created_at=datetime.now()
            )
            
            return self.storage_manager.save_asr_result(result)
            
        except Exception as e:
            logger.error(f"保存ASR结果失败 {file_id}: {e}")
            return False
    
    def save_vad_result(self, file_id: str, speech_segments: List[Dict],
                       speech_ratio: float, total_speech_duration: float) -> bool:
        """保存VAD结果
        
        Args:
            file_id: 文件ID
            speech_segments: 语音片段列表
            speech_ratio: 语音比例
            total_speech_duration: 总语音时长
            
        Returns:
            是否保存成功
        """
        try:
            result = VADResult(
                file_id=file_id,
                speech_segments=speech_segments,
                speech_ratio=speech_ratio,
                total_speech_duration=total_speech_duration,
                created_at=datetime.now()
            )
            
            return self.storage_manager.save_vad_result(result)
            
        except Exception as e:
            logger.error(f"保存VAD结果失败 {file_id}: {e}")
            return False
    
    def save_quality_assessment(self, file_id: str, snr_score: float,
                               clarity_score: float, overall_score: float,
                               quality_metrics: Optional[Dict[str, Any]] = None) -> bool:
        """保存质量评估结果
        
        Args:
            file_id: 文件ID
            snr_score: 信噪比分数
            clarity_score: 清晰度分数
            overall_score: 总体分数
            quality_metrics: 其他质量指标
            
        Returns:
            是否保存成功
        """
        try:
            result = QualityAssessment(
                file_id=file_id,
                snr_score=snr_score,
                clarity_score=clarity_score,
                overall_score=overall_score,
                quality_metrics=quality_metrics or {},
                created_at=datetime.now()
            )
            
            return self.storage_manager.save_quality_assessment(result)
            
        except Exception as e:
            logger.error(f"保存质量评估结果失败 {file_id}: {e}")
            return False
    
    def mark_file_completed(self, file_id: str) -> bool:
        """标记文件处理完成
        
        Args:
            file_id: 文件ID
            
        Returns:
            是否更新成功
        """
        return self.storage_manager.update_processing_status(
            file_id=file_id,
            status=ProcessingStatus.COMPLETED
        )
    
    def mark_file_failed(self, file_id: str) -> bool:
        """标记文件处理失败
        
        Args:
            file_id: 文件ID
            
        Returns:
            是否更新成功
        """
        return self.storage_manager.update_processing_status(
            file_id=file_id,
            status=ProcessingStatus.FAILED
        )
    
    def get_file_for_processing(self, file_id: str, local_path: str) -> bool:
        """下载文件用于处理
        
        Args:
            file_id: 文件ID
            local_path: 本地保存路径
            
        Returns:
            是否下载成功
        """
        return self.storage_manager.download_audio_file(file_id, local_path)
    
    def cleanup_temp_files(self, file_paths: List[str]):
        """清理临时文件
        
        Args:
            file_paths: 要清理的文件路径列表
        """
        for file_path in file_paths:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    logger.debug(f"清理临时文件: {file_path}")
            except Exception as e:
                logger.warning(f"清理临时文件失败 {file_path}: {e}")
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """获取处理统计信息
        
        Returns:
            处理统计信息
        """
        return self.storage_manager.get_storage_stats()
    
    def close(self):
        """关闭存储连接"""
        self.storage_manager.close()

class LegacyPipelineWrapper:
    """遗留Pipeline包装器
    
    包装现有的pipeline代码，使其能够使用新的存储系统
    """
    
    def __init__(self, config_path: str, legacy_pipeline):
        """初始化包装器
        
        Args:
            config_path: 存储配置文件路径
            legacy_pipeline: 现有的pipeline实例
        """
        self.adapter = PipelineStorageAdapter(config_path)
        self.legacy_pipeline = legacy_pipeline
        
        # 替换原有的结果存储
        if hasattr(legacy_pipeline, 'result_storage'):
            self.original_result_storage = legacy_pipeline.result_storage
            legacy_pipeline.result_storage = self
        
        logger.info("遗留Pipeline包装器初始化完成")
    
    def store_result(self, file_path: str, stage: str, success: bool, 
                    processing_time: float, error_msg: str = None, **kwargs):
        """存储结果（兼容原有接口）
        
        Args:
            file_path: 文件路径
            stage: 处理阶段
            success: 是否成功
            processing_time: 处理时间
            error_msg: 错误信息
            **kwargs: 其他参数
        """
        # 获取文件ID
        file_id = self.adapter.get_file_id(file_path)
        if not file_id:
            # 如果文件未注册，先注册
            file_id = self.adapter.register_input_file(file_path)
        
        # 保存阶段结果
        self.adapter.save_stage_result(
            file_id=file_id,
            stage_name=stage,
            success=success,
            processing_time=processing_time,
            error_message=error_msg,
            output_data=kwargs
        )
        
        # 如果是最后阶段，更新文件状态
        if stage in ['quality_assessment', 'vad_processing']:  # 假设这些是最后阶段
            if success:
                self.adapter.mark_file_completed(file_id)
            else:
                self.adapter.mark_file_failed(file_id)
    
    def print_summary(self):
        """打印处理摘要（兼容原有接口）"""
        stats = self.adapter.get_processing_stats()
        
        print("\n=== 处理摘要 ===")
        print(f"总文件数: {stats.get('total_files', 0)}")
        print(f"总大小: {stats.get('total_size', 0) / (1024*1024):.2f} MB")
        
        # 按类型统计
        by_type = stats.get('by_type', [])
        if by_type:
            print("\n按类型统计:")
            type_stats = {}
            for item in by_type:
                audio_type = item.get('type', 'unknown')
                size = item.get('size', 0)
                if audio_type in type_stats:
                    type_stats[audio_type] += size
                else:
                    type_stats[audio_type] = size
            
            for audio_type, total_size in type_stats.items():
                print(f"  {audio_type}: {total_size / (1024*1024):.2f} MB")
    
    def close(self):
        """关闭包装器"""
        self.adapter.close()

def integrate_with_existing_pipeline(pipeline_instance, config_path: str):
    """将现有pipeline与新存储系统集成
    
    Args:
        pipeline_instance: 现有的pipeline实例
        config_path: 存储配置文件路径
        
    Returns:
        包装后的pipeline实例
    """
    wrapper = LegacyPipelineWrapper(config_path, pipeline_instance)
    return wrapper

# 使用示例
if __name__ == '__main__':
    # 示例：如何集成现有pipeline
    
    # 假设有一个现有的pipeline类
    class ExistingPipeline:
        def __init__(self):
            self.result_storage = None
        
        def process_file(self, file_path: str):
            # 模拟处理过程
            import time
            start_time = time.time()
            
            # 模拟各个处理阶段
            stages = ['signal_filtering', 'source_separation', 'asr', 'quality_assessment']
            
            for stage in stages:
                # 模拟处理
                time.sleep(0.1)
                processing_time = time.time() - start_time
                
                # 存储结果
                if self.result_storage:
                    self.result_storage.store_result(
                        file_path=file_path,
                        stage=stage,
                        success=True,
                        processing_time=processing_time
                    )
    
    # 集成示例
    config_path = "../config/storage_config.yaml"
    
    # 创建原有pipeline
    original_pipeline = ExistingPipeline()
    
    # 集成新存储系统
    integrated_pipeline = integrate_with_existing_pipeline(
        original_pipeline, config_path
    )
    
    # 使用集成后的pipeline
    test_file = "test_audio.mp3"
    if os.path.exists(test_file):
        integrated_pipeline.process_file(test_file)
        integrated_pipeline.print_summary()
    
    # 关闭
    integrated_pipeline.close()