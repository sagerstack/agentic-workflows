"""
Custom Template Service for Workflow Engine.

Provides a custom template system using [% %] syntax instead of Jinja2 to avoid conflicts.
Supports conditional logic with if/else/endif statements and integrates with variable substitution.
"""

import re
import logging
from typing import Dict, Any, Optional


class TemplateProcessingError(Exception):
    """Exception raised when template processing fails."""

    def __init__(self, message: str, template: str, context: Dict[str, Any]):
        super().__init__(message)
        self.template = template
        self.context = context


class TemplateService:
    """
    Custom template service with [% %] syntax for conditional logic.

    Supports:
    - [% if condition %] ... [% else %] ... [% endif %]
    - Comparison operators: ==, !=, <, <=, >, >=
    - Variables: iteration_number, step_id, workflow_name
    - Preserves ${variable} syntax for later variable substitution
    """

    def __init__(self, debug: bool = False):
        """
        Initialize the template service.

        Args:
            debug: Enable debug logging for template processing
        """
        self.debug = debug
        self.logger = logging.getLogger(__name__)

        if self.debug:
            self.logger.setLevel(logging.DEBUG)

        # Pattern to match template blocks: [% if condition %], [% else %], [% endif %]
        self.block_pattern = re.compile(r"\[%\s*(.*?)\s*%\]")

        # Pattern to parse condition: variable operator value
        self.condition_pattern = re.compile(r"(\w+)\s*([=!<>]+)\s*(.+)")

    def process_template(self, template: str, context: Dict[str, Any]) -> str:
        """
        Process a template with conditional logic using [% %] syntax.

        Args:
            template: Template string with conditional blocks
            context: Context variables for condition evaluation

        Returns:
            Processed template with conditions resolved

        Raises:
            TemplateProcessingError: If template syntax is invalid
        """
        if self.debug:
            self.logger.debug(
                "Processing template",
                extra={
                    "template": template[:200],  # Truncate for logging
                    "context": context,
                },
            )

        try:
            result = self._process_conditional_blocks(template, context)

            if self.debug:
                self.logger.debug(
                    "Template processing completed",
                    extra={
                        "original_length": len(template),
                        "result_length": len(result),
                    },
                )

            return result

        except Exception as e:
            if isinstance(e, TemplateProcessingError):
                raise
            else:
                raise TemplateProcessingError(
                    f"Unexpected error during template processing: {str(e)}",
                    template,
                    context,
                )

    def _process_conditional_blocks(
        self, template: str, context: Dict[str, Any]
    ) -> str:
        """
        Process all conditional blocks in the template.

        Args:
            template: Template string
            context: Context variables

        Returns:
            Template with conditional blocks processed
        """
        result = template

        while True:
            # Find the first complete if-endif block
            if_match = self._find_if_block(result, context)
            if not if_match:
                break

            start_pos, end_pos, if_content, else_content, condition = if_match

            # Evaluate the condition
            condition_result = self._evaluate_condition(condition, context)

            # Choose content based on condition result
            chosen_content = if_content if condition_result else (else_content or "")

            # Replace the entire block with the chosen content
            result = result[:start_pos] + chosen_content + result[end_pos:]

        return result

    def _find_if_block(self, template: str, context: Dict[str, Any]) -> Optional[tuple]:
        """
        Find the first complete if-endif block in the template.

        Args:
            template: Template string
            context: Context variables for error reporting

        Returns:
            Tuple of (start_pos, end_pos, if_content, else_content, condition) or None
        """
        # Find all template blocks
        blocks = list(self.block_pattern.finditer(template))

        if not blocks:
            return None

        # Look for if statements
        for i, block in enumerate(blocks):
            block_content = block.group(1).strip()

            if block_content.startswith("if "):
                # Found an if statement, now find corresponding else and endif
                condition = block_content[3:].strip()  # Remove 'if '
                if_start = block.start()
                if_content_start = block.end()

                # Look for else and endif
                else_pos = None
                endif_pos = None
                nesting_level = 0

                for j in range(i + 1, len(blocks)):
                    inner_block = blocks[j]
                    inner_content = inner_block.group(1).strip()

                    if inner_content.startswith("if "):
                        nesting_level += 1
                    elif inner_content == "endif":
                        if nesting_level == 0:
                            endif_pos = j
                            break
                        else:
                            nesting_level -= 1
                    elif inner_content == "else" and nesting_level == 0:
                        if else_pos is None:  # Only take the first else at this level
                            else_pos = j

                if endif_pos is None:
                    raise TemplateProcessingError(
                        f"Missing endif for if statement at position {if_start}",
                        template,
                        context,
                    )

                # Check for nested conditions (not supported)
                # We need to check if there were any nested if statements encountered
                nested_ifs_found = False
                for j in range(i + 1, endif_pos):
                    if j < len(blocks):
                        inner_content = blocks[j].group(1).strip()
                        if inner_content.startswith("if "):
                            nested_ifs_found = True
                            break

                if nested_ifs_found:
                    raise TemplateProcessingError(
                        "Nested conditions are not supported", template, context
                    )

                # Extract content
                if else_pos is not None:
                    if_content = template[if_content_start : blocks[else_pos].start()]
                    else_content = template[
                        blocks[else_pos].end() : blocks[endif_pos].start()
                    ]
                else:
                    if_content = template[if_content_start : blocks[endif_pos].start()]
                    else_content = None

                end_pos = blocks[endif_pos].end()

                return (if_start, end_pos, if_content, else_content, condition)

        # Check for orphaned else or endif
        for block in blocks:
            block_content = block.group(1).strip()
            if block_content == "else":
                raise TemplateProcessingError(
                    "Unexpected else without matching if statement", template, context
                )
            elif block_content == "endif":
                raise TemplateProcessingError(
                    "Unexpected endif without matching if statement", template, context
                )

        return None

    def _evaluate_condition(self, condition: str, context: Dict[str, Any]) -> bool:
        """
        Evaluate a condition string.

        Args:
            condition: Condition string like "iteration_number == 1"
            context: Context variables

        Returns:
            Boolean result of condition evaluation
        """
        condition = condition.strip()

        # Parse the condition
        match = self.condition_pattern.match(condition)
        if not match:
            raise TemplateProcessingError(
                f"Invalid condition syntax: {condition}", condition, context
            )

        variable_name = match.group(1)
        operator = match.group(2)
        value_str = match.group(3).strip()

        # Get variable value from context
        variable_value = context.get(variable_name)

        # Parse the comparison value
        comparison_value = self._parse_value(value_str)

        # Perform comparison
        return self._compare_values(variable_value, operator, comparison_value)

    def _parse_value(self, value_str: str) -> Any:
        """
        Parse a value string to appropriate Python type.

        Args:
            value_str: String representation of value

        Returns:
            Parsed value
        """
        value_str = value_str.strip()

        # Remove quotes for string values
        if (value_str.startswith("'") and value_str.endswith("'")) or (
            value_str.startswith('"') and value_str.endswith('"')
        ):
            return value_str[1:-1]

        # Try to parse as integer
        try:
            return int(value_str)
        except ValueError:
            pass

        # Try to parse as float
        try:
            return float(value_str)
        except ValueError:
            pass

        # Return as string
        return value_str

    def _compare_values(self, left: Any, operator: str, right: Any) -> bool:
        """
        Compare two values using the specified operator.

        Args:
            left: Left operand
            operator: Comparison operator
            right: Right operand

        Returns:
            Boolean result of comparison
        """
        # Handle None values (missing context variables)
        if left is None:
            left = 0 if isinstance(right, (int, float)) else ""

        # Ensure types match for comparison
        if type(left) != type(right):
            # Try to convert to same type
            if isinstance(left, (int, float)) and isinstance(right, (int, float)):
                pass  # Both numeric, comparison will work
            elif isinstance(left, str) or isinstance(right, str):
                # Convert both to string
                left = str(left)
                right = str(right)

        # Perform comparison
        if operator == "==":
            return bool(left == right)
        elif operator == "!=":
            return bool(left != right)
        elif operator == "<":
            return bool(left < right)
        elif operator == "<=":
            return bool(left <= right)
        elif operator == ">":
            return bool(left > right)
        elif operator == ">=":
            return bool(left >= right)
        else:
            raise TemplateProcessingError(
                f"Unsupported operator: {operator}", f"{left} {operator} {right}", {}
            )
