"""
Comprehensive domain service for collecting and managing execution metrics.

This service provides enterprise-grade metrics collection, performance monitoring,
and observability capabilities following domain-driven design principles.
"""

import asyncio
import psutil
import statistics
import threading
from abc import ABC, abstractmethod
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from enum import Enum, IntEnum
from typing import Dict, Any, List, Optional, Tuple, Union, Iterator, Protocol
from collections import defaultdict, deque
from threading import Lock, RLock

from pydantic import BaseModel, Field, validator

from ..models.execution_context import WorkflowExecutionContext, ExecutionStatus
from ..exceptions import (
    WorkflowExecutionError,
    ExecutionErrorContext,
    ErrorSeverity,
    ErrorRecoveryStrategy,
)


class MetricType(str, Enum):
    """Enumeration of metric types for categorization."""

    PERFORMANCE = "performance"
    RESOURCE = "resource"
    EXECUTION = "execution"
    TIMING = "timing"
    THROUGHPUT = "throughput"
    ERROR = "error"


class TimeWindow(BaseModel):
    """Time window for metrics aggregation."""

    start_time: datetime = Field(..., description="Start time of the window")
    end_time: datetime = Field(..., description="End time of the window")
    duration_seconds: float = Field(..., description="Duration of the window in seconds")

    @validator('duration_seconds', always=True)
    def calculate_duration(cls, v, values):
        """Calculate duration from start and end times."""
        if 'start_time' in values and 'end_time' in values:
            return (values['end_time'] - values['start_time']).total_seconds()
        return v


class MetricsConfig(BaseModel):
    """Configuration for metrics collection behavior."""

    collect_performance_metrics: bool = Field(default=True, description="Enable performance metrics collection")
    collect_resource_metrics: bool = Field(default=True, description="Enable resource metrics collection")
    collect_timing_metrics: bool = Field(default=True, description="Enable timing metrics collection")
    retention_days: int = Field(default=30, gt=0, description="Number of days to retain metrics")
    aggregation_window_minutes: int = Field(default=5, gt=0, description="Aggregation window in minutes")
    max_metrics_buffer_size: int = Field(default=10000, gt=0, description="Maximum metrics buffer size")
    enable_real_time_export: bool = Field(default=False, description="Enable real-time metrics export")
    resource_collection_interval_seconds: float = Field(default=1.0, gt=0, description="Resource collection interval")
    enable_statistical_analysis: bool = Field(default=True, description="Enable statistical analysis")
    enable_trend_analysis: bool = Field(default=True, description="Enable trend analysis")


class StatisticalSummary(BaseModel):
    """Statistical summary of metrics data."""

    count: int = Field(..., description="Number of data points")
    mean: float = Field(..., description="Mean value")
    median: float = Field(..., description="Median value")
    std_dev: float = Field(..., description="Standard deviation")
    min_value: float = Field(..., description="Minimum value")
    max_value: float = Field(..., description="Maximum value")
    percentile_25: float = Field(..., description="25th percentile")
    percentile_75: float = Field(..., description="75th percentile")
    percentile_95: float = Field(..., description="95th percentile")
    percentile_99: float = Field(..., description="99th percentile")

    @classmethod
    def from_values(cls, values: List[float]) -> 'StatisticalSummary':
        """Create statistical summary from list of values."""
        if not values:
            return cls(
                count=0, mean=0.0, median=0.0, std_dev=0.0,
                min_value=0.0, max_value=0.0,
                percentile_25=0.0, percentile_75=0.0,
                percentile_95=0.0, percentile_99=0.0
            )

        sorted_values = sorted(values)
        count = len(values)
        mean_val = statistics.mean(values)
        median_val = statistics.median(values)
        std_dev_val = statistics.stdev(values) if count > 1 else 0.0

        def percentile(data: List[float], p: float) -> float:
            """Calculate percentile value."""
            k = (len(data) - 1) * p
            f = int(k)
            c = k - f
            if f == len(data) - 1:
                return data[f]
            return data[f] * (1 - c) + data[f + 1] * c

        return cls(
            count=count,
            mean=mean_val,
            median=median_val,
            std_dev=std_dev_val,
            min_value=min(values),
            max_value=max(values),
            percentile_25=percentile(sorted_values, 0.25),
            percentile_75=percentile(sorted_values, 0.75),
            percentile_95=percentile(sorted_values, 0.95),
            percentile_99=percentile(sorted_values, 0.99)
        )


