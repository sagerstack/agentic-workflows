"""
Integration Tests for Enhanced Logging with Complete Workflow Execution

These tests validate the enhanced logging functionality across complete workflow
execution scenarios, ensuring that all logging components work together correctly
and that log correlation works across all workflow components.

Test Coverage:
- Complete workflow execution with enhanced logging
- Log correlation across workflow components
- Error context capture in various failure scenarios
- Cross-iteration logging consistency
- Performance impact validation during workflow execution
"""

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, List
from unittest.mock import Mock, patch, MagicMock
import logging
from io import StringIO

import pytest

from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.exceptions import WorkflowExecutionError, ExecutionErrorContext
from workflow_engine.config import Settings


class TestCompleteWorkflowLoggingIntegration:
    """Test complete workflow execution with enhanced logging integration."""

    def setup_method(self):
        """Set up test environment for each test."""
        self.enhanced_logging_service = EnhancedLoggingService()

        # Create temporary directory for test files
        self.temp_dir = tempfile.mkdtemp()
        self.test_workflow_file = Path(self.temp_dir) / "test_workflow.yaml"

        # Set up logging capture
        self.log_stream = StringIO()
        self.log_handler = logging.StreamHandler(self.log_stream)
        self.log_handler.setLevel(logging.DEBUG)

        # Store original handlers
        self.original_handlers = logging.getLogger().handlers.copy()

        # Clear existing handlers and add our test handler
        logging.getLogger().handlers.clear()
        logging.getLogger().addHandler(self.log_handler)

    def teardown_method(self):
        """Clean up test environment after each test."""
        # Restore original logging handlers
        logging.getLogger().handlers.clear()
        for handler in self.original_handlers:
            logging.getLogger().addHandler(handler)

        # Clean up temporary files
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def create_test_workflow(self, execution_mode: str = "single", step_count: int = 3) -> Workflow:
        """Create a test workflow with specified configuration."""
        steps = []
        for i in range(step_count):
            step = Step(
                id=f"step_{i+1}",
                agent=AgentType.CLAUDE_SONNET,
                prompt=f"Execute step {i+1}: Process data with ${{'input_data'}}",
                file_patterns=[f"*.step{i+1}"]
            )
            steps.append(step)

        settings = WorkflowSettings(
            execution_mode=ExecutionMode.SINGLE if execution_mode == "single" else ExecutionMode.LOOP,
            max_iterations=3 if execution_mode == "loop" else 1,
            max_duration=300,
            max_duration_type="seconds"
        )

        return Workflow(
            name="enhanced_logging_test_workflow",
            inputs=[{"name": "input_data", "value": "test_data"}],
            settings=settings,
            steps=steps
        )

    def extract_logged_events(self) -> List[Dict[str, Any]]:
        """Extract and parse logged events from captured logs."""
        log_content = self.log_stream.getvalue()
        events = []

        for line in log_content.strip().split('\n'):
            if line.strip():
                try:
                    # Try to parse as JSON log
                    if '{' in line and '}' in line:
                        json_part = line[line.find('{'):line.rfind('}')+1]
                        event = json.loads(json_part)
                        events.append(event)
                except json.JSONDecodeError:
                    # If not JSON, create a simple event
                    events.append({"message": line, "level": "info"})

        return events

    def test_complete_workflow_execution_logging_integration(self):
        """Test complete workflow execution with enhanced logging."""
        workflow = self.create_test_workflow(execution_mode="single", step_count=2)

        # Mock the agent execution to simulate successful workflow execution
        with patch('workflow_engine.infrastructure.agents.claude_cli_agent.ClaudeCliAgent') as mock_agent_class:
            mock_agent = Mock()
            mock_agent.execute.return_value = "Step completed successfully"
            mock_agent_class.return_value = mock_agent

            with patch('workflow_engine.container.Container') as mock_container:
                mock_container_instance = Mock()
                mock_container.return_value = mock_container_instance
                mock_container_instance.get.return_value = self.enhanced_logging_service

                # Create execution context
                execution_context = WorkflowExecutionContext(
                    workflow=workflow,
                    inputs={"input_data": "test_integration_data"}
                )

                # Execute workflow with enhanced logging
                use_case = ExecuteWorkflowUseCase()

                # Mock the file system and other dependencies
                with patch('workflow_engine.infrastructure.file_system.file_system_adapter.FileSystemAdapter') as mock_fs:
                    mock_fs_instance = Mock()
                    mock_fs_instance.write_file.return_value = None
                    mock_fs_instance.read_file.return_value = "test content"
                    mock_fs.return_value = mock_fs_instance

                    # Execute workflow
                    result = use_case.execute(workflow, {"input_data": "test_integration_data"})

                    # Verify workflow execution completed
                    assert result is not None

                    # Extract and analyze logged events
                    events = self.extract_logged_events()

                    # Verify comprehensive logging occurred
                    self.verify_workflow_lifecycle_logging(events)
                    self.verify_step_execution_logging(events)
                    self.verify_correlation_consistency(events)

    def test_cross_iteration_logging_consistency(self):
        """Test logging consistency across multiple iterations in loop mode."""
        workflow = self.create_test_workflow(execution_mode="loop", step_count=2)

        iteration_logs = []

        for iteration in range(3):
            # Simulate iteration execution with enhanced logging
            execution_context = WorkflowExecutionContext(
                workflow=workflow,
                inputs={"input_data": f"iteration_{iteration}_data"}
            )

            # Log iteration start
            self.enhanced_logging_service.log_iteration_start(
                execution_id=f"exec-{iteration}",
                workflow_name=workflow.name,
                iteration_number=iteration + 1,
                iteration_context={
                    "iteration_variables": {"iteration_data": f"data_{iteration}"},
                    "previous_iteration_outputs": f"output_{iteration-1}" if iteration > 0 else None
                }
            )

            # Log step executions within iteration
            for step_idx, step in enumerate(workflow.steps):
                self.enhanced_logging_service.log_step_start(
                    execution_id=f"exec-{iteration}",
                    step_id=step.id,
                    step_context={
                        "iteration": iteration + 1,
                        "step_index": step_idx,
                        "agent_type": step.agent.value,
                        "prompt_template": step.prompt
                    }
                )

                # Simulate step completion
                step_output = f"Step {step.id} completed in iteration {iteration + 1}"
                self.enhanced_logging_service.log_step_completion(
                    execution_id=f"exec-{iteration}",
                    step_id=step.id,
                    output=step_output,
                    step_metrics={
                        "execution_duration": 1.5 + iteration * 0.2,
                        "output_size": len(step_output),
                        "iteration": iteration + 1
                    }
                )

            # Log iteration completion
            self.enhanced_logging_service.log_iteration_completion(
                execution_id=f"exec-{iteration}",
                workflow_name=workflow.name,
                iteration_number=iteration + 1,
                iteration_summary={
                    "steps_completed": len(workflow.steps),
                    "total_duration": 3.0 + iteration * 0.5,
                    "outputs_generated": len(workflow.steps)
                }
            )

            # Capture logs for this iteration
            iteration_events = self.extract_logged_events()
            iteration_logs.append(iteration_events)

            # Clear log stream for next iteration
            self.log_stream.truncate(0)
            self.log_stream.seek(0)

        # Verify cross-iteration consistency
        self.verify_cross_iteration_consistency(iteration_logs)

    def test_error_context_capture_integration(self):
        """Test error context capture during workflow execution failures."""
        workflow = self.create_test_workflow(execution_mode="single", step_count=2)

        # Create error context for step failure
        error_context = ExecutionErrorContext(
            execution_id="exec-error-integration",
            workflow_name=workflow.name,
            current_iteration=1,
            step_id="step_2",
            agent_type="claude_sonnet",
            execution_phase="step_execution",
            available_variables={"input_data": "test_data", "step_1_output": "previous_result"},
            prompt_template="Execute step 2: Process data with ${input_data}",
            workflow_state={
                "completed_steps": ["step_1"],
                "current_step": "step_2",
                "total_steps": 2,
                "execution_start_time": "2024-01-01T10:00:00Z"
            }
        )

        # Create workflow execution error
        workflow_error = WorkflowExecutionError(
            message="Step execution failed: Agent timeout during processing",
            context=error_context,
            recovery_suggestions=[
                "Increase step timeout configuration",
                "Retry step with simplified prompt",
                "Check agent availability and configuration"
            ],
            technical_details={
                "agent_type": "claude_sonnet",
                "timeout_seconds": 120,
                "elapsed_seconds": 125,
                "last_response": "Processing..."
            }
        )

        # Log the error using enhanced logging
        self.enhanced_logging_service.log_workflow_execution_error(workflow_error)

        # Extract and verify error logging
        events = self.extract_logged_events()

        # Verify comprehensive error context capture
        error_events = [e for e in events if e.get('level') == 'ERROR' or 'error' in e.get('message', '').lower()]
        assert len(error_events) > 0, "No error events found in logs"

        # Verify error context completeness
        for event in error_events:
            if 'extra' in event or 'error_context' in event:
                self.verify_error_context_completeness(event)

    def test_performance_impact_during_workflow_execution(self):
        """Test performance impact of enhanced logging during workflow execution."""
        workflow = self.create_test_workflow(execution_mode="single", step_count=5)

        # Measure execution time with enhanced logging
        start_time = time.time()

        for step in workflow.steps:
            # Simulate step execution with comprehensive logging
            step_start_time = time.time()

            self.enhanced_logging_service.log_step_start(
                execution_id="exec-performance-test",
                step_id=step.id,
                step_context={
                    "agent_type": step.agent.value,
                    "prompt_template": step.prompt,
                    "file_patterns": step.file_patterns or [],
                    "performance_test": True
                }
            )

            # Simulate step processing
            time.sleep(0.01)  # Small delay to simulate work

            # Log detailed step information
            self.enhanced_logging_service.log_variable_resolution_with_context(
                template=step.prompt,
                context_variables={"input_data": "performance_test_data"},
                missing_variables=[]
            )

            step_end_time = time.time()
            step_duration = step_end_time - step_start_time

            self.enhanced_logging_service.log_step_completion(
                execution_id="exec-performance-test",
                step_id=step.id,
                output=f"Step {step.id} completed successfully",
                step_metrics={
                    "execution_duration": step_duration,
                    "logging_overhead_measured": True,
                    "step_index": workflow.steps.index(step)
                }
            )

        total_duration = time.time() - start_time

        # Verify performance impact is within acceptable limits
        # For 5 steps with logging, total overhead should be minimal
        assert total_duration < 1.0, f"Enhanced logging caused excessive overhead: {total_duration:.3f}s"

        # Verify logs were generated without impacting performance
        events = self.extract_logged_events()
        assert len(events) >= 10, "Insufficient logging events generated during performance test"

    def verify_workflow_lifecycle_logging(self, events: List[Dict[str, Any]]):
        """Verify that workflow lifecycle events are properly logged."""
        lifecycle_events = [
            e for e in events
            if any(keyword in e.get('message', '').lower()
                  for keyword in ['workflow', 'start', 'complete', 'execution'])
        ]

        assert len(lifecycle_events) > 0, "No workflow lifecycle events found"

        # Check for workflow start logging
        start_events = [e for e in lifecycle_events if 'start' in e.get('message', '').lower()]
        assert len(start_events) > 0, "Workflow start event not logged"

        # Check for workflow completion logging
        completion_events = [e for e in lifecycle_events if 'complet' in e.get('message', '').lower()]
        assert len(completion_events) > 0, "Workflow completion event not logged"

    def verify_step_execution_logging(self, events: List[Dict[str, Any]]):
        """Verify that step execution events are properly logged."""
        step_events = [
            e for e in events
            if any(keyword in e.get('message', '').lower()
                  for keyword in ['step', 'execution', 'agent'])
        ]

        assert len(step_events) > 0, "No step execution events found"

        # Verify step-specific information is logged
        for event in step_events:
            if 'extra' in event and 'step_id' in event['extra']:
                assert event['extra']['step_id'], "Step ID missing from step event"
            if 'extra' in event and 'execution_id' in event['extra']:
                assert event['extra']['execution_id'], "Execution ID missing from step event"

    def verify_correlation_consistency(self, events: List[Dict[str, Any]]):
        """Verify that correlation IDs are consistent across all events."""
        execution_ids = set()
        correlation_ids = set()

        for event in events:
            if 'extra' in event:
                if 'execution_id' in event['extra']:
                    execution_ids.add(event['extra']['execution_id'])
                if 'correlation_id' in event['extra']:
                    correlation_ids.add(event['extra']['correlation_id'])

        # Verify consistency in correlation
        if execution_ids:
            assert len(execution_ids) <= 2, f"Too many execution IDs found: {execution_ids}"

        # Verify correlation IDs are present where expected
        correlation_events = [e for e in events if 'extra' in e and 'correlation_id' in e['extra']]
        if correlation_events:
            assert len(correlation_ids) > 0, "Correlation IDs found but set is empty"

    def verify_cross_iteration_consistency(self, iteration_logs: List[List[Dict[str, Any]]]):
        """Verify logging consistency across multiple iterations."""
        assert len(iteration_logs) == 3, "Expected 3 iterations of logs"

        for iteration_idx, iteration_events in enumerate(iteration_logs):
            # Verify each iteration has start and completion events
            start_events = [e for e in iteration_events if 'start' in e.get('message', '').lower()]
            completion_events = [e for e in iteration_events if 'complet' in e.get('message', '').lower()]

            assert len(start_events) > 0, f"Iteration {iteration_idx} missing start events"
            assert len(completion_events) > 0, f"Iteration {iteration_idx} missing completion events"

            # Verify iteration-specific context
            iteration_events_with_context = [
                e for e in iteration_events
                if 'extra' in e and 'iteration' in str(e['extra']).lower()
            ]
            assert len(iteration_events_with_context) > 0, f"Iteration {iteration_idx} missing iteration context"

    def verify_error_context_completeness(self, error_event: Dict[str, Any]):
        """Verify that error events contain complete context information."""
        # Check for required error context fields
        required_fields = ['execution_id', 'workflow_name', 'step_id', 'agent_type', 'execution_phase']

        if 'extra' in error_event:
            extra = error_event['extra']
            if 'error_context' in extra:
                error_context = extra['error_context']
                for field in required_fields:
                    assert field in error_context, f"Missing required error context field: {field}"

            # Verify error structure
            if 'error' in extra:
                error_info = extra['error']
                assert 'type' in error_info, "Error type missing from error event"
                assert 'message' in error_info, "Error message missing from error event"
                assert 'severity' in error_info, "Error severity missing from error event"


