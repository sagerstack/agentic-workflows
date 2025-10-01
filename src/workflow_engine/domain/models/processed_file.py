"""
ProcessedFile value object for tracking files processed during workflow execution.

This module provides the ProcessedFile value object that supports iteration-based
naming conventions and file metadata tracking for the workflow engine.
"""

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, field_validator, model_validator, computed_field, ConfigDict

from ..exceptions import WorkflowDomainError, FileProcessingError, FileValidationError


class FileStatus(str, Enum):
    """Enumeration of possible file processing statuses."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class FileMetadata(BaseModel):
    """File metadata information including size, checksum, and timestamps."""

    file_size_bytes: int = Field(..., ge=0, description="File size in bytes")
    checksum_md5: str = Field(..., description="MD5 checksum of file content")
    checksum_sha256: Optional[str] = Field(None, description="SHA256 checksum of file content")
    created_at: datetime = Field(..., description="File creation timestamp")
    modified_at: datetime = Field(..., description="File last modified timestamp")
    accessed_at: Optional[datetime] = Field(None, description="File last accessed timestamp")
    mime_type: Optional[str] = Field(None, description="MIME type of the file")

    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
        frozen=True  # Value object immutability
    )

    @field_validator('checksum_md5')
    @classmethod
    def validate_md5_checksum(cls, v: str) -> str:
        """Validate MD5 checksum format."""
        if len(v) != 32 or not all(c in '0123456789abcdef' for c in v.lower()):
            raise ValueError("MD5 checksum must be 32 hexadecimal characters")
        return v.lower()

    @field_validator('checksum_sha256')
    @classmethod
    def validate_sha256_checksum(cls, v: Optional[str]) -> Optional[str]:
        """Validate SHA256 checksum format."""
        if v is None:
            return v
        if len(v) != 64 or not all(c in '0123456789abcdef' for c in v.lower()):
            raise ValueError("SHA256 checksum must be 64 hexadecimal characters")
        return v.lower()

    @classmethod
    def from_file_path(cls, file_path: Path) -> "FileMetadata":
        """
        Create FileMetadata from a file path by reading file system information.

        Args:
            file_path: Path to the file

        Returns:
            FileMetadata instance with populated information

        Raises:
            FileProcessingError: If file cannot be read or accessed
        """
        try:
            if not file_path.exists():
                raise FileProcessingError(f"File does not exist: {file_path}")

            stat = file_path.stat()

            # Calculate checksums
            md5_hash = hashlib.md5()
            sha256_hash = hashlib.sha256()

            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    md5_hash.update(chunk)
                    sha256_hash.update(chunk)

            # Determine MIME type (basic implementation)
            mime_type = None
            suffix = file_path.suffix.lower()
            mime_map = {
                '.md': 'text/markdown',
                '.txt': 'text/plain',
                '.json': 'application/json',
                '.py': 'text/x-python',
                '.yaml': 'text/yaml',
                '.yml': 'text/yaml',
                '.xml': 'text/xml',
                '.html': 'text/html',
                '.css': 'text/css',
                '.js': 'text/javascript'
            }
            mime_type = mime_map.get(suffix)

            return cls(
                file_size_bytes=stat.st_size,
                checksum_md5=md5_hash.hexdigest(),
                checksum_sha256=sha256_hash.hexdigest(),
                created_at=datetime.fromtimestamp(stat.st_ctime, tz=timezone.utc),
                modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                accessed_at=datetime.fromtimestamp(stat.st_atime, tz=timezone.utc),
                mime_type=mime_type
            )

        except (OSError, IOError) as e:
            raise FileProcessingError(f"Failed to read file metadata: {e}")


class ProcessedFile(BaseModel):
    """
    Value object representing a file processed during workflow execution.

    Supports iteration-based naming conventions:
    - Original: document.md
    - Iteration 1: document_1_processed.md
    - Iteration 2: document_2_processed.md
    - etc.

    This is a value object that encapsulates file processing state, metadata,
    and provides utilities for file naming and history tracking.
    """

    original_path: Path = Field(..., description="Original file path before processing")
    current_path: Path = Field(..., description="Current file path after processing")
    iteration: int = Field(..., ge=0, description="Processing iteration number (0 = original)")
    status: FileStatus = Field(default=FileStatus.PENDING, description="Current processing status")
    metadata: FileMetadata = Field(..., description="File metadata information")

    # Processing context
    workflow_execution_id: str = Field(..., description="ID of the workflow execution that processed this file")
    step_id: Optional[str] = Field(None, description="ID of the step that processed this file")
    processing_started_at: Optional[datetime] = Field(None, description="When processing started")
    processing_completed_at: Optional[datetime] = Field(None, description="When processing completed")

    # Error handling
    error_message: Optional[str] = Field(None, description="Error message if processing failed")

    # Parent file reference for tracking history
    parent_file_id: Optional[str] = Field(None, description="ID of the parent file in processing chain")

    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat(),
            Path: lambda v: str(v)
        },
        frozen=True,  # Value object immutability
        arbitrary_types_allowed=True
    )

    @computed_field
    @property
    def file_id(self) -> str:
        """Unique identifier for this file based on path and iteration."""
        return f"{self.original_path.stem}_{self.iteration}_{self.metadata.checksum_md5[:8]}"

    @computed_field
    @property
    def is_original(self) -> bool:
        """Check if this is the original file (iteration 0)."""
        return self.iteration == 0

    @computed_field
    @property
    def is_processed(self) -> bool:
        """Check if this file has been processed (iteration > 0)."""
        return self.iteration > 0

    @computed_field
    @property
    def processing_duration_seconds(self) -> Optional[float]:
        """Calculate processing duration in seconds."""
        if self.processing_started_at and self.processing_completed_at:
            return (self.processing_completed_at - self.processing_started_at).total_seconds()
        return None

    @field_validator('original_path', 'current_path')
    @classmethod
    def validate_paths(cls, v: Path) -> Path:
        """Ensure paths are absolute and properly formatted."""
        if not v.is_absolute():
            raise ValueError("File paths must be absolute")
        return v

    @model_validator(mode='after')
    def validate_current_path_naming(self) -> 'ProcessedFile':
        """Validate that current_path follows iteration naming convention."""
        if self.iteration == 0:
            # Original file should have same path
            if self.current_path != self.original_path:
                raise ValueError("Current path must match original path for iteration 0")
        else:
            # Processed file should follow naming convention
            expected_path = self.generate_processed_path(self.original_path, self.iteration)
            if self.current_path != expected_path:
                raise ValueError(f"Current path {self.current_path} does not match expected processed path {expected_path}")

        return self

    @classmethod
    def create_original(
        cls,
        file_path: Path,
        workflow_execution_id: str,
        step_id: Optional[str] = None
    ) -> "ProcessedFile":
        """
        Create a ProcessedFile instance for an original (unprocessed) file.

        Args:
            file_path: Path to the original file
            workflow_execution_id: ID of the workflow execution
            step_id: Optional step ID that will process this file

        Returns:
            ProcessedFile instance for the original file

        Raises:
            FileProcessingError: If file metadata cannot be read
        """
        metadata = FileMetadata.from_file_path(file_path)

        return cls(
            original_path=file_path,
            current_path=file_path,
            iteration=0,
            status=FileStatus.PENDING,
            metadata=metadata,
            workflow_execution_id=workflow_execution_id,
            step_id=step_id
        )

    @classmethod
    def create_processed(
        cls,
        parent_file: "ProcessedFile",
        processed_file_path: Path,
        step_id: str,
        status: FileStatus = FileStatus.COMPLETED
    ) -> "ProcessedFile":
        """
        Create a ProcessedFile instance for a processed file based on a parent file.

        Args:
            parent_file: The parent file that was processed
            processed_file_path: Path to the processed file
            step_id: ID of the step that processed the file
            status: Processing status

        Returns:
            ProcessedFile instance for the processed file

        Raises:
            FileProcessingError: If file metadata cannot be read
        """
        new_iteration = parent_file.iteration + 1
        metadata = FileMetadata.from_file_path(processed_file_path)

        return cls(
            original_path=parent_file.original_path,
            current_path=processed_file_path,
            iteration=new_iteration,
            status=status,
            metadata=metadata,
            workflow_execution_id=parent_file.workflow_execution_id,
            step_id=step_id,
            processing_completed_at=datetime.now(timezone.utc),
            parent_file_id=parent_file.file_id
        )

    @staticmethod
    def generate_processed_path(original_path: Path, iteration: int) -> Path:
        """
        Generate the file path for a processed file based on iteration.

        Args:
            original_path: Original file path
            iteration: Processing iteration number (must be > 0)

        Returns:
            Path for the processed file following naming convention

        Raises:
            ValueError: If iteration is not greater than 0
        """
        if iteration <= 0:
            raise ValueError("Iteration must be greater than 0 for processed files")

        stem = original_path.stem
        suffix = original_path.suffix
        parent = original_path.parent

        processed_name = f"{stem}_{iteration}_processed{suffix}"
        return parent / processed_name

    @staticmethod
    def parse_processed_filename(file_path: Path) -> tuple[str, int]:
        """
        Parse a processed filename to extract original stem and iteration number.

        Args:
            file_path: Path to the processed file

        Returns:
            Tuple of (original_stem, iteration_number)

        Raises:
            FileValidationError: If filename doesn't match processing pattern
        """
        filename = file_path.stem

        # Pattern: {original_stem}_{iteration}_processed
        if not filename.endswith('_processed'):
            raise FileValidationError(f"File {file_path.name} is not a processed file")

        # Remove '_processed' suffix
        base_name = filename[:-10]  # len('_processed') = 10

        # Split by '_' and take the last part as iteration
        parts = base_name.split('_')
        if len(parts) < 2:
            raise FileValidationError(f"Invalid processed filename format: {file_path.name}")

        try:
            iteration = int(parts[-1])
            original_stem = '_'.join(parts[:-1])
            return original_stem, iteration
        except ValueError:
            raise FileValidationError(f"Invalid iteration number in filename: {file_path.name}")

    def start_processing(self, step_id: str) -> "ProcessedFile":
        """
        Mark the file as starting processing.

        Args:
            step_id: ID of the step starting the processing

        Returns:
            New ProcessedFile instance with updated status
        """
        return self.model_copy(update={
            'status': FileStatus.PROCESSING,
            'step_id': step_id,
            'processing_started_at': datetime.now(timezone.utc),
            'error_message': None
        })

    def complete_processing(self, processed_file_path: Path) -> "ProcessedFile":
        """
        Mark the file processing as completed with the processed file path.

        Args:
            processed_file_path: Path to the completed processed file

        Returns:
            New ProcessedFile instance with updated status and path

        Raises:
            FileProcessingError: If processed file cannot be read
        """
        new_metadata = FileMetadata.from_file_path(processed_file_path)

        return self.model_copy(update={
            'current_path': processed_file_path,
            'status': FileStatus.COMPLETED,
            'metadata': new_metadata,
            'processing_completed_at': datetime.now(timezone.utc)
        })

    def fail_processing(self, error_message: str) -> "ProcessedFile":
        """
        Mark the file processing as failed with an error message.

        Args:
            error_message: Description of the processing failure

        Returns:
            New ProcessedFile instance with failed status
        """
        return self.model_copy(update={
            'status': FileStatus.FAILED,
            'error_message': error_message,
            'processing_completed_at': datetime.now(timezone.utc)
        })

    def archive(self) -> "ProcessedFile":
        """
        Mark the file as archived.

        Returns:
            New ProcessedFile instance with archived status
        """
        return self.model_copy(update={
            'status': FileStatus.ARCHIVED
        })

    def get_next_iteration_path(self) -> Path:
        """
        Get the file path for the next processing iteration.

        Returns:
            Path for the next iteration processed file
        """
        return self.generate_processed_path(self.original_path, self.iteration + 1)

    def is_same_processing_chain(self, other: "ProcessedFile") -> bool:
        """
        Check if another ProcessedFile belongs to the same processing chain.

        Args:
            other: Another ProcessedFile to compare

        Returns:
            True if files belong to the same processing chain
        """
        return (self.original_path == other.original_path and
                self.workflow_execution_id == other.workflow_execution_id)

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary representation for serialization.

        Returns:
            Dictionary representation of the ProcessedFile
        """
        return {
            'file_id': self.file_id,
            'original_path': str(self.original_path),
            'current_path': str(self.current_path),
            'iteration': self.iteration,
            'status': self.status.value,
            'metadata': self.metadata.model_dump(),
            'workflow_execution_id': self.workflow_execution_id,
            'step_id': self.step_id,
            'processing_started_at': self.processing_started_at.isoformat() if self.processing_started_at else None,
            'processing_completed_at': self.processing_completed_at.isoformat() if self.processing_completed_at else None,
            'processing_duration_seconds': self.processing_duration_seconds,
            'error_message': self.error_message,
            'parent_file_id': self.parent_file_id,
            'is_original': self.is_original,
            'is_processed': self.is_processed
        }


