"""Unit tests for Kafka stack."""

import pytest
from aws_cdk import App, Environment
from aws_cdk.assertions import Template, Match

from infrastructure.stacks.kafka_stack import KafkaStack
from infrastructure.stacks.network_stack import NetworkStack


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
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1,
        },
        "kafka": {
            "cluster_name": "etl-kafka-test",
            "broker_count": 3,
            "instance_type": "kafka.t3.small",
            "topics": {
                "api_responses": {
                    "name": "api-responses-test",
                    "partitions": 10,
                    "replication_factor": 3,
                    "retention_ms": 604800000,
                },
                "etl_events": {
                    "name": "etl-events-test",
                    "partitions": 10,
                    "replication_factor": 3,
                    "retention_ms": 604800000,
                },
            },
        },
        "cloudwatch": {
            "log_retention_days": 7,
        },
        "tags": {
            "Project": "event-driven-etl-api",
            "Environment": "test",
        },
    }


@pytest.fixture
def network_stack(app, config):
    """Create network stack for testing."""
    return NetworkStack(
        app,
        "TestNetworkStack",
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )


@pytest.fixture
def kafka_stack(app, network_stack, config):
    """Create Kafka stack for testing."""
    return KafkaStack(
        app,
        "TestKafkaStack",
        vpc=network_stack.vpc,
        config=config,
        env=Environment(account="123456789012", region="us-east-1"),
    )