class TestLogCorrelationIntegration:
    """Test log correlation across different workflow components."""

    def setup_method(self):
        """Set up test environment."""
        self.enhanced_logging_service = EnhancedLoggingService()

    def test_correlation_across_workflow_components(self):
        """Test that correlation IDs are maintained across all workflow components."""
        execution_id = "exec-correlation-test"

        # Simulate logging from different components with same correlation
        with patch.object(self.enhanced_logging_service, 'logger') as mock_logger:
            # Set correlation context
            self.enhanced_logging_service.correlator.set_correlation_context(
                execution_id=execution_id,
                workflow_name="correlation_test_workflow"
            )

            # Log from workflow level
            self.enhanced_logging_service.log_workflow_start(
                execution_id=execution_id,
                workflow_name="correlation_test_workflow",
                workflow_config={"test": True}
            )

            # Log from step level
            self.enhanced_logging_service.log_step_start(
                execution_id=execution_id,
                step_id="correlation_step",
                step_context={"agent": "claude_sonnet"}
            )

            # Log from variable resolution
            self.enhanced_logging_service.log_variable_resolution_attempt(
                template="Test ${variable}",
                context_variables={"variable": "value"},
                missing_variables=[]
            )

            # Verify all calls maintain correlation
            assert mock_logger.info.call_count >= 3

            for call in mock_logger.info.call_args_list:
                extra = call[1].get('extra', {})
                assert extra.get('execution_id') == execution_id
                assert extra.get('workflow_name') == "correlation_test_workflow"

    def test_correlation_inheritance_in_error_scenarios(self):
        """Test correlation inheritance during error scenarios."""
        execution_id = "exec-error-correlation"

        with patch.object(self.enhanced_logging_service, 'logger') as mock_logger:
            # Set correlation context
            self.enhanced_logging_service.correlator.set_correlation_context(
                execution_id=execution_id,
                workflow_name="correlation_test_workflow"
            )

            # Create error with context
            error_context = ExecutionErrorContext(
                execution_id=execution_id,
                workflow_name="error_correlation_test",
                current_iteration=1,
                step_id="error_step",
                agent_type="claude_sonnet",
                execution_phase="error_phase"
            )

            error = WorkflowExecutionError(
                message="Test error for correlation",
                context=error_context
            )

            # Log error
            self.enhanced_logging_service.log_workflow_execution_error(error)

            # Verify error maintains correlation
            mock_logger.error.assert_called_once()
            error_call = mock_logger.error.call_args
            extra = error_call[1].get('extra', {})

            assert extra.get('execution_id') == execution_id
            assert extra.get('workflow_name') == "error_correlation_test"


