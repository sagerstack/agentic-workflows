"""
Unit tests for FileProcessingService domain service.

This module tests the file processing service following TDD principles,
covering file discovery, iteration-based naming, processing chains,
and archiving capabilities with business rule validation.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from workflow_engine.domain.services.file_processing_service import (
    FileProcessingService,
    FileDiscoveryConfig,
    FileProcessingConfig,
    ArchiveConfig,
    ProcessingChainResult,
    FileDiscoveryResult,
    FileProcessingError,
    ProcessingConflictError,
)
from workflow_engine.domain.models.processed_file import (
    ProcessedFile,
    FileMetadata,
    FileStatus,
    FileProcessingChain,
)
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType, WorkflowInput
from workflow_engine.domain.exceptions import (
    FileProcessingError as DomainFileProcessingError,
    FileValidationError,
    WorkflowDomainError,
)


# Global fixtures for all test classes
@pytest.fixture
def temp_dir():
    """Create a temporary directory for testing."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def sample_workflow():
    """Create a sample workflow for testing."""
    settings = WorkflowSettings(
        execution_mode=ExecutionMode.LOOP,
        max_iterations=3,
        max_duration=30,
        max_duration_type=DurationType.MINUTES
    )

    step = Step(
        id="step1",
        name="Test Step",
        prompt="Test prompt",
        agent=AgentType.CLAUDE_CODE,
        model="claude-3-sonnet",
        file_patterns=["*.md"],
        file_search_dir="./docs"
    )

    return Workflow(
        name="test_workflow",
        inputs=[],  # Empty inputs for testing
        steps=[step],
        settings=settings
    )


@pytest.fixture
def execution_context(sample_workflow):
    """Create a workflow execution context for testing."""
    return WorkflowExecutionContext(
        workflow=sample_workflow,
        max_iterations=3
    )


@pytest.fixture
def file_processing_service():
    """Create a FileProcessingService instance."""
    return FileProcessingService()


@pytest.fixture
def sample_files(temp_dir):
    """Create sample files for testing."""
    files = {}

    # Original files
    files['doc1'] = temp_dir / "document.md"
    files['doc1'].write_text("# Document 1\nContent here")

    files['doc2'] = temp_dir / "README.md"
    files['doc2'].write_text("# README\nProject documentation")

    files['config'] = temp_dir / "config.yaml"
    files['config'].write_text("key: value")

    # Create subdirectory with files
    sub_dir = temp_dir / "subdocs"
    sub_dir.mkdir()
    files['sub_doc'] = sub_dir / "subdoc.md"
    files['sub_doc'].write_text("# Sub Document")

    # Already processed files
    files['processed1'] = temp_dir / "document_1_processed.md"
    files['processed1'].write_text("# Document 1 - Processed\nProcessed content")

    files['processed2'] = temp_dir / "document_2_processed.md"
    files['processed2'].write_text("# Document 1 - Second Processing")

    return files


@pytest.fixture
def complex_file_structure(temp_dir):
    """Create a complex file structure for advanced testing."""
    structure = {
        'root_files': [],
        'nested_files': [],
        'processed_chains': []
    }

    # Root level files
    for i in range(3):
        file_path = temp_dir / f"doc_{i}.md"
        file_path.write_text(f"Document {i} content")
        structure['root_files'].append(file_path)

    # Nested directories
    for level in range(2):
        level_dir = temp_dir / f"level_{level}"
        level_dir.mkdir()

        for i in range(2):
            file_path = level_dir / f"nested_{level}_{i}.md"
            file_path.write_text(f"Nested document {level}-{i}")
            structure['nested_files'].append(file_path)

    # Processing chains
    base_doc = temp_dir / "chain_doc.md"
    base_doc.write_text("Chain document content")
    structure['processed_chains'].append(base_doc)

    for iteration in range(1, 4):
        processed_path = temp_dir / f"chain_doc_{iteration}_processed.md"
        processed_path.write_text(f"Processed iteration {iteration}")
        structure['processed_chains'].append(processed_path)

    return structure


class TestFileProcessingService:
    """Test cases for FileProcessingService."""
    pass