class PerformanceMetrics(BaseModel):
    """Performance metrics for workflow execution."""

    execution_id: str = Field(..., description="Execution ID")
    workflow_name: str = Field(..., description="Workflow name")
    start_time: datetime = Field(..., description="Execution start time")
    end_time: Optional[datetime] = Field(None, description="Execution end time")
    total_duration_seconds: Optional[float] = Field(None, description="Total execution duration")
    step_count: int = Field(default=0, description="Number of steps executed")
    iteration_count: int = Field(default=0, description="Number of iterations executed")
    success_rate: float = Field(default=0.0, ge=0.0, le=1.0, description="Success rate (0.0-1.0)")
    error_rate: float = Field(default=0.0, ge=0.0, le=1.0, description="Error rate (0.0-1.0)")
    average_step_duration: Optional[float] = Field(None, description="Average step duration in seconds")
    throughput_steps_per_second: Optional[float] = Field(None, description="Throughput in steps per second")
    memory_peak_mb: Optional[float] = Field(None, description="Peak memory usage in MB")
    cpu_peak_percent: Optional[float] = Field(None, description="Peak CPU usage percentage")
    error_message: Optional[str] = Field(None, description="Error message if execution failed")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @property
    def execution_duration_seconds(self) -> float:
        """Calculate execution duration from start and end times."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return self.total_duration_seconds or 0.0

    @property
    def failure_rate(self) -> float:
        """Calculate failure rate from success rate."""
        return 1.0 - self.success_rate


class ResourceMetrics(BaseModel):
    """Resource utilization metrics."""

    timestamp: datetime = Field(..., description="Timestamp of measurement")
    execution_id: str = Field(..., description="Execution ID")
    memory_usage_mb: float = Field(default=0.0, description="Memory usage in MB")
    memory_peak_mb: float = Field(default=0.0, description="Peak memory usage in MB")
    cpu_usage_percent: float = Field(default=0.0, description="CPU usage percentage")
    cpu_peak_percent: float = Field(default=0.0, description="Peak CPU usage percentage")
    disk_io_read_mb: float = Field(default=0.0, description="Disk I/O read in MB")
    disk_io_write_mb: float = Field(default=0.0, description="Disk I/O write in MB")
    network_bytes_sent: int = Field(default=0, description="Network bytes sent")
    network_bytes_received: int = Field(default=0, description="Network bytes received")
    thread_count: int = Field(default=0, description="Number of active threads")
    file_descriptors: int = Field(default=0, description="Number of open file descriptors")


class ExecutionMetrics(BaseModel):
    """Individual execution step/iteration metrics."""

    execution_id: str = Field(..., description="Execution ID")
    workflow_name: str = Field(..., description="Workflow name")
    step_id: Optional[str] = Field(None, description="Step ID if this is a step metric")
    iteration_number: Optional[int] = Field(None, description="Iteration number if this is an iteration metric")
    start_time: datetime = Field(..., description="Start time")
    end_time: Optional[datetime] = Field(None, description="End time")
    duration_seconds: Optional[float] = Field(None, description="Duration in seconds")
    status: Optional[ExecutionStatus] = Field(None, description="Execution status")
    agent_type: Optional[str] = Field(None, description="Agent type used")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    retry_count: int = Field(default=0, description="Number of retries")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class AggregatedMetrics(BaseModel):
    """Aggregated metrics over a time window."""

    time_window: TimeWindow = Field(..., description="Time window for aggregation")
    total_executions: int = Field(..., description="Total number of executions")
    successful_executions: int = Field(..., description="Number of successful executions")
    failed_executions: int = Field(..., description="Number of failed executions")
    performance_summary: Optional[StatisticalSummary] = Field(None, description="Performance statistics")
    resource_summary: Optional[StatisticalSummary] = Field(None, description="Resource usage statistics")
    step_duration_summary: Optional[StatisticalSummary] = Field(None, description="Step duration statistics")
    throughput_summary: Optional[StatisticalSummary] = Field(None, description="Throughput statistics")
    trends: Dict[str, Any] = Field(default_factory=dict, description="Trend analysis results")

    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.total_executions == 0:
            return 0.0
        return self.successful_executions / self.total_executions

    @property
    def failure_rate(self) -> float:
        """Calculate failure rate."""
        return 1.0 - self.success_rate


class MetricsCollectionError(WorkflowExecutionError):
    """Raised when metrics collection fails."""

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        metric_type: MetricType,
        collection_details: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> None:
        # Set metrics-specific recovery strategies
        default_strategies = [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.SKIP]
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        # Generate metrics-specific recovery suggestions
        default_suggestions = [
            "Check system permissions for metrics collection",
            "Verify system resources are available",
            "Consider disabling problematic metric types",
            "Review metrics collection configuration"
        ]
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Set metrics-specific error code
        error_code = kwargs.pop('error_code', "METRICS_COLLECT_001")

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            severity=ErrorSeverity.WARNING,  # Metrics failures are typically non-critical
            **kwargs
        )

        self.metric_type = metric_type
        self.collection_details = collection_details or {}


class MetricsExporter(ABC):
    """Abstract interface for metrics export."""

    @abstractmethod
    def export_performance_metric(self, metric: PerformanceMetrics) -> None:
        """Export a performance metric."""
        pass

    @abstractmethod
    def export_resource_metric(self, metric: ResourceMetrics) -> None:
        """Export a resource metric."""
        pass

    @abstractmethod
    def export_execution_metric(self, metric: ExecutionMetrics) -> None:
        """Export an execution metric."""
        pass

    @abstractmethod
    def export_aggregated_metrics(self, metrics: AggregatedMetrics) -> None:
        """Export aggregated metrics."""
        pass


class ConsoleMetricsExporter(MetricsExporter):
    """Simple console-based metrics exporter for development."""

    def export_performance_metric(self, metric: PerformanceMetrics) -> None:
        """Export performance metric to console."""
        print(f"PERFORMANCE: {metric.execution_id} - {metric.workflow_name} - {metric.total_duration_seconds}s")

    def export_resource_metric(self, metric: ResourceMetrics) -> None:
        """Export resource metric to console."""
        print(f"RESOURCE: {metric.execution_id} - CPU: {metric.cpu_usage_percent}% - Memory: {metric.memory_usage_mb}MB")

    def export_execution_metric(self, metric: ExecutionMetrics) -> None:
        """Export execution metric to console."""
        print(f"EXECUTION: {metric.execution_id} - {metric.step_id or 'iteration'} - {metric.status}")

    def export_aggregated_metrics(self, metrics: AggregatedMetrics) -> None:
        """Export aggregated metrics to console."""
        print(f"AGGREGATED: {metrics.total_executions} executions - {metrics.success_rate:.2%} success rate")


class ExecutionTracker:
    """Context manager for tracking execution metrics."""

    def __init__(self, metrics_service: 'MetricsService', execution_id: str, workflow_name: str):
        self.metrics_service = metrics_service
        self.execution_id = execution_id
        self.workflow_name = workflow_name

    def start_iteration(self, iteration_number: int) -> None:
        """Start tracking an iteration."""
        self.metrics_service.track_iteration_start(self.execution_id, iteration_number)

    def end_iteration(self, iteration_number: int, status: ExecutionStatus = ExecutionStatus.COMPLETED) -> None:
        """End tracking an iteration."""
        self.metrics_service.track_iteration_end(self.execution_id, iteration_number, status)

    def start_step(self, step_id: str, agent_type: str) -> None:
        """Start tracking a step."""
        self.metrics_service.track_step_start(self.execution_id, 1, step_id, agent_type)

    def end_step(self, step_id: str, status: ExecutionStatus, error_message: Optional[str] = None) -> None:
        """End tracking a step."""
        self.metrics_service.track_step_end(self.execution_id, 1, step_id, status, error_message)


class MetricsService:
    """
    Enterprise-grade domain service for collecting and managing execution metrics.

    This service provides comprehensive metrics collection, performance monitoring,
    and observability capabilities with configurable behavior and robust error handling.

    Key Features:
    - Multi-type metrics collection (performance, resource, execution, timing)
    - Statistical analysis and trend detection
    - Real-time and batch metrics export
    - Thread-safe concurrent operations
    - Configurable retention and aggregation policies
    - Rich error context and recovery strategies
    - Resource-efficient buffering and cleanup
    """

    def __init__(
        self,
        config: Optional[MetricsConfig] = None,
        exporter: Optional[MetricsExporter] = None
    ) -> None:
        """Initialize the metrics service.

        Args:
            config: Configuration for metrics collection behavior
            exporter: Optional metrics exporter for real-time export
        """
        self.config = config or MetricsConfig()
        self.exporter = exporter

        # Thread-safe data storage
        self._lock = RLock()
        self._performance_metrics: List[PerformanceMetrics] = []
        self._resource_metrics: List[ResourceMetrics] = []
        self._execution_metrics: List[ExecutionMetrics] = []

        # Tracking state
        self._workflow_start_times: Dict[str, datetime] = {}
        self._iteration_start_times: Dict[str, datetime] = {}
        self._step_start_times: Dict[str, datetime] = {}
        self._current_workflows: Dict[str, Dict[str, Any]] = {}

        # Resource monitoring
        self._resource_monitoring_active = False
        self._resource_monitoring_thread: Optional[threading.Thread] = None

        # Statistical caches
        self._statistics_cache: Dict[str, Tuple[datetime, Any]] = {}
        self._cache_ttl_seconds = 300  # 5 minutes

    def track_workflow_start(self, execution_id: str, workflow_name: str) -> None:
        """Track the start of a workflow execution.

        Args:
            execution_id: Unique execution identifier
            workflow_name: Name of the workflow being executed
        """
        with self._lock:
            start_time = datetime.now(timezone.utc)
            self._workflow_start_times[execution_id] = start_time
            self._current_workflows[execution_id] = {
                "workflow_name": workflow_name,
                "start_time": start_time,
                "step_count": 0,
                "iteration_count": 0,
                "resource_peak_memory": 0.0,
                "resource_peak_cpu": 0.0
            }

            # Start resource monitoring if enabled
            if self.config.collect_resource_metrics and not self._resource_monitoring_active:
                self._start_resource_monitoring()

    def track_workflow_end(
        self,
        execution_id: str,
        success: bool,
        error_message: Optional[str] = None
    ) -> None:
        """Track the end of a workflow execution.

        Args:
            execution_id: Unique execution identifier
            success: Whether the workflow completed successfully
            error_message: Optional error message if the workflow failed
        """
        with self._lock:
            if execution_id not in self._workflow_start_times:
                return

            end_time = datetime.now(timezone.utc)
            start_time = self._workflow_start_times[execution_id]
            workflow_info = self._current_workflows.get(execution_id, {})

            if self.config.collect_performance_metrics:
                performance_metric = PerformanceMetrics(
                    execution_id=execution_id,
                    workflow_name=workflow_info.get("workflow_name", "unknown"),
                    start_time=start_time,
                    end_time=end_time,
                    total_duration_seconds=(end_time - start_time).total_seconds(),
                    step_count=workflow_info.get("step_count", 0),
                    iteration_count=workflow_info.get("iteration_count", 0),
                    success_rate=1.0 if success else 0.0,
                    error_rate=0.0 if success else 1.0,
                    memory_peak_mb=workflow_info.get("resource_peak_memory", 0.0),
                    cpu_peak_percent=workflow_info.get("resource_peak_cpu", 0.0),
                    error_message=error_message
                )

                self._add_performance_metric(performance_metric)

                # Real-time export if enabled
                if self.config.enable_real_time_export and self.exporter:
                    try:
                        self.exporter.export_performance_metric(performance_metric)
                    except Exception:
                        # Don't fail workflow execution due to export errors
                        pass

            # Cleanup
            del self._workflow_start_times[execution_id]
            if execution_id in self._current_workflows:
                del self._current_workflows[execution_id]

            # Stop resource monitoring if no active workflows
            if not self._current_workflows and self._resource_monitoring_active:
                self._stop_resource_monitoring()

    def track_iteration_start(self, execution_id: str, iteration_number: int) -> None:
        """Track the start of an iteration.

        Args:
            execution_id: Unique execution identifier
            iteration_number: Iteration number (1-based)
        """
        with self._lock:
            key = f"{execution_id}_{iteration_number}"
            self._iteration_start_times[key] = datetime.now(timezone.utc)

            # Update workflow iteration count
            if execution_id in self._current_workflows:
                self._current_workflows[execution_id]["iteration_count"] = max(
                    self._current_workflows[execution_id]["iteration_count"],
                    iteration_number
                )

    def track_iteration_end(
        self,
        execution_id: str,
        iteration_number: int,
        status: ExecutionStatus = ExecutionStatus.COMPLETED,
        error_message: Optional[str] = None
    ) -> None:
        """Track the end of an iteration.

        Args:
            execution_id: Unique execution identifier
            iteration_number: Iteration number (1-based)
            status: Final execution status
            error_message: Optional error message if iteration failed
        """
        with self._lock:
            key = f"{execution_id}_{iteration_number}"
            if key not in self._iteration_start_times:
                return

            end_time = datetime.now(timezone.utc)
            start_time = self._iteration_start_times[key]
            workflow_name = self._current_workflows.get(execution_id, {}).get("workflow_name", "unknown")

            if self.config.collect_timing_metrics:
                execution_metric = ExecutionMetrics(
                    execution_id=execution_id,
                    workflow_name=workflow_name,
                    iteration_number=iteration_number,
                    start_time=start_time,
                    end_time=end_time,
                    duration_seconds=(end_time - start_time).total_seconds(),
                    status=status,
                    error_message=error_message
                )

                self._add_execution_metric(execution_metric)

            # Cleanup
            del self._iteration_start_times[key]

    def track_step_start(
        self,
        execution_id: str,
        iteration_number: int,
        step_id: str,
        agent_type: str
    ) -> None:
        """Track the start of a step execution.

        Args:
            execution_id: Unique execution identifier
            iteration_number: Iteration number (1-based)
            step_id: Step identifier
            agent_type: Type of agent executing the step
        """
        with self._lock:
            key = f"{execution_id}_{iteration_number}_{step_id}"
            self._step_start_times[key] = datetime.now(timezone.utc)

            # Update workflow step count
            if execution_id in self._current_workflows:
                self._current_workflows[execution_id]["step_count"] += 1

    def track_step_end(
        self,
        execution_id: str,
        iteration_number: int,
        step_id: str,
        status: ExecutionStatus,
        error_message: Optional[str] = None,
        retry_count: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Track the end of a step execution.

        Args:
            execution_id: Unique execution identifier
            iteration_number: Iteration number (1-based)
            step_id: Step identifier
            status: Final execution status
            error_message: Optional error message if step failed
            retry_count: Number of retries attempted
            metadata: Additional step metadata
        """
        with self._lock:
            key = f"{execution_id}_{iteration_number}_{step_id}"
            if key not in self._step_start_times:
                return

            end_time = datetime.now(timezone.utc)
            start_time = self._step_start_times[key]
            workflow_name = self._current_workflows.get(execution_id, {}).get("workflow_name", "unknown")

            if self.config.collect_timing_metrics:
                execution_metric = ExecutionMetrics(
                    execution_id=execution_id,
                    workflow_name=workflow_name,
                    step_id=step_id,
                    iteration_number=iteration_number,
                    start_time=start_time,
                    end_time=end_time,
                    duration_seconds=(end_time - start_time).total_seconds(),
                    status=status,
                    error_message=error_message,
                    retry_count=retry_count,
                    metadata=metadata or {}
                )

                self._add_execution_metric(execution_metric)

            # Cleanup
            del self._step_start_times[key]

    def collect_resource_metrics(self, execution_id: str) -> None:
        """Collect current resource usage metrics.

        Args:
            execution_id: Execution ID to associate with the metrics
        """
        if not self.config.collect_resource_metrics:
            return

        try:
            timestamp = datetime.now(timezone.utc)

            # Collect system metrics
            memory_info = psutil.virtual_memory()
            memory_usage_mb = memory_info.used / (1024 * 1024)

            cpu_usage_percent = psutil.cpu_percent(interval=None)

            # Disk I/O
            disk_io = psutil.disk_io_counters()
            disk_read_mb = (disk_io.read_bytes / (1024 * 1024)) if disk_io else 0.0
            disk_write_mb = (disk_io.write_bytes / (1024 * 1024)) if disk_io else 0.0

            # Network I/O
            net_io = psutil.net_io_counters()
            net_sent = net_io.bytes_sent if net_io else 0
            net_recv = net_io.bytes_recv if net_io else 0

            # Process info
            process = psutil.Process()
            thread_count = process.num_threads()
            fd_count = process.num_fds() if hasattr(process, 'num_fds') else 0

            resource_metric = ResourceMetrics(
                timestamp=timestamp,
                execution_id=execution_id,
                memory_usage_mb=memory_usage_mb,
                cpu_usage_percent=cpu_usage_percent,
                disk_io_read_mb=disk_read_mb,
                disk_io_write_mb=disk_write_mb,
                network_bytes_sent=net_sent,
                network_bytes_received=net_recv,
                thread_count=thread_count,
                file_descriptors=fd_count
            )

            with self._lock:
                self._add_resource_metric(resource_metric)

                # Update peak values
                if execution_id in self._current_workflows:
                    workflow_info = self._current_workflows[execution_id]
                    workflow_info["resource_peak_memory"] = max(
                        workflow_info.get("resource_peak_memory", 0.0),
                        memory_usage_mb
                    )
                    workflow_info["resource_peak_cpu"] = max(
                        workflow_info.get("resource_peak_cpu", 0.0),
                        cpu_usage_percent
                    )

                # Real-time export if enabled
                if self.config.enable_real_time_export and self.exporter:
                    try:
                        self.exporter.export_resource_metric(resource_metric)
                    except Exception:
                        # Don't fail execution due to export errors
                        pass

        except Exception as e:
            # Create fallback metric with error indication
            resource_metric = ResourceMetrics(
                timestamp=datetime.now(timezone.utc),
                execution_id=execution_id,
                memory_usage_mb=0.0,
                cpu_usage_percent=0.0
            )

            with self._lock:
                self._add_resource_metric(resource_metric)

    def get_performance_metrics(self, execution_id: str) -> Optional[PerformanceMetrics]:
        """Get performance metrics for a specific execution.

        Args:
            execution_id: Execution ID to retrieve metrics for

        Returns:
            Performance metrics if found, None otherwise
        """
        with self._lock:
            for metric in self._performance_metrics:
                if metric.execution_id == execution_id:
                    return metric
            return None

    def get_resource_metrics_by_execution(self, execution_id: str) -> List[ResourceMetrics]:
        """Get all resource metrics for a specific execution.

        Args:
            execution_id: Execution ID to retrieve metrics for

        Returns:
            List of resource metrics for the execution
        """
        with self._lock:
            return [metric for metric in self._resource_metrics if metric.execution_id == execution_id]

    def get_execution_metrics_by_workflow(self, workflow_name: str) -> List[ExecutionMetrics]:
        """Get all execution metrics for a specific workflow.

        Args:
            workflow_name: Workflow name to retrieve metrics for

        Returns:
            List of execution metrics for the workflow
        """
        with self._lock:
            return [metric for metric in self._execution_metrics if metric.workflow_name == workflow_name]

    def calculate_aggregate_metrics(
        self,
        start_time: datetime,
        end_time: datetime,
        workflow_name: Optional[str] = None
    ) -> AggregatedMetrics:
        """Calculate aggregated metrics for a time window.

        Args:
            start_time: Start of the time window
            end_time: End of the time window
            workflow_name: Optional workflow name to filter by

        Returns:
            Aggregated metrics for the time window
        """
        with self._lock:
            time_window = TimeWindow(
                start_time=start_time,
                end_time=end_time,
                duration_seconds=(end_time - start_time).total_seconds()
            )

            # Filter metrics by time window and workflow
            filtered_execution_metrics = [
                metric for metric in self._execution_metrics
                if start_time <= metric.start_time <= end_time
                and (workflow_name is None or metric.workflow_name == workflow_name)
            ]

            # Calculate basic counts
            total_executions = len(filtered_execution_metrics)
            successful_executions = sum(
                1 for metric in filtered_execution_metrics
                if metric.status == ExecutionStatus.COMPLETED
            )
            failed_executions = total_executions - successful_executions

            # Statistical analysis if enabled
            performance_summary = None
            step_duration_summary = None

            if self.config.enable_statistical_analysis and filtered_execution_metrics:
                # Performance statistics
                durations = [
                    metric.duration_seconds for metric in filtered_execution_metrics
                    if metric.duration_seconds is not None
                ]
                if durations:
                    performance_summary = StatisticalSummary.from_values(durations)

                # Step duration statistics
                step_durations = [
                    metric.duration_seconds for metric in filtered_execution_metrics
                    if metric.step_id is not None and metric.duration_seconds is not None
                ]
                if step_durations:
                    step_duration_summary = StatisticalSummary.from_values(step_durations)

            # Trend analysis if enabled
            trends = {}
            if self.config.enable_trend_analysis:
                trends = self._analyze_trends(filtered_execution_metrics, time_window)

            return AggregatedMetrics(
                time_window=time_window,
                total_executions=total_executions,
                successful_executions=successful_executions,
                failed_executions=failed_executions,
                performance_summary=performance_summary,
                step_duration_summary=step_duration_summary,
                trends=trends
            )

    def get_workflow_performance_summary(self, workflow_name: str) -> Dict[str, Any]:
        """Get performance summary for a specific workflow.

        Args:
            workflow_name: Name of the workflow

        Returns:
            Dictionary with performance summary statistics
        """
        with self._lock:
            workflow_performance_metrics = [
                metric for metric in self._performance_metrics
                if metric.workflow_name == workflow_name
            ]

            if not workflow_performance_metrics:
                return {
                    "total_executions": 0,
                    "average_duration": 0.0,
                    "success_rate": 0.0,
                    "min_duration": 0.0,
                    "max_duration": 0.0
                }

            total_executions = len(workflow_performance_metrics)
            durations = [
                metric.total_duration_seconds for metric in workflow_performance_metrics
                if metric.total_duration_seconds is not None
            ]
            success_rates = [metric.success_rate for metric in workflow_performance_metrics]

            return {
                "total_executions": total_executions,
                "average_duration": statistics.mean(durations) if durations else 0.0,
                "success_rate": statistics.mean(success_rates) if success_rates else 0.0,
                "min_duration": min(durations) if durations else 0.0,
                "max_duration": max(durations) if durations else 0.0,
                "median_duration": statistics.median(durations) if durations else 0.0
            }

    def export_metrics_to_dict(self) -> Dict[str, Any]:
        """Export all metrics to dictionary format.

        Returns:
            Dictionary containing all collected metrics
        """
        with self._lock:
            return {
                "performance_metrics": [metric.dict() for metric in self._performance_metrics],
                "resource_metrics": [metric.dict() for metric in self._resource_metrics],
                "execution_metrics": [metric.dict() for metric in self._execution_metrics],
                "collection_info": {
                    "total_performance_metrics": len(self._performance_metrics),
                    "total_resource_metrics": len(self._resource_metrics),
                    "total_execution_metrics": len(self._execution_metrics),
                    "config": self.config.dict()
                }
            }

    def clear_old_metrics(self) -> None:
        """Clear metrics older than the retention period."""
        cutoff_time = datetime.now(timezone.utc) - timedelta(days=self.config.retention_days)

        with self._lock:
            self._performance_metrics = [
                metric for metric in self._performance_metrics
                if metric.start_time > cutoff_time
            ]
            self._resource_metrics = [
                metric for metric in self._resource_metrics
                if metric.timestamp > cutoff_time
            ]
            self._execution_metrics = [
                metric for metric in self._execution_metrics
                if metric.start_time > cutoff_time
            ]

            # Clear statistics cache
            self._statistics_cache.clear()

    @contextmanager
    def track_execution(self, execution_id: str, workflow_name: str) -> Iterator[ExecutionTracker]:
        """Context manager for tracking complete execution lifecycle.

        Args:
            execution_id: Unique execution identifier
            workflow_name: Name of the workflow

        Yields:
            ExecutionTracker for managing iteration and step tracking
        """
        self.track_workflow_start(execution_id, workflow_name)
        tracker = ExecutionTracker(self, execution_id, workflow_name)
        try:
            yield tracker
        finally:
            # Determine success based on any collected failure metrics
            has_failures = any(
                metric.status == ExecutionStatus.FAILED
                for metric in self._execution_metrics
                if metric.execution_id == execution_id
            )
            self.track_workflow_end(execution_id, success=not has_failures)

    def _add_performance_metric(self, metric: PerformanceMetrics) -> None:
        """Add a performance metric with buffer management."""
        self._performance_metrics.append(metric)
        self._manage_buffer_size()

    def _add_resource_metric(self, metric: ResourceMetrics) -> None:
        """Add a resource metric with buffer management."""
        self._resource_metrics.append(metric)
        self._manage_buffer_size()

    def _add_execution_metric(self, metric: ExecutionMetrics) -> None:
        """Add an execution metric with buffer management."""
        self._execution_metrics.append(metric)
        self._manage_buffer_size()

    def _manage_buffer_size(self) -> None:
        """Manage buffer sizes to prevent memory overflow."""
        max_size = self.config.max_metrics_buffer_size

        # Keep only the most recent metrics if buffer is full
        if len(self._execution_metrics) > max_size:
            self._execution_metrics = sorted(
                self._execution_metrics,
                key=lambda x: x.start_time,
                reverse=True
            )[:max_size]

        if len(self._resource_metrics) > max_size:
            self._resource_metrics = sorted(
                self._resource_metrics,
                key=lambda x: x.timestamp,
                reverse=True
            )[:max_size]

        if len(self._performance_metrics) > max_size:
            self._performance_metrics = sorted(
                self._performance_metrics,
                key=lambda x: x.start_time,
                reverse=True
            )[:max_size]

    def _start_resource_monitoring(self) -> None:
        """Start background resource monitoring thread."""
        if self._resource_monitoring_active:
            return

        self._resource_monitoring_active = True

        def monitor_resources():
            while self._resource_monitoring_active:
                try:
                    with self._lock:
                        active_executions = list(self._current_workflows.keys())

                    for execution_id in active_executions:
                        self.collect_resource_metrics(execution_id)

                    threading.Event().wait(self.config.resource_collection_interval_seconds)
                except Exception:
                    # Continue monitoring despite errors
                    pass

        self._resource_monitoring_thread = threading.Thread(
            target=monitor_resources,
            daemon=True,
            name="MetricsResourceMonitor"
        )
        self._resource_monitoring_thread.start()

    def _stop_resource_monitoring(self) -> None:
        """Stop background resource monitoring thread."""
        self._resource_monitoring_active = False
        if self._resource_monitoring_thread:
            self._resource_monitoring_thread.join(timeout=1.0)
            self._resource_monitoring_thread = None

    def _analyze_trends(self, metrics: List[ExecutionMetrics], time_window: TimeWindow) -> Dict[str, Any]:
        """Analyze trends in the provided metrics."""
        if len(metrics) < 2:
            return {"insufficient_data": True}

        # Sort by time
        sorted_metrics = sorted(metrics, key=lambda x: x.start_time)

        # Calculate throughput trend
        throughput_trend = "stable"
        if len(sorted_metrics) >= 4:
            # Compare first half vs second half
            midpoint = len(sorted_metrics) // 2
            first_half = sorted_metrics[:midpoint]
            second_half = sorted_metrics[midpoint:]

            first_half_rate = len(first_half) / (time_window.duration_seconds / 2)
            second_half_rate = len(second_half) / (time_window.duration_seconds / 2)

            if second_half_rate > first_half_rate * 1.1:
                throughput_trend = "increasing"
            elif second_half_rate < first_half_rate * 0.9:
                throughput_trend = "decreasing"

        # Calculate error rate trend
        error_rate_trend = "stable"
        errors_first_half = sum(
            1 for metric in sorted_metrics[:len(sorted_metrics)//2]
            if metric.status == ExecutionStatus.FAILED
        )
        errors_second_half = sum(
            1 for metric in sorted_metrics[len(sorted_metrics)//2:]
            if metric.status == ExecutionStatus.FAILED
        )

        if errors_second_half > errors_first_half:
            error_rate_trend = "increasing"
        elif errors_second_half < errors_first_half:
            error_rate_trend = "decreasing"

        return {
            "throughput": throughput_trend,
            "error_rate": error_rate_trend,
            "sample_size": len(metrics),
            "time_window_minutes": time_window.duration_seconds / 60
        }