class TestEnhancedLoggingPerformanceIntegration:
    """Test performance characteristics of enhanced logging in realistic scenarios."""

    def setup_method(self):
        """Set up performance test environment."""
        self.enhanced_logging_service = EnhancedLoggingService()

    def test_concurrent_workflow_logging_performance(self):
        """Test performance under concurrent workflow execution scenarios."""
        import concurrent.futures
        import threading

        execution_times = []

        def simulate_workflow_execution(workflow_id: int):
            """Simulate a workflow execution with comprehensive logging."""
            start_time = time.time()
            execution_id = f"exec-concurrent-{workflow_id}"

            # Simulate workflow with multiple steps
            self.enhanced_logging_service.log_workflow_start(
                execution_id=execution_id,
                workflow_name=f"concurrent_workflow_{workflow_id}",
                workflow_config={"workflow_id": workflow_id, "concurrent_test": True}
            )

            # Simulate 5 steps with logging
            for step_num in range(5):
                step_id = f"step_{step_num}"

                self.enhanced_logging_service.log_step_start(
                    execution_id=execution_id,
                    step_id=step_id,
                    step_context={
                        "workflow_id": workflow_id,
                        "step_number": step_num,
                        "concurrent_execution": True
                    }
                )

                # Simulate some work
                time.sleep(0.001)

                self.enhanced_logging_service.log_step_completion(
                    execution_id=execution_id,
                    step_id=step_id,
                    output=f"Step {step_num} completed",
                    step_metrics={"duration": 0.001, "workflow_id": workflow_id}
                )

            self.enhanced_logging_service.log_workflow_completion(
                execution_id=execution_id,
                workflow_name=f"concurrent_workflow_{workflow_id}",
                workflow_summary={
                    "total_steps": 5,
                    "workflow_id": workflow_id,
                    "execution_mode": "concurrent"
                }
            )

            execution_time = time.time() - start_time
            execution_times.append(execution_time)
            return execution_time

        # Run 10 concurrent workflows
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(simulate_workflow_execution, i) for i in range(10)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

        # Verify performance characteristics
        assert len(results) == 10, "Not all concurrent workflows completed"
        assert all(time_taken < 1.0 for time_taken in results), "Some workflows took too long"

        # Verify average performance is acceptable
        avg_time = sum(results) / len(results)
        assert avg_time < 0.5, f"Average execution time too high: {avg_time:.3f}s"

    def test_memory_usage_under_heavy_logging(self):
        """Test memory usage characteristics under heavy logging scenarios."""
        import psutil
        import os

        # Get initial memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Generate heavy logging load
        for workflow_num in range(20):
            execution_id = f"exec-memory-test-{workflow_num}"

            # Log workflow with many steps and detailed context
            for step_num in range(10):
                # Log with large context data
                large_context = {
                    "step_data": "x" * 1000,  # 1KB of data per step
                    "workflow_num": workflow_num,
                    "step_num": step_num,
                    "detailed_info": {
                        "metrics": {"value_" + str(i): i for i in range(100)},
                        "status": "processing",
                        "timestamp": time.time()
                    }
                }

                self.enhanced_logging_service.log_step_start(
                    execution_id=execution_id,
                    step_id=f"step_{step_num}",
                    step_context=large_context
                )

        # Check memory usage after heavy logging
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory

        # Verify memory usage is reasonable (should not increase by more than 50MB)
        assert memory_increase < 50, f"Memory usage increased by {memory_increase:.2f}MB - too high"

    def test_log_throughput_performance(self):
        """Test log throughput under high-frequency logging."""
        log_count = 1000
        start_time = time.time()

        # Generate high-frequency logs
        for i in range(log_count):
            self.enhanced_logging_service.log_step_start(
                execution_id=f"exec-throughput-{i % 10}",
                step_id=f"step_{i}",
                step_context={
                    "iteration": i,
                    "throughput_test": True,
                    "timestamp": time.time()
                }
            )

        total_time = time.time() - start_time
        throughput = log_count / total_time

        # Verify acceptable throughput (should handle at least 500 logs/second)
        assert throughput > 500, f"Log throughput too low: {throughput:.2f} logs/second"
        assert total_time < 5.0, f"Total logging time too high: {total_time:.3f}s"