class TestFileDiscovery:
    """Test file discovery functionality."""

    def test_discover_files_with_glob_patterns(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery using glob patterns."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.md"],
            include_subdirectories=False
        )

        result = file_processing_service.discover_files(config)

        assert isinstance(result, FileDiscoveryResult)
        assert len(result.discovered_files) >= 2  # document.md, README.md, processed files

        # Check that markdown files are found
        file_names = [f.name for f in result.discovered_files]
        assert "document.md" in file_names
        assert "README.md" in file_names

        # Should not include config.yaml
        assert "config.yaml" not in file_names

    def test_discover_files_with_subdirectories(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery including subdirectories."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.md"],
            include_subdirectories=True
        )

        result = file_processing_service.discover_files(config)

        # Should find files in subdirectories too
        file_paths = [str(f) for f in result.discovered_files]
        assert any("subdoc.md" in path for path in file_paths)

    def test_discover_files_multiple_patterns(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery with multiple glob patterns."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.md", "*.yaml"],
            include_subdirectories=False
        )

        result = file_processing_service.discover_files(config)

        file_names = [f.name for f in result.discovered_files]
        assert "document.md" in file_names
        assert "config.yaml" in file_names

    def test_discover_files_fallback_directories(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery with fallback directories."""
        non_existent_dir = temp_dir / "nonexistent"

        config = FileDiscoveryConfig(
            search_directories=[str(non_existent_dir), str(temp_dir)],
            patterns=["*.md"],
            use_fallback_directories=True
        )

        result = file_processing_service.discover_files(config)

        # Should fall back to second directory
        assert len(result.discovered_files) > 0
        assert result.fallback_directories_used == [str(temp_dir)]

    def test_discover_files_exclude_processed(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery excluding already processed files."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.md"],
            exclude_processed_files=True
        )

        result = file_processing_service.discover_files(config)

        # Should exclude files with _processed suffix
        file_names = [f.name for f in result.discovered_files]
        assert "document.md" in file_names
        assert "document_1_processed.md" not in file_names
        assert "document_2_processed.md" not in file_names

    def test_discover_files_empty_result(self, file_processing_service, temp_dir):
        """Test file discovery with no matching files."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.nonexistent"]
        )

        result = file_processing_service.discover_files(config)

        assert len(result.discovered_files) == 0
        assert result.total_files_found == 0


class TestIterationBasedNaming:
    """Test iteration-based file naming strategies."""

    def test_generate_next_iteration_path(self, file_processing_service, temp_dir):
        """Test generation of next iteration file path."""
        original_path = temp_dir / "document.md"
        original_path.write_text("Content")

        # First iteration
        next_path = file_processing_service.generate_next_iteration_path(original_path, 1)
        expected_path = temp_dir / "document_1_processed.md"
        assert next_path == expected_path

        # Second iteration
        next_path = file_processing_service.generate_next_iteration_path(original_path, 2)
        expected_path = temp_dir / "document_2_processed.md"
        assert next_path == expected_path

    def test_find_latest_iteration(self, file_processing_service, temp_dir, sample_files):
        """Test finding the latest iteration of a file."""
        original_path = temp_dir / "document.md"

        latest_iteration = file_processing_service.find_latest_iteration(original_path)

        # Should find iteration 2 as the latest
        assert latest_iteration == 2

    def test_find_latest_iteration_original_only(self, file_processing_service, temp_dir):
        """Test finding latest iteration when only original exists."""
        original_path = temp_dir / "newdoc.md"
        original_path.write_text("New content")

        latest_iteration = file_processing_service.find_latest_iteration(original_path)

        assert latest_iteration == 0

    def test_get_processing_chain_files(self, file_processing_service, temp_dir, sample_files):
        """Test getting all files in a processing chain."""
        original_path = temp_dir / "document.md"

        chain_files = file_processing_service.get_processing_chain_files(original_path)

        # Should include original + 2 processed files
        assert len(chain_files) == 3
        assert original_path in chain_files
        assert temp_dir / "document_1_processed.md" in chain_files
        assert temp_dir / "document_2_processed.md" in chain_files

    def test_resolve_naming_conflicts_increment(self, file_processing_service, temp_dir):
        """Test resolving naming conflicts with increment strategy."""
        original_path = temp_dir / "document.md"
        original_path.write_text("Content")

        # Create conflicting file
        conflict_path = temp_dir / "document_1_processed.md"
        conflict_path.write_text("Existing content")

        config = FileProcessingConfig(
            conflict_resolution="increment",
            preserve_original=True
        )

        resolved_path = file_processing_service.resolve_naming_conflict(
            original_path, 1, config
        )

        # Should increment to avoid conflict
        expected_path = temp_dir / "document_1_processed_1.md"
        assert resolved_path == expected_path

    def test_resolve_naming_conflicts_timestamp(self, file_processing_service, temp_dir):
        """Test resolving naming conflicts with timestamp strategy."""
        original_path = temp_dir / "document.md"
        original_path.write_text("Content")

        # Create conflicting file
        conflict_path = temp_dir / "document_1_processed.md"
        conflict_path.write_text("Existing content")

        config = FileProcessingConfig(
            conflict_resolution="timestamp",
            preserve_original=True
        )

        with patch('workflow_engine.domain.services.file_processing_service.datetime') as mock_datetime:
            mock_datetime.now.return_value.strftime.return_value = "20240315_143022"

            resolved_path = file_processing_service.resolve_naming_conflict(
                original_path, 1, config
            )

            expected_path = temp_dir / "document_1_processed_20240315_143022.md"
            assert resolved_path == expected_path


