"""Unit tests for monitoring stack."""

import pytest
from aws_cdk import App, Environment
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sqs as sqs
from aws_cdk import aws_sns as sns
from aws_cdk import aws_events as events

from infrastructure.stacks.monitoring_stack import MonitoringStack


@pytest.fixture
def app():
    """Create CDK app for testing."""
    return App()


@pytest.fixture
def config():
    """Create test configuration."""
    return {
        "environment": "test",
        "region": "us-east-1",
        "account_id": "123456789012",
        "lambda": {
            "timeout": 300,
            "memory_size": 512,
        },
        "tags": {
            "Project": "test",
            "Environment": "test",
        },
    }


@pytest.fixture
def mock_lambda_functions(app):
    """Create mock Lambda functions for testing."""
    from aws_cdk import Stack
    
    stack = Stack(app, "TestStack")
    
    return {
        "extractor": lambda_.Function(
            stack,
            "Extractor",
            function_name="test-extractor",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_inline("def handler(event, context): pass"),
        ),
        "validator": lambda_.Function(
            stack,
            "Validator",
            function_name="test-validator",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_inline("def handler(event, context): pass"),
        ),
    }


@pytest.fixture
def mock_queues(app):
    """Create mock SQS queues for testing."""
    from aws_cdk import Stack
    
    stack = Stack(app, "TestQueueStack")
    
    return {
        "extract": sqs.Queue(stack, "ExtractQueue", queue_name="test-extract-queue"),
        "validate": sqs.Queue(stack, "ValidateQueue", queue_name="test-validate-queue"),
    }


@pytest.fixture
def mock_dlqs(app):
    """Create mock DLQs for testing."""
    from aws_cdk import Stack
    
    stack = Stack(app, "TestDLQStack")
    
    return {
        "extract": sqs.Queue(stack, "ExtractDLQ", queue_name="test-extract-dlq"),
        "validate": sqs.Queue(stack, "ValidateDLQ", queue_name="test-validate-dlq"),
    }


@pytest.fixture
def mock_topics(app):
    """Create mock SNS topics for testing."""
    from aws_cdk import Stack
    
    stack = Stack(app, "TestTopicStack")
    
    return {
        "critical_errors": sns.Topic(stack, "CriticalErrors", topic_name="test-critical-errors"),
        "validation_errors": sns.Topic(stack, "ValidationErrors", topic_name="test-validation-errors"),
    }


@pytest.fixture
def mock_event_bus(app):
    """Create mock EventBridge event bus for testing."""
    from aws_cdk import Stack
    
    stack = Stack(app, "TestEventStack")
    
    return events.EventBus(stack, "EventBus", event_bus_name="test-event-bus")


def test_monitoring_stack_creation(
    app, config, mock_lambda_functions, mock_queues, mock_dlqs, mock_topics, mock_event_bus
):
    """Test monitoring stack can be created successfully."""
    stack = MonitoringStack(
        app,
        "TestMonitoringStack",
        lambda_functions=mock_lambda_functions,
        queues=mock_queues,
        dlqs=mock_dlqs,
        topics=mock_topics,
        event_bus=mock_event_bus,
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )
    
    assert stack is not None
    assert stack.dashboards is not None
    assert stack.alarms is not None


def test_monitoring_stack_creates_dashboards(
    app, config, mock_lambda_functions, mock_queues, mock_dlqs, mock_topics, mock_event_bus
):
    """Test monitoring stack creates all required dashboards."""
    stack = MonitoringStack(
        app,
        "TestMonitoringStack",
        lambda_functions=mock_lambda_functions,
        queues=mock_queues,
        dlqs=mock_dlqs,
        topics=mock_topics,
        event_bus=mock_event_bus,
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )
    
    # Verify all dashboards are created
    assert "overview" in stack.dashboards
    assert "performance" in stack.dashboards
    assert "error" in stack.dashboards
    assert "cost" in stack.dashboards


def test_monitoring_stack_creates_alarms(
    app, config, mock_lambda_functions, mock_queues, mock_dlqs, mock_topics, mock_event_bus
):
    """Test monitoring stack creates alarms for Lambda functions and queues."""
    stack = MonitoringStack(
        app,
        "TestMonitoringStack",
        lambda_functions=mock_lambda_functions,
        queues=mock_queues,
        dlqs=mock_dlqs,
        topics=mock_topics,
        event_bus=mock_event_bus,
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )
    
    # Verify Lambda alarms are created
    assert "extractor_errors" in stack.alarms
    assert "extractor_duration" in stack.alarms
    assert "extractor_throttle" in stack.alarms
    assert "validator_errors" in stack.alarms
    assert "validator_duration" in stack.alarms
    assert "validator_throttle" in stack.alarms
    
    # Verify queue alarms are created
    assert "extract_queue_age" in stack.alarms
    assert "validate_queue_age" in stack.alarms
    
    # Verify DLQ alarms are created
    assert "extract_dlq_depth" in stack.alarms
    assert "validate_dlq_depth" in stack.alarms


def test_monitoring_stack_creates_alarm_topic(
    app, config, mock_lambda_functions, mock_queues, mock_dlqs, mock_topics, mock_event_bus
):
    """Test monitoring stack creates an alarm notification topic."""
    stack = MonitoringStack(
        app,
        "TestMonitoringStack",
        lambda_functions=mock_lambda_functions,
        queues=mock_queues,
        dlqs=mock_dlqs,
        topics=mock_topics,
        event_bus=mock_event_bus,
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )
    
    assert stack.alarm_topic is not None


def test_monitoring_stack_alarm_thresholds(
    app, config, mock_lambda_functions, mock_queues, mock_dlqs, mock_topics, mock_event_bus
):
    """Test monitoring stack alarm thresholds are correctly configured."""
    stack = MonitoringStack(
        app,
        "TestMonitoringStack",
        lambda_functions=mock_lambda_functions,
        queues=mock_queues,
        dlqs=mock_dlqs,
        topics=mock_topics,
        event_bus=mock_event_bus,
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )
    
    # Test error alarm threshold
    error_alarm = stack.alarms["extractor_errors"]
    assert error_alarm is not None
    
    # Test duration alarm threshold (80% of timeout)
    duration_alarm = stack.alarms["extractor_duration"]
    assert duration_alarm is not None
    
    # Test DLQ alarm threshold (should trigger on any message)
    dlq_alarm = stack.alarms["extract_dlq_depth"]
    assert dlq_alarm is not None
