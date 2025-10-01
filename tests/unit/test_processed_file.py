"""
Unit tests for ProcessedFile domain model.

This module contains comprehensive tests for the ProcessedFile value object,
FileMetadata, FileStatus, and FileProcessingChain classes.
"""

import hashlib
import os
import tempfile
import pytest
from datetime import datetime, timezone
from pathlib import Path
from pydantic import ValidationError

from workflow_engine.domain.models.processed_file import (
    ProcessedFile,
    FileMetadata,
    FileStatus,
    FileProcessingChain,
)
from workflow_engine.domain.exceptions import FileProcessingError, FileValidationError


class TestFileMetadata:
    """Test FileMetadata value object."""

    def test_file_metadata_creation(self):
        """Test basic FileMetadata creation."""
        now = datetime.now(timezone.utc)
        metadata = FileMetadata(
            file_size_bytes=1024,
            checksum_md5="d41d8cd98f00b204e9800998ecf8427e",
            checksum_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            created_at=now,
            modified_at=now,
            mime_type="text/plain"
        )

        assert metadata.file_size_bytes == 1024
        assert metadata.checksum_md5 == "d41d8cd98f00b204e9800998ecf8427e"
        assert metadata.checksum_sha256 == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        assert metadata.created_at == now
        assert metadata.modified_at == now
        assert metadata.mime_type == "text/plain"

    def test_file_metadata_invalid_size(self):
        """Test FileMetadata with invalid file size."""
        with pytest.raises(ValidationError):
            FileMetadata(
                file_size_bytes=-1,
                checksum_md5="d41d8cd98f00b204e9800998ecf8427e",
                created_at=datetime.now(timezone.utc),
                modified_at=datetime.now(timezone.utc)
            )

    def test_file_metadata_invalid_md5(self):
        """Test FileMetadata with invalid MD5 checksum."""
        with pytest.raises(ValidationError):
            FileMetadata(
                file_size_bytes=1024,
                checksum_md5="invalid_md5",
                created_at=datetime.now(timezone.utc),
                modified_at=datetime.now(timezone.utc)
            )

    def test_file_metadata_invalid_sha256(self):
        """Test FileMetadata with invalid SHA256 checksum."""
        with pytest.raises(ValidationError):
            FileMetadata(
                file_size_bytes=1024,
                checksum_md5="d41d8cd98f00b204e9800998ecf8427e",
                checksum_sha256="invalid_sha256",
                created_at=datetime.now(timezone.utc),
                modified_at=datetime.now(timezone.utc)
            )

    def test_file_metadata_case_insensitive_checksums(self):
        """Test FileMetadata normalizes checksums to lowercase."""
        metadata = FileMetadata(
            file_size_bytes=1024,
            checksum_md5="D41D8CD98F00B204E9800998ECF8427E",
            checksum_sha256="E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855",
            created_at=datetime.now(timezone.utc),
            modified_at=datetime.now(timezone.utc)
        )

        assert metadata.checksum_md5 == "d41d8cd98f00b204e9800998ecf8427e"
        assert metadata.checksum_sha256 == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

    def test_file_metadata_from_file_path(self):
        """Test creating FileMetadata from actual file."""
        # Create a temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write("# Test Document\n\nThis is a test.")
            temp_path = Path(f.name)

        try:
            metadata = FileMetadata.from_file_path(temp_path)

            assert metadata.file_size_bytes > 0
            assert len(metadata.checksum_md5) == 32
            assert len(metadata.checksum_sha256) == 64
            assert metadata.created_at is not None
            assert metadata.modified_at is not None
            assert metadata.mime_type == "text/markdown"

            # Verify checksums are correct
            content = temp_path.read_bytes()
            expected_md5 = hashlib.md5(content).hexdigest()
            expected_sha256 = hashlib.sha256(content).hexdigest()

            assert metadata.checksum_md5 == expected_md5
            assert metadata.checksum_sha256 == expected_sha256

        finally:
            temp_path.unlink()

    def test_file_metadata_from_nonexistent_file(self):
        """Test FileMetadata creation from non-existent file."""
        with pytest.raises(FileProcessingError):
            FileMetadata.from_file_path(Path("/nonexistent/file.txt"))

    def test_file_metadata_mime_type_detection(self):
        """Test MIME type detection for various file extensions."""
        test_cases = [
            ('.md', 'text/markdown'),
            ('.txt', 'text/plain'),
            ('.json', 'application/json'),
            ('.py', 'text/x-python'),
            ('.yaml', 'text/yaml'),
            ('.yml', 'text/yaml'),
            ('.unknown', None)
        ]

        for suffix, expected_mime in test_cases:
            with tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False) as f:
                f.write("test content")
                temp_path = Path(f.name)

            try:
                metadata = FileMetadata.from_file_path(temp_path)
                assert metadata.mime_type == expected_mime
            finally:
                temp_path.unlink()


