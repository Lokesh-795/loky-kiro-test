"""Lambda layers stack for code reusability."""

from aws_cdk import Stack, Tags, aws_lambda as lambda_
from constructs import Construct


class LambdaLayersStack(Stack):
    """Lambda layers stack."""

    def __init__(self, scope: Construct, construct_id: str, config: dict, **kwargs) -> None:
        """Initialize Lambda layers stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create Lambda layers
        self.layers = {}

        # boto3-aws-sdk layer
        self.layers["boto3_aws_sdk"] = lambda_.LayerVersion(
            self,
            "Boto3AwsSdkLayer",
            layer_version_name=f"boto3-aws-sdk-layer-{config['environment']}",
            code=lambda_.Code.from_asset("../lambda_layers/boto3_aws_sdk"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_11],
            description="AWS SDK utilities for Lambda functions",
        )

        # logging-monitoring layer
        self.layers["logging_monitoring"] = lambda_.LayerVersion(
            self,
            "LoggingMonitoringLayer",
            layer_version_name=f"logging-monitoring-layer-{config['environment']}",
            code=lambda_.Code.from_asset("../lambda_layers/logging_monitoring"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_11],
            description="Logging and monitoring utilities for Lambda functions",
        )

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)
