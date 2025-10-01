"""
FileProcessingService domain service for managing file processing chains.

This service encapsulates the business logic for handling file processing across
workflow iterations with iteration-based naming strategy, file discovery with glob
patterns, processing chain management, archiving, and integration with the workflow
execution system.

The service is stateless and operates purely on domain objects, making decisions
based on business rules while maintaining consistency with domain model constraints.
"""

import glob
import shutil
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set, Union
from enum import Enum
from pydantic import BaseModel, Field, field_validator, ConfigDict

from ..models.processed_file import (
    ProcessedFile, FileProcessingChain, FileStatus, FileMetadata
)
from ..models.execution_context import WorkflowExecutionContext
from ..models.step import Step
from ..exceptions import FileProcessingError, FileValidationError, WorkflowDomainError


class ArchiveStrategy(str, Enum):
    """Strategy for handling file archiving."""

    TIMESTAMP = "timestamp"
    INCREMENT = "increment"
    OVERWRITE = "overwrite"


class NamingConflictStrategy(str, Enum):
    """Strategy for handling naming conflicts."""

    TIMESTAMP = "timestamp"
    INCREMENT = "increment"
    ERROR = "error"


class ConflictResolutionStrategy(str, Enum):
    """Strategies for resolving file naming conflicts."""

    INCREMENT = "increment"
    TIMESTAMP = "timestamp"
    ERROR = "error"
    OVERWRITE = "overwrite"


class FileDiscoveryConfig(BaseModel):
    """Configuration for file discovery operations."""

    search_directories: List[str] = Field(..., description="Directories to search for files")
    patterns: List[str] = Field(..., description="Glob patterns to match files")
    include_subdirectories: bool = Field(default=True, description="Whether to search subdirectories")
    exclude_processed_files: bool = Field(default=True, description="Whether to exclude already processed files")
    use_fallback_directories: bool = Field(default=True, description="Whether to use fallback directories if primary fails")
    max_files: Optional[int] = Field(default=None, description="Maximum number of files to discover")

    model_config = ConfigDict(frozen=True)

    @field_validator('search_directories')
    @classmethod
    def validate_search_directories(cls, v: List[str]) -> List[str]:
        """Validate that search directories are provided."""
        if not v:
            raise ValueError("At least one search directory must be provided")
        return v

    @field_validator('patterns')
    @classmethod
    def validate_patterns(cls, v: List[str]) -> List[str]:
        """Validate that patterns are provided."""
        if not v:
            raise ValueError("At least one pattern must be provided")
        return v


class FileProcessingConfig(BaseModel):
    """Configuration for file processing operations."""

    max_chain_length: int = Field(default=10, gt=0, description="Maximum number of iterations in a processing chain")
    preserve_original: bool = Field(default=True, description="Whether to preserve original files")
    conflict_resolution: ConflictResolutionStrategy = Field(default=ConflictResolutionStrategy.INCREMENT, description="Strategy for resolving naming conflicts")
    max_file_size_mb: float = Field(default=100.0, gt=0, description="Maximum file size in MB")
    max_concurrent_files: int = Field(default=5, gt=0, description="Maximum number of files to process concurrently")
    backup_before_processing: bool = Field(default=False, description="Whether to backup files before processing")

    model_config = ConfigDict(frozen=True)


class ArchiveConfig(BaseModel):
    """Configuration for file archiving operations."""

    archive_directory: str = Field(..., description="Directory to archive files to")
    archive_pattern: str = Field(default="{filename}", description="Pattern for archived file names")
    preserve_structure: bool = Field(default=True, description="Whether to preserve directory structure")
    include_metadata: bool = Field(default=True, description="Whether to include metadata files")
    cleanup_after_archive: bool = Field(default=False, description="Whether to delete original files after archiving")
    compression_enabled: bool = Field(default=False, description="Whether to compress archived files")

    model_config = ConfigDict(frozen=True)


class ProcessingChainResult(BaseModel):
    """Result of processing a file in a chain."""

    success: bool = Field(..., description="Whether processing was successful")
    processed_file: Optional[ProcessedFile] = Field(None, description="The processed file")
    error_message: Optional[str] = Field(None, description="Error message if processing failed")
    processing_duration_seconds: float = Field(..., description="Time taken for processing")
    original_file_size: int = Field(..., description="Size of original file in bytes")
    processed_file_size: Optional[int] = Field(None, description="Size of processed file in bytes")

    model_config = ConfigDict(arbitrary_types_allowed=True)


class ProcessingConflictError(FileProcessingError):
    """Raised when a file processing conflict occurs and cannot be resolved."""
    pass


class FileDiscoveryResult(BaseModel):
    """Result of file discovery operation."""

    discovered_files: List[Path] = Field(default_factory=list, description="List of discovered files")
    total_files_found: int = Field(..., description="Total number of files found")
    search_directories_used: List[str] = Field(default_factory=list, description="Directories that were searched")
    fallback_directories_used: List[str] = Field(default_factory=list, description="Fallback directories that were used")
    excluded_files: List[Path] = Field(default_factory=list, description="Files that were excluded")
    discovery_duration_seconds: float = Field(..., description="Time taken for discovery")

    model_config = ConfigDict(arbitrary_types_allowed=True)


class FileProcessingOptions(BaseModel):
    """Options for file processing operations."""

    max_file_size_mb: float = Field(default=100.0, gt=0, description="Maximum file size in MB")
    allowed_extensions: List[str] = Field(default_factory=list, description="Allowed file extensions")
    create_backup: bool = Field(default=True, description="Whether to create backup files")
    archive_strategy: ArchiveStrategy = Field(default=ArchiveStrategy.TIMESTAMP, description="Strategy for archiving")
    naming_conflict_strategy: NamingConflictStrategy = Field(default=NamingConflictStrategy.TIMESTAMP, description="Strategy for handling naming conflicts")
    preserve_timestamps: bool = Field(default=True, description="Whether to preserve original timestamps")

    @field_validator('allowed_extensions')
    @classmethod
    def validate_extensions(cls, v: List[str]) -> List[str]:
        """Ensure extensions start with dot."""
        validated = []
        for ext in v:
            if not ext.startswith('.'):
                ext = f'.{ext}'
            validated.append(ext.lower())
        return validated