class TestFileProcessingChain:
    """Test file processing chain management."""

    def test_create_processing_chain_from_files(self, file_processing_service, temp_dir, sample_files, execution_context):
        """Test creating a processing chain from discovered files."""
        original_path = temp_dir / "document.md"
        chain_files = [
            original_path,
            temp_dir / "document_1_processed.md",
            temp_dir / "document_2_processed.md"
        ]

        chain = file_processing_service.create_processing_chain_from_files(
            chain_files, execution_context.execution_id
        )

        assert isinstance(chain, FileProcessingChain)
        assert chain.original_file.original_path == original_path
        assert len(chain.processed_files) == 2
        assert chain.current_file.iteration == 2

    def test_process_file_in_chain(self, file_processing_service, temp_dir, execution_context):
        """Test processing a file in a chain."""
        original_path = temp_dir / "newdoc.md"
        original_path.write_text("# New Document\nOriginal content")

        # Create original processed file
        original_file = ProcessedFile.create_original(
            original_path, execution_context.execution_id, "step1"
        )

        # Simulate processing
        processed_content = "# New Document - Processed\nProcessed content"

        with patch.object(file_processing_service, '_simulate_file_processing', return_value=processed_content):
            result = file_processing_service.process_file_in_chain(
                original_file, execution_context, "step1"
            )

        assert isinstance(result, ProcessingChainResult)
        assert result.success
        assert result.processed_file.iteration == 1
        assert result.processed_file.status == FileStatus.COMPLETED

    def test_process_file_chain_multiple_iterations(self, file_processing_service, temp_dir, execution_context):
        """Test processing multiple iterations of a file."""
        original_path = temp_dir / "iterationdoc.md"
        original_path.write_text("Original content")

        config = FileProcessingConfig(
            max_chain_length=3,
            preserve_original=True
        )

        # Mock processing function
        def mock_process(content, iteration):
            return f"Processed content - iteration {iteration}"

        with patch.object(file_processing_service, '_simulate_file_processing', side_effect=lambda f, step: mock_process(f.read_text(), f.stem.split('_')[-1] if '_' in f.stem else "1")):
            chain = file_processing_service.process_file_chain(
                original_path, execution_context, "step1", config
            )

        # Should create a chain with multiple iterations
        assert len(chain.processed_files) > 0
        assert chain.current_file.iteration > 0


class TestFileArchiving:
    """Test file archiving functionality."""

    def test_archive_processed_files(self, file_processing_service, temp_dir, sample_files):
        """Test archiving processed files."""
        archive_dir = temp_dir / "archive"

        config = ArchiveConfig(
            archive_directory=str(archive_dir),
            archive_pattern="archived_{timestamp}_{filename}",
            preserve_structure=True
        )

        files_to_archive = [
            temp_dir / "document_1_processed.md",
            temp_dir / "document_2_processed.md"
        ]

        archived_files = file_processing_service.archive_files(files_to_archive, config)

        assert len(archived_files) == 2
        assert archive_dir.exists()

        # Check archived files exist
        for archived_path in archived_files:
            assert archived_path.exists()
            assert "archived_" in archived_path.name

    def test_archive_with_metadata(self, file_processing_service, temp_dir, sample_files, execution_context):
        """Test archiving with metadata preservation."""
        archive_dir = temp_dir / "archive"

        config = ArchiveConfig(
            archive_directory=str(archive_dir),
            include_metadata=True,
            preserve_structure=True
        )

        # Create processing chain first
        original_path = temp_dir / "document.md"
        chain_files = file_processing_service.get_processing_chain_files(original_path)
        chain = file_processing_service.create_processing_chain_from_files(
            chain_files, execution_context.execution_id
        )

        archived_files = file_processing_service.archive_processing_chain(chain, config)

        # Should create metadata files
        metadata_files = [f for f in archive_dir.rglob("*.metadata.json")]
        assert len(metadata_files) > 0

    def test_cleanup_after_archiving(self, file_processing_service, temp_dir, sample_files):
        """Test cleanup of original files after archiving."""
        archive_dir = temp_dir / "archive"

        config = ArchiveConfig(
            archive_directory=str(archive_dir),
            cleanup_after_archive=True
        )

        files_to_archive = [temp_dir / "document_1_processed.md"]
        original_exists = files_to_archive[0].exists()

        archived_files = file_processing_service.archive_files(files_to_archive, config)

        assert original_exists  # Was there before
        assert not files_to_archive[0].exists()  # Should be cleaned up
        assert len(archived_files) == 1
        assert archived_files[0].exists()


