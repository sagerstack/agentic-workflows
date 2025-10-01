import os
from typing import List, Tuple

from ...application.services import FileSystem as FileSystemInterface

class FileSystemAdapter(FileSystemInterface):
    """A concrete adapter for interacting with the local file system."""

    def read_file(self, file_path: str) -> str:
        """
        Reads the content of a file.

        Args:
            file_path: The path to the file.

        Returns:
            The content of the file as a string.

        Raises:
            FileNotFoundError: If the file does not exist.
            IOError: For other I/O related errors.
        """
        try:
            with open(file_path, 'r') as f:
                return f.read()
        except FileNotFoundError:
            raise
        except PermissionError:
            raise
        except Exception as e:
            raise IOError(f"Error reading file {file_path}: {e}") from e

    def write_file(self, file_path: str, content: str) -> None:
        """
        Writes content to a file.

        Args:
            file_path: The path to the file.
            content: The content to write.

        Raises:
            IOError: For I/O related errors.
        """
        try:
            with open(file_path, 'w') as f:
                f.write(content)
        except PermissionError:
            raise
        except Exception as e:
            raise IOError(f"Error writing to file {file_path}: {e}") from e

    def list_directory(self, directory_path: str) -> Tuple[List[str], List[str]]:
        """
        Lists files and subdirectories within a given directory.

        Args:
            directory_path: The path to the directory.

        Returns:
            A tuple containing two lists: (files, directories).

        Raises:
            FileNotFoundError: If the directory does not exist.
            IOError: For other I/O related errors.
        """
        files = []
        dirs = []
        try:
            for item in os.listdir(directory_path):
                item_path = os.path.join(directory_path, item)
                if os.path.isfile(item_path):
                    files.append(item)
                elif os.path.isdir(item_path):
                    dirs.append(item)
            return files, dirs
        except FileNotFoundError:
            raise
        except Exception as e:
            raise IOError(f"Error listing directory {directory_path}: {e}") from e

    def file_exists(self, file_path: str) -> bool:
        """
        Checks if a file exists.

        Args:
            file_path: The path to the file.

        Returns:
            True if the file exists, False otherwise.
        """
        return os.path.isfile(file_path)

    def create_directory(self, directory_path: str) -> None:
        """
        Creates a directory (and parent directories if needed).

        Args:
            directory_path: The path to the directory to create.

        Raises:
            IOError: For I/O related errors.
        """
        try:
            os.makedirs(directory_path, exist_ok=True)
        except PermissionError:
            raise
        except Exception as e:
            raise IOError(f"Error creating directory {directory_path}: {e}") from e
