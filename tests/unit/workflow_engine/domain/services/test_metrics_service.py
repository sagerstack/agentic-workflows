"""
Comprehensive tests for MetricsService domain service.

Tests cover performance monitoring, resource tracking, observability,
and metrics aggregation following TDD principles and enterprise-grade requirements.
"""

import pytest
import time
import threading
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from unittest.mock import Mock, patch, MagicMock

from pydantic import BaseModel, ValidationError

from workflow_engine.domain.services.metrics_service import (
    MetricsService,
    MetricsConfig,
    PerformanceMetrics,
    ResourceMetrics,
    ExecutionMetrics,
    AggregatedMetrics,
    MetricsExporter,
    MetricsCollectionError,
    TimeWindow,
    MetricType,
    StatisticalSummary,
)
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.exceptions import (
    WorkflowExecutionError,
    ExecutionErrorContext,
    ErrorSeverity,
)


class TestMetricsConfig:
    """Test cases for MetricsConfig model."""

    def test_metrics_config_defaults(self):
        """Test MetricsConfig with default values."""
        config = MetricsConfig()

        assert config.collect_performance_metrics is True
        assert config.collect_resource_metrics is True
        assert config.collect_timing_metrics is True
        assert config.retention_days == 30
        assert config.aggregation_window_minutes == 5
        assert config.max_metrics_buffer_size == 10000
        assert config.enable_real_time_export is False

    def test_metrics_config_custom(self):
        """Test MetricsConfig with custom values."""
        config = MetricsConfig(
            collect_performance_metrics=False,
            collect_resource_metrics=True,
            retention_days=7,
            aggregation_window_minutes=10,
            max_metrics_buffer_size=5000,
            enable_real_time_export=True
        )

        assert config.collect_performance_metrics is False
        assert config.collect_resource_metrics is True
        assert config.retention_days == 7
        assert config.aggregation_window_minutes == 10
        assert config.max_metrics_buffer_size == 5000
        assert config.enable_real_time_export is True

    def test_metrics_config_validation(self):
        """Test MetricsConfig validation constraints."""
        with pytest.raises(ValidationError):
            MetricsConfig(retention_days=0)

        with pytest.raises(ValidationError):
            MetricsConfig(aggregation_window_minutes=0)

        with pytest.raises(ValidationError):
            MetricsConfig(max_metrics_buffer_size=0)


class TestPerformanceMetrics:
    """Test cases for PerformanceMetrics model."""

    def test_performance_metrics_creation(self):
        """Test PerformanceMetrics creation."""
        metrics = PerformanceMetrics(
            execution_id="exec_001",
            workflow_name="test_workflow",
            start_time=datetime.now(timezone.utc),
            total_duration_seconds=120.5,
            step_count=5,
            iteration_count=2,
            success_rate=0.9,
            average_step_duration=24.1,
            throughput_steps_per_second=0.041
        )

        assert metrics.execution_id == "exec_001"
        assert metrics.workflow_name == "test_workflow"
        assert metrics.total_duration_seconds == 120.5
        assert metrics.step_count == 5
        assert metrics.iteration_count == 2
        assert metrics.success_rate == 0.9
        assert metrics.average_step_duration == 24.1
        assert metrics.throughput_steps_per_second == 0.041

    def test_performance_metrics_calculation_properties(self):
        """Test PerformanceMetrics calculated properties."""
        start_time = datetime.now(timezone.utc)
        end_time = start_time + timedelta(seconds=100)

        metrics = PerformanceMetrics(
            execution_id="exec_001",
            workflow_name="test_workflow",
            start_time=start_time,
            end_time=end_time,
            step_count=10,
            total_duration_seconds=100.0
        )

        assert metrics.execution_duration_seconds == 100.0
        assert abs(metrics.throughput_steps_per_second - 0.1) < 0.001  # 10 steps / 100 seconds


