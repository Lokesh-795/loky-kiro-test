"""Simple unit tests for monitoring stack without pytest fixtures."""

from aws_cdk import App, Environment, Stack
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_sqs as sqs
from aws_cdk import aws_sns as sns
from aws_cdk import aws_events as events

from infrastructure.stacks.monitoring_stack import MonitoringStack


def test_monitoring_stack_creation():
    """Test monitoring stack can be created successfully."""
    app = App()
    
    # Create test configuration
    config = {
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
    
    # Create mock resources
    mock_stack = Stack(app, "MockStack")
    
    mock_lambda_functions = {
        "extractor": lambda_.Function(
            mock_stack,
            "Extractor",
            function_name="test-extractor",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="index.handler",
            code=lambda_.Code.from_inline("def handler(event, context): pass"),
        ),
    }
    
    mock_queues = {
        "extract": sqs.Queue(mock_stack, "ExtractQueue", queue_name="test-extract-queue"),
    }
    
    mock_dlqs = {
        "extract": sqs.Queue(mock_stack, "ExtractDLQ", queue_name="test-extract-dlq"),
    }
    
    mock_topics = {
        "critical_errors": sns.Topic(mock_stack, "CriticalErrors", topic_name="test-critical-errors"),
    }
    
    mock_event_bus = events.EventBus(mock_stack, "EventBus", event_bus_name="test-event-bus")
    
    # Create monitoring stack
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
    
    # Verify stack was created
    assert stack is not None
    assert stack.dashboards is not None
    assert stack.alarms is not None
    
    # Verify dashboards were created
    assert "overview" in stack.dashboards
    assert "performance" in stack.dashboards
    assert "error" in stack.dashboards
    assert "cost" in stack.dashboards
    
    # Verify alarms were created
    assert "extractor_errors" in stack.alarms
    assert "extractor_duration" in stack.alarms
    assert "extractor_throttle" in stack.alarms
    assert "extract_queue_age" in stack.alarms
    assert "extract_dlq_depth" in stack.alarms
    
    # Verify alarm topic was created
    assert stack.alarm_topic is not None
    
    print("✓ All monitoring stack tests passed!")


if __name__ == "__main__":
    test_monitoring_stack_creation()
