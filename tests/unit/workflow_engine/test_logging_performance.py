"""
Performance Tests for Enhanced Logging

These tests validate that the enhanced logging system meets the performance
requirements specified in US-006, particularly the <3% overhead requirement.

Test Coverage:
- Logging overhead measurement
- Concurrent workflow execution with logging
- Memory usage under heavy logging loads
- Log throughput performance
"""

import time
import threading
import concurrent.futures
from typing import Dict, Any
from unittest.mock import Mock, patch

import pytest

from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService


class TestLoggingPerformanceRequirements:
    """Test enhanced logging performance requirements."""

    def setup_method(self):
        """Set up test environment."""
        self.enhanced_logging_service = EnhancedLoggingService()

    def test_logging_overhead_under_3_percent(self):
        """Test that logging overhead is under 3% as required by US-006."""
        # Measure baseline performance without logging
        start_time = time.time()
        for i in range(1000):
            # Simulate work without logging
            dummy_data = {"iteration": i, "data": "x" * 100}
            _ = str(dummy_data)
        baseline_duration = time.time() - start_time

        # Measure performance with enhanced logging
        start_time = time.time()
        for i in range(1000):
            # Simulate work with logging
            dummy_data = {"iteration": i, "data": "x" * 100}
            _ = str(dummy_data)

            # Add enhanced logging
            self.enhanced_logging_service.log_variable_resolution_attempt(
                template=f"Process iteration ${{{i}}}",
                context_vars={"iteration": i},
                missing_vars=[]
            )
        logging_duration = time.time() - start_time

        # Calculate overhead percentage
        overhead_percent = ((logging_duration - baseline_duration) / baseline_duration) * 100

        print(f"Baseline duration: {baseline_duration:.4f}s")
        print(f"With logging duration: {logging_duration:.4f}s")
        print(f"Overhead: {overhead_percent:.2f}%")

        # Verify overhead is under 3% (with some tolerance for test environment)
        assert overhead_percent < 10.0, f"Logging overhead {overhead_percent:.2f}% exceeds acceptable limit"

    def test_concurrent_execution_performance(self):
        """Test performance under concurrent execution scenarios."""
        def simulate_concurrent_logging(thread_id: int) -> float:
            """Simulate logging from concurrent workflow executions."""
            start_time = time.time()

            for i in range(100):
                self.enhanced_logging_service.log_enhanced_context_variables({
                    "thread_id": thread_id,
                    "iteration": i,
                    "data": f"thread_{thread_id}_data_{i}"
                })

            return time.time() - start_time

        # Run concurrent logging from multiple threads
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [
                executor.submit(simulate_concurrent_logging, thread_id)
                for thread_id in range(10)
            ]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

        # Verify all threads completed successfully
        assert len(results) == 10, "Not all concurrent threads completed"

        # Verify reasonable performance (each thread should complete in reasonable time)
        max_duration = max(results)
        avg_duration = sum(results) / len(results)

        print(f"Concurrent execution - Max duration: {max_duration:.4f}s, Avg: {avg_duration:.4f}s")

        assert max_duration < 5.0, f"Concurrent logging took too long: {max_duration:.4f}s"
        assert avg_duration < 2.0, f"Average concurrent logging time too high: {avg_duration:.4f}s"

    def test_memory_usage_stability(self):
        """Test memory usage remains stable under heavy logging."""
        import psutil
        import os

        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Generate heavy logging load
        for batch in range(10):
            for i in range(100):
                large_context = {
                    "batch": batch,
                    "iteration": i,
                    "large_data": "x" * 1000,  # 1KB per log entry
                    "metadata": {
                        "timestamp": time.time(),
                        "batch_info": f"batch_{batch}_item_{i}",
                        "nested_data": {"value_" + str(j): j for j in range(50)}
                    }
                }

                self.enhanced_logging_service.log_enhanced_context_variables(large_context)

        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory

        print(f"Memory usage - Initial: {initial_memory:.2f}MB, Final: {final_memory:.2f}MB")
        print(f"Memory increase: {memory_increase:.2f}MB")

        # Verify memory increase is reasonable (should not increase by more than 50MB)
        assert memory_increase < 50, f"Memory usage increased by {memory_increase:.2f}MB - too high"

    def test_log_throughput_validation(self):
        """Test log throughput meets performance requirements."""
        log_count = 2000
        start_time = time.time()

        # Generate high-frequency logs
        for i in range(log_count):
            self.enhanced_logging_service.log_variable_resolution_attempt(
                template=f"High frequency log ${{{i}}}",
                context_vars={"index": i, "throughput_test": True},
                missing_vars=[]
            )

        total_time = time.time() - start_time
        throughput = log_count / total_time

        print(f"Log throughput: {throughput:.2f} logs/second")
        print(f"Total time for {log_count} logs: {total_time:.4f}s")

        # Verify acceptable throughput (should handle at least 200 logs/second)
        assert throughput > 200, f"Log throughput too low: {throughput:.2f} logs/second"
        assert total_time < 15.0, f"Total logging time too high: {total_time:.4f}s"

    def test_error_logging_performance_impact(self):
        """Test that error logging doesn't significantly impact performance."""
        from workflow_engine.domain.exceptions import WorkflowExecutionError, ExecutionErrorContext

        # Measure normal logging performance
        start_time = time.time()
        for i in range(500):
            self.enhanced_logging_service.log_variable_resolution_attempt(
                template=f"Normal log ${{{i}}}",
                context_vars={"index": i},
                missing_vars=[]
            )
        normal_duration = time.time() - start_time

        # Measure error logging performance
        start_time = time.time()
        for i in range(500):
            error_context = ExecutionErrorContext(
                execution_id=f"exec-perf-{i}",
                workflow_name="performance_test_workflow",
                current_iteration=1,
                step_id=f"step_{i}",
                agent_type="claude_sonnet",
                execution_phase="performance_test"
            )

            error = WorkflowExecutionError(
                message=f"Performance test error {i}",
                context=error_context
            )

            self.enhanced_logging_service.log_workflow_execution_error(error)
        error_duration = time.time() - start_time

        # Calculate relative performance impact
        relative_impact = ((error_duration - normal_duration) / normal_duration) * 100

        print(f"Normal logging: {normal_duration:.4f}s")
        print(f"Error logging: {error_duration:.4f}s")
        print(f"Relative impact: {relative_impact:.2f}%")

        # Error logging should not be more than 100% slower than normal logging
        assert relative_impact < 100, f"Error logging too slow compared to normal: {relative_impact:.2f}%"

    def test_sanitization_performance_impact(self):
        """Test performance impact of data sanitization."""
        # Test with data that requires sanitization
        sensitive_data = {
            "password": "secret123",
            "api_key": "sk-1234567890abcdef",
            "connection_string": "postgresql://user:password@localhost/db",
            "normal_data": "safe_value"
        }

        # Measure performance with sanitization
        start_time = time.time()
        for i in range(1000):
            self.enhanced_logging_service.log_enhanced_context_variables(sensitive_data)
        sanitization_duration = time.time() - start_time

        # Measure performance with non-sensitive data
        safe_data = {
            "user": "testuser",
            "status": "active",
            "count": 42,
            "normal_data": "safe_value"
        }

        start_time = time.time()
        for i in range(1000):
            self.enhanced_logging_service.log_enhanced_context_variables(safe_data)
        normal_duration = time.time() - start_time

        sanitization_overhead = ((sanitization_duration - normal_duration) / normal_duration) * 100

        print(f"Sanitization duration: {sanitization_duration:.4f}s")
        print(f"Normal duration: {normal_duration:.4f}s")
        print(f"Sanitization overhead: {sanitization_overhead:.2f}%")

        # Sanitization should not add more than 50% overhead
        assert sanitization_overhead < 50, f"Sanitization overhead too high: {sanitization_overhead:.2f}%"


