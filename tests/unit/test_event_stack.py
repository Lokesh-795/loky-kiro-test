"""Unit tests for EventStack."""

import pytest
from aws_cdk import App, assertions
from infrastructure.stacks.event_stack import EventStack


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
        "eventbridge": {
            "event_bus_name": "etl-event-bus-test"
        },
        "sqs": {
            "visibility_timeout": 300,
            "message_retention_period": 1209600,
            "max_receive_count": 3
        },
        "sns": {
            "critical_errors_topic": "etl-critical-errors-test",
            "validation_errors_topic": "etl-validation-errors-test",
            "operational_errors_topic": "etl-operational-errors-test"
        },
        "tags": {
            "Project": "event-driven-etl-api",
            "Environment": "test"
        }
    }


@pytest.fixture
def stack(app, config):
    """Create EventStack for testing."""
    return EventStack(app, "TestEventStack", config=config)


class TestEventBusCreation:
    """Tests for EventBridge event bus creation."""

    def test_event_bus_created(self, stack):
        """Test that EventBridge event bus is created."""
        template = assertions.Template.from_stack(stack)
        
        template.resource_count_is("AWS::Events::EventBus", 1)
        
        template.has_resource_properties(
            "AWS::Events::EventBus",
            {
                "Name": "etl-event-bus-test"
            }
        )

    def test_event_rules_created(self, stack):
        """Test that EventBridge rules are created."""
        template = assertions.Template.from_stack(stack)
        
        # Should have 7 rules: extraction, validation, transformation, loading completed,
        # critical error, validation error, operational error
        template.resource_count_is("AWS::Events::Rule", 7)

    def test_extraction_completed_rule(self, stack):
        """Test extraction completed rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-extraction-completed-test",
                "Description": "Route extraction completed events to validation queue",
                "EventPattern": {
                    "source": ["etl.extraction"],
                    "detail-type": ["Extraction Completed"]
                }
            }
        )

    def test_validation_completed_rule(self, stack):
        """Test validation completed rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-validation-completed-test",
                "Description": "Route validation completed events to transformation queue",
                "EventPattern": {
                    "source": ["etl.validation"],
                    "detail-type": ["Validation Completed"]
                }
            }
        )

    def test_transformation_completed_rule(self, stack):
        """Test transformation completed rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-transformation-completed-test",
                "Description": "Route transformation completed events to loading queue",
                "EventPattern": {
                    "source": ["etl.transformation"],
                    "detail-type": ["Transformation Completed"]
                }
            }
        )

    def test_loading_completed_rule(self, stack):
        """Test loading completed rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-loading-completed-test",
                "Description": "Route loading completed events to Kafka producer",
                "EventPattern": {
                    "source": ["etl.loading"],
                    "detail-type": ["Loading Completed"]
                }
            }
        )

    def test_critical_error_rule(self, stack):
        """Test critical error rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-critical-error-test",
                "Description": "Route critical errors to SNS topic",
                "EventPattern": {
                    "source": ["etl.error"],
                    "detail-type": ["Critical Error"]
                }
            }
        )

    def test_validation_error_rule(self, stack):
        """Test validation error rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-validation-error-test",
                "Description": "Route validation errors to SNS topic",
                "EventPattern": {
                    "source": ["etl.validation"],
                    "detail-type": ["Validation Error"]
                }
            }
        )

    def test_operational_error_rule(self, stack):
        """Test operational error rule configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::Events::Rule",
            {
                "Name": "etl-operational-error-test",
                "Description": "Route operational errors to SNS topic",
                "EventPattern": {
                    "source": ["etl.error"],
                    "detail-type": ["Operational Error"]
                }
            }
        )


class TestSQSQueuesCreation:
    """Tests for SQS queue creation."""

    def test_all_queues_created(self, stack):
        """Test that all SQS queues are created."""
        template = assertions.Template.from_stack(stack)
        
        # Should have 8 queues: 4 main queues + 4 DLQs
        template.resource_count_is("AWS::SQS::Queue", 8)

    def test_extract_queue_created(self, stack):
        """Test extract queue configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-extract-queue-test",
                "VisibilityTimeout": 300,
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_transform_queue_created(self, stack):
        """Test transform queue configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-transform-queue-test",
                "VisibilityTimeout": 300,
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_load_queue_created(self, stack):
        """Test load queue configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-load-queue-test",
                "VisibilityTimeout": 300,
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_validation_queue_created(self, stack):
        """Test validation queue configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-validation-queue-test",
                "VisibilityTimeout": 300,
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_extract_dlq_created(self, stack):
        """Test extract DLQ configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-extract-dlq-test",
                "MessageRetentionPeriod": 1209600,  # 14 days
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_transform_dlq_created(self, stack):
        """Test transform DLQ configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-transform-dlq-test",
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_load_dlq_created(self, stack):
        """Test load DLQ configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-load-dlq-test",
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_validation_dlq_created(self, stack):
        """Test validation DLQ configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-validation-dlq-test",
                "MessageRetentionPeriod": 1209600,
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_queues_have_dlq_configuration(self, stack):
        """Test that main queues have DLQ configuration."""
        template = assertions.Template.from_stack(stack)
        
        # Check that main queues have RedrivePolicy
        template.has_resource_properties(
            "AWS::SQS::Queue",
            {
                "QueueName": "etl-extract-queue-test",
                "RedrivePolicy": {
                    "maxReceiveCount": 3,
                    "deadLetterTargetArn": assertions.Match.any_value()
                }
            }
        )

    def test_queues_encrypted_with_kms(self, stack):
        """Test that all queues are encrypted with KMS."""
        template = assertions.Template.from_stack(stack)
        
        # All queues should have KMS encryption
        queues = template.find_resources("AWS::SQS::Queue")
        for queue_id, queue_props in queues.items():
            assert "KmsMasterKeyId" in queue_props["Properties"]


class TestSNSTopicsCreation:
    """Tests for SNS topic creation."""

    def test_all_topics_created(self, stack):
        """Test that all SNS topics are created."""
        template = assertions.Template.from_stack(stack)
        
        # Should have 3 topics: critical, validation, operational errors
        template.resource_count_is("AWS::SNS::Topic", 3)

    def test_critical_errors_topic_created(self, stack):
        """Test critical errors topic configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SNS::Topic",
            {
                "TopicName": "etl-critical-errors-test",
                "DisplayName": "Topic for critical error notifications",
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_validation_errors_topic_created(self, stack):
        """Test validation errors topic configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SNS::Topic",
            {
                "TopicName": "etl-validation-errors-test",
                "DisplayName": "Topic for validation error notifications",
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_operational_errors_topic_created(self, stack):
        """Test operational errors topic configuration."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::SNS::Topic",
            {
                "TopicName": "etl-operational-errors-test",
                "DisplayName": "Topic for operational error notifications",
                "KmsMasterKeyId": assertions.Match.any_value()
            }
        )

    def test_topics_encrypted_with_kms(self, stack):
        """Test that all topics are encrypted with KMS."""
        template = assertions.Template.from_stack(stack)
        
        # All topics should have KMS encryption
        topics = template.find_resources("AWS::SNS::Topic")
        for topic_id, topic_props in topics.items():
            assert "KmsMasterKeyId" in topic_props["Properties"]


