"""Lambda functions stack for ETL processing."""

from aws_cdk import (
    Duration,
    Stack,
    Tags,
    aws_lambda as lambda_,
    aws_iam as iam,
    aws_events as events,
    aws_events_targets as targets,
    aws_lambda_event_sources as event_sources,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
)
from constructs import Construct


class LambdaFunctionsStack(Stack):
    """Lambda functions stack for ETL processing."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        vpc,
        layers: dict,
        buckets: dict,
        tables: dict,
        event_bus,
        queues: dict,
        topics: dict,
        glue_database,
        config: dict,
        **kwargs
    ) -> None:
        """Initialize Lambda functions stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            vpc: VPC from network stack
            layers: Lambda layers from layers stack
            buckets: S3 buckets from storage stack
            tables: DynamoDB tables from storage stack
            event_bus: EventBridge event bus from event stack
            queues: SQS queues from event stack
            topics: SNS topics from event stack
            glue_database: Glue database from storage stack
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create IAM role for Lambda functions
        lambda_role = iam.Role(
            self,
            "LambdaExecutionRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaVPCAccessExecutionRole"
                ),
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaBasicExecutionRole"
                ),
            ],
        )

        # Grant permissions to Lambda role
        for bucket in buckets.values():
            bucket.grant_read_write(lambda_role)

        for table in tables.values():
            table.grant_read_write_data(lambda_role)

        # Grant EventBridge permissions
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                actions=["events:PutEvents"],
                resources=[event_bus.event_bus_arn],
            )
        )

        # Grant CloudWatch metrics permissions
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                actions=["cloudwatch:PutMetricData"],
                resources=["*"],
            )
        )

        # Grant X-Ray tracing permissions
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "xray:PutTraceSegments",
                    "xray:PutTelemetryRecords",
                ],
                resources=["*"],
            )
        )

        # Common Lambda configuration
        lambda_config = {
            "runtime": lambda_.Runtime.PYTHON_3_11,
            "timeout": Duration.seconds(config["lambda"]["timeout"]),
            "memory_size": config["lambda"]["memory_size"],
            "role": lambda_role,
            "vpc": vpc,
            "tracing": lambda_.Tracing.ACTIVE,  # Enable X-Ray tracing
            "environment": {
                "PROCESSED_BUCKET": buckets["processed_data"].bucket_name,
                "EVENT_BUS_NAME": event_bus.event_bus_name,
                "SALES_TABLE_NAME": tables["sales"].table_name,
                "LOG_LEVEL": "INFO",
            },
        }

        # 1. Sales CSV Extractor Lambda
        self.extractor_function = lambda_.Function(
            self,
            "SalesCSVExtractor",
            function_name=f"sales-csv-extractor-{config['environment']}",
            code=lambda_.Code.from_asset("../lambda_functions/extract"),
            handler="sales_csv_extractor.lambda_handler",
            description="Extract sales data from CSV files in S3",
            layers=[layers["boto3_aws_sdk"], layers["logging_monitoring"]],
            **lambda_config,
        )

        # Note: S3 event notification will be configured manually after deployment
        # to avoid cyclic dependency between Storage and Lambda Functions stacks

        # 2. Sales Validator Lambda
        self.validator_function = lambda_.Function(
            self,
            "SalesValidator",
            function_name=f"sales-validator-{config['environment']}",
            code=lambda_.Code.from_asset("../lambda_functions/validate"),
            handler="sales_validator.lambda_handler",
            description="Validate sales data quality",
            layers=[layers["boto3_aws_sdk"], layers["logging_monitoring"]],
            **lambda_config,
        )

        # Add EventBridge rule to trigger validator after extraction
        extraction_rule = events.Rule(
            self,
            "ExtractionCompletedRule",
            event_bus=event_bus,
            rule_name=f"trigger-validator-{config['environment']}",
            description="Trigger validator after extraction completes",
            event_pattern=events.EventPattern(
                source=["etl.extraction"],
                detail_type=["Extraction Completed"],
            ),
        )
        extraction_rule.add_target(targets.LambdaFunction(self.validator_function))

        # 3. Sales Transformer Lambda
        self.transformer_function = lambda_.Function(
            self,
            "SalesTransformer",
            function_name=f"sales-transformer-{config['environment']}",
            code=lambda_.Code.from_asset("../lambda_functions/transform"),
            handler="sales_transformer.lambda_handler",
            description="Transform sales data",
            layers=[layers["boto3_aws_sdk"], layers["logging_monitoring"]],
            **lambda_config,
        )

        # Add EventBridge rule to trigger transformer after validation
        validation_rule = events.Rule(
            self,
            "ValidationCompletedRule",
            event_bus=event_bus,
            rule_name=f"trigger-transformer-{config['environment']}",
            description="Trigger transformer after validation completes",
            event_pattern=events.EventPattern(
                source=["etl.validation"],
                detail_type=["Validation Completed"],
            ),
        )
        validation_rule.add_target(targets.LambdaFunction(self.transformer_function))

        # 4. Sales DynamoDB Loader Lambda
        self.loader_function = lambda_.Function(
            self,
            "SalesDynamoDBLoader",
            function_name=f"sales-dynamodb-loader-{config['environment']}",
            code=lambda_.Code.from_asset("../lambda_functions/load"),
            handler="sales_dynamodb_loader.lambda_handler",
            description="Load sales data to DynamoDB",
            layers=[layers["boto3_aws_sdk"], layers["logging_monitoring"]],
            memory_size=512,  # DynamoDB writes need less memory than Parquet
            **{k: v for k, v in lambda_config.items() if k != "memory_size"},
        )

        # Add EventBridge rule to trigger loader after transformation
        transformation_rule = events.Rule(
            self,
            "TransformationCompletedRule",
            event_bus=event_bus,
            rule_name=f"trigger-loader-{config['environment']}",
            description="Trigger loader after transformation completes",
            event_pattern=events.EventPattern(
                source=["etl.transformation"],
                detail_type=["Transformation Completed"],
            ),
        )
        transformation_rule.add_target(targets.LambdaFunction(self.loader_function))

        # Add SNS subscriptions for error notifications
        from aws_cdk import aws_sns_subscriptions as sns_subs
        
        for topic_name, topic in topics.items():
            error_handler = lambda_.Function(
                self,
                f"ErrorHandler{topic_name.title()}",
                function_name=f"error-handler-{topic_name}-{config['environment']}",
                code=lambda_.Code.from_inline(
                    """
import json
import logging

logger = logging.getLogger()
logger.setLevel('INFO')

def lambda_handler(event, context):
    # Simple error handler that logs the error
    for record in event['Records']:
        message = json.loads(record['Sns']['Message'])
        logger.error(f"Error notification: {json.dumps(message)}")
    
    return {'statusCode': 200}
"""
                ),
                handler="index.lambda_handler",
                runtime=lambda_.Runtime.PYTHON_3_11,
                timeout=Duration.seconds(60),
                description=f"Handle {topic_name} errors",
            )
            
            topic.add_subscription(sns_subs.LambdaSubscription(error_handler))

        # Store function references for other stacks
        self.etl_functions = {
            "extractor": self.extractor_function,
            "validator": self.validator_function,
            "transformer": self.transformer_function,
            "loader": self.loader_function,
        }

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)
