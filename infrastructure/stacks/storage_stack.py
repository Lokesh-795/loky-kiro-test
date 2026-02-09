"""Storage stack for S3, DynamoDB, and Glue Catalog."""

from aws_cdk import (
    Duration,
    RemovalPolicy,
    Stack,
    Tags,
    aws_dynamodb as dynamodb,
    aws_glue as glue,
    aws_iam as iam,
    aws_kms as kms,
    aws_s3 as s3,
)
from constructs import Construct


class StorageStack(Stack):
    """Storage infrastructure stack."""

    def __init__(self, scope: Construct, construct_id: str, config: dict, **kwargs) -> None:
        """Initialize storage stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create KMS key for S3 bucket encryption
        self.kms_key = kms.Key(
            self,
            "StorageKMSKey",
            description=f"KMS key for ETL storage encryption ({config['environment']})",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
        )

        # Create S3 buckets
        self.buckets = {}
        
        # Raw data bucket
        self.buckets["raw_data"] = self._create_bucket(
            "RawDataBucket",
            config["s3"]["raw_data_bucket"],
            config,
            "Bucket for raw input data"
        )

        # Processed data bucket
        self.buckets["processed_data"] = self._create_bucket(
            "ProcessedDataBucket",
            config["s3"]["processed_data_bucket"],
            config,
            "Bucket for processed/transformed data"
        )

        # Athena results bucket
        self.buckets["athena_results"] = self._create_bucket(
            "AthenaResultsBucket",
            config["s3"]["athena_results_bucket"],
            config,
            "Bucket for Athena query results"
        )

        # Logs bucket
        self.buckets["logs"] = self._create_bucket(
            "LogsBucket",
            config["s3"]["logs_bucket"],
            config,
            "Bucket for application and access logs",
            enable_access_logs=False  # Logs bucket doesn't need its own access logs
        )

        # Note: Access logging is configured in the _create_bucket method
        # for each bucket except the logs bucket itself

        # Create DynamoDB table for idempotency records
        self.tables = {}
        
        # Build table properties
        table_props = {
            "table_name": config["dynamodb"]["idempotency_table"],
            "partition_key": dynamodb.Attribute(
                name="idempotency_key",
                type=dynamodb.AttributeType.STRING
            ),
            "billing_mode": dynamodb.BillingMode.PAY_PER_REQUEST
            if config["dynamodb"]["billing_mode"] == "PAY_PER_REQUEST"
            else dynamodb.BillingMode.PROVISIONED,
            "encryption": dynamodb.TableEncryption.AWS_MANAGED,
            "time_to_live_attribute": config["dynamodb"]["ttl_attribute"],
            "removal_policy": RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
        }
        
        # Add point-in-time recovery if configured
        if config["dynamodb"].get("point_in_time_recovery", False):
            table_props["point_in_time_recovery"] = True
        
        self.tables["idempotency"] = dynamodb.Table(
            self,
            "IdempotencyTable",
            **table_props
        )

        # Add GSI for querying by workflow_id
        self.tables["idempotency"].add_global_secondary_index(
            index_name="workflow-id-index",
            partition_key=dynamodb.Attribute(
                name="workflow_id",
                type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Create DynamoDB table for sales data (replaces Athena/Glue Catalog)
        sales_table_props = {
            "table_name": f"sales-data-{config['environment']}",
            "partition_key": dynamodb.Attribute(
                name="order_id",
                type=dynamodb.AttributeType.STRING
            ),
            "sort_key": dynamodb.Attribute(
                name="date_order_id",  # Composite key: YYYY-MM-DD#ORDER_ID
                type=dynamodb.AttributeType.STRING
            ),
            "billing_mode": dynamodb.BillingMode.PAY_PER_REQUEST,
            "encryption": dynamodb.TableEncryption.AWS_MANAGED,
            "removal_policy": RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
            "point_in_time_recovery": config["dynamodb"].get("point_in_time_recovery", False),
        }
        
        self.tables["sales"] = dynamodb.Table(
            self,
            "SalesDataTable",
            **sales_table_props
        )

        # Add GSI for querying by customer name
        self.tables["sales"].add_global_secondary_index(
            index_name="customer-name-index",
            partition_key=dynamodb.Attribute(
                name="customer_name",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="order_date",
                type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Add GSI for querying by product
        self.tables["sales"].add_global_secondary_index(
            index_name="product-index",
            partition_key=dynamodb.Attribute(
                name="product",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="order_date",
                type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Add GSI for querying by date range
        self.tables["sales"].add_global_secondary_index(
            index_name="date-index",
            partition_key=dynamodb.Attribute(
                name="year",
                type=dynamodb.AttributeType.NUMBER
            ),
            sort_key=dynamodb.Attribute(
                name="order_date",
                type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        # Create Glue Data Catalog database (kept for potential future use)
        self.glue_database = glue.CfnDatabase(
            self,
            "GlueDatabase",
            catalog_id=self.account,
            database_input=glue.CfnDatabase.DatabaseInputProperty(
                name=config["glue"]["database_name"],
                description=f"Glue Data Catalog database for ETL system ({config['environment']})",
                location_uri=f"s3://{self.buckets['processed_data'].bucket_name}/",
            ),
        )

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)

        # Export bucket names as CloudFormation outputs
        from aws_cdk import CfnOutput
        
        CfnOutput(
            self,
            "RawDataBucketName",
            value=self.buckets["raw_data"].bucket_name,
            description="Raw data S3 bucket name",
        )
        
        CfnOutput(
            self,
            "ProcessedDataBucketName",
            value=self.buckets["processed_data"].bucket_name,
            description="Processed data S3 bucket name",
        )
        
        CfnOutput(
            self,
            "AthenaResultsBucketName",
            value=self.buckets["athena_results"].bucket_name,
            description="Athena results S3 bucket name",
        )
        
        CfnOutput(
            self,
            "LogsBucketName",
            value=self.buckets["logs"].bucket_name,
            description="Logs S3 bucket name",
        )
        
        CfnOutput(
            self,
            "IdempotencyTableName",
            value=self.tables["idempotency"].table_name,
            description="Idempotency DynamoDB table name",
        )
        
        CfnOutput(
            self,
            "SalesTableName",
            value=self.tables["sales"].table_name,
            description="Sales data DynamoDB table name",
        )
        
        CfnOutput(
            self,
            "GlueDatabaseName",
            value=self.glue_database.ref,
            description="Glue Catalog database name (optional, for future use)",
        )

    def _create_bucket(
        self,
        construct_id: str,
        bucket_name: str,
        config: dict,
        description: str,
        enable_access_logs: bool = True,
    ) -> s3.Bucket:
        """Create an S3 bucket with standard configuration.

        Args:
            construct_id: CDK construct ID
            bucket_name: Name of the bucket
            config: Configuration dictionary
            description: Bucket description
            enable_access_logs: Whether to enable access logging (default: True)

        Returns:
            S3 Bucket construct
        """
        # Determine lifecycle rules
        lifecycle_rules = []
        if "lifecycle_days" in config["s3"]:
            lifecycle_rules.append(
                s3.LifecycleRule(
                    id="TransitionToIA",
                    enabled=True,
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(config["s3"]["lifecycle_days"])
                        )
                    ]
                )
            )

        # Determine server access logs configuration
        server_access_logs_bucket = None
        server_access_logs_prefix = None
        if enable_access_logs and "logs" in self.buckets:
            server_access_logs_bucket = self.buckets["logs"]
            server_access_logs_prefix = f"{construct_id}/"

        # Create bucket
        bucket = s3.Bucket(
            self,
            construct_id,
            bucket_name=bucket_name,
            encryption=s3.BucketEncryption.KMS,
            encryption_key=self.kms_key,
            versioned=config["s3"].get("versioning_enabled", False),
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            lifecycle_rules=lifecycle_rules if lifecycle_rules else None,
            server_access_logs_bucket=server_access_logs_bucket,
            server_access_logs_prefix=server_access_logs_prefix,
            removal_policy=RemovalPolicy.RETAIN if config["environment"] == "prod" else RemovalPolicy.DESTROY,
            auto_delete_objects=False if config["environment"] == "prod" else True,
        )

        # Add bucket policy to enforce encryption
        bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="DenyUnencryptedObjectUploads",
                effect=iam.Effect.DENY,
                principals=[iam.AnyPrincipal()],
                actions=["s3:PutObject"],
                resources=[bucket.arn_for_objects("*")],
                conditions={
                    "StringNotEquals": {
                        "s3:x-amz-server-side-encryption": "aws:kms"
                    }
                }
            )
        )

        # Add bucket policy to enforce SSL/TLS
        bucket.add_to_resource_policy(
            iam.PolicyStatement(
                sid="DenyInsecureTransport",
                effect=iam.Effect.DENY,
                principals=[iam.AnyPrincipal()],
                actions=["s3:*"],
                resources=[
                    bucket.bucket_arn,
                    bucket.arn_for_objects("*")
                ],
                conditions={
                    "Bool": {
                        "aws:SecureTransport": "false"
                    }
                }
            )
        )

        return bucket