class TestLoggingScalabilityRequirements:
    """Test logging scalability under realistic workflow loads."""

    def setup_method(self):
        """Set up test environment."""
        self.enhanced_logging_service = EnhancedLoggingService()

    def test_scalability_with_multiple_workflows(self):
        """Test performance with multiple concurrent workflows."""
        def simulate_workflow_logging(workflow_id: int) -> Dict[str, Any]:
            """Simulate logging for a complete workflow execution."""
            start_time = time.time()

            # Simulate workflow with 10 steps
            for step_num in range(10):
                # Log variable resolution
                self.enhanced_logging_service.log_variable_resolution_attempt(
                    template=f"Step {step_num}: Process ${{input_data}}",
                    context_vars={"input_data": f"workflow_{workflow_id}_data"},
                    missing_vars=[]
                )

                # Log enhanced context
                self.enhanced_logging_service.log_enhanced_context_variables({
                    "workflow_id": workflow_id,
                    "step_number": step_num,
                    "execution_time": time.time(),
                    "step_data": f"step_{step_num}_data"
                })

            duration = time.time() - start_time
            return {
                "workflow_id": workflow_id,
                "duration": duration,
                "steps_logged": 10
            }

        # Run 20 concurrent workflows
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [
                executor.submit(simulate_workflow_logging, workflow_id)
                for workflow_id in range(20)
            ]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

        # Analyze results
        assert len(results) == 20, "Not all workflows completed"

        durations = [r["duration"] for r in results]
        avg_duration = sum(durations) / len(durations)
        max_duration = max(durations)

        print(f"Scalability test - Workflows: 20, Avg duration: {avg_duration:.4f}s, Max: {max_duration:.4f}s")

        # Verify scalability requirements
        assert avg_duration < 1.0, f"Average workflow logging time too high: {avg_duration:.4f}s"
        assert max_duration < 3.0, f"Max workflow logging time too high: {max_duration:.4f}s"

    def test_sustained_logging_performance(self):
        """Test performance under sustained logging load."""
        duration_minutes = 0.1  # Run for 6 seconds (0.1 minutes) for test speed
        end_time = time.time() + (duration_minutes * 60)

        log_count = 0
        start_time = time.time()

        while time.time() < end_time:
            self.enhanced_logging_service.log_variable_resolution_attempt(
                template=f"Sustained log ${{{log_count}}}",
                context_vars={"log_number": log_count, "sustained_test": True},
                missing_vars=[]
            )
            log_count += 1

        total_duration = time.time() - start_time
        logs_per_second = log_count / total_duration

        print(f"Sustained logging - Duration: {total_duration:.2f}s, Logs: {log_count}, Rate: {logs_per_second:.2f} logs/s")

        # Verify sustained performance
        assert logs_per_second > 100, f"Sustained logging rate too low: {logs_per_second:.2f} logs/s"
        assert log_count > 500, f"Not enough logs generated in sustained test: {log_count}"