class TestResourceMetrics:
    """Test cases for ResourceMetrics model."""

    def test_resource_metrics_creation(self):
        """Test ResourceMetrics creation."""
        metrics = ResourceMetrics(
            timestamp=datetime.now(timezone.utc),
            execution_id="exec_001",
            memory_usage_mb=256.5,
            memory_peak_mb=312.0,
            cpu_usage_percent=45.2,
            cpu_peak_percent=78.5,
            disk_io_read_mb=12.3,
            disk_io_write_mb=8.7,
            network_bytes_sent=1024,
            network_bytes_received=2048
        )

        assert metrics.execution_id == "exec_001"
        assert metrics.memory_usage_mb == 256.5
        assert metrics.memory_peak_mb == 312.0
        assert metrics.cpu_usage_percent == 45.2
        assert metrics.cpu_peak_percent == 78.5
        assert metrics.disk_io_read_mb == 12.3
        assert metrics.disk_io_write_mb == 8.7
        assert metrics.network_bytes_sent == 1024
        assert metrics.network_bytes_received == 2048

    def test_resource_metrics_defaults(self):
        """Test ResourceMetrics with default values."""
        metrics = ResourceMetrics(
            timestamp=datetime.now(timezone.utc),
            execution_id="exec_001"
        )

        assert metrics.memory_usage_mb == 0.0
        assert metrics.cpu_usage_percent == 0.0
        assert metrics.disk_io_read_mb == 0.0
        assert metrics.network_bytes_sent == 0


class TestExecutionMetrics:
    """Test cases for ExecutionMetrics model."""

    def test_execution_metrics_creation(self):
        """Test ExecutionMetrics creation."""
        metrics = ExecutionMetrics(
            execution_id="exec_001",
            workflow_name="test_workflow",
            step_id="step_001",
            iteration_number=1,
            start_time=datetime.now(timezone.utc),
            duration_seconds=15.5,
            status=ExecutionStatus.COMPLETED,
            agent_type="claude_code",
            metadata={"model": "claude-3-5-sonnet", "retry_count": 0}
        )

        assert metrics.execution_id == "exec_001"
        assert metrics.workflow_name == "test_workflow"
        assert metrics.step_id == "step_001"
        assert metrics.iteration_number == 1
        assert metrics.duration_seconds == 15.5
        assert metrics.status == ExecutionStatus.COMPLETED
        assert metrics.agent_type == "claude_code"
        assert metrics.metadata["model"] == "claude-3-5-sonnet"
        assert metrics.metadata["retry_count"] == 0

    def test_execution_metrics_optional_fields(self):
        """Test ExecutionMetrics with optional fields."""
        metrics = ExecutionMetrics(
            execution_id="exec_001",
            workflow_name="test_workflow",
            start_time=datetime.now(timezone.utc)
        )

        assert metrics.step_id is None
        assert metrics.iteration_number is None
        assert metrics.duration_seconds is None
        assert metrics.status is None
        assert metrics.metadata == {}


class TestStatisticalSummary:
    """Test cases for StatisticalSummary model."""

    def test_statistical_summary_creation(self):
        """Test StatisticalSummary creation and calculations."""
        summary = StatisticalSummary(
            count=100,
            mean=25.5,
            median=24.0,
            std_dev=5.2,
            min_value=10.0,
            max_value=45.0,
            percentile_95=38.0,
            percentile_99=42.0
        )

        assert summary.count == 100
        assert summary.mean == 25.5
        assert summary.median == 24.0
        assert summary.std_dev == 5.2
        assert summary.min_value == 10.0
        assert summary.max_value == 45.0
        assert summary.percentile_95 == 38.0
        assert summary.percentile_99 == 42.0

    def test_statistical_summary_from_values(self):
        """Test StatisticalSummary creation from raw values."""
        values = [10.0, 20.0, 30.0, 40.0, 50.0]
        summary = StatisticalSummary.from_values(values)

        assert summary.count == 5
        assert summary.mean == 30.0
        assert summary.min_value == 10.0
        assert summary.max_value == 50.0
        assert summary.median == 30.0


class TestAggregatedMetrics:
    """Test cases for AggregatedMetrics model."""

    def test_aggregated_metrics_creation(self):
        """Test AggregatedMetrics creation."""
        time_window = TimeWindow(
            start_time=datetime.now(timezone.utc) - timedelta(hours=1),
            end_time=datetime.now(timezone.utc),
            duration_seconds=3600
        )

        performance_summary = StatisticalSummary.from_values([10.0, 20.0, 30.0])
        resource_summary = StatisticalSummary.from_values([50.0, 60.0, 70.0])

        metrics = AggregatedMetrics(
            time_window=time_window,
            total_executions=100,
            successful_executions=95,
            failed_executions=5,
            performance_summary=performance_summary,
            resource_summary=resource_summary,
            trends={"throughput": "increasing", "error_rate": "stable"}
        )

        assert metrics.total_executions == 100
        assert metrics.successful_executions == 95
        assert metrics.failed_executions == 5
        assert metrics.success_rate == 0.95
        assert metrics.failure_rate == 0.05
        assert metrics.performance_summary.mean == 20.0
        assert metrics.trends["throughput"] == "increasing"


