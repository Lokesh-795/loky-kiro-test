"""Monitoring stack for CloudWatch dashboards and alarms."""

from aws_cdk import (
    Duration,
    Stack,
    Tags,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
    aws_lambda as lambda_,
)
from constructs import Construct


class MonitoringStack(Stack):
    """Monitoring infrastructure stack."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        lambda_functions: dict,
        queues: dict,
        dlqs: dict,
        topics: dict,
        event_bus,
        config: dict,
        **kwargs
    ) -> None:
        """Initialize monitoring stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            lambda_functions: Dictionary of Lambda functions to monitor
            queues: Dictionary of SQS queues to monitor
            dlqs: Dictionary of Dead Letter Queues to monitor
            topics: Dictionary of SNS topics for alarm notifications
            event_bus: EventBridge event bus to monitor
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Store references
        self.lambda_functions = lambda_functions
        self.queues = queues
        self.dlqs = dlqs
        self.topics = topics
        self.event_bus = event_bus
        self.config = config

        # Create alarm notification topic
        self.alarm_topic = sns.Topic(
            self,
            "AlarmTopic",
            topic_name=f"etl-alarms-{config['environment']}",
            display_name="ETL System Alarms",
        )

        # Create CloudWatch dashboards
        self.dashboards = {}
        self._create_overview_dashboard()
        self._create_performance_dashboard()
        self._create_error_dashboard()
        self._create_cost_dashboard()

        # Create CloudWatch alarms
        self.alarms = {}
        self._create_lambda_alarms()
        self._create_queue_alarms()
        self._create_dlq_alarms()

        # Enable X-Ray tracing for Lambda functions
        self._enable_xray_tracing()

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)

    def _create_overview_dashboard(self) -> None:
        """Create Overview dashboard showing high-level metrics."""
        dashboard = cloudwatch.Dashboard(
            self,
            "OverviewDashboard",
            dashboard_name=f"ETL-Overview-{self.config['environment']}",
        )

        # Lambda invocations widget
        lambda_invocations = cloudwatch.GraphWidget(
            title="Lambda Invocations",
            left=[
                func.metric_invocations(
                    statistic="Sum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Lambda errors widget
        lambda_errors = cloudwatch.GraphWidget(
            title="Lambda Errors",
            left=[
                func.metric_errors(
                    statistic="Sum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Queue depth widget
        queue_depth = cloudwatch.GraphWidget(
            title="Queue Depth",
            left=[
                queue.metric_approximate_number_of_messages_visible(
                    statistic="Average",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, queue in self.queues.items()
            ],
            width=12,
            height=6,
        )

        # DLQ depth widget
        dlq_depth = cloudwatch.GraphWidget(
            title="Dead Letter Queue Depth",
            left=[
                dlq.metric_approximate_number_of_messages_visible(
                    statistic="Average",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, dlq in self.dlqs.items()
            ],
            width=12,
            height=6,
        )

        # Add widgets to dashboard
        dashboard.add_widgets(lambda_invocations, lambda_errors)
        dashboard.add_widgets(queue_depth, dlq_depth)

        self.dashboards["overview"] = dashboard

    def _create_performance_dashboard(self) -> None:
        """Create Performance dashboard showing latency and throughput metrics."""
        dashboard = cloudwatch.Dashboard(
            self,
            "PerformanceDashboard",
            dashboard_name=f"ETL-Performance-{self.config['environment']}",
        )

        # Lambda duration widget
        lambda_duration = cloudwatch.GraphWidget(
            title="Lambda Duration (ms)",
            left=[
                func.metric_duration(
                    statistic="Average",
                    period=Duration.minutes(5),
                    label=f"{name} (avg)",
                )
                for name, func in self.lambda_functions.items()
            ],
            right=[
                func.metric_duration(
                    statistic="Maximum",
                    period=Duration.minutes(5),
                    label=f"{name} (max)",
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Lambda concurrent executions widget
        lambda_concurrent = cloudwatch.GraphWidget(
            title="Lambda Concurrent Executions",
            left=[
                func.metric("ConcurrentExecutions", statistic="Maximum", period=Duration.minutes(1), label=name)
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Queue age widget
        queue_age = cloudwatch.GraphWidget(
            title="Queue Message Age (seconds)",
            left=[
                queue.metric_approximate_age_of_oldest_message(
                    statistic="Maximum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, queue in self.queues.items()
            ],
            width=12,
            height=6,
        )

        # Lambda throttles widget
        lambda_throttles = cloudwatch.GraphWidget(
            title="Lambda Throttles",
            left=[
                func.metric_throttles(
                    statistic="Sum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Add widgets to dashboard
        dashboard.add_widgets(lambda_duration, lambda_concurrent)
        dashboard.add_widgets(queue_age, lambda_throttles)

        self.dashboards["performance"] = dashboard

    def _create_error_dashboard(self) -> None:
        """Create Error dashboard showing error rates and failed operations."""
        dashboard = cloudwatch.Dashboard(
            self,
            "ErrorDashboard",
            dashboard_name=f"ETL-Error-{self.config['environment']}",
        )

        # Lambda errors widget
        lambda_errors = cloudwatch.GraphWidget(
            title="Lambda Errors",
            left=[
                func.metric_errors(
                    statistic="Sum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Lambda invocations for context
        lambda_invocations = cloudwatch.GraphWidget(
            title="Lambda Invocations (for context)",
            left=[
                func.metric_invocations(
                    statistic="Sum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # DLQ messages widget
        dlq_messages = cloudwatch.GraphWidget(
            title="DLQ Messages Received",
            left=[
                dlq.metric("NumberOfMessagesSent", statistic="Sum", period=Duration.minutes(5), label=name)
                for name, dlq in self.dlqs.items()
            ],
            width=12,
            height=6,
        )

        # SNS notifications widget
        sns_notifications = cloudwatch.GraphWidget(
            title="SNS Error Notifications",
            left=[
                topic.metric_number_of_messages_published(
                    statistic="Sum",
                    period=Duration.minutes(5),
                    label=name,
                )
                for name, topic in self.topics.items()
            ],
            width=12,
            height=6,
        )

        # Add widgets to dashboard
        dashboard.add_widgets(lambda_errors, lambda_invocations)
        dashboard.add_widgets(dlq_messages, sns_notifications)

        self.dashboards["error"] = dashboard

    def _create_cost_dashboard(self) -> None:
        """Create Cost dashboard showing resource usage and estimated costs."""
        dashboard = cloudwatch.Dashboard(
            self,
            "CostDashboard",
            dashboard_name=f"ETL-Cost-{self.config['environment']}",
        )

        # Lambda invocations (cost driver)
        lambda_invocations = cloudwatch.GraphWidget(
            title="Lambda Invocations (Cost Driver)",
            left=[
                func.metric_invocations(
                    statistic="Sum",
                    period=Duration.hours(1),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Lambda duration (cost driver)
        lambda_duration = cloudwatch.GraphWidget(
            title="Lambda Duration Sum (milliseconds)",
            left=[
                func.metric_duration(
                    statistic="Sum",
                    period=Duration.hours(1),
                    label=name,
                )
                for name, func in self.lambda_functions.items()
            ],
            width=12,
            height=6,
        )

        # Queue messages processed (cost driver)
        queue_messages = cloudwatch.GraphWidget(
            title="Queue Messages Processed",
            left=[
                queue.metric("NumberOfMessagesReceived", statistic="Sum", period=Duration.hours(1), label=name)
                for name, queue in self.queues.items()
            ],
            width=12,
            height=6,
        )

        # SNS notifications (cost driver)
        sns_messages = cloudwatch.GraphWidget(
            title="SNS Notifications Sent",
            left=[
                topic.metric_number_of_messages_published(
                    statistic="Sum",
                    period=Duration.hours(1),
                    label=name,
                )
                for name, topic in self.topics.items()
            ],
            width=12,
            height=6,
        )

        # Add widgets to dashboard
        dashboard.add_widgets(lambda_invocations, lambda_duration)
        dashboard.add_widgets(queue_messages, sns_messages)

        self.dashboards["cost"] = dashboard

    def _create_lambda_alarms(self) -> None:
        """Create CloudWatch alarms for Lambda functions."""
        alarm_action = cw_actions.SnsAction(self.alarm_topic)

        for name, func in self.lambda_functions.items():
            # Error count alarm (simpler than error rate)
            error_alarm = cloudwatch.Alarm(
                self,
                f"{name}ErrorAlarm",
                alarm_name=f"etl-{name}-errors-{self.config['environment']}",
                alarm_description=f"Errors detected for {name} Lambda function",
                metric=func.metric_errors(
                    statistic="Sum",
                    period=Duration.minutes(5),
                ),
                threshold=5,  # More than 5 errors in 5 minutes
                evaluation_periods=2,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            )
            error_alarm.add_alarm_action(alarm_action)
            self.alarms[f"{name}_errors"] = error_alarm

            # Duration alarm (latency)
            duration_alarm = cloudwatch.Alarm(
                self,
                f"{name}DurationAlarm",
                alarm_name=f"etl-{name}-duration-{self.config['environment']}",
                alarm_description=f"Duration for {name} Lambda function exceeds 80% of timeout",
                metric=func.metric_duration(
                    statistic="Average",
                    period=Duration.minutes(5),
                ),
                threshold=self.config["lambda"]["timeout"] * 1000 * 0.8,  # 80% of timeout in ms
                evaluation_periods=2,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            )
            duration_alarm.add_alarm_action(alarm_action)
            self.alarms[f"{name}_duration"] = duration_alarm

            # Throttle alarm
            throttle_alarm = cloudwatch.Alarm(
                self,
                f"{name}ThrottleAlarm",
                alarm_name=f"etl-{name}-throttle-{self.config['environment']}",
                alarm_description=f"Throttles detected for {name} Lambda function",
                metric=func.metric_throttles(
                    statistic="Sum",
                    period=Duration.minutes(5),
                ),
                threshold=1,
                evaluation_periods=1,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            )
            throttle_alarm.add_alarm_action(alarm_action)
            self.alarms[f"{name}_throttle"] = throttle_alarm

    def _create_queue_alarms(self) -> None:
        """Create CloudWatch alarms for SQS queues."""
        alarm_action = cw_actions.SnsAction(self.alarm_topic)

        for name, queue in self.queues.items():
            # Queue age alarm
            age_alarm = cloudwatch.Alarm(
                self,
                f"{name}QueueAgeAlarm",
                alarm_name=f"etl-{name}-queue-age-{self.config['environment']}",
                alarm_description=f"Messages in {name} queue are older than 5 minutes",
                metric=queue.metric_approximate_age_of_oldest_message(
                    statistic="Maximum",
                    period=Duration.minutes(5),
                ),
                threshold=300,  # 5 minutes in seconds
                evaluation_periods=2,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            )
            age_alarm.add_alarm_action(alarm_action)
            self.alarms[f"{name}_queue_age"] = age_alarm

    def _create_dlq_alarms(self) -> None:
        """Create CloudWatch alarms for Dead Letter Queues."""
        alarm_action = cw_actions.SnsAction(self.alarm_topic)

        for name, dlq in self.dlqs.items():
            # DLQ depth alarm (critical)
            dlq_alarm = cloudwatch.Alarm(
                self,
                f"{name}DLQAlarm",
                alarm_name=f"etl-{name}-dlq-depth-{self.config['environment']}",
                alarm_description=f"Messages detected in {name} DLQ - requires investigation",
                metric=dlq.metric_approximate_number_of_messages_visible(
                    statistic="Average",
                    period=Duration.minutes(1),
                ),
                threshold=1,
                evaluation_periods=1,
                comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
            )
            dlq_alarm.add_alarm_action(alarm_action)
            self.alarms[f"{name}_dlq_depth"] = dlq_alarm

    def _enable_xray_tracing(self) -> None:
        """Enable X-Ray tracing for Lambda functions.
        
        Note: X-Ray tracing is enabled by setting the tracing property on Lambda functions.
        This is typically done when creating the Lambda function, but we document it here
        for completeness. The actual implementation would require modifying the Lambda
        function definitions in the LambdaFunctionsStack.
        """
        # X-Ray tracing should be enabled in the Lambda function definitions
        # by setting: tracing=lambda_.Tracing.ACTIVE
        # This is documented here as a requirement but implemented in LambdaFunctionsStack
        pass