class TestProcessedFile:
    """Test ProcessedFile value object."""

    @pytest.fixture
    def temp_file(self):
        """Create a temporary file for testing."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write("# Original Document\n\nThis is the original content.")
            temp_path = Path(f.name)

        yield temp_path
        if temp_path.exists():
            temp_path.unlink()

    @pytest.fixture
    def file_metadata(self, temp_file):
        """Create FileMetadata for testing."""
        return FileMetadata.from_file_path(temp_file)

    def test_processed_file_creation_original(self, temp_file):
        """Test creating original ProcessedFile."""
        workflow_id = "test-workflow-123"
        step_id = "test-step-1"

        processed_file = ProcessedFile.create_original(
            file_path=temp_file,
            workflow_execution_id=workflow_id,
            step_id=step_id
        )

        assert processed_file.original_path == temp_file
        assert processed_file.current_path == temp_file
        assert processed_file.iteration == 0
        assert processed_file.status == FileStatus.PENDING
        assert processed_file.workflow_execution_id == workflow_id
        assert processed_file.step_id == step_id
        assert processed_file.is_original
        assert not processed_file.is_processed
        assert processed_file.file_id.startswith(f"{temp_file.stem}_0_")

    def test_processed_file_creation_processed(self, temp_file, file_metadata):
        """Test creating processed ProcessedFile."""
        # Create original file
        workflow_id = "test-workflow-123"
        original_file = ProcessedFile.create_original(temp_file, workflow_id, "step-1")

        # Create processed file
        processed_path = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        processed_path.write_text("# Processed Document\n\nThis is the processed content.")

        try:
            processed_file = ProcessedFile.create_processed(
                parent_file=original_file,
                processed_file_path=processed_path,
                step_id="step-2"
            )

            assert processed_file.original_path == temp_file
            assert processed_file.current_path == processed_path
            assert processed_file.iteration == 1
            assert processed_file.status == FileStatus.COMPLETED
            assert processed_file.workflow_execution_id == workflow_id
            assert processed_file.step_id == "step-2"
            assert not processed_file.is_original
            assert processed_file.is_processed
            assert processed_file.parent_file_id == original_file.file_id

        finally:
            if processed_path.exists():
                processed_path.unlink()

    def test_processed_file_invalid_paths(self, file_metadata):
        """Test ProcessedFile with invalid paths."""
        workflow_id = "test-workflow-123"

        # Relative path should fail
        with pytest.raises(ValidationError):
            ProcessedFile(
                original_path=Path("relative/path.md"),
                current_path=Path("/absolute/path.md"),
                iteration=0,
                metadata=file_metadata,
                workflow_execution_id=workflow_id
            )

    def test_processed_file_path_naming_validation(self, temp_file, file_metadata):
        """Test that current_path validates against naming convention."""
        workflow_id = "test-workflow-123"

        # For iteration 0, current_path must match original_path
        with pytest.raises(ValidationError):
            ProcessedFile(
                original_path=temp_file,
                current_path=temp_file.parent / "different_file.md",
                iteration=0,
                metadata=file_metadata,
                workflow_execution_id=workflow_id
            )

        # For iteration > 0, current_path must follow naming convention
        with pytest.raises(ValidationError):
            ProcessedFile(
                original_path=temp_file,
                current_path=temp_file.parent / "wrong_name.md",
                iteration=1,
                metadata=file_metadata,
                workflow_execution_id=workflow_id
            )

    def test_generate_processed_path(self, temp_file):
        """Test processed path generation."""
        # Test valid iterations
        path_1 = ProcessedFile.generate_processed_path(temp_file, 1)
        expected_1 = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        assert path_1 == expected_1

        path_2 = ProcessedFile.generate_processed_path(temp_file, 2)
        expected_2 = temp_file.parent / f"{temp_file.stem}_2_processed{temp_file.suffix}"
        assert path_2 == expected_2

        # Test invalid iteration
        with pytest.raises(ValueError):
            ProcessedFile.generate_processed_path(temp_file, 0)

    def test_parse_processed_filename(self, temp_file):
        """Test parsing processed filenames."""
        # Valid processed filename
        processed_path = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        original_stem, iteration = ProcessedFile.parse_processed_filename(processed_path)
        assert original_stem == temp_file.stem
        assert iteration == 1

        # Complex filename with underscores
        complex_path = Path("/test/my_complex_file_name_3_processed.md")
        original_stem, iteration = ProcessedFile.parse_processed_filename(complex_path)
        assert original_stem == "my_complex_file_name"
        assert iteration == 3

        # Invalid filename (not processed)
        with pytest.raises(FileValidationError):
            ProcessedFile.parse_processed_filename(temp_file)

        # Invalid filename (missing iteration)
        invalid_path = Path("/test/file_processed.md")
        with pytest.raises(FileValidationError):
            ProcessedFile.parse_processed_filename(invalid_path)

        # Invalid filename (non-numeric iteration)
        invalid_path = Path("/test/file_abc_processed.md")
        with pytest.raises(FileValidationError):
            ProcessedFile.parse_processed_filename(invalid_path)

    def test_processed_file_state_transitions(self, temp_file):
        """Test ProcessedFile state transitions."""
        # Create original file
        workflow_id = "test-workflow-123"
        original_file = ProcessedFile.create_original(temp_file, workflow_id)

        # Start processing
        processing_file = original_file.start_processing("step-1")
        assert processing_file.status == FileStatus.PROCESSING
        assert processing_file.step_id == "step-1"
        assert processing_file.processing_started_at is not None

        # Create processed file path
        processed_path = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        processed_path.write_text("# Processed Content")

        try:
            # Complete processing
            completed_file = processing_file.complete_processing(processed_path)
            assert completed_file.status == FileStatus.COMPLETED
            assert completed_file.current_path == processed_path
            assert completed_file.processing_completed_at is not None
            assert completed_file.processing_duration_seconds is not None

            # Fail processing
            failed_file = processing_file.fail_processing("Processing failed")
            assert failed_file.status == FileStatus.FAILED
            assert failed_file.error_message == "Processing failed"
            assert failed_file.processing_completed_at is not None

            # Archive
            archived_file = completed_file.archive()
            assert archived_file.status == FileStatus.ARCHIVED

        finally:
            if processed_path.exists():
                processed_path.unlink()

    def test_processed_file_next_iteration_path(self, temp_file):
        """Test getting next iteration path."""
        workflow_id = "test-workflow-123"
        original_file = ProcessedFile.create_original(temp_file, workflow_id)

        next_path = original_file.get_next_iteration_path()
        expected_path = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        assert next_path == expected_path

    def test_processed_file_same_processing_chain(self, temp_file):
        """Test checking if files belong to same processing chain."""
        workflow_id = "test-workflow-123"
        different_workflow_id = "different-workflow-456"

        file1 = ProcessedFile.create_original(temp_file, workflow_id)
        file2 = ProcessedFile.create_original(temp_file, workflow_id)
        file3 = ProcessedFile.create_original(temp_file, different_workflow_id)

        assert file1.is_same_processing_chain(file2)
        assert not file1.is_same_processing_chain(file3)

    def test_processed_file_to_dict(self, temp_file):
        """Test ProcessedFile serialization to dictionary."""
        workflow_id = "test-workflow-123"
        processed_file = ProcessedFile.create_original(temp_file, workflow_id, "step-1")

        file_dict = processed_file.to_dict()

        assert file_dict['file_id'] == processed_file.file_id
        assert file_dict['original_path'] == str(temp_file)
        assert file_dict['current_path'] == str(temp_file)
        assert file_dict['iteration'] == 0
        assert file_dict['status'] == FileStatus.PENDING.value
        assert file_dict['workflow_execution_id'] == workflow_id
        assert file_dict['step_id'] == "step-1"
        assert file_dict['is_original'] is True
        assert file_dict['is_processed'] is False


class TestFileProcessingChain:
    """Test FileProcessingChain functionality."""

    @pytest.fixture
    def temp_file(self):
        """Create a temporary file for testing."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
            f.write("# Original Document\n\nThis is the original content.")
            temp_path = Path(f.name)

        yield temp_path
        if temp_path.exists():
            temp_path.unlink()

    @pytest.fixture
    def original_file(self, temp_file):
        """Create original ProcessedFile for testing."""
        return ProcessedFile.create_original(temp_file, "test-workflow-123", "step-1")

    @pytest.fixture
    def processing_chain_with_files(self, temp_file, original_file):
        """Create processing chain with multiple processed files."""
        processed_files = []
        cleanup_paths = []

        # Create processed files
        for i in range(1, 4):  # Create 3 processed files
            processed_path = temp_file.parent / f"{temp_file.stem}_{i}_processed{temp_file.suffix}"
            processed_path.write_text(f"# Processed Document {i}\n\nProcessed content {i}")
            cleanup_paths.append(processed_path)

            processed_file = ProcessedFile.create_processed(
                parent_file=processed_files[-1] if processed_files else original_file,
                processed_file_path=processed_path,
                step_id=f"step-{i+1}"
            )
            processed_files.append(processed_file)

        chain = FileProcessingChain(
            original_file=original_file,
            processed_files=processed_files
        )

        yield chain

        # Cleanup
        for path in cleanup_paths:
            if path.exists():
                path.unlink()

    def test_file_processing_chain_creation(self, original_file):
        """Test basic FileProcessingChain creation."""
        chain = FileProcessingChain(original_file=original_file)

        assert chain.original_file == original_file
        assert len(chain.processed_files) == 0
        assert chain.current_file == original_file
        assert chain.total_iterations == 0
        assert chain.chain_length == 1

    def test_file_processing_chain_with_processed_files(self, processing_chain_with_files):
        """Test FileProcessingChain with processed files."""
        chain = processing_chain_with_files

        assert len(chain.processed_files) == 3
        assert chain.current_file == chain.processed_files[-1]
        assert chain.total_iterations == 3
        assert chain.chain_length == 4
        assert chain.current_file.iteration == 3

    def test_file_processing_chain_invalid_sequence(self, original_file, temp_file):
        """Test FileProcessingChain validation with invalid iteration sequence."""
        # Create processed file with wrong iteration
        processed_path = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        processed_path.write_text("Processed content")

        try:
            processed_file = ProcessedFile.create_processed(
                parent_file=original_file,
                processed_file_path=processed_path,
                step_id="step-2"
            )

            # Manually create a file with wrong iteration
            wrong_iteration_file = processed_file.model_copy(update={'iteration': 3})

            with pytest.raises(ValidationError):
                FileProcessingChain(
                    original_file=original_file,
                    processed_files=[wrong_iteration_file]
                )

        finally:
            if processed_path.exists():
                processed_path.unlink()

    def test_file_processing_chain_add_processed_file(self, original_file, temp_file):
        """Test adding processed file to chain."""
        chain = FileProcessingChain(original_file=original_file)

        # Create processed file
        processed_path = temp_file.parent / f"{temp_file.stem}_1_processed{temp_file.suffix}"
        processed_path.write_text("Processed content")

        try:
            processed_file = ProcessedFile.create_processed(
                parent_file=original_file,
                processed_file_path=processed_path,
                step_id="step-2"
            )

            new_chain = chain.add_processed_file(processed_file)

            assert len(new_chain.processed_files) == 1
            assert new_chain.current_file == processed_file
            assert new_chain.total_iterations == 1

        finally:
            if processed_path.exists():
                processed_path.unlink()

    def test_file_processing_chain_get_file_by_iteration(self, processing_chain_with_files):
        """Test getting file by iteration number."""
        chain = processing_chain_with_files

        # Test getting original file
        file_0 = chain.get_file_by_iteration(0)
        assert file_0 == chain.original_file
        assert file_0.iteration == 0

        # Test getting processed files
        file_1 = chain.get_file_by_iteration(1)
        assert file_1.iteration == 1

        file_3 = chain.get_file_by_iteration(3)
        assert file_3.iteration == 3

        # Test invalid iteration
        with pytest.raises(ValueError):
            chain.get_file_by_iteration(4)

        with pytest.raises(ValueError):
            chain.get_file_by_iteration(-1)

    def test_file_processing_chain_rollback(self, processing_chain_with_files):
        """Test rolling back processing chain."""
        chain = processing_chain_with_files

        # Rollback to iteration 1
        rollback_chain = chain.rollback_to_iteration(1)
        assert len(rollback_chain.processed_files) == 1
        assert rollback_chain.current_file.iteration == 1

        # Rollback to original
        original_chain = chain.rollback_to_iteration(0)
        assert len(original_chain.processed_files) == 0
        assert original_chain.current_file == original_chain.original_file

        # Test invalid rollback
        with pytest.raises(ValueError):
            chain.rollback_to_iteration(5)

    def test_file_processing_chain_history(self, processing_chain_with_files):
        """Test getting processing history."""
        chain = processing_chain_with_files

        history = chain.get_processing_history()
        assert len(history) == 4  # Original + 3 processed files

        # Check that history is in order
        assert history[0]['iteration'] == 0
        assert history[1]['iteration'] == 1
        assert history[2]['iteration'] == 2
        assert history[3]['iteration'] == 3

        # Check that all entries have required fields
        for entry in history:
            assert 'file_id' in entry
            assert 'original_path' in entry
            assert 'current_path' in entry
            assert 'iteration' in entry
            assert 'status' in entry

    def test_file_processing_chain_archive_entire_chain(self, processing_chain_with_files):
        """Test archiving entire processing chain."""
        chain = processing_chain_with_files

        archived_chain = chain.archive_entire_chain()

        # Check that all files are archived
        assert archived_chain.original_file.status == FileStatus.ARCHIVED
        for processed_file in archived_chain.processed_files:
            assert processed_file.status == FileStatus.ARCHIVED