class TestMetricsService:
    """Test cases for MetricsService."""

    @pytest.fixture
    def service(self):
        """Create MetricsService instance for testing."""
        return MetricsService()

    @pytest.fixture
    def configured_service(self):
        """Create MetricsService with custom configuration."""
        config = MetricsConfig(
            collect_performance_metrics=True,
            collect_resource_metrics=True,
            retention_days=7,
            aggregation_window_minutes=1,
            max_metrics_buffer_size=1000
        )
        return MetricsService(config=config)

    @pytest.fixture
    def mock_context(self):
        """Create a mock WorkflowExecutionContext."""
        return Mock(spec=WorkflowExecutionContext)

    def test_service_initialization_defaults(self, service):
        """Test service initialization with default configuration."""
        assert isinstance(service.config, MetricsConfig)
        assert service.config.collect_performance_metrics is True
        assert len(service._execution_metrics) == 0
        assert len(service._performance_metrics) == 0
        assert len(service._resource_metrics) == 0

    def test_service_initialization_custom(self, configured_service):
        """Test service initialization with custom configuration."""
        assert configured_service.config.retention_days == 7
        assert configured_service.config.aggregation_window_minutes == 1

    def test_track_workflow_start(self, service):
        """Test workflow start tracking."""
        execution_id = "exec_001"
        workflow_name = "test_workflow"

        service.track_workflow_start(execution_id, workflow_name)

        assert execution_id in service._workflow_start_times
        assert service._current_workflows[execution_id]["workflow_name"] == workflow_name
        assert service._current_workflows[execution_id]["step_count"] == 0
        assert service._current_workflows[execution_id]["iteration_count"] == 0

    def test_track_workflow_end_success(self, service):
        """Test successful workflow end tracking."""
        execution_id = "exec_001"
        workflow_name = "test_workflow"

        # Start workflow first
        service.track_workflow_start(execution_id, workflow_name)
        time.sleep(0.1)  # Small delay to ensure duration > 0

        # End workflow
        service.track_workflow_end(execution_id, success=True)

        # Check metrics were recorded
        assert len(service._performance_metrics) == 1
        performance_metric = service._performance_metrics[0]
        assert performance_metric.execution_id == execution_id
        assert performance_metric.workflow_name == workflow_name
        assert performance_metric.total_duration_seconds > 0

        # Check cleanup
        assert execution_id not in service._workflow_start_times
        assert execution_id not in service._current_workflows

    def test_track_workflow_end_failure(self, service):
        """Test failed workflow end tracking."""
        execution_id = "exec_001"
        workflow_name = "test_workflow"

        service.track_workflow_start(execution_id, workflow_name)
        service.track_workflow_end(execution_id, success=False, error_message="Test error")

        performance_metric = service._performance_metrics[0]
        assert performance_metric.success_rate == 0.0
        assert performance_metric.error_message == "Test error"

    def test_track_iteration_start(self, service):
        """Test iteration start tracking."""
        execution_id = "exec_001"
        iteration_number = 1

        service.track_workflow_start(execution_id, "test_workflow")
        service.track_iteration_start(execution_id, iteration_number)

        assert f"{execution_id}_{iteration_number}" in service._iteration_start_times
        assert service._current_workflows[execution_id]["iteration_count"] == 1

    def test_track_iteration_end(self, service):
        """Test iteration end tracking."""
        execution_id = "exec_001"
        iteration_number = 1

        service.track_workflow_start(execution_id, "test_workflow")
        service.track_iteration_start(execution_id, iteration_number)
        time.sleep(0.1)
        service.track_iteration_end(execution_id, iteration_number)

        # Check execution metric was recorded
        iteration_metrics = [m for m in service._execution_metrics
                           if m.execution_id == execution_id and m.iteration_number == iteration_number]
        assert len(iteration_metrics) == 1
        assert iteration_metrics[0].duration_seconds > 0

    def test_track_step_start(self, service):
        """Test step start tracking."""
        execution_id = "exec_001"
        iteration_number = 1
        step_id = "step_001"
        agent_type = "claude_code"

        service.track_workflow_start(execution_id, "test_workflow")
        service.track_step_start(execution_id, iteration_number, step_id, agent_type)

        key = f"{execution_id}_{iteration_number}_{step_id}"
        assert key in service._step_start_times
        assert service._current_workflows[execution_id]["step_count"] == 1

    def test_track_step_end_success(self, service):
        """Test successful step end tracking."""
        execution_id = "exec_001"
        iteration_number = 1
        step_id = "step_001"
        agent_type = "claude_code"

        service.track_workflow_start(execution_id, "test_workflow")
        service.track_step_start(execution_id, iteration_number, step_id, agent_type)
        time.sleep(0.1)
        service.track_step_end(execution_id, iteration_number, step_id, ExecutionStatus.COMPLETED)

        # Check execution metric was recorded
        step_metrics = [m for m in service._execution_metrics
                       if m.step_id == step_id and m.execution_id == execution_id]
        assert len(step_metrics) == 1
        assert step_metrics[0].status == ExecutionStatus.COMPLETED
        assert step_metrics[0].duration_seconds > 0
        assert step_metrics[0].agent_type == agent_type

    def test_track_step_end_failure(self, service):
        """Test failed step end tracking."""
        execution_id = "exec_001"
        iteration_number = 1
        step_id = "step_001"

        service.track_workflow_start(execution_id, "test_workflow")
        service.track_step_start(execution_id, iteration_number, step_id, "claude_code")
        service.track_step_end(execution_id, iteration_number, step_id,
                              ExecutionStatus.FAILED, error_message="Step failed")

        step_metrics = [m for m in service._execution_metrics
                       if m.step_id == step_id and m.execution_id == execution_id]
        assert len(step_metrics) == 1
        assert step_metrics[0].status == ExecutionStatus.FAILED
        assert step_metrics[0].error_message == "Step failed"

    @patch('psutil.virtual_memory')
    @patch('psutil.cpu_percent')
    @patch('psutil.disk_io_counters')
    @patch('psutil.net_io_counters')
    def test_collect_resource_metrics(self, mock_net, mock_disk, mock_cpu, mock_memory, service):
        """Test resource metrics collection."""
        # Mock system metrics
        mock_memory.return_value = Mock(used=256 * 1024 * 1024)  # 256 MB
        mock_cpu.return_value = 45.5
        mock_disk.return_value = Mock(read_bytes=1024*1024, write_bytes=512*1024)
        mock_net.return_value = Mock(bytes_sent=2048, bytes_recv=4096)

        execution_id = "exec_001"
        service.collect_resource_metrics(execution_id)

        # Check resource metric was recorded
        assert len(service._resource_metrics) == 1
        resource_metric = service._resource_metrics[0]
        assert resource_metric.execution_id == execution_id
        assert resource_metric.memory_usage_mb == 256.0
        assert resource_metric.cpu_usage_percent == 45.5
        assert resource_metric.disk_io_read_mb == 1.0
        assert resource_metric.network_bytes_sent == 2048

    def test_collect_resource_metrics_disabled(self):
        """Test resource metrics collection when disabled."""
        config = MetricsConfig(collect_resource_metrics=False)
        service = MetricsService(config=config)

        service.collect_resource_metrics("exec_001")

        # No metrics should be collected
        assert len(service._resource_metrics) == 0

    def test_get_performance_metrics(self, service):
        """Test getting performance metrics."""
        execution_id = "exec_001"

        # Create some test data
        service.track_workflow_start(execution_id, "test_workflow")
        time.sleep(0.1)
        service.track_workflow_end(execution_id, success=True)

        metrics = service.get_performance_metrics(execution_id)
        assert metrics is not None
        assert metrics.execution_id == execution_id
        assert metrics.total_duration_seconds > 0

    def test_get_performance_metrics_not_found(self, service):
        """Test getting performance metrics for non-existent execution."""
        metrics = service.get_performance_metrics("nonexistent")
        assert metrics is None

    def test_get_resource_metrics_by_execution(self, service):
        """Test getting resource metrics by execution ID."""
        execution_id = "exec_001"

        # Add some resource metrics
        service._resource_metrics.append(ResourceMetrics(
            timestamp=datetime.now(timezone.utc),
            execution_id=execution_id,
            memory_usage_mb=128.0
        ))
        service._resource_metrics.append(ResourceMetrics(
            timestamp=datetime.now(timezone.utc),
            execution_id="other_exec",
            memory_usage_mb=256.0
        ))

        metrics = service.get_resource_metrics_by_execution(execution_id)
        assert len(metrics) == 1
        assert metrics[0].execution_id == execution_id
        assert metrics[0].memory_usage_mb == 128.0

    def test_get_execution_metrics_by_workflow(self, service):
        """Test getting execution metrics by workflow name."""
        workflow_name = "test_workflow"

        # Add some execution metrics
        service._execution_metrics.append(ExecutionMetrics(
            execution_id="exec_001",
            workflow_name=workflow_name,
            step_id="step_001",
            start_time=datetime.now(timezone.utc)
        ))
        service._execution_metrics.append(ExecutionMetrics(
            execution_id="exec_002",
            workflow_name="other_workflow",
            step_id="step_002",
            start_time=datetime.now(timezone.utc)
        ))

        metrics = service.get_execution_metrics_by_workflow(workflow_name)
        assert len(metrics) == 1
        assert metrics[0].workflow_name == workflow_name
        assert metrics[0].step_id == "step_001"

    def test_calculate_aggregate_metrics(self, service):
        """Test calculating aggregate metrics."""
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(hours=1)

        # Add some test data
        for i in range(10):
            service._execution_metrics.append(ExecutionMetrics(
                execution_id=f"exec_{i:03d}",
                workflow_name="test_workflow",
                step_id=f"step_{i:03d}",
                start_time=start_time + timedelta(minutes=i*5),
                duration_seconds=10.0 + i,
                status=ExecutionStatus.COMPLETED if i < 8 else ExecutionStatus.FAILED
            ))

        aggregated = service.calculate_aggregate_metrics(start_time, now)

        assert aggregated.total_executions == 10
        assert aggregated.successful_executions == 8
        assert aggregated.failed_executions == 2
        assert aggregated.success_rate == 0.8
        assert aggregated.performance_summary.count == 10
        assert aggregated.performance_summary.mean == 14.5  # Average of 10-19

    def test_get_workflow_performance_summary(self, service):
        """Test getting workflow performance summary."""
        workflow_name = "test_workflow"

        # Add some performance metrics
        for i in range(5):
            service._performance_metrics.append(PerformanceMetrics(
                execution_id=f"exec_{i:03d}",
                workflow_name=workflow_name,
                start_time=datetime.now(timezone.utc),
                total_duration_seconds=100.0 + i*10,
                step_count=5,
                iteration_count=1,
                success_rate=1.0 if i < 4 else 0.0
            ))

        summary = service.get_workflow_performance_summary(workflow_name)

        assert summary["total_executions"] == 5
        assert summary["average_duration"] == 120.0  # (100+110+120+130+140)/5
        assert summary["success_rate"] == 0.8  # 4 successful out of 5
        assert "min_duration" in summary
        assert "max_duration" in summary

    def test_export_metrics_to_dict(self, service):
        """Test exporting metrics to dictionary format."""
        # Add some test data
        service._performance_metrics.append(PerformanceMetrics(
            execution_id="exec_001",
            workflow_name="test_workflow",
            start_time=datetime.now(timezone.utc),
            total_duration_seconds=100.0,
            step_count=5
        ))

        exported = service.export_metrics_to_dict()

        assert "performance_metrics" in exported
        assert "resource_metrics" in exported
        assert "execution_metrics" in exported
        assert len(exported["performance_metrics"]) == 1
        assert exported["performance_metrics"][0]["execution_id"] == "exec_001"

    def test_clear_old_metrics(self, service):
        """Test clearing old metrics based on retention policy."""
        now = datetime.now(timezone.utc)
        old_time = now - timedelta(days=service.config.retention_days + 1)

        # Add old and new metrics
        service._performance_metrics.append(PerformanceMetrics(
            execution_id="old_exec",
            workflow_name="test_workflow",
            start_time=old_time,
            total_duration_seconds=100.0
        ))
        service._performance_metrics.append(PerformanceMetrics(
            execution_id="new_exec",
            workflow_name="test_workflow",
            start_time=now,
            total_duration_seconds=100.0
        ))

        service.clear_old_metrics()

        # Only new metrics should remain
        assert len(service._performance_metrics) == 1
        assert service._performance_metrics[0].execution_id == "new_exec"

    def test_metrics_buffer_size_limit(self):
        """Test that metrics buffer respects size limits."""
        config = MetricsConfig(max_metrics_buffer_size=3)
        service = MetricsService(config=config)

        # Add more metrics than buffer size
        for i in range(5):
            service._execution_metrics.append(ExecutionMetrics(
                execution_id=f"exec_{i:03d}",
                workflow_name="test_workflow",
                start_time=datetime.now(timezone.utc)
            ))

        # Should only keep the most recent metrics up to buffer size
        assert len(service._execution_metrics) <= config.max_metrics_buffer_size

    def test_concurrent_metrics_collection(self, service):
        """Test that metrics collection is thread-safe."""
        def collect_metrics(thread_id):
            for i in range(10):
                execution_id = f"exec_{thread_id}_{i:03d}"
                service.track_workflow_start(execution_id, "test_workflow")
                service.track_workflow_end(execution_id, success=True)

        threads = []
        for i in range(5):
            thread = threading.Thread(target=collect_metrics, args=(i,))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        # Should have collected metrics from all threads
        assert len(service._performance_metrics) == 50

    def test_error_handling_in_resource_collection(self, service):
        """Test error handling when resource collection fails."""
        with patch('psutil.virtual_memory', side_effect=Exception("System error")):
            # Should not raise exception, but handle gracefully
            service.collect_resource_metrics("exec_001")

            # Should still record a metric with default values
            assert len(service._resource_metrics) == 1
            metric = service._resource_metrics[0]
            assert metric.memory_usage_mb == 0.0  # Default fallback value

    def test_real_time_export_integration(self):
        """Test real-time metrics export when enabled."""
        mock_exporter = Mock(spec=MetricsExporter)
        config = MetricsConfig(enable_real_time_export=True)
        service = MetricsService(config=config, exporter=mock_exporter)

        execution_id = "exec_001"
        service.track_workflow_start(execution_id, "test_workflow")
        service.track_workflow_end(execution_id, success=True)

        # Should have called exporter
        assert mock_exporter.export_performance_metric.call_count == 1

    def test_metrics_service_context_manager(self, service):
        """Test using MetricsService as a context manager for execution tracking."""
        execution_id = "exec_001"
        workflow_name = "test_workflow"

        with service.track_execution(execution_id, workflow_name) as tracker:
            tracker.start_iteration(1)
            tracker.start_step("step_001", "claude_code")
            time.sleep(0.1)
            tracker.end_step("step_001", ExecutionStatus.COMPLETED)
            tracker.end_iteration(1)

        # Should have recorded complete execution metrics
        assert len(service._performance_metrics) == 1
        performance_metric = service._performance_metrics[0]
        assert performance_metric.execution_id == execution_id
        assert performance_metric.workflow_name == workflow_name