class TestErrorHandling:
    """Test error handling and validation."""

    def test_file_processing_error_invalid_file(self, file_processing_service, temp_dir, execution_context):
        """Test error handling for invalid files."""
        non_existent_path = temp_dir / "nonexistent.md"

        with pytest.raises(FileProcessingError):
            ProcessedFile.create_original(
                non_existent_path, execution_context.execution_id, "step1"
            )

    def test_processing_conflict_error(self, file_processing_service, temp_dir):
        """Test error handling for processing conflicts."""
        config = FileProcessingConfig(
            conflict_resolution="error",  # Fail on conflict
            preserve_original=True
        )

        original_path = temp_dir / "document.md"
        original_path.write_text("Content")

        # Create conflicting file
        conflict_path = temp_dir / "document_1_processed.md"
        conflict_path.write_text("Existing content")

        with pytest.raises(ProcessingConflictError):
            file_processing_service.resolve_naming_conflict(original_path, 1, config)

    def test_invalid_iteration_number(self, file_processing_service, temp_dir):
        """Test error handling for invalid iteration numbers."""
        original_path = temp_dir / "document.md"

        with pytest.raises(ValueError):
            file_processing_service.generate_next_iteration_path(original_path, 0)

        with pytest.raises(ValueError):
            file_processing_service.generate_next_iteration_path(original_path, -1)

    def test_archive_directory_creation_failure(self, file_processing_service, temp_dir):
        """Test error handling when archive directory cannot be created."""
        # Try to archive to a location that cannot be created (invalid path)
        config = ArchiveConfig(
            archive_directory="/invalid/path/that/cannot/be/created"
        )

        files_to_archive = [temp_dir / "document.md"]

        with pytest.raises(FileProcessingError):
            file_processing_service.archive_files(files_to_archive, config)


class TestIntegrationWithDomainModels:
    """Test integration with ProcessedFile and WorkflowExecutionContext."""

    def test_integration_with_processed_file_model(self, file_processing_service, temp_dir, execution_context):
        """Test integration with ProcessedFile domain model."""
        original_path = temp_dir / "integration.md"
        original_path.write_text("Integration test content")

        # Create original file
        processed_file = ProcessedFile.create_original(
            original_path, execution_context.execution_id, "step1"
        )

        # Process using service
        with patch.object(file_processing_service, '_simulate_file_processing', return_value="Processed content"):
            result = file_processing_service.process_file_in_chain(
                processed_file, execution_context, "step1"
            )

        assert result.processed_file.original_path == original_path
        assert result.processed_file.workflow_execution_id == execution_context.execution_id
        assert result.processed_file.step_id == "step1"

    def test_integration_with_execution_context(self, file_processing_service, temp_dir, execution_context):
        """Test integration with WorkflowExecutionContext."""
        original_path = temp_dir / "context_integration.md"
        original_path.write_text("Context integration test")

        # Start execution
        execution_context.start_execution()

        config = FileProcessingConfig(preserve_original=True)

        with patch.object(file_processing_service, '_simulate_file_processing', return_value="Processed"):
            chain = file_processing_service.process_file_chain(
                original_path, execution_context, "step1", config
            )

        # Should integrate with execution context
        assert chain.original_file.workflow_execution_id == execution_context.execution_id

    def test_file_validation_with_step_configuration(self, file_processing_service, temp_dir, sample_workflow):
        """Test file validation against step configuration."""
        step = sample_workflow.steps[0]
        step.file_patterns = ["*.md", "*.txt"]
        step.file_search_dir = str(temp_dir)

        # Create files
        valid_file = temp_dir / "valid.md"
        valid_file.write_text("Valid content")

        invalid_file = temp_dir / "invalid.py"
        invalid_file.write_text("print('hello')")

        # Test validation
        assert file_processing_service.validate_file_against_step(valid_file, step)
        assert not file_processing_service.validate_file_against_step(invalid_file, step)