class TestKafkaStack:
    """Test cases for Kafka stack."""

    def test_msk_cluster_created(self, kafka_stack):
        """Test that MSK cluster is created with correct configuration."""
        template = Template.from_stack(kafka_stack)

        # Verify MSK cluster exists
        template.resource_count_is("AWS::MSK::Cluster", 1)

        # Verify cluster configuration
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "ClusterName": "etl-kafka-test",
                "KafkaVersion": "3.5.1",
                "NumberOfBrokerNodes": 3,
            },
        )

    def test_msk_cluster_encryption(self, kafka_stack):
        """Test that MSK cluster has encryption enabled."""
        template = Template.from_stack(kafka_stack)

        # Verify encryption in transit
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "EncryptionInfo": {
                    "EncryptionInTransit": {
                        "ClientBroker": "TLS",
                        "InCluster": True,
                    }
                }
            },
        )

    def test_msk_cluster_iam_authentication(self, kafka_stack):
        """Test that MSK cluster has IAM authentication enabled."""
        template = Template.from_stack(kafka_stack)

        # Verify IAM authentication
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "ClientAuthentication": {
                    "Sasl": {"Iam": {"Enabled": True}}
                }
            },
        )

    def test_msk_cluster_monitoring(self, kafka_stack):
        """Test that MSK cluster has enhanced monitoring enabled."""
        template = Template.from_stack(kafka_stack)

        # Verify enhanced monitoring
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {"EnhancedMonitoring": "PER_TOPIC_PER_BROKER"},
        )

    def test_msk_cluster_logging(self, kafka_stack):
        """Test that MSK cluster has CloudWatch logging enabled."""
        template = Template.from_stack(kafka_stack)

        # Verify CloudWatch logging
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "LoggingInfo": {
                    "BrokerLogs": {
                        "CloudWatchLogs": {
                            "Enabled": True,
                            "LogGroup": Match.string_like_regexp(
                                r"/aws/msk/etl-kafka-test/broker"
                            ),
                        }
                    }
                }
            },
        )

    def test_cloudwatch_log_group_created(self, kafka_stack):
        """Test that CloudWatch log group is created."""
        template = Template.from_stack(kafka_stack)

        # Verify log group exists
        template.resource_count_is("AWS::Logs::LogGroup", 1)

        # Verify log group configuration
        template.has_resource_properties(
            "AWS::Logs::LogGroup",
            {
                "LogGroupName": "/aws/msk/etl-kafka-test/broker",
                "RetentionInDays": 7,
            },
        )

    def test_security_group_created(self, kafka_stack):
        """Test that security group is created for MSK cluster."""
        template = Template.from_stack(kafka_stack)

        # Verify security group exists
        template.has_resource_properties(
            "AWS::EC2::SecurityGroup",
            {
                "GroupDescription": "Security group for MSK cluster",
            },
        )

    def test_security_group_ingress_rules(self, kafka_stack):
        """Test that security group has correct ingress rules."""
        template = Template.from_stack(kafka_stack)

        # Verify security group has ingress rules for Kafka ports
        template.has_resource_properties(
            "AWS::EC2::SecurityGroup",
            {
                "SecurityGroupIngress": Match.array_with(
                    [
                        # Kafka IAM authentication port
                        Match.object_like(
                            {
                                "IpProtocol": "tcp",
                                "FromPort": 9098,
                                "ToPort": 9098,
                            }
                        ),
                        # Kafka TLS port
                        Match.object_like(
                            {
                                "IpProtocol": "tcp",
                                "FromPort": 9094,
                                "ToPort": 9094,
                            }
                        ),
                        # Kafka plaintext port (internal)
                        Match.object_like(
                            {
                                "IpProtocol": "tcp",
                                "FromPort": 9092,
                                "ToPort": 9092,
                            }
                        ),
                        # Zookeeper port
                        Match.object_like(
                            {
                                "IpProtocol": "tcp",
                                "FromPort": 2181,
                                "ToPort": 2181,
                            }
                        ),
                    ]
                )
            },
        )

    def test_cluster_configuration_created(self, kafka_stack):
        """Test that MSK cluster configuration is created."""
        template = Template.from_stack(kafka_stack)

        # Verify cluster configuration exists
        template.resource_count_is("AWS::MSK::Configuration", 1)

        # Verify configuration properties
        template.has_resource_properties(
            "AWS::MSK::Configuration",
            {
                "Name": "etl-kafka-test-config",
                "KafkaVersionsList": ["3.5.1"],
            },
        )

    def test_cluster_configuration_server_properties(self, kafka_stack):
        """Test that cluster configuration has correct server properties."""
        template = Template.from_stack(kafka_stack)

        # Verify server properties contain key settings
        template.has_resource_properties(
            "AWS::MSK::Configuration",
            {
                "ServerProperties": Match.string_like_regexp(
                    r".*auto\.create\.topics\.enable=true.*"
                )
            },
        )

        template.has_resource_properties(
            "AWS::MSK::Configuration",
            {
                "ServerProperties": Match.string_like_regexp(
                    r".*default\.replication\.factor=3.*"
                )
            },
        )

        template.has_resource_properties(
            "AWS::MSK::Configuration",
            {
                "ServerProperties": Match.string_like_regexp(
                    r".*min\.insync\.replicas=2.*"
                )
            },
        )

    def test_kafka_producer_policy_created(self, kafka_stack):
        """Test that Kafka producer IAM policy is created."""
        template = Template.from_stack(kafka_stack)

        # Verify producer policy exists
        template.has_resource_properties(
            "AWS::IAM::ManagedPolicy",
            {
                "ManagedPolicyName": "etl-kafka-test-producer-policy",
                "Description": "IAM policy for Kafka producers to publish messages",
            },
        )

    def test_kafka_producer_policy_permissions(self, kafka_stack):
        """Test that producer policy has correct permissions."""
        template = Template.from_stack(kafka_stack)

        # Verify producer policy has required actions
        template.has_resource_properties(
            "AWS::IAM::ManagedPolicy",
            {
                "PolicyDocument": {
                    "Statement": Match.array_with(
                        [
                            # Connect and describe cluster
                            Match.object_like(
                                {
                                    "Effect": "Allow",
                                    "Action": Match.array_with(
                                        [
                                            "kafka-cluster:Connect",
                                            "kafka-cluster:DescribeCluster",
                                        ]
                                    ),
                                }
                            ),
                            # Write data to topics
                            Match.object_like(
                                {
                                    "Effect": "Allow",
                                    "Action": Match.array_with(
                                        [
                                            "kafka-cluster:CreateTopic",
                                            "kafka-cluster:DescribeTopic",
                                            "kafka-cluster:WriteData",
                                        ]
                                    ),
                                }
                            ),
                        ]
                    )
                }
            },
        )

    def test_kafka_consumer_policy_created(self, kafka_stack):
        """Test that Kafka consumer IAM policy is created."""
        template = Template.from_stack(kafka_stack)

        # Verify consumer policy exists
        template.has_resource_properties(
            "AWS::IAM::ManagedPolicy",
            {
                "ManagedPolicyName": "etl-kafka-test-consumer-policy",
                "Description": "IAM policy for Kafka consumers to read messages",
            },
        )

    def test_kafka_consumer_policy_permissions(self, kafka_stack):
        """Test that consumer policy has correct permissions."""
        template = Template.from_stack(kafka_stack)

        # Verify consumer policy has required actions
        template.has_resource_properties(
            "AWS::IAM::ManagedPolicy",
            {
                "PolicyDocument": {
                    "Statement": Match.array_with(
                        [
                            # Connect and describe cluster
                            Match.object_like(
                                {
                                    "Effect": "Allow",
                                    "Action": Match.array_with(
                                        [
                                            "kafka-cluster:Connect",
                                            "kafka-cluster:DescribeCluster",
                                        ]
                                    ),
                                }
                            ),
                            # Read data from topics
                            Match.object_like(
                                {
                                    "Effect": "Allow",
                                    "Action": Match.array_with(
                                        [
                                            "kafka-cluster:DescribeTopic",
                                            "kafka-cluster:ReadData",
                                        ]
                                    ),
                                }
                            ),
                        ]
                    )
                }
            },
        )

    def test_broker_storage_configuration(self, kafka_stack):
        """Test that brokers have correct storage configuration."""
        template = Template.from_stack(kafka_stack)

        # Verify EBS storage configuration
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "BrokerNodeGroupInfo": {
                    "StorageInfo": {
                        "EBSStorageInfo": {
                            "VolumeSize": 100,
                        }
                    }
                }
            },
        )

    def test_broker_instance_type(self, kafka_stack):
        """Test that brokers use correct instance type."""
        template = Template.from_stack(kafka_stack)

        # Verify instance type
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "BrokerNodeGroupInfo": {
                    "InstanceType": "kafka.t3.small",
                }
            },
        )

    def test_tags_applied(self, kafka_stack):
        """Test that tags are applied to resources."""
        template = Template.from_stack(kafka_stack)

        # Verify tags on MSK cluster
        template.has_resource_properties(
            "AWS::MSK::Cluster",
            {
                "Tags": {
                    "Project": "event-driven-etl-api",
                    "Environment": "test",
                }
            },
        )


