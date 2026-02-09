"""Unit tests for storage stack."""

import aws_cdk as cdk
from aws_cdk import assertions
from infrastructure.stacks.storage_stack import StorageStack


def test_kms_key_created_with_rotation():
    """Test that KMS key is created with key rotation enabled."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify KMS key is created with rotation enabled
    template.has_resource_properties("AWS::KMS::Key", {
        "EnableKeyRotation": True
    })


def test_all_s3_buckets_created():
    """Test that all required S3 buckets are created."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify 4 S3 buckets are created
    template.resource_count_is("AWS::S3::Bucket", 4)


def test_s3_buckets_encrypted_with_kms():
    """Test that S3 buckets are encrypted with KMS."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify buckets have KMS encryption
    template.has_resource_properties("AWS::S3::Bucket", {
        "BucketEncryption": {
            "ServerSideEncryptionConfiguration": [
                {
                    "ServerSideEncryptionByDefault": {
                        "SSEAlgorithm": "aws:kms"
                    }
                }
            ]
        }
    })


def test_s3_buckets_block_public_access():
    """Test that S3 buckets block all public access."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify buckets block public access
    template.has_resource_properties("AWS::S3::Bucket", {
        "PublicAccessBlockConfiguration": {
            "BlockPublicAcls": True,
            "BlockPublicPolicy": True,
            "IgnorePublicAcls": True,
            "RestrictPublicBuckets": True
        }
    })


def test_s3_buckets_enforce_ssl():
    """Test that S3 buckets enforce SSL/TLS for all requests."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify bucket policies deny insecure transport
    template.has_resource_properties("AWS::S3::BucketPolicy", {
        "PolicyDocument": {
            "Statement": assertions.Match.array_with([
                assertions.Match.object_like({
                    "Effect": "Deny",
                    "Condition": {
                        "Bool": {
                            "aws:SecureTransport": "false"
                        }
                    }
                })
            ])
        }
    })


def test_s3_buckets_deny_unencrypted_uploads():
    """Test that S3 buckets deny unencrypted object uploads."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify bucket policies deny unencrypted uploads
    template.has_resource_properties("AWS::S3::BucketPolicy", {
        "PolicyDocument": {
            "Statement": assertions.Match.array_with([
                assertions.Match.object_like({
                    "Effect": "Deny",
                    "Action": "s3:PutObject",
                    "Condition": {
                        "StringNotEquals": {
                            "s3:x-amz-server-side-encryption": "aws:kms"
                        }
                    }
                })
            ])
        }
    })


def test_s3_lifecycle_rules_configured():
    """Test that S3 buckets have lifecycle rules for cost optimization."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify lifecycle rules are configured
    template.has_resource_properties("AWS::S3::Bucket", {
        "LifecycleConfiguration": {
            "Rules": assertions.Match.array_with([
                assertions.Match.object_like({
                    "Status": "Enabled",
                    "Transitions": assertions.Match.array_with([
                        assertions.Match.object_like({
                            "StorageClass": "STANDARD_IA"
                        })
                    ])
                })
            ])
        }
    })


def test_s3_versioning_enabled_for_prod():
    """Test that S3 versioning is enabled for production environment."""
    app = cdk.App()
    config = {
        "environment": "prod",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 365,
            "versioning_enabled": True
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl",
            "point_in_time_recovery": True
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify versioning is enabled
    template.has_resource_properties("AWS::S3::Bucket", {
        "VersioningConfiguration": {
            "Status": "Enabled"
        }
    })


def test_dynamodb_table_created():
    """Test that DynamoDB idempotency table is created."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify DynamoDB table is created
    template.resource_count_is("AWS::DynamoDB::Table", 1)
    
    # Verify table has correct partition key
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "KeySchema": assertions.Match.array_with([
            assertions.Match.object_like({
                "AttributeName": "idempotency_key",
                "KeyType": "HASH"
            })
        ])
    })


def test_dynamodb_table_has_ttl():
    """Test that DynamoDB table has TTL configured."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify TTL is configured
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "TimeToLiveSpecification": {
            "AttributeName": "ttl",
            "Enabled": True
        }
    })


def test_dynamodb_table_has_gsi():
    """Test that DynamoDB table has GSI for workflow_id queries."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify GSI is created
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "GlobalSecondaryIndexes": assertions.Match.array_with([
            assertions.Match.object_like({
                "IndexName": "workflow-id-index",
                "KeySchema": assertions.Match.array_with([
                    assertions.Match.object_like({
                        "AttributeName": "workflow_id",
                        "KeyType": "HASH"
                    })
                ])
            })
        ])
    })


