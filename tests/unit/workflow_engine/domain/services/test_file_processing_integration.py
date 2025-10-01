"""Integration tests for file processing functionality."""

import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import Mock

from workflow_engine.domain.services.file_processing_service import (
    FileProcessingService,
    FileDiscoveryConfig,
    FileProcessingConfig,
    ArchiveConfig,
    ConflictResolutionStrategy,
    ArchiveStrategy,
    NamingConflictStrategy
)
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.models.processed_file import ProcessedFile, FileProcessingChain, FileStatus
from workflow_engine.domain.exceptions import FileProcessingError, FileValidationError


class TestFileProcessingIntegration:
    """Integration tests for file processing functionality."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for testing."""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir)
        shutil.rmtree(temp_dir)

    @pytest.fixture
    def file_processing_service(self):
        """Create a FileProcessingService instance."""
        return FileProcessingService()

    @pytest.fixture
    def sample_files(self, temp_dir):
        """Create sample files for testing."""
        files = []
        
        # Create original files
        original1 = temp_dir / "document1.md"
        original1.write_text("# Document 1\n\nThis is the original content.")
        files.append(original1)
        
        original2 = temp_dir / "document2.txt"
        original2.write_text("This is document 2 content.")
        files.append(original2)
        
        # Create some processed files
        processed1 = temp_dir / "document1_1_processed.md"
        processed1.write_text("# Document 1 - Processed\n\nThis is processed content.")
        files.append(processed1)
        
        processed2 = temp_dir / "document1_2_processed.md"
        processed2.write_text("# Document 1 - Processed Again\n\nThis is double processed content.")
        files.append(processed2)
        
        return files

    @pytest.fixture
    def execution_context(self):
        """Create a sample execution context."""
        workflow = Workflow(
            name="Test Workflow",
            inputs=[],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.LOOP,
                max_iterations=3
            ),
            steps=[]
        )
        
        return WorkflowExecutionContext(
            workflow_id="test-execution-123",
            workflow_name=workflow.name,
            start_time=datetime.now(timezone.utc),
            initial_context={},
            current_status=ExecutionStatus.RUNNING,
            workflow=workflow,
        )

    def test_file_discovery_with_patterns(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery with glob patterns."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.md", "*.txt"],
            include_subdirectories=False,
            exclude_processed_files=False
        )
        
        result = file_processing_service.discover_files(config)
        
        assert result.total_files_found >= 4  # At least our sample files
        assert len(result.discovered_files) >= 4
        assert str(temp_dir) in result.search_directories_used

    def test_file_discovery_exclude_processed(self, file_processing_service, temp_dir, sample_files):
        """Test file discovery excluding processed files."""
        config = FileDiscoveryConfig(
            search_directories=[str(temp_dir)],
            patterns=["*.md"],
            include_subdirectories=False,
            exclude_processed_files=True
        )
        
        result = file_processing_service.discover_files(config)
        
        # Should only find original files, not processed ones
        discovered_names = [f.name for f in result.discovered_files]
        assert "document1.md" in discovered_names
        assert "document1_1_processed.md" not in discovered_names
        assert "document1_2_processed.md" not in discovered_names

    def test_generate_processed_filename(self, file_processing_service, temp_dir):
        """Test processed filename generation."""
        original_path = temp_dir / "document.md"
        
        # Test iteration 1
        processed_path = file_processing_service.generate_processed_filename(original_path, 1)
        assert processed_path.name == "document_1_processed.md"
        
        # Test iteration 2
        processed_path = file_processing_service.generate_processed_filename(original_path, 2)
        assert processed_path.name == "document_2_processed.md"

    def test_find_latest_iteration(self, file_processing_service, temp_dir, sample_files):
        """Test finding the latest iteration of a file."""
        original_path = temp_dir / "document1.md"
        
        latest_iteration = file_processing_service.find_latest_iteration(original_path)
        assert latest_iteration == 2  # We have iterations 1 and 2

    def test_get_processing_chain_files(self, file_processing_service, temp_dir, sample_files):
        """Test getting all files in a processing chain."""
        original_path = temp_dir / "document1.md"
        
        chain_files = file_processing_service.get_processing_chain_files(original_path)
        
        assert len(chain_files) == 3  # Original + 2 processed
        assert chain_files[0] == original_path
        assert chain_files[1].name == "document1_1_processed.md"
        assert chain_files[2].name == "document1_2_processed.md"

    def test_create_processing_chain(self, file_processing_service, temp_dir, execution_context):
        """Test creating a processing chain from an original file."""
        original_path = temp_dir / "document1.md"
        original_path.write_text("# Original Document")
        
        chain = file_processing_service.create_processing_chain(
            original_path, execution_context, "test_step"
        )
        
        assert chain.original_file.current_path == original_path
        assert chain.original_file.iteration == 0
        assert len(chain.processed_files) == 0
        assert chain.current_file == chain.original_file

    def test_process_to_next_iteration(self, file_processing_service, temp_dir, execution_context):
        """Test processing a file to the next iteration."""
        # Create original file
        original_path = temp_dir / "test_document.md"
        original_path.write_text("# Test Document")
        
        # Create processing chain
        chain = file_processing_service.create_processing_chain(
            original_path, execution_context, "test_step"
        )
        
        # Create processed file
        processed_path = temp_dir / "test_document_1_processed.md"
        processed_path.write_text("# Processed Test Document")
        
        # Process to next iteration
        updated_chain = file_processing_service.process_to_next_iteration(
            chain, processed_path, "test_step", FileStatus.COMPLETED
        )
        
        assert len(updated_chain.processed_files) == 1
        assert updated_chain.current_file.iteration == 1
        assert updated_chain.current_file.current_path == processed_path

    def test_resolve_naming_conflict_increment(self, file_processing_service, temp_dir):
        """Test resolving naming conflicts with increment strategy."""
        original_path = temp_dir / "conflict_test.md"
        
        # Create a file that would conflict
        conflict_path = temp_dir / "conflict_test_1_processed.md"
        conflict_path.write_text("# Existing processed file")
        
        config = FileProcessingConfig(
            conflict_resolution=ConflictResolutionStrategy.INCREMENT
        )
        
        resolved_path = file_processing_service.resolve_naming_conflict(
            original_path, 1, config
        )
        
        # Should get a new name with increment
        assert resolved_path.name == "conflict_test_1_processed_1.md"

    def test_resolve_naming_conflict_timestamp(self, file_processing_service, temp_dir):
        """Test resolving naming conflicts with timestamp strategy."""
        original_path = temp_dir / "timestamp_test.md"
        
        # Create a file that would conflict
        conflict_path = temp_dir / "timestamp_test_1_processed.md"
        conflict_path.write_text("# Existing processed file")
        
        config = FileProcessingConfig(
            conflict_resolution=ConflictResolutionStrategy.TIMESTAMP
        )
        
        resolved_path = file_processing_service.resolve_naming_conflict(
            original_path, 1, config
        )
        
        # Should get a new name with timestamp
        assert "timestamp_test_1_processed_" in resolved_path.name
        assert resolved_path.name.endswith(".md")

    def test_resolve_naming_conflict_error(self, file_processing_service, temp_dir):
        """Test resolving naming conflicts with error strategy."""
        original_path = temp_dir / "error_test.md"
        
        # Create a file that would conflict
        conflict_path = temp_dir / "error_test_1_processed.md"
        conflict_path.write_text("# Existing processed file")
        
        config = FileProcessingConfig(
            conflict_resolution=ConflictResolutionStrategy.ERROR
        )
        
        with pytest.raises(FileProcessingError) as exc_info:
            file_processing_service.resolve_naming_conflict(original_path, 1, config)
        
        assert "File already exists" in str(exc_info.value)

    def test_parse_processed_filename(self, file_processing_service, temp_dir):
        """Test parsing processed filenames."""
        processed_path = temp_dir / "document_3_processed.md"
        
        stem, iteration = file_processing_service.parse_processed_filename(processed_path)
        
        assert stem == "document"
        assert iteration == 3

    def test_parse_invalid_processed_filename(self, file_processing_service, temp_dir):
        """Test parsing invalid processed filenames."""
        invalid_path = temp_dir / "invalid_filename.md"
        
        with pytest.raises(FileValidationError):
            file_processing_service.parse_processed_filename(invalid_path)

    def test_validate_file_against_step(self, file_processing_service, temp_dir):
        """Test validating files against step patterns."""
        file_path = temp_dir / "test.md"
        file_path.write_text("# Test")
        
        # Step with matching pattern
        matching_step = Step(
            id="test_step",
            name="Test Step",
            prompt="Process file",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            file_patterns=["*.md"]
        )
        
        assert file_processing_service.validate_file_against_step(file_path, matching_step)
        
        # Step with non-matching pattern
        non_matching_step = Step(
            id="test_step",
            name="Test Step",
            prompt="Process file",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            file_patterns=["*.txt"]
        )
        
        assert not file_processing_service.validate_file_against_step(file_path, non_matching_step)

    def test_validate_file_size(self, file_processing_service, temp_dir):
        """Test file size validation."""
        # Create a small file
        small_file = temp_dir / "small.md"
        small_file.write_text("# Small file")
        
        config = FileProcessingConfig(max_file_size_mb=1.0)
        
        # Should not raise exception
        file_processing_service.validate_file_size(small_file, config)
        
        # Create a large file (simulate by writing a lot of content)
        large_file = temp_dir / "large.md"
        large_content = "# Large file\n" + "x" * (2 * 1024 * 1024)  # 2MB
        large_file.write_text(large_content)
        
        config_small_limit = FileProcessingConfig(max_file_size_mb=1.0)
        
        with pytest.raises(FileProcessingError) as exc_info:
            file_processing_service.validate_file_size(large_file, config_small_limit)
        
        assert "exceeds maximum size" in str(exc_info.value)

    def test_archive_files(self, file_processing_service, temp_dir, sample_files):
        """Test archiving files."""
        archive_dir = temp_dir / "archive"
        
        config = ArchiveConfig(
            archive_directory=str(archive_dir),
            archive_pattern="{filename}",
            preserve_structure=False,
            include_metadata=True
        )
        
        files_to_archive = [temp_dir / "document1.md", temp_dir / "document2.txt"]
        
        archived_files = file_processing_service.archive_files(files_to_archive, config)
        
        assert len(archived_files) == 2
        assert archive_dir.exists()
        
        # Check that files were copied
        for archived_file in archived_files:
            assert archived_file.exists()
            assert archived_file.parent == archive_dir

    def test_archive_processing_chain(self, file_processing_service, temp_dir, execution_context):
        """Test archiving an entire processing chain."""
        # Create a processing chain
        original_path = temp_dir / "chain_test.md"
        original_path.write_text("# Chain Test")
        
        chain = file_processing_service.create_processing_chain(
            original_path, execution_context, "test_step"
        )
        
        # Add a processed file
        processed_path = temp_dir / "chain_test_1_processed.md"
        processed_path.write_text("# Processed Chain Test")
        
        chain = file_processing_service.process_to_next_iteration(
            chain, processed_path, "test_step", FileStatus.COMPLETED
        )
        
        # Archive the chain
        archive_dir = temp_dir / "chain_archive"
        config = ArchiveConfig(
            archive_directory=str(archive_dir),
            archive_pattern="{filename}",
            preserve_structure=False
        )
        
        archived_files = file_processing_service.archive_processing_chain(chain, config)
        
        assert len(archived_files) == 2  # Original + 1 processed
        assert archive_dir.exists()

    def test_process_file_in_chain(self, file_processing_service, temp_dir, execution_context):
        """Test processing a file in a chain."""
        # Create original file
        original_path = temp_dir / "process_test.md"
        original_path.write_text("# Process Test")
        
        # Create processing chain
        chain = file_processing_service.create_processing_chain(
            original_path, execution_context, "test_step"
        )
        
        # Process the file
        result = file_processing_service.process_file_in_chain(
            chain.original_file, execution_context, "test_step"
        )
        
        assert result.success
        assert result.processed_file is not None
        assert result.processed_file.iteration == 1
        assert result.processing_duration_seconds > 0

    def test_process_multiple_files(self, file_processing_service, temp_dir, execution_context):
        """Test processing multiple files."""
        # Create multiple files
        files = []
        for i in range(3):
            file_path = temp_dir / f"multi_test_{i}.md"
            file_path.write_text(f"# Multi Test {i}")
            files.append(file_path)
        
        # Process all files
        results = file_processing_service.process_multiple_files(
            files, execution_context, "test_step"
        )
        
        assert len(results) == 3
        for result in results:
            assert result.success
            assert result.processed_file is not None

    def test_get_processing_history(self, file_processing_service, temp_dir, execution_context):
        """Test getting processing history."""
        # Create a processing chain with multiple iterations
        original_path = temp_dir / "history_test.md"
        original_path.write_text("# History Test")
        
        chain = file_processing_service.create_processing_chain(
            original_path, execution_context, "test_step"
        )
        
        # Add processed files
        processed1_path = temp_dir / "history_test_1_processed.md"
        processed1_path.write_text("# Processed 1")
        
        chain = file_processing_service.process_to_next_iteration(
            chain, processed1_path, "test_step", FileStatus.COMPLETED
        )
        
        processed2_path = temp_dir / "history_test_2_processed.md"
        processed2_path.write_text("# Processed 2")
        
        chain = file_processing_service.process_to_next_iteration(
            chain, processed2_path, "test_step", FileStatus.COMPLETED
        )
        
        # Get processing history
        history = file_processing_service.get_processing_history(chain)
        
        assert history.original_file_path == original_path
        assert history.current_iteration == 2
        assert history.total_iterations == 3  # Original + 2 processed
        assert len(history.iterations) == 3

    def test_cleanup_processing_artifacts(self, file_processing_service, temp_dir, sample_files):
        """Test cleaning up processing artifacts."""
        original_path = temp_dir / "document1.md"
        
        # Clean up artifacts, keeping latest
        remaining_files = file_processing_service.cleanup_processing_artifacts(
            original_path, keep_latest=True, remove_backups=False
        )
        
        # Should keep original and latest processed file
        assert len(remaining_files) == 2
        assert original_path in remaining_files
        assert any("document1_2_processed.md" in str(f) for f in remaining_files)

    def test_create_backup_file(self, file_processing_service, temp_dir):
        """Test creating backup files."""
        original_file = temp_dir / "backup_test.md"
        original_file.write_text("# Backup Test")
        
        backup_path = file_processing_service.create_backup_file(original_file)
        
        assert backup_path.exists()
        assert backup_path != original_file
        assert "backup" in backup_path.name
        assert backup_path.read_text() == original_file.read_text()

    def test_restore_from_backup(self, file_processing_service, temp_dir):
        """Test restoring from backup."""
        original_file = temp_dir / "restore_test.md"
        original_file.write_text("# Original Content")
        
        # Create backup
        backup_path = file_processing_service.create_backup_file(original_file)
        
        # Modify original
        original_file.write_text("# Modified Content")
        
        # Restore from backup
        file_processing_service.restore_from_backup(original_file, backup_path)
        
        assert original_file.read_text() == "# Original Content"