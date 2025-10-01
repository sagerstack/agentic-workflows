import yaml
from pydantic import ValidationError

from workflow_engine.application.services import WorkflowParser
from workflow_engine.domain.models.workflow import Workflow
from workflow_engine.domain.exceptions import WorkflowDomainError

class YamlParser(WorkflowParser):
    """A parser for YAML workflow files."""

    def parse(self, yaml_content: str) -> Workflow:
        """
        Parses a YAML string and returns a Workflow object.

        Args:
            yaml_content: The YAML string to parse.

        Returns:
            A validated Workflow object.

        Raises:
            WorkflowDomainError: If the YAML is invalid or does not match the
                                 Workflow model schema.
        """
        try:
            data = yaml.safe_load(yaml_content)
            if data is None:
                raise WorkflowDomainError("YAML content is empty or invalid.")
            
            workflow = Workflow(**data)
            return workflow
        except yaml.YAMLError as e:
            raise WorkflowDomainError(f"Invalid YAML syntax: {e}") from e
        except ValidationError as e:
            raise WorkflowDomainError(f"Workflow validation failed: {e}") from e
        except Exception as e:
            # Catch any other unexpected errors during parsing/instantiation
            raise WorkflowDomainError(f"An unexpected error occurred during parsing: {e}") from e
