"""Event stack for EventBridge, SQS, and SNS."""

from aws_cdk import (
    Duration,
    RemovalPolicy,
    Stack,
    Tags,
    aws_events as events,
    aws_sqs as sqs,
    aws_sns as sns,
    aws_kms as kms,
)
from constructs import Construct


class EventStack(Stack):
    """Event infrastructure stack for EventBridge, SQS, and SNS."""

    def __init__(self, scope: Construct, construct_id: str, config: dict, **kwargs) -> None:
        """Initialize event stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create KMS key for event encryption
        self.kms_key = kms.Key(
            self,
            "EventKMSKey",
            description=f"KMS key for event encryption ({config['environment']})",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
        )

        # Create EventBridge event bus
        self.event_bus = events.EventBus(
            self,
            "ETLEventBus",
            event_bus_name=config["eventbridge"]["event_bus_name"],
        )

        # Create Dead Letter Queues (DLQs) for each processing stage
        self.dlqs = {}
        
        # Extract DLQ
        self.dlqs["extract"] = self._create_dlq(
            "ExtractDLQ",
            "etl-extract-dlq",
            config,
            "Dead letter queue for extraction failures"
        )

        # Transform DLQ
        self.dlqs["transform"] = self._create_dlq(
            "TransformDLQ",
            "etl-transform-dlq",
            config,
            "Dead letter queue for transformation failures"
        )

        # Load DLQ
        self.dlqs["load"] = self._create_dlq(
            "LoadDLQ",
            "etl-load-dlq",
            config,
            "Dead letter queue for loading failures"
        )

        # Validation DLQ
        self.dlqs["validation"] = self._create_dlq(
            "ValidationDLQ",
            "etl-validation-dlq",
            config,
            "Dead letter queue for validation failures"
        )

        # Create SQS queues for async processing
        self.queues = {}

        # Extract queue
        self.queues["extract"] = self._create_queue(
            "ExtractQueue",
            "etl-extract-queue",
            config,
            self.dlqs["extract"],
            "Queue for extraction tasks"
        )

        # Transform queue
        self.queues["transform"] = self._create_queue(
            "TransformQueue",
            "etl-transform-queue",
            config,
            self.dlqs["transform"],
            "Queue for transformation tasks"
        )

        # Load queue
        self.queues["load"] = self._create_queue(
            "LoadQueue",
            "etl-load-queue",
            config,
            self.dlqs["load"],
            "Queue for loading tasks"
        )

        # Validation queue
        self.queues["validation"] = self._create_queue(
            "ValidationQueue",
            "etl-validation-queue",
            config,
            self.dlqs["validation"],
            "Queue for validation tasks"
        )

        # Create SNS topics for error notifications
        self.topics = {}

        # Critical errors topic
        self.topics["critical_errors"] = self._create_topic(
            "CriticalErrorsTopic",
            config["sns"]["critical_errors_topic"],
            config,
            "Topic for critical error notifications"
        )

        # Validation errors topic
        self.topics["validation_errors"] = self._create_topic(
            "ValidationErrorsTopic",
            config["sns"]["validation_errors_topic"],
            config,
            "Topic for validation error notifications"
        )

        # Operational errors topic
        self.topics["operational_errors"] = self._create_topic(
            "OperationalErrorsTopic",
            config["sns"]["operational_errors_topic"],
            config,
            "Topic for operational error notifications"
        )

        # Create EventBridge rules for ETL events
        self._create_event_rules(config)

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)

        # Export event bus name as CloudFormation output
        from aws_cdk import CfnOutput
        
        CfnOutput(
            self,
            "EventBusName",
            value=self.event_bus.event_bus_name,
            description="EventBridge event bus name",
        )

    def _create_dlq(
        self,
        construct_id: str,
        queue_name: str,
        config: dict,
        description: str,
    ) -> sqs.Queue:
        """Create a Dead Letter Queue with standard configuration.

        Args:
            construct_id: CDK construct ID
            queue_name: Name of the queue
            config: Configuration dictionary
            description: Queue description

        Returns:
            SQS Queue construct
        """
        queue = sqs.Queue(
            self,
            construct_id,
            queue_name=f"{queue_name}-{config['environment']}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            retention_period=Duration.days(14),  # DLQ messages retained for 14 days
            visibility_timeout=Duration.seconds(config["sqs"]["visibility_timeout"]),
            removal_policy=RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
        )

        return queue

    def _create_queue(
        self,
        construct_id: str,
        queue_name: str,
        config: dict,
        dlq: sqs.Queue,
        description: str,
    ) -> sqs.Queue:
        """Create an SQS queue with DLQ configuration.

        Args:
            construct_id: CDK construct ID
            queue_name: Name of the queue
            config: Configuration dictionary
            dlq: Dead letter queue for failed messages
            description: Queue description

        Returns:
            SQS Queue construct
        """
        queue = sqs.Queue(
            self,
            construct_id,
            queue_name=f"{queue_name}-{config['environment']}",
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.kms_key,
            visibility_timeout=Duration.seconds(config["sqs"]["visibility_timeout"]),
            retention_period=Duration.seconds(config["sqs"]["message_retention_period"]),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=config["sqs"]["max_receive_count"],
                queue=dlq,
            ),
            removal_policy=RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
        )

        return queue

    def _create_topic(
        self,
        construct_id: str,
        topic_name: str,
        config: dict,
        description: str,
    ) -> sns.Topic:
        """Create an SNS topic with standard configuration.

        Args:
            construct_id: CDK construct ID
            topic_name: Name of the topic
            config: Configuration dictionary
            description: Topic description

        Returns:
            SNS Topic construct
        """
        topic = sns.Topic(
            self,
            construct_id,
            topic_name=topic_name,
            display_name=description,
            master_key=self.kms_key,
        )

        return topic

    def _create_event_rules(self, config: dict) -> None:
        """Create EventBridge rules for ETL events.

        Args:
            config: Configuration dictionary
        """
        # Rule for extraction completed events
        events.Rule(
            self,
            "ExtractionCompletedRule",
            event_bus=self.event_bus,
            rule_name=f"etl-extraction-completed-{config['environment']}",
            description="Route extraction completed events to validation queue",
            event_pattern=events.EventPattern(
                source=["etl.extraction"],
                detail_type=["Extraction Completed"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )

        # Rule for validation completed events
        events.Rule(
            self,
            "ValidationCompletedRule",
            event_bus=self.event_bus,
            rule_name=f"etl-validation-completed-{config['environment']}",
            description="Route validation completed events to transformation queue",
            event_pattern=events.EventPattern(
                source=["etl.validation"],
                detail_type=["Validation Completed"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )

        # Rule for transformation completed events
        events.Rule(
            self,
            "TransformationCompletedRule",
            event_bus=self.event_bus,
            rule_name=f"etl-transformation-completed-{config['environment']}",
            description="Route transformation completed events to loading queue",
            event_pattern=events.EventPattern(
                source=["etl.transformation"],
                detail_type=["Transformation Completed"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )

        # Rule for loading completed events
        events.Rule(
            self,
            "LoadingCompletedRule",
            event_bus=self.event_bus,
            rule_name=f"etl-loading-completed-{config['environment']}",
            description="Route loading completed events to Kafka producer",
            event_pattern=events.EventPattern(
                source=["etl.loading"],
                detail_type=["Loading Completed"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )

        # Rule for critical errors
        events.Rule(
            self,
            "CriticalErrorRule",
            event_bus=self.event_bus,
            rule_name=f"etl-critical-error-{config['environment']}",
            description="Route critical errors to SNS topic",
            event_pattern=events.EventPattern(
                source=["etl.error"],
                detail_type=["Critical Error"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )

        # Rule for validation errors
        events.Rule(
            self,
            "ValidationErrorRule",
            event_bus=self.event_bus,
            rule_name=f"etl-validation-error-{config['environment']}",
            description="Route validation errors to SNS topic",
            event_pattern=events.EventPattern(
                source=["etl.validation"],
                detail_type=["Validation Error"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )

        # Rule for operational errors
        events.Rule(
            self,
            "OperationalErrorRule",
            event_bus=self.event_bus,
            rule_name=f"etl-operational-error-{config['environment']}",
            description="Route operational errors to SNS topic",
            event_pattern=events.EventPattern(
                source=["etl.error"],
                detail_type=["Operational Error"],
            ),
            targets=[],  # Targets will be added when Lambda functions are created
        )