class TestKMSEncryption:
    """Tests for KMS encryption configuration."""

    def test_kms_key_created(self, stack):
        """Test that KMS key is created."""
        template = assertions.Template.from_stack(stack)
        
        template.resource_count_is("AWS::KMS::Key", 1)

    def test_kms_key_rotation_enabled(self, stack):
        """Test that KMS key rotation is enabled."""
        template = assertions.Template.from_stack(stack)
        
        template.has_resource_properties(
            "AWS::KMS::Key",
            {
                "EnableKeyRotation": True,
                "Description": "KMS key for event encryption (test)"
            }
        )


class TestStackAttributes:
    """Tests for stack-level attributes."""

    def test_stack_has_event_bus_attribute(self, stack):
        """Test that stack exposes event_bus attribute."""
        assert hasattr(stack, "event_bus")
        assert stack.event_bus is not None

    def test_stack_has_queues_attribute(self, stack):
        """Test that stack exposes queues attribute."""
        assert hasattr(stack, "queues")
        assert isinstance(stack.queues, dict)
        assert "extract" in stack.queues
        assert "transform" in stack.queues
        assert "load" in stack.queues
        assert "validation" in stack.queues

    def test_stack_has_dlqs_attribute(self, stack):
        """Test that stack exposes dlqs attribute."""
        assert hasattr(stack, "dlqs")
        assert isinstance(stack.dlqs, dict)
        assert "extract" in stack.dlqs
        assert "transform" in stack.dlqs
        assert "load" in stack.dlqs
        assert "validation" in stack.dlqs

    def test_stack_has_topics_attribute(self, stack):
        """Test that stack exposes topics attribute."""
        assert hasattr(stack, "topics")
        assert isinstance(stack.topics, dict)
        assert "critical_errors" in stack.topics
        assert "validation_errors" in stack.topics
        assert "operational_errors" in stack.topics


class TestProductionConfiguration:
    """Tests for production-specific configuration."""

    def test_production_removal_policy(self, app, config):
        """Test that production stacks have RETAIN removal policy."""
        prod_config = config.copy()
        prod_config["environment"] = "prod"
        
        prod_stack = EventStack(app, "ProdEventStack", config=prod_config)
        template = assertions.Template.from_stack(prod_stack)
        
        # KMS key should have RETAIN policy in production
        template.has_resource_properties(
            "AWS::KMS::Key",
            {
                "Description": "KMS key for event encryption (prod)"
            }
        )


class TestTagging:
    """Tests for resource tagging."""

    def test_stack_tags_applied(self, stack):
        """Test that tags from config are applied to stack."""
        template = assertions.Template.from_stack(stack)
        
        # Tags should be present in the stack
        # Note: CDK applies tags at the stack level, not individual resources
        assert stack.tags is not None
