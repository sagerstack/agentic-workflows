import pytest
from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser
from workflow_engine.domain.models import Workflow, Step, AgentType, ExecutionMode

class TestYamlParser:
    def test_parse_valid_yaml(self):
        """
        Tests that a valid YAML string is correctly parsed into a Workflow object.
        """
        yaml_content = """
        name: Test Workflow
        inputs: []
        settings:
          execution_mode: single
        steps:
          - id: step1
            name: First Step
            prompt: "Do something"
            agent: gemini_cli
            model: gemini-pro
        """
        
        parser = YamlParser()
        workflow = parser.parse(yaml_content)
        
        assert isinstance(workflow, Workflow)
        assert workflow.name == "Test Workflow"
        assert workflow.settings.execution_mode == ExecutionMode.SINGLE
        assert len(workflow.steps) == 1
        assert workflow.steps[0].id == "step1"
        assert workflow.steps[0].agent == AgentType.GEMINI_CLI

    def test_parse_invalid_yaml_raises_error(self):
        """
        Tests that parsing a syntactically incorrect YAML string raises an error.
        """
        invalid_yaml_content = "name: Test Workflow\n  settings: indented-wrong"
        
        parser = YamlParser()
        
        with pytest.raises(Exception): # In a real implementation, this would be a specific parsing error
            parser.parse(invalid_yaml_content)

    def test_parse_missing_required_field_raises_error(self):
        """
        Tests that YAML missing a required field raises a validation error.
        """
        yaml_content_missing_steps = """
        name: Test Workflow
        inputs: []
        settings:
          execution_mode: single
        """
        
        parser = YamlParser()
        
        with pytest.raises(Exception): # This would be a specific validation error
            parser.parse(yaml_content_missing_steps)