class FileProcessingValidationResult(BaseModel):
    """Result of file processing validation."""

    is_valid: bool = Field(..., description="Whether validation passed")
    validation_errors: List[str] = Field(default_factory=list, description="List of validation errors")
    warnings: List[str] = Field(default_factory=list, description="List of validation warnings")


class FileProcessingChainResult(BaseModel):
    """Result of processing an entire file chain."""

    chain: FileProcessingChain = Field(..., description="The processing chain")
    success: bool = Field(..., description="Whether processing was successful")
    error_message: Optional[str] = Field(None, description="Error message if processing failed")
    processing_duration_seconds: float = Field(..., description="Total processing duration")
    artifacts_created: List[Path] = Field(default_factory=list, description="Artifacts created during processing")

    model_config = {"arbitrary_types_allowed": True}


class ProcessingHistory(BaseModel):
    """Complete processing history for a file."""

    original_file_path: Path = Field(..., description="Original file path")
    current_iteration: int = Field(..., description="Current iteration number")
    total_iterations: int = Field(..., description="Total number of processing iterations")
    iterations: List[Dict[str, Any]] = Field(..., description="List of iteration details")
    total_processing_time_seconds: float = Field(..., description="Total time spent processing")

    model_config = {"arbitrary_types_allowed": True}