class FileProcessingChain(BaseModel):
    """
    Manages a chain of processed files for tracking file history and rollback scenarios.

    This class provides utilities for managing the complete processing history
    of a file through multiple iterations.
    """

    original_file: ProcessedFile = Field(..., description="The original file")
    processed_files: List[ProcessedFile] = Field(default_factory=list, description="List of processed files in chronological order")

    model_config = ConfigDict(frozen=True)

    @field_validator('processed_files')
    @classmethod
    def validate_processed_files_chain(cls, v: List[ProcessedFile], info) -> List[ProcessedFile]:
        """Validate that processed files form a proper chain."""
        if not v:
            return v

        original_file = info.data.get('original_file')
        if not original_file:
            return v

        # Check that all files belong to the same processing chain
        for processed_file in v:
            if not original_file.is_same_processing_chain(processed_file):
                raise ValueError("All processed files must belong to the same processing chain")

        # Check iteration sequence
        expected_iteration = 1
        for processed_file in v:
            if processed_file.iteration != expected_iteration:
                raise ValueError(f"Expected iteration {expected_iteration}, got {processed_file.iteration}")
            expected_iteration += 1

        return v

    @computed_field
    @property
    def current_file(self) -> ProcessedFile:
        """Get the current (latest) file in the processing chain."""
        return self.processed_files[-1] if self.processed_files else self.original_file

    @computed_field
    @property
    def total_iterations(self) -> int:
        """Get the total number of processing iterations."""
        return len(self.processed_files)

    @computed_field
    @property
    def chain_length(self) -> int:
        """Get the total length of the processing chain including original."""
        return len(self.processed_files) + 1

    def add_processed_file(self, processed_file: ProcessedFile) -> "FileProcessingChain":
        """
        Add a new processed file to the chain.

        Args:
            processed_file: The processed file to add

        Returns:
            New FileProcessingChain with the added file

        Raises:
            ValueError: If the file doesn't belong to this chain or iteration is invalid
        """
        if not self.original_file.is_same_processing_chain(processed_file):
            raise ValueError("Processed file must belong to the same processing chain")

        expected_iteration = len(self.processed_files) + 1
        if processed_file.iteration != expected_iteration:
            raise ValueError(f"Expected iteration {expected_iteration}, got {processed_file.iteration}")

        new_processed_files = self.processed_files + [processed_file]
        return self.model_copy(update={'processed_files': new_processed_files})

    def get_file_by_iteration(self, iteration: int) -> ProcessedFile:
        """
        Get a file by its iteration number.

        Args:
            iteration: The iteration number (0 = original)

        Returns:
            The ProcessedFile for the specified iteration

        Raises:
            ValueError: If iteration number is invalid
        """
        if iteration == 0:
            return self.original_file

        if iteration < 1 or iteration > len(self.processed_files):
            raise ValueError(f"Invalid iteration {iteration}. Valid range: 0-{len(self.processed_files)}")

        return self.processed_files[iteration - 1]

    def rollback_to_iteration(self, iteration: int) -> "FileProcessingChain":
        """
        Rollback the processing chain to a specific iteration.

        Args:
            iteration: The iteration to rollback to (0 = original)

        Returns:
            New FileProcessingChain rolled back to the specified iteration

        Raises:
            ValueError: If iteration number is invalid
        """
        if iteration < 0 or iteration > len(self.processed_files):
            raise ValueError(f"Invalid iteration {iteration}. Valid range: 0-{len(self.processed_files)}")

        if iteration == 0:
            # Rollback to original
            return self.model_copy(update={'processed_files': []})

        # Keep only files up to the specified iteration
        new_processed_files = self.processed_files[:iteration]
        return self.model_copy(update={'processed_files': new_processed_files})

    def get_processing_history(self) -> List[Dict[str, Any]]:
        """
        Get the complete processing history as a list of dictionaries.

        Returns:
            List of dictionaries representing each file in the processing chain
        """
        history = [self.original_file.to_dict()]
        history.extend([f.to_dict() for f in self.processed_files])
        return history

    def archive_entire_chain(self) -> "FileProcessingChain":
        """
        Archive all files in the processing chain.

        Returns:
            New FileProcessingChain with all files archived
        """
        archived_original = self.original_file.archive()
        archived_processed = [f.archive() for f in self.processed_files]

        return self.model_copy(update={
            'original_file': archived_original,
            'processed_files': archived_processed
        })