import pytest
from unittest.mock import mock_open, patch, MagicMock
import os

from workflow_engine.infrastructure.file_system.file_system_adapter import FileSystemAdapter
from workflow_engine.application.services import FileSystem as FileSystemInterface

class TestFileSystemAdapter:
    def test_file_system_adapter_inherits_from_interface(self):
        """
        Ensures FileSystemAdapter correctly inherits from FileSystemInterface.
        """
        adapter = FileSystemAdapter()
        assert isinstance(adapter, FileSystemInterface)

    def test_read_file_success(self):
        """
        Tests successful reading of a file.
        """
        mock_file_content = "Hello, world!\nThis is a test."
        with patch("builtins.open", mock_open(read_data=mock_file_content)) as mock_file:
            adapter = FileSystemAdapter()
            content = adapter.read_file("/path/to/file.txt")
            mock_file.assert_called_once_with("/path/to/file.txt", "r")
            assert content == mock_file_content

    def test_read_file_not_found(self):
        """
        Tests reading a non-existent file raises FileNotFoundError.
        """
        with patch("builtins.open", side_effect=FileNotFoundError):
            adapter = FileSystemAdapter()
            with pytest.raises(FileNotFoundError):
                adapter.read_file("/path/to/nonexistent.txt")

    def test_write_file_success(self):
        """
        Tests successful writing to a file.
        """
        mock_file_content = "New content to write."
        with patch("builtins.open", mock_open()) as mock_file:
            adapter = FileSystemAdapter()
            adapter.write_file("/path/to/output.txt", mock_file_content)
            mock_file.assert_called_once_with("/path/to/output.txt", "w")
            mock_file().write.assert_called_once_with(mock_file_content)

    def test_write_file_permission_denied(self):
        """
        Tests writing to a file with permission denied raises PermissionError.
        """
        with patch("builtins.open", side_effect=PermissionError):
            adapter = FileSystemAdapter()
            with pytest.raises(PermissionError):
                adapter.write_file("/path/to/protected.txt", "content")

    def test_list_directory_success(self):
        """
        Tests successful listing of directory contents.
        """
        mock_listdir_result = ["file1.txt", "subdir", "file2.py"]
        with patch("os.listdir", return_value=mock_listdir_result) as mock_os_listdir:
            with patch("os.path.isfile", side_effect=lambda x: x.endswith(".txt") or x.endswith(".py")):
                with patch("os.path.isdir", side_effect=lambda x: x.endswith("subdir")):
                    adapter = FileSystemAdapter()
                    files, dirs = adapter.list_directory("/test_dir")
                    mock_os_listdir.assert_called_once_with("/test_dir")
                    assert sorted(files) == sorted(["file1.txt", "file2.py"])
                    assert sorted(dirs) == sorted(["subdir"])

    def test_list_directory_not_found(self):
        """
        Tests listing a non-existent directory raises FileNotFoundError.
        """
        with patch("builtins.open", side_effect=FileNotFoundError):
            adapter = FileSystemAdapter()
            with pytest.raises(FileNotFoundError):
                adapter.list_directory("/path/to/nonexistent_dir")

    def test_list_directory_empty(self):
        """
        Tests listing an empty directory returns empty lists.
        """
        with patch("os.listdir", return_value=[]) as mock_os_listdir:
            adapter = FileSystemAdapter()
            files, dirs = adapter.list_directory("/empty_dir")
            mock_os_listdir.assert_called_once_with("/empty_dir")
            assert files == []
            assert dirs == []