class TestBusinessRules:
    """Test business rule enforcement."""

    def test_max_chain_length_enforcement(self, file_processing_service, temp_dir, execution_context):
        """Test enforcement of maximum chain length."""
        config = FileProcessingConfig(
            max_chain_length=2,
            preserve_original=True
        )

        original_path = temp_dir / "chain_limit.md"
        original_path.write_text("Original content")

        # Create a chain that would exceed the limit
        with patch.object(file_processing_service, '_simulate_file_processing', return_value="Processed"):
            # This should respect the max_chain_length
            chain = file_processing_service.process_file_chain(
                original_path, execution_context, "step1", config
            )

        # Should not exceed max chain length
        assert len(chain.processed_files) <= config.max_chain_length

    def test_file_size_limits(self, file_processing_service, temp_dir, execution_context):
        """Test file size limit enforcement."""
        config = FileProcessingConfig(
            max_file_size_mb=0.001,  # Very small limit
            preserve_original=True
        )

        # Create a large file
        large_file = temp_dir / "large.md"
        large_file.write_text("x" * 10000)  # Larger than limit

        with pytest.raises(FileProcessingError, match="exceeds maximum size"):
            file_processing_service.validate_file_size(large_file, config)

    def test_concurrent_processing_limits(self, file_processing_service):
        """Test concurrent processing limits."""
        config = FileProcessingConfig(
            max_concurrent_files=2,
            preserve_original=True
        )

        # Test the configuration is respected
        assert config.max_concurrent_files == 2

        # This would be tested with actual concurrent processing
        # For now, just verify the configuration is stored
        assert file_processing_service.validate_processing_config(config)


# Helper functions and fixtures for complex test scenarios

@pytest.fixture
def complex_file_structure(temp_dir):
    """Create a complex file structure for advanced testing."""
    structure = {
        'root_files': [],
        'nested_files': [],
        'processed_chains': []
    }

    # Root level files
    for i in range(3):
        file_path = temp_dir / f"doc_{i}.md"
        file_path.write_text(f"Document {i} content")
        structure['root_files'].append(file_path)

    # Nested directories
    for level in range(2):
        level_dir = temp_dir / f"level_{level}"
        level_dir.mkdir()

        for i in range(2):
            file_path = level_dir / f"nested_{level}_{i}.md"
            file_path.write_text(f"Nested document {level}-{i}")
            structure['nested_files'].append(file_path)

    # Processing chains
    base_doc = temp_dir / "chain_doc.md"
    base_doc.write_text("Chain document content")
    structure['processed_chains'].append(base_doc)

    for iteration in range(1, 4):
        processed_path = temp_dir / f"chain_doc_{iteration}_processed.md"
        processed_path.write_text(f"Processed iteration {iteration}")
        structure['processed_chains'].append(processed_path)

    return structure


class TestComplexScenarios:
    """Test complex scenarios with multiple files and iterations."""

    def test_bulk_file_processing(self, file_processing_service, complex_file_structure, execution_context):
        """Test processing multiple files in bulk."""
        config = FileProcessingConfig(
            max_concurrent_files=2,
            preserve_original=True
        )

        files_to_process = complex_file_structure['root_files']

        with patch.object(file_processing_service, '_simulate_file_processing', return_value="Bulk processed"):
            results = file_processing_service.process_multiple_files(
                files_to_process, execution_context, "step1", config
            )

        assert len(results) == len(files_to_process)
        assert all(result.success for result in results)

    def test_nested_directory_processing(self, file_processing_service, complex_file_structure, execution_context):
        """Test processing files in nested directories."""
        config = FileDiscoveryConfig(
            search_directories=[str(complex_file_structure['nested_files'][0].parent.parent)],
            patterns=["*.md"],
            include_subdirectories=True
        )

        result = file_processing_service.discover_files(config)

        # Should find files in nested directories
        assert len(result.discovered_files) > len(complex_file_structure['root_files'])

    def test_processing_chain_restoration(self, file_processing_service, complex_file_structure, execution_context):
        """Test restoration of existing processing chains."""
        chain_files = complex_file_structure['processed_chains']
        original_file = chain_files[0]

        # Reconstruct the chain
        chain = file_processing_service.reconstruct_processing_chain(
            original_file, execution_context.execution_id
        )

        assert isinstance(chain, FileProcessingChain)
        assert len(chain.processed_files) == 3  # 3 processed iterations
        assert chain.current_file.iteration == 3