class FileProcessingService:
    """
    Domain service for managing file processing chains with iteration-based naming.

    This service encapsulates the complex business logic for:
    - File discovery with glob patterns and directory searching
    - Iteration-based naming strategy (*_processed.md format)
    - Processing chain management and validation
    - File archiving and cleanup operations
    - Integration with ProcessedFile and WorkflowExecutionContext
    - Error handling and business rule enforcement

    Key responsibilities:
    - File discovery and validation according to step patterns
    - Generation and management of iteration-based file names
    - Processing chain lifecycle management
    - File archiving with configurable strategies
    - Conflict resolution for file naming
    - Integration with domain events through WorkflowExecutionContext
    """

    def __init__(self) -> None:
        """Initialize the file processing service."""
        # Service is stateless - no instance variables needed
        pass

    def discover_files(self, config: FileDiscoveryConfig) -> FileDiscoveryResult:
        """
        Discover files matching the specified patterns and configuration.

        Args:
            config: File discovery configuration

        Returns:
            FileDiscoveryResult with discovered files and metadata

        Raises:
            FileProcessingError: If discovery fails or no valid directories found
        """
        start_time = datetime.now(timezone.utc)
        discovered_files: List[Path] = []
        search_directories_used: List[str] = []
        fallback_directories_used: List[str] = []
        excluded_files: List[Path] = []

        for i, directory_str in enumerate(config.search_directories):
            directory = Path(directory_str)

            if not directory.exists():
                if config.use_fallback_directories:
                    continue  # Try next directory
                else:
                    raise FileProcessingError(f"Search directory does not exist: {directory}")

            search_directories_used.append(directory_str)

            # Mark directories as fallback if they're not the first directory in the original config
            if i > 0 and config.use_fallback_directories:
                fallback_directories_used.append(directory_str)

            # Discover files using patterns
            for pattern in config.patterns:
                if config.include_subdirectories:
                    pattern_path = directory / "**" / pattern
                    files = glob.glob(str(pattern_path), recursive=True)
                else:
                    pattern_path = directory / pattern
                    files = glob.glob(str(pattern_path))

                for file_path_str in files:
                    file_path = Path(file_path_str)

                    # Skip if not a file
                    if not file_path.is_file():
                        continue

                    # Exclude processed files if requested
                    if config.exclude_processed_files and self._is_processed_file(file_path):
                        excluded_files.append(file_path)
                        continue

                    discovered_files.append(file_path)

                    # Check max files limit
                    if config.max_files and len(discovered_files) >= config.max_files:
                        break

                if config.max_files and len(discovered_files) >= config.max_files:
                    break

            if config.max_files and len(discovered_files) >= config.max_files:
                break

        # Check if any valid directories were found
        if not search_directories_used:
            raise FileProcessingError("No valid search directories found")

        # Remove duplicates while preserving order
        unique_files = []
        seen = set()
        for file_path in discovered_files:
            if file_path not in seen:
                unique_files.append(file_path)
                seen.add(file_path)

        discovery_duration = (datetime.now(timezone.utc) - start_time).total_seconds()

        return FileDiscoveryResult(
            discovered_files=unique_files,
            total_files_found=len(unique_files),
            search_directories_used=search_directories_used,
            fallback_directories_used=fallback_directories_used,
            excluded_files=excluded_files,
            discovery_duration_seconds=discovery_duration
        )

    def discover_files_legacy(
        self,
        base_directory: Path,
        patterns: List[str],
        recursive: bool = True,
        follow_symlinks: bool = False
    ) -> FileDiscoveryResult:
        """
        Discover files matching glob patterns in the specified directory.

        Args:
            base_directory: Directory to search for files
            patterns: List of glob patterns to match (e.g., ["*.md", "**/*.txt"])
            recursive: Whether to search recursively
            follow_symlinks: Whether to follow symbolic links

        Returns:
            FileDiscoveryResult with discovered files and metadata

        Raises:
            FileProcessingError: If directory doesn't exist or is inaccessible
        """
        if not base_directory.exists():
            raise FileProcessingError(f"Directory does not exist: {base_directory}")

        if not base_directory.is_dir():
            raise FileProcessingError(f"Path is not a directory: {base_directory}")

        discovered_files: Set[Path] = set()
        skipped_files = []

        for pattern in patterns:
            try:
                # Convert pattern to be relative to base directory
                search_pattern = str(base_directory / pattern)

                # Use recursive glob only if pattern explicitly includes ** or recursive is True and pattern would benefit
                use_recursive = recursive and ('**' in pattern or pattern.startswith('**/'))
                matches = glob.glob(search_pattern, recursive=use_recursive)

                for match in matches:
                    file_path = Path(match)
                    if file_path.is_file():
                        # Check if it's a symlink and we're not following them
                        if file_path.is_symlink() and not follow_symlinks:
                            skipped_files.append({
                                "file": str(file_path),
                                "reason": "symlink_skipped",
                                "pattern": pattern
                            })
                            continue

                        discovered_files.add(file_path)
                    else:
                        skipped_files.append({
                            "file": str(file_path),
                            "reason": "not_a_file",
                            "pattern": pattern
                        })

            except Exception as e:
                skipped_files.append({
                    "pattern": pattern,
                    "reason": f"pattern_error: {str(e)}"
                })

        # Sort files for consistent ordering
        sorted_files = sorted(discovered_files)

        return FileDiscoveryResult(
            discovered_files=sorted_files,
            total_files=len(sorted_files),
            patterns_used=patterns,
            base_directory=base_directory,
            skipped_files=skipped_files
        )

    def generate_processed_filename(self, original_path: Path, iteration: int) -> Path:
        """
        Generate processed filename following iteration-based naming convention.

        Args:
            original_path: Original file path
            iteration: Processing iteration number (must be > 0)

        Returns:
            Path for the processed file (e.g., document_1_processed.md)

        Raises:
            ValueError: If iteration is not greater than 0
        """
        if iteration <= 0:
            raise ValueError("Iteration must be greater than 0 for processed files")

        return ProcessedFile.generate_processed_path(original_path, iteration)

    def generate_next_iteration_path(self, original_path: Path, iteration: int) -> Path:
        """
        Generate the file path for the next processing iteration.

        Args:
            original_path: Path to the original file
            iteration: Iteration number (must be > 0)

        Returns:
            Path for the processed file following naming convention

        Raises:
            ValueError: If iteration is not greater than 0
        """
        return self.generate_processed_filename(original_path, iteration)

    def validate_file_content(self, file_path: Path) -> None:
        """
        Validates the content of a file.

        Args:
            file_path: Path to the file to validate.

        Raises:
            FileValidationError: If the file content is invalid.
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            # Check for non-printable characters (excluding whitespace)
            for char in content:
                if not char.isprintable() and not char.isspace():
                    raise FileValidationError(f"File contains non-printable characters: {file_path}")
        except UnicodeDecodeError:
            raise FileValidationError(f"File is not a valid UTF-8 text file: {file_path}")
        except Exception as e:
            raise FileValidationError(f"Could not validate file content for {file_path}: {e}")

    def to_debug_string(self) -> str:
        """Returns a debug string representation of the service state."""
        return f"FileProcessingService(patterns={self.pattern_manager}, total_processed={len(self._processed_files)})"

    def get_processing_chain_files(self, original_path: Path) -> List[Path]:
        """
        Get all files in a processing chain, ordered from original to latest iteration.

        Args:
            original_path: Path to the original file

        Returns:
            List of files in the processing chain
        """
        chain_files = []

        if original_path.exists():
            chain_files.append(original_path)

        # Find all processed iterations
        parent_dir = original_path.parent
        stem = original_path.stem
        suffix = original_path.suffix

        pattern = f"{stem}_*_processed{suffix}"
        processed_files = list(parent_dir.glob(pattern))

        # Sort by iteration number
        iteration_files = []
        for processed_file in processed_files:
            try:
                _, iteration = ProcessedFile.parse_processed_filename(processed_file)
                iteration_files.append((iteration, processed_file))
            except FileValidationError:
                continue

        # Sort by iteration and add to chain
        iteration_files.sort(key=lambda x: x[0])
        chain_files.extend([file_path for _, file_path in iteration_files])

        return chain_files

    def resolve_naming_conflict(
        self,
        original_path: Path,
        iteration: int,
        config: FileProcessingConfig
    ) -> Path:
        """
        Resolve naming conflicts for processed files.

        Args:
            original_path: Path to the original file
            iteration: Iteration number
            config: Processing configuration

        Returns:
            Resolved file path

        Raises:
            ProcessingConflictError: If conflict cannot be resolved
        """
        proposed_path = self.generate_next_iteration_path(original_path, iteration)

        if not proposed_path.exists():
            return proposed_path

        if config.conflict_resolution == ConflictResolutionStrategy.ERROR:
            raise ProcessingConflictError(f"File already exists: {proposed_path}")

        elif config.conflict_resolution == ConflictResolutionStrategy.OVERWRITE:
            return proposed_path

        elif config.conflict_resolution == ConflictResolutionStrategy.INCREMENT:
            counter = 1
            while True:
                stem = proposed_path.stem
                suffix = proposed_path.suffix
                parent = proposed_path.parent
                new_name = f"{stem}_{counter}{suffix}"
                new_path = parent / new_name

                if not new_path.exists():
                    return new_path

                counter += 1
                if counter > 1000:  # Safety limit
                    raise ProcessingConflictError("Unable to resolve naming conflict after 1000 attempts")

        elif config.conflict_resolution == ConflictResolutionStrategy.TIMESTAMP:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            stem = proposed_path.stem
            suffix = proposed_path.suffix
            parent = proposed_path.parent
            new_name = f"{stem}_{timestamp}{suffix}"
            return parent / new_name

        else:
            raise ProcessingConflictError(f"Unknown conflict resolution strategy: {config.conflict_resolution}")

    def parse_processed_filename(self, file_path: Path) -> Tuple[str, int]:
        """
        Parse a processed filename to extract original stem and iteration number.

        Args:
            file_path: Path to the processed file

        Returns:
            Tuple of (original_stem, iteration_number)

        Raises:
            FileValidationError: If filename doesn't match processing pattern
        """
        return ProcessedFile.parse_processed_filename(file_path)

    def create_processing_chain(
        self,
        original_file_path: Path,
        context: WorkflowExecutionContext,
        step_id: str
    ) -> FileProcessingChain:
        """
        Create a new processing chain for an original file.

        Args:
            original_file_path: Path to the original file
            context: Workflow execution context
            step_id: ID of the step that will process this file

        Returns:
            FileProcessingChain with the original file

        Raises:
            FileProcessingError: If file cannot be accessed or read
        """
        if not original_file_path.exists():
            raise FileProcessingError(f"File does not exist: {original_file_path}")

        original_file = ProcessedFile.create_original(
            file_path=original_file_path,
            workflow_execution_id=context.execution_id,
            step_id=step_id
        )

        return FileProcessingChain(
            original_file=original_file,
            processed_files=[]
        )

    def process_to_next_iteration(
        self,
        chain: FileProcessingChain,
        processed_file_path: Path,
        step_id: str,
        status: FileStatus = FileStatus.COMPLETED
    ) -> FileProcessingChain:
        """
        Process a file to the next iteration in the chain.

        Args:
            chain: Current processing chain
            processed_file_path: Path to the newly processed file
            step_id: ID of the step that processed the file
            status: Status of the processed file

        Returns:
            Updated FileProcessingChain with the new processed file

        Raises:
            FileProcessingError: If processed file cannot be read
        """
        if not processed_file_path.exists():
            raise FileProcessingError(f"Processed file does not exist: {processed_file_path}")

        # Get the current file (latest in chain)
        current_file = chain.current_file

        # Create the new processed file
        processed_file = ProcessedFile.create_processed(
            parent_file=current_file,
            processed_file_path=processed_file_path,
            step_id=step_id,
            status=status
        )

        # Add to chain
        return chain.add_processed_file(processed_file)

    def create_processing_chain_from_files(
        self,
        chain_files: List[Path],
        workflow_execution_id: str
    ) -> FileProcessingChain:
        """
        Create a FileProcessingChain from a list of files.

        Args:
            chain_files: List of files in the processing chain (ordered)
            workflow_execution_id: ID of the workflow execution

        Returns:
            FileProcessingChain instance

        Raises:
            FileProcessingError: If chain cannot be constructed
        """
        if not chain_files:
            raise FileProcessingError("Cannot create processing chain from empty file list")

        # First file should be the original
        original_path = chain_files[0]
        if not original_path.exists():
            raise FileProcessingError(f"Original file does not exist: {original_path}")

        # Create original processed file
        original_file = ProcessedFile.create_original(
            original_path, workflow_execution_id
        )

        # Create processed files for remaining chain files
        processed_files = []
        for i, file_path in enumerate(chain_files[1:], 1):
            if not file_path.exists():
                raise FileProcessingError(f"Chain file does not exist: {file_path}")

            # Validate that this is a properly named processed file
            try:
                _, iteration = ProcessedFile.parse_processed_filename(file_path)
                if iteration != i:
                    raise FileProcessingError(f"Invalid iteration sequence. Expected {i}, got {iteration}")
            except FileValidationError as e:
                raise FileProcessingError(f"Invalid processed file in chain: {e}")

            # Create processed file instance
            processed_file = ProcessedFile.create_processed(
                original_file if i == 1 else processed_files[-1],
                file_path,
                step_id="",  # Will be set by actual processing
                status=FileStatus.COMPLETED
            )
            processed_files.append(processed_file)

        return FileProcessingChain(
            original_file=original_file,
            processed_files=processed_files
        )

    def reconstruct_processing_chain(
        self,
        original_path: Path,
        workflow_execution_id: str
    ) -> FileProcessingChain:
        """
        Reconstruct a processing chain from files on disk.

        Args:
            original_path: Path to the original file
            workflow_execution_id: ID of the workflow execution

        Returns:
            Reconstructed FileProcessingChain

        Raises:
            FileProcessingError: If chain cannot be reconstructed
        """
        chain_files = self.get_processing_chain_files(original_path)
        return self.create_processing_chain_from_files(chain_files, workflow_execution_id)

    def process_file_in_chain(
        self,
        processed_file: ProcessedFile,
        execution_context: WorkflowExecutionContext,
        step_id: str,
        config: Optional[FileProcessingConfig] = None
    ) -> ProcessingChainResult:
        """
        Process a file and create the next iteration in the processing chain.

        Args:
            processed_file: The file to process
            execution_context: Workflow execution context
            step_id: ID of the step performing the processing
            config: Optional processing configuration

        Returns:
            ProcessingChainResult with the new processed file

        Raises:
            FileProcessingError: If processing fails
        """
        if config is None:
            config = FileProcessingConfig()

        start_time = datetime.now(timezone.utc)

        try:
            # Validate file size
            self.validate_file_size(processed_file.current_path, config)

            # Check chain length limits
            next_iteration = processed_file.iteration + 1
            if next_iteration > config.max_chain_length:
                raise FileProcessingError(f"Maximum chain length ({config.max_chain_length}) exceeded")

            # Generate next iteration path
            next_path = self.resolve_naming_conflict(
                processed_file.original_path, next_iteration, config
            )

            # Create backup if requested
            if config.backup_before_processing:
                self._create_backup(processed_file.current_path)

            # Simulate file processing (this would be replaced with actual processing logic)
            processed_content = self._simulate_file_processing(processed_file.current_path, step_id)

            # Write processed content
            self._atomic_write_file(next_path, processed_content)

            # Create new processed file
            new_processed_file = ProcessedFile.create_processed(
                processed_file,
                next_path,
                step_id,
                FileStatus.COMPLETED
            )

            processing_duration = (datetime.now(timezone.utc) - start_time).total_seconds()

            return ProcessingChainResult(
                success=True,
                processed_file=new_processed_file,
                processing_duration_seconds=processing_duration,
                original_file_size=processed_file.current_path.stat().st_size,
                processed_file_size=next_path.stat().st_size
            )

        except Exception as e:
            processing_duration = (datetime.now(timezone.utc) - start_time).total_seconds()

            return ProcessingChainResult(
                success=False,
                error_message=str(e),
                processing_duration_seconds=processing_duration,
                original_file_size=processed_file.current_path.stat().st_size if processed_file.current_path.exists() else 0
            )

    def process_file_chain(
        self,
        original_path: Path,
        execution_context: WorkflowExecutionContext,
        step_id: str,
        config: Optional[FileProcessingConfig] = None
    ) -> FileProcessingChain:
        """
        Process a complete file chain, potentially multiple iterations.

        Args:
            original_path: Path to the original file
            execution_context: Workflow execution context
            step_id: ID of the step performing the processing
            config: Optional processing configuration

        Returns:
            FileProcessingChain with all processed files

        Raises:
            FileProcessingError: If processing fails
        """
        if config is None:
            config = FileProcessingConfig()

        # Create or reconstruct existing chain
        try:
            chain = self.reconstruct_processing_chain(original_path, execution_context.execution_id)
            current_file = chain.current_file
        except FileProcessingError:
            # Create new chain
            original_file = ProcessedFile.create_original(
                original_path, execution_context.execution_id, step_id
            )
            chain = FileProcessingChain(original_file=original_file, processed_files=[])
            current_file = original_file

        # Process additional iterations as needed
        # This is a simplified example - actual logic would depend on business rules
        if len(chain.processed_files) < config.max_chain_length:
            result = self.process_file_in_chain(current_file, execution_context, step_id, config)
            if result.success and result.processed_file:
                chain = chain.add_processed_file(result.processed_file)

        return chain

    def process_multiple_files(
        self,
        files: List[Path],
        execution_context: WorkflowExecutionContext,
        step_id: str,
        config: Optional[FileProcessingConfig] = None
    ) -> List[ProcessingChainResult]:
        """
        Process multiple files, respecting concurrency limits.

        Args:
            files: List of files to process
            execution_context: Workflow execution context
            step_id: ID of the step performing the processing
            config: Optional processing configuration

        Returns:
            List of ProcessingChainResult for each file

        Raises:
            FileProcessingError: If processing fails
        """
        if config is None:
            config = FileProcessingConfig()

        results = []

        # Process files in batches based on concurrency limit
        for i in range(0, len(files), config.max_concurrent_files):
            batch = files[i:i + config.max_concurrent_files]

            for file_path in batch:
                try:
                    # Create original processed file
                    original_file = ProcessedFile.create_original(
                        file_path, execution_context.execution_id, step_id
                    )

                    # Process the file
                    result = self.process_file_in_chain(
                        original_file, execution_context, step_id, config
                    )
                    results.append(result)

                except Exception as e:
                    # Create failed result
                    result = ProcessingChainResult(
                        success=False,
                        error_message=str(e),
                        processing_duration_seconds=0.0,
                        original_file_size=file_path.stat().st_size if file_path.exists() else 0
                    )
                    results.append(result)

        return results

    def archive_files(
        self,
        files: List[Path],
        config: ArchiveConfig
    ) -> List[Path]:
        """
        Archive files according to the specified configuration.

        Args:
            files: List of files to archive
            config: Archive configuration

        Returns:
            List of archived file paths

        Raises:
            FileProcessingError: If archiving fails
        """
        archive_dir = Path(config.archive_directory)

        try:
            archive_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise FileProcessingError(f"Failed to create archive directory: {e}")

        archived_files = []

        for file_path in files:
            if not file_path.exists():
                continue

            # Generate archive file name
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            archive_name = config.archive_pattern.format(
                filename=file_path.name,
                timestamp=timestamp,
                stem=file_path.stem,
                suffix=file_path.suffix
            )

            if config.preserve_structure:
                # Preserve relative directory structure
                relative_path = file_path.relative_to(file_path.anchor) if file_path.is_absolute() else file_path
                archive_path = archive_dir / relative_path.parent / archive_name
                archive_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                archive_path = archive_dir / archive_name

            try:
                # Copy file to archive
                shutil.copy2(file_path, archive_path)
                archived_files.append(archive_path)

                # Create metadata file if requested
                if config.include_metadata:
                    metadata_path = archive_path.with_suffix(archive_path.suffix + ".metadata.json")
                    metadata = self._create_file_metadata(file_path)
                    self._atomic_write_file(metadata_path, json.dumps(metadata, indent=2))

                # Clean up original if requested
                if config.cleanup_after_archive:
                    file_path.unlink()

            except (OSError, IOError) as e:
                raise FileProcessingError(f"Failed to archive file {file_path}: {e}")

        return archived_files

    def archive_processing_chain(
        self,
        chain: FileProcessingChain,
        config: ArchiveConfig
    ) -> List[Path]:
        """
        Archive an entire processing chain.

        Args:
            chain: Processing chain to archive
            config: Archive configuration

        Returns:
            List of archived file paths

        Raises:
            FileProcessingError: If archiving fails
        """
        files_to_archive = [chain.original_file.current_path]
        files_to_archive.extend([pf.current_path for pf in chain.processed_files])

        return self.archive_files(files_to_archive, config)

    def validate_file_against_step(self, file_path: Path, step: Step) -> bool:
        """
        Validate that a file matches the step's file pattern requirements.

        Args:
            file_path: Path to the file to validate
            step: Step configuration to validate against

        Returns:
            True if file is valid for the step
        """
        if not step.file_patterns:
            return True  # No patterns specified, accept all files

        for pattern in step.file_patterns:
            if file_path.match(pattern):
                return True

        return False

    def validate_file_size(self, file_path: Path, config: FileProcessingConfig) -> None:
        """
        Validate that a file does not exceed size limits.

        Args:
            file_path: Path to the file to validate
            config: Processing configuration with size limits

        Raises:
            FileProcessingError: If file exceeds size limit
        """
        if not file_path.exists():
            raise FileProcessingError(f"File does not exist: {file_path}")

        file_size_bytes = file_path.stat().st_size
        max_size_bytes = config.max_file_size_mb * 1024 * 1024

        if file_size_bytes > max_size_bytes:
            raise FileProcessingError(
                f"File {file_path} size ({file_size_bytes} bytes) exceeds maximum size "
                f"({config.max_file_size_mb} MB)"
            )

    def validate_processing_config(self, config: FileProcessingConfig) -> bool:
        """
        Validate that a processing configuration is valid.

        Args:
            config: Processing configuration to validate

        Returns:
            True if configuration is valid

        Raises:
            ValueError: If configuration is invalid
        """
        if config.max_chain_length <= 0:
            raise ValueError("max_chain_length must be greater than 0")

        if config.max_file_size_mb <= 0:
            raise ValueError("max_file_size_mb must be greater than 0")

        if config.max_concurrent_files <= 0:
            raise ValueError("max_concurrent_files must be greater than 0")

        return True

    def _is_processed_file(self, file_path: Path) -> bool:
        """Check if a file is a processed file based on naming convention."""
        try:
            ProcessedFile.parse_processed_filename(file_path)
            return True
        except FileValidationError:
            return False

    def _simulate_file_processing(self, file_path: Path, step_id: str) -> str:
        """
        Simulate file processing for testing purposes.
        In actual implementation, this would invoke the appropriate processing logic.
        """
        original_content = file_path.read_text()
        return f"# Processed by {step_id}\n\n{original_content}\n\n<!-- Processed at {datetime.now(timezone.utc).isoformat()} -->"

    def _create_backup(self, file_path: Path) -> Path:
        """Create a backup of a file before processing."""
        backup_path = file_path.with_suffix(file_path.suffix + ".backup")
        shutil.copy2(file_path, backup_path)
        return backup_path

    def _create_file_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Create metadata dictionary for a file."""
        stat = file_path.stat()
        return {
            "file_path": str(file_path),
            "file_name": file_path.name,
            "file_size_bytes": stat.st_size,
            "created_at": datetime.fromtimestamp(stat.st_ctime, timezone.utc).isoformat(),
            "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            "archived_at": datetime.now(timezone.utc).isoformat(),
        }

    def find_latest_iteration_legacy(
        self,
        original_file_path: Path,
        search_directory: Optional[Path] = None
    ) -> Tuple[Path, int]:
        """
        Find the latest iteration of a file in the specified directory.

        Args:
            original_file_path: Original file path
            search_directory: Directory to search (defaults to original file's directory)

        Returns:
            Tuple of (latest_file_path, iteration_number)
        """
        if search_directory is None:
            search_directory = original_file_path.parent

        original_stem = original_file_path.stem
        original_suffix = original_file_path.suffix

        # Find all processed files for this original
        pattern = f"{original_stem}_*_processed{original_suffix}"
        processed_files = list(search_directory.glob(pattern))

        max_iteration = 0
        latest_file = original_file_path

        for processed_file in processed_files:
            try:
                _, iteration = self.parse_processed_filename(processed_file)
                if iteration > max_iteration:
                    max_iteration = iteration
                    latest_file = processed_file
            except FileValidationError:
                # Skip files that don't match the expected pattern
                continue

        return latest_file, max_iteration

    def archive_file(
        self,
        file_path: Path,
        archive_directory: Path,
        strategy: ArchiveStrategy = ArchiveStrategy.TIMESTAMP
    ) -> Path:
        """
        Archive a file using the specified strategy.

        Args:
            file_path: File to archive
            archive_directory: Directory to archive to
            strategy: Archiving strategy to use

        Returns:
            Path to the archived file

        Raises:
            FileProcessingError: If archiving fails
        """
        if not file_path.exists():
            raise FileProcessingError(f"File to archive does not exist: {file_path}")

        # Ensure archive directory exists
        archive_directory.mkdir(parents=True, exist_ok=True)

        # Determine archive filename based on strategy
        if strategy == ArchiveStrategy.TIMESTAMP:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")[:-3]
            archive_name = f"{file_path.stem}_{timestamp}{file_path.suffix}"
        elif strategy == ArchiveStrategy.INCREMENT:
            archive_name = self._get_incremented_filename(file_path.name, archive_directory)
        else:  # OVERWRITE
            archive_name = file_path.name

        archive_path = archive_directory / archive_name

        try:
            # Move the file to archive
            shutil.move(str(file_path), str(archive_path))
            return archive_path
        except Exception as e:
            raise FileProcessingError(f"Failed to archive file {file_path}: {str(e)}")

    def _get_incremented_filename(self, base_name: str, directory: Path) -> str:
        """Get an incremented filename that doesn't conflict with existing files."""
        path = Path(base_name)
        stem = path.stem
        suffix = path.suffix

        counter = 0
        while True:
            if counter == 0:
                candidate = base_name
            else:
                candidate = f"{stem}_{counter}{suffix}"

            if not (directory / candidate).exists():
                return candidate

            counter += 1

    def handle_naming_conflict(
        self,
        intended_path: Path,
        original_path: Path,
        iteration: int,
        strategy: NamingConflictStrategy = NamingConflictStrategy.TIMESTAMP
    ) -> Path:
        """
        Handle naming conflicts when a processed file already exists.

        Args:
            intended_path: The intended path for the processed file
            original_path: Original file path for context
            iteration: Current iteration number
            strategy: Strategy for resolving conflicts

        Returns:
            Resolved path that doesn't conflict

        Raises:
            FileProcessingError: If strategy is ERROR and conflict exists
        """
        if not intended_path.exists():
            return intended_path

        if strategy == NamingConflictStrategy.ERROR:
            raise FileProcessingError(f"File already exists: {intended_path}")

        original_stem = original_path.stem
        suffix = original_path.suffix
        directory = intended_path.parent

        if strategy == NamingConflictStrategy.TIMESTAMP:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")[:-3]
            new_name = f"{original_stem}_{iteration}_processed_{timestamp}{suffix}"
        else:  # INCREMENT
            base_name = f"{original_stem}_{iteration}_processed"
            counter = 1
            while True:
                new_name = f"{base_name}_{counter}{suffix}"
                if not (directory / new_name).exists():
                    break
                counter += 1

        return directory / new_name

    def cleanup_processing_artifacts(
        self,
        original_file_path: Path,
        search_directory: Optional[Path] = None,
        keep_latest: bool = True,
        remove_backups: bool = False
    ) -> List[Path]:
        """
        Clean up processing artifacts for a file, optionally keeping the latest.

        Args:
            original_file_path: Original file path
            search_directory: Directory to search for artifacts
            keep_latest: Whether to keep the latest processed file
            remove_backups: Whether to remove backup files

        Returns:
            List of remaining files after cleanup
        """
        if search_directory is None:
            search_directory = original_file_path.parent

        original_stem = original_file_path.stem
        original_suffix = original_file_path.suffix

        # Find all processed files
        pattern = f"{original_stem}_*_processed{original_suffix}"
        processed_files = list(search_directory.glob(pattern))

        # Parse and sort by iteration
        files_with_iterations = []
        for file_path in processed_files:
            try:
                _, iteration = self.parse_processed_filename(file_path)
                files_with_iterations.append((file_path, iteration))
            except FileValidationError:
                # Skip files that don't match expected pattern
                continue

        # Sort by iteration (ascending)
        files_with_iterations.sort(key=lambda x: x[1])

        remaining_files = [original_file_path]

        # Remove intermediate files, keep latest if requested
        for i, (file_path, iteration) in enumerate(files_with_iterations):
            is_latest = (i == len(files_with_iterations) - 1)

            if keep_latest and is_latest:
                remaining_files.append(file_path)
            else:
                try:
                    file_path.unlink()
                except Exception:
                    # If we can't remove the file, add it to remaining
                    remaining_files.append(file_path)

        # Handle backup files
        if remove_backups:
            backup_patterns = [
                f"{original_file_path}.backup",
                f"{original_file_path}.bak",
                f"{original_file_path}~"
            ]

            for pattern in backup_patterns:
                backup_file = Path(pattern)
                if backup_file.exists():
                    try:
                        backup_file.unlink()
                    except Exception:
                        remaining_files.append(backup_file)

        return remaining_files

    def validate_processing_options(self, options: FileProcessingOptions) -> FileProcessingValidationResult:
        """
        Validate file processing options for consistency and business rules.

        Args:
            options: Processing options to validate

        Returns:
            Validation result with errors and warnings
        """
        errors = []
        warnings = []

        # Validate max file size
        if options.max_file_size_mb <= 0:
            errors.append("max_file_size_mb must be positive")
        elif options.max_file_size_mb > 1000:  # 1GB
            warnings.append("max_file_size_mb is very large (>1GB), consider reducing")

        # Validate extensions
        if options.allowed_extensions:
            for ext in options.allowed_extensions:
                if not ext.startswith('.'):
                    warnings.append(f"Extension '{ext}' should start with '.'")
                if len(ext) < 2:
                    errors.append(f"Invalid extension '{ext}' - too short")

        return FileProcessingValidationResult(
            is_valid=len(errors) == 0,
            validation_errors=errors,
            warnings=warnings
        )

    def validate_file_for_processing(
        self,
        file_path: Path,
        options: FileProcessingOptions
    ) -> None:
        """
        Validate that a file meets processing requirements.

        Args:
            file_path: File to validate
            options: Processing options with validation rules

        Raises:
            FileValidationError: If file doesn't meet requirements
        """
        if not file_path.exists():
            raise FileValidationError(f"File does not exist: {file_path}")

        if not file_path.is_file():
            raise FileValidationError(f"Path is not a file: {file_path}")

        # Check file size
        file_size_mb = file_path.stat().st_size / (1024 * 1024)
        if file_size_mb > options.max_file_size_mb:
            raise FileValidationError(
                f"File size {file_size_mb:.2f}MB exceeds maximum {options.max_file_size_mb}MB"
            )

        # Check file extension
        if options.allowed_extensions:
            file_extension = file_path.suffix.lower()
            if file_extension not in options.allowed_extensions:
                raise FileValidationError(
                    f"File extension {file_extension} not allowed. "
                    f"Allowed: {', '.join(options.allowed_extensions)}"
                )

    def get_processing_history(self, chain: FileProcessingChain) -> ProcessingHistory:
        """
        Get complete processing history for a file processing chain.

        Args:
            chain: File processing chain

        Returns:
            ProcessingHistory with detailed iteration information
        """
        iterations = []
        total_time = 0.0

        # Add original file
        original_info = {
            "iteration": 0,
            "file_path": str(chain.original_file.current_path),
            "status": chain.original_file.status.value,
            "created_at": chain.original_file.metadata.created_at.isoformat(),
            "file_size_bytes": chain.original_file.metadata.file_size_bytes,
            "step_id": chain.original_file.step_id
        }
        iterations.append(original_info)

        # Add processed files
        for processed_file in chain.processed_files:
            iteration_info = {
                "iteration": processed_file.iteration,
                "file_path": str(processed_file.current_path),
                "status": processed_file.status.value,
                "created_at": processed_file.metadata.created_at.isoformat(),
                "file_size_bytes": processed_file.metadata.file_size_bytes,
                "step_id": processed_file.step_id,
                "processing_started_at": (
                    processed_file.processing_started_at.isoformat()
                    if processed_file.processing_started_at else None
                ),
                "processing_completed_at": (
                    processed_file.processing_completed_at.isoformat()
                    if processed_file.processing_completed_at else None
                ),
                "processing_duration_seconds": processed_file.processing_duration_seconds,
                "parent_file_id": processed_file.parent_file_id
            }
            iterations.append(iteration_info)

            if processed_file.processing_duration_seconds:
                total_time += processed_file.processing_duration_seconds

        return ProcessingHistory(
            original_file_path=chain.original_file.original_path,
            current_iteration=chain.current_file.iteration,
            total_iterations=chain.total_iterations,
            iterations=iterations,
            total_processing_time_seconds=total_time
        )

    def find_files_by_step_patterns(
        self,
        step_patterns: List[str],
        search_directories: List[Path],
        fallback_directory: Optional[Path] = None
    ) -> Dict[str, List[Path]]:
        """
        Find files matching step-defined patterns across multiple directories.

        Args:
            step_patterns: List of glob patterns from step configuration
            search_directories: List of directories to search
            fallback_directory: Fallback directory if primary searches fail

        Returns:
            Dictionary mapping pattern to list of matching files
        """
        results = {}

        for pattern in step_patterns:
            pattern_matches = []

            # Search in each directory
            for directory in search_directories:
                if directory.exists() and directory.is_dir():
                    try:
                        discovery_result = self.discover_files(
                            base_directory=directory,
                            patterns=[pattern]
                        )
                        pattern_matches.extend(discovery_result.discovered_files)
                    except FileProcessingError:
                        # Continue to next directory on error
                        continue

            # Use fallback if no files found
            if not pattern_matches and fallback_directory:
                if fallback_directory.exists() and fallback_directory.is_dir():
                    try:
                        discovery_result = self.discover_files(
                            base_directory=fallback_directory,
                            patterns=[pattern]
                        )
                        pattern_matches.extend(discovery_result.discovered_files)
                    except FileProcessingError:
                        pass

            # Remove duplicates while preserving order
            seen = set()
            unique_matches = []
            for file_path in pattern_matches:
                if file_path not in seen:
                    seen.add(file_path)
                    unique_matches.append(file_path)

            results[pattern] = unique_matches

        return results

    def create_backup_file(self, file_path: Path) -> Path:
        """
        Create a backup copy of a file before processing.

        Args:
            file_path: File to backup

        Returns:
            Path to the backup file

        Raises:
            FileProcessingError: If backup creation fails
        """
        if not file_path.exists():
            raise FileProcessingError(f"File to backup does not exist: {file_path}")

        # Generate backup filename
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_path = file_path.parent / f"{file_path.stem}_backup_{timestamp}{file_path.suffix}"

        try:
            shutil.copy2(str(file_path), str(backup_path))
            return backup_path
        except Exception as e:
            raise FileProcessingError(f"Failed to create backup of {file_path}: {str(e)}")

    def restore_from_backup(self, original_path: Path, backup_path: Path) -> None:
        """
        Restore a file from its backup.

        Args:
            original_path: Path where the original file should be restored
            backup_path: Path to the backup file

        Raises:
            FileProcessingError: If restoration fails
        """
        if not backup_path.exists():
            raise FileProcessingError(f"Backup file does not exist: {backup_path}")

        try:
            shutil.copy2(str(backup_path), str(original_path))
        except Exception as e:
            raise FileProcessingError(f"Failed to restore from backup {backup_path}: {str(e)}")

    def create_processing_chain_for_iteration(
        self,
        files_to_process: List[Path],
        iteration_number: int,
        step_id: str,
        options: FileProcessingOptions
    ) -> FileProcessingChain:
        """
        Create a processing chain for multiple files in a specific iteration.

        This method supports iteration-based file processing as required by AC5.

        Args:
            files_to_process: List of files to process in this iteration
            iteration_number: Current iteration number
            step_id: ID of the step processing these files
            options: File processing options

        Returns:
            FileProcessingChain for this iteration

        Raises:
            FileProcessingError: If chain cannot be created
        """
        if not files_to_process:
            raise FileProcessingError("Cannot create processing chain from empty file list")

        # For now, use the first file as the primary file for the chain
        # Future enhancement: support multiple files per chain
        primary_file = files_to_process[0]

        if not primary_file.exists():
            raise FileProcessingError(f"Primary file does not exist: {primary_file}")

        # Create the base chain ID incorporating iteration
        chain_id = f"{step_id}_iter_{iteration_number}"

        # Create original processed file with iteration-based naming
        original_file = ProcessedFile.create_original(
            primary_file,
            chain_id,
            step_id=step_id
        )

        # Create file processing chain
        chain = FileProcessingChain(original_file=original_file)

        # TODO: Apply file processing options if specified
        # For now, return the basic chain. Future enhancement: implement backup handling

        return chain

    def process_chain(
        self,
        file_processing_chain: FileProcessingChain,
        iteration_number: int
    ) -> Dict[str, Any]:
        """
        Process a file processing chain for the current iteration.

        Args:
            file_processing_chain: The file processing chain to process
            iteration_number: Current iteration number

        Returns:
            Dictionary containing processing results

        Raises:
            FileProcessingError: If processing fails
        """
        try:
            # For now, return a basic processing result
            # Future enhancement: implement actual file processing logic
            original_file = file_processing_chain.original_file

            return {
                "success": True,
                "processed_files": [str(original_file.file_path)],
                "iteration": iteration_number,
                "original_file": str(original_file.file_path),
                "chain_id": original_file.chain_id
            }

        except Exception as e:
            raise FileProcessingError(f"Failed to process file chain: {str(e)}")

    def _atomic_write_file(self, file_path: Path, content: str) -> None:
        """Atomically write content to a file."""
        temp_path = file_path.with_suffix(f"{file_path.suffix}.tmp")
        try:
            temp_path.write_text(content)
            os.rename(temp_path, file_path)
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            raise FileProcessingError(f"Failed to atomically write to {file_path}: {e}")