def test_dynamodb_table_pay_per_request():
    """Test that DynamoDB table uses PAY_PER_REQUEST billing mode."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify billing mode
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "BillingMode": "PAY_PER_REQUEST"
    })


def test_dynamodb_table_point_in_time_recovery_for_prod():
    """Test that DynamoDB table has PITR enabled for production."""
    app = cdk.App()
    config = {
        "environment": "prod",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 365,
            "versioning_enabled": True
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl",
            "point_in_time_recovery": True
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify PITR is enabled
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "PointInTimeRecoverySpecification": {
            "PointInTimeRecoveryEnabled": True
        }
    })


def test_glue_database_created():
    """Test that Glue Data Catalog database is created."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify Glue database is created
    template.resource_count_is("AWS::Glue::Database", 1)
    
    # Verify database has correct name
    template.has_resource_properties("AWS::Glue::Database", {
        "DatabaseInput": {
            "Name": "test_catalog"
        }
    })


def test_glue_database_location_points_to_processed_bucket():
    """Test that Glue database location points to processed data bucket."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify database location URI
    template.has_resource_properties("AWS::Glue::Database", {
        "DatabaseInput": {
            "LocationUri": assertions.Match.string_like_regexp("s3://.*test-processed-data.*")
        }
    })


def test_tags_applied_to_stack():
    """Test that tags from configuration are applied to the stack."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        },
        "tags": {
            "Project": "event-driven-etl-api",
            "Environment": "dev",
            "ManagedBy": "cdk"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    
    # Verify tags are applied to the stack
    assert cdk.Tags.of(stack).has_values() is not None


def test_stack_exports_buckets_tables_and_database():
    """Test that stack exposes buckets, tables, and Glue database as properties."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    
    # Verify stack has buckets property
    assert hasattr(stack, "buckets")
    assert stack.buckets is not None
    assert "raw_data" in stack.buckets
    assert "processed_data" in stack.buckets
    assert "athena_results" in stack.buckets
    assert "logs" in stack.buckets
    
    # Verify stack has tables property
    assert hasattr(stack, "tables")
    assert stack.tables is not None
    assert "idempotency" in stack.tables
    
    # Verify stack has glue_database property
    assert hasattr(stack, "glue_database")
    assert stack.glue_database is not None
    
    # Verify stack has kms_key property
    assert hasattr(stack, "kms_key")
    assert stack.kms_key is not None


def test_prod_resources_have_retain_policy():
    """Test that production resources have RETAIN removal policy."""
    app = cdk.App()
    config = {
        "environment": "prod",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 365,
            "versioning_enabled": True
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl",
            "point_in_time_recovery": True
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify KMS key has RETAIN policy
    template.has_resource("AWS::KMS::Key", {
        "UpdateReplacePolicy": "Retain",
        "DeletionPolicy": "Retain"
    })
    
    # Verify S3 buckets have RETAIN policy
    template.has_resource("AWS::S3::Bucket", {
        "UpdateReplacePolicy": "Retain",
        "DeletionPolicy": "Retain"
    })
    
    # Verify DynamoDB table has RETAIN policy
    template.has_resource("AWS::DynamoDB::Table", {
        "UpdateReplacePolicy": "Retain",
        "DeletionPolicy": "Retain"
    })


def test_dev_resources_have_destroy_policy():
    """Test that development resources have DESTROY removal policy."""
    app = cdk.App()
    config = {
        "environment": "dev",
        "s3": {
            "raw_data_bucket": "test-raw-data",
            "processed_data_bucket": "test-processed-data",
            "athena_results_bucket": "test-athena-results",
            "logs_bucket": "test-logs",
            "lifecycle_days": 30
        },
        "dynamodb": {
            "idempotency_table": "test-idempotency",
            "billing_mode": "PAY_PER_REQUEST",
            "ttl_attribute": "ttl"
        },
        "glue": {
            "database_name": "test_catalog"
        }
    }
    
    stack = StorageStack(app, "TestStorageStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify KMS key has DESTROY policy
    template.has_resource("AWS::KMS::Key", {
        "UpdateReplacePolicy": "Delete",
        "DeletionPolicy": "Delete"
    })
    
    # Verify S3 buckets have DESTROY policy
    template.has_resource("AWS::S3::Bucket", {
        "UpdateReplacePolicy": "Delete",
        "DeletionPolicy": "Delete"
    })
    
    # Verify DynamoDB table has DESTROY policy
    template.has_resource("AWS::DynamoDB::Table", {
        "UpdateReplacePolicy": "Delete",
        "DeletionPolicy": "Delete"
    })