class TestMetricsCollectionError:
    """Test cases for MetricsCollectionError exception."""

    def test_metrics_collection_error_creation(self):
        """Test MetricsCollectionError creation with context."""
        context = ExecutionErrorContext(
            execution_id="exec_001",
            workflow_name="test_workflow"
        )

        error = MetricsCollectionError(
            message="Failed to collect metrics",
            context=context,
            metric_type=MetricType.RESOURCE,
            collection_details={"component": "memory", "error": "permission denied"}
        )

        assert str(error) == "Failed to collect metrics"
        assert error.context.execution_id == "exec_001"
        assert error.metric_type == MetricType.RESOURCE
        assert error.collection_details["component"] == "memory"
        assert error.error_code == "METRICS_COLLECT_001"


class TestMetricsExporter:
    """Test cases for MetricsExporter interface."""

    def test_metrics_exporter_interface(self):
        """Test that MetricsExporter defines the expected interface."""
        exporter = Mock(spec=MetricsExporter)

        # Test that all expected methods exist
        assert hasattr(exporter, 'export_performance_metric')
        assert hasattr(exporter, 'export_resource_metric')
        assert hasattr(exporter, 'export_execution_metric')
        assert hasattr(exporter, 'export_aggregated_metrics')

    def test_console_metrics_exporter(self):
        """Test ConsoleMetricsExporter implementation."""
        from workflow_engine.domain.services.metrics_service import ConsoleMetricsExporter

        exporter = ConsoleMetricsExporter()

        # Test that it can export without errors
        performance_metric = PerformanceMetrics(
            execution_id="exec_001",
            workflow_name="test_workflow",
            start_time=datetime.now(timezone.utc),
            total_duration_seconds=100.0
        )

        # Should not raise any exceptions
        exporter.export_performance_metric(performance_metric)