class TestKafkaStackServerProperties:
    """Test cases for Kafka server properties generation."""

    def test_server_properties_format(self, kafka_stack):
        """Test that server properties are correctly formatted."""
        kafka_config = {
            "topics": {
                "api_responses": {
                    "partitions": 10,
                    "replication_factor": 3,
                    "retention_ms": 604800000,
                },
                "etl_events": {
                    "partitions": 10,
                    "replication_factor": 3,
                    "retention_ms": 604800000,
                },
            }
        }

        properties = kafka_stack._get_server_properties(kafka_config)

        # Verify key properties are present
        assert "auto.create.topics.enable=true" in properties
        assert "num.partitions=10" in properties
        assert "default.replication.factor=3" in properties
        assert "min.insync.replicas=2" in properties
        assert "log.retention.ms=604800000" in properties
        assert "compression.type=snappy" in properties

    def test_server_properties_no_empty_lines(self, kafka_stack):
        """Test that server properties don't have leading/trailing empty lines."""
        kafka_config = {
            "topics": {
                "api_responses": {
                    "partitions": 10,
                    "replication_factor": 3,
                    "retention_ms": 604800000,
                },
                "etl_events": {
                    "partitions": 10,
                    "replication_factor": 3,
                    "retention_ms": 604800000,
                },
            }
        }

        properties = kafka_stack._get_server_properties(kafka_config)

        # Verify no leading/trailing whitespace
        assert properties == properties.strip()
        assert not properties.startswith("\n")
        assert not properties.endswith("\n\n")