class TestFileStatusEnum:
    """Test FileStatus enumeration."""

    def test_file_status_values(self):
        """Test FileStatus enum values."""
        assert FileStatus.PENDING.value == "pending"
        assert FileStatus.PROCESSING.value == "processing"
        assert FileStatus.COMPLETED.value == "completed"
        assert FileStatus.FAILED.value == "failed"
        assert FileStatus.ARCHIVED.value == "archived"

    def test_file_status_comparison(self):
        """Test FileStatus comparison."""
        assert FileStatus.PENDING == FileStatus.PENDING
        assert FileStatus.PENDING != FileStatus.PROCESSING


class TestProcessedFileIntegration:
    """Integration tests for ProcessedFile workflow scenarios."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for testing."""
        with tempfile.TemporaryDirectory() as temp_dir:
            yield Path(temp_dir)

    def test_complete_file_processing_workflow(self, temp_dir):
        """Test a complete file processing workflow with multiple iterations."""
        # Create original file
        original_path = temp_dir / "document.md"
        original_path.write_text("# Original Document\n\nOriginal content.")

        workflow_id = "test-workflow-123"

        try:
            # Step 1: Create original ProcessedFile
            original_file = ProcessedFile.create_original(
                file_path=original_path,
                workflow_execution_id=workflow_id,
                step_id="step-1"
            )

            # Step 2: Start processing
            processing_file = original_file.start_processing("step-1")
            assert processing_file.status == FileStatus.PROCESSING

            # Step 3: Complete first iteration
            processed_path_1 = temp_dir / "document_1_processed.md"
            processed_path_1.write_text("# Processed Document v1\n\nFirst iteration.")

            completed_file_1 = processing_file.complete_processing(processed_path_1)
            assert completed_file_1.status == FileStatus.COMPLETED
            assert completed_file_1.iteration == 0  # This is still the original file object

            # Step 4: Create processed file object for iteration 1
            processed_file_1 = ProcessedFile.create_processed(
                parent_file=original_file,
                processed_file_path=processed_path_1,
                step_id="step-2"
            )
            assert processed_file_1.iteration == 1

            # Step 5: Process second iteration
            processing_file_2 = processed_file_1.start_processing("step-3")
            processed_path_2 = temp_dir / "document_2_processed.md"
            processed_path_2.write_text("# Processed Document v2\n\nSecond iteration.")

            processed_file_2 = ProcessedFile.create_processed(
                parent_file=processed_file_1,
                processed_file_path=processed_path_2,
                step_id="step-3"
            )
            assert processed_file_2.iteration == 2

            # Step 6: Create processing chain
            chain = FileProcessingChain(
                original_file=original_file,
                processed_files=[processed_file_1, processed_file_2]
            )

            assert chain.total_iterations == 2
            assert chain.current_file.iteration == 2
            assert chain.current_file.current_path == processed_path_2

            # Step 7: Verify file naming conventions
            assert processed_path_1.name == "document_1_processed.md"
            assert processed_path_2.name == "document_2_processed.md"

            # Step 8: Test rollback scenario
            rollback_chain = chain.rollback_to_iteration(1)
            assert rollback_chain.current_file.iteration == 1

        finally:
            # Cleanup is handled by temp_dir fixture
            pass

    def test_file_processing_error_scenarios(self, temp_dir):
        """Test error scenarios in file processing."""
        # Create original file
        original_path = temp_dir / "document.md"
        original_path.write_text("# Document\n\nContent.")

        workflow_id = "test-workflow-123"

        try:
            # Create original ProcessedFile
            original_file = ProcessedFile.create_original(
                file_path=original_path,
                workflow_execution_id=workflow_id
            )

            # Test processing failure
            processing_file = original_file.start_processing("step-1")
            failed_file = processing_file.fail_processing("Step execution failed")

            assert failed_file.status == FileStatus.FAILED
            assert failed_file.error_message == "Step execution failed"
            assert failed_file.processing_completed_at is not None

            # Test invalid processed file creation (non-existent file)
            non_existent_path = temp_dir / "nonexistent_1_processed.md"
            with pytest.raises(FileProcessingError):
                ProcessedFile.create_processed(
                    parent_file=original_file,
                    processed_file_path=non_existent_path,
                    step_id="step-2"
                )

        finally:
            # Cleanup is handled by temp_dir fixture
            pass