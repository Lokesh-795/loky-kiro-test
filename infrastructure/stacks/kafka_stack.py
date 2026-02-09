"""Kafka stack for MSK cluster."""

from aws_cdk import (
    Stack,
    Tags,
    aws_msk as msk,
    aws_ec2 as ec2,
    aws_logs as logs,
    aws_iam as iam,
    RemovalPolicy,
)
from constructs import Construct


class KafkaStack(Stack):
    """Kafka infrastructure stack for MSK cluster."""

    def __init__(self, scope: Construct, construct_id: str, vpc, config: dict, **kwargs) -> None:
        """Initialize Kafka stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            vpc: VPC for Kafka cluster
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        kafka_config = config["kafka"]

        # Create security group for MSK cluster
        self.msk_security_group = ec2.SecurityGroup(
            self,
            "MSKSecurityGroup",
            vpc=vpc,
            description="Security group for MSK cluster",
            allow_all_outbound=True,
        )

        # Allow Kafka traffic within the security group (broker-to-broker communication)
        self.msk_security_group.add_ingress_rule(
            peer=self.msk_security_group,
            connection=ec2.Port.tcp(9092),
            description="Kafka plaintext (internal)",
        )

        self.msk_security_group.add_ingress_rule(
            peer=self.msk_security_group,
            connection=ec2.Port.tcp(9094),
            description="Kafka TLS (internal)",
        )

        self.msk_security_group.add_ingress_rule(
            peer=self.msk_security_group,
            connection=ec2.Port.tcp(9098),
            description="Kafka IAM authentication",
        )

        # Allow Zookeeper traffic within the security group
        self.msk_security_group.add_ingress_rule(
            peer=self.msk_security_group,
            connection=ec2.Port.tcp(2181),
            description="Zookeeper",
        )

        # Allow Lambda functions to connect to Kafka
        # This will be configured when Lambda security group is available
        self.msk_security_group.add_ingress_rule(
            peer=ec2.Peer.ipv4(vpc.vpc_cidr_block),
            connection=ec2.Port.tcp(9098),
            description="Kafka IAM authentication from VPC",
        )

        # Create CloudWatch log group for MSK broker logs
        self.broker_log_group = logs.LogGroup(
            self,
            "MSKBrokerLogGroup",
            log_group_name=f"/aws/msk/{kafka_config['cluster_name']}/broker",
            retention=logs.RetentionDays.ONE_WEEK,  # Use enum value instead of config
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Create MSK cluster configuration
        # This defines Kafka broker settings
        self.cluster_configuration = msk.CfnConfiguration(
            self,
            "MSKClusterConfiguration",
            name=f"{kafka_config['cluster_name']}-config",
            description="MSK cluster configuration for ETL API",
            kafka_versions_list=["3.5.1"],
            server_properties=self._get_server_properties(kafka_config),
        )

        # Select private subnets for MSK cluster (one per AZ)
        private_subnets = vpc.select_subnets(
            subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
        ).subnet_ids

        # Create MSK cluster
        self.kafka_cluster = msk.CfnCluster(
            self,
            "MSKCluster",
            cluster_name=kafka_config["cluster_name"],
            kafka_version="3.5.1",
            number_of_broker_nodes=kafka_config["broker_count"],
            broker_node_group_info=msk.CfnCluster.BrokerNodeGroupInfoProperty(
                instance_type=kafka_config["instance_type"],
                client_subnets=private_subnets[:kafka_config["broker_count"]],
                security_groups=[self.msk_security_group.security_group_id],
                storage_info=msk.CfnCluster.StorageInfoProperty(
                    ebs_storage_info=msk.CfnCluster.EBSStorageInfoProperty(
                        volume_size=100,  # 100 GB per broker
                        provisioned_throughput=msk.CfnCluster.ProvisionedThroughputProperty(
                            enabled=False  # Use baseline throughput for cost optimization
                        ),
                    )
                ),
            ),
            # Enable encryption in transit (TLS)
            encryption_info=msk.CfnCluster.EncryptionInfoProperty(
                encryption_in_transit=msk.CfnCluster.EncryptionInTransitProperty(
                    client_broker="TLS",  # Enforce TLS for client-broker communication
                    in_cluster=True,  # Enable TLS for broker-to-broker communication
                )
            ),
            # Enable IAM authentication
            client_authentication=msk.CfnCluster.ClientAuthenticationProperty(
                sasl=msk.CfnCluster.SaslProperty(
                    iam=msk.CfnCluster.IamProperty(enabled=True)
                )
            ),
            # Enhanced monitoring
            enhanced_monitoring="PER_TOPIC_PER_BROKER",
            # CloudWatch logging
            logging_info=msk.CfnCluster.LoggingInfoProperty(
                broker_logs=msk.CfnCluster.BrokerLogsProperty(
                    cloud_watch_logs=msk.CfnCluster.CloudWatchLogsProperty(
                        enabled=True, log_group=self.broker_log_group.log_group_name
                    )
                )
            ),
            # Apply cluster configuration
            configuration_info=msk.CfnCluster.ConfigurationInfoProperty(
                arn=self.cluster_configuration.attr_arn,
                revision=1,
            ),
        )

        # Create IAM policy for Kafka producers (Lambda functions)
        self.kafka_producer_policy = iam.ManagedPolicy(
            self,
            "KafkaProducerPolicy",
            managed_policy_name=f"{kafka_config['cluster_name']}-producer-policy",
            description="IAM policy for Kafka producers to publish messages",
            statements=[
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[
                        "kafka-cluster:Connect",
                        "kafka-cluster:DescribeCluster",
                    ],
                    resources=[self.kafka_cluster.attr_arn],
                ),
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[
                        "kafka-cluster:CreateTopic",
                        "kafka-cluster:DescribeTopic",
                        "kafka-cluster:WriteData",
                    ],
                    resources=[
                        f"{self.kafka_cluster.attr_arn}/topic/*",
                    ],
                ),
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[
                        "kafka-cluster:AlterGroup",
                        "kafka-cluster:DescribeGroup",
                    ],
                    resources=[
                        f"{self.kafka_cluster.attr_arn}/group/*",
                    ],
                ),
            ],
        )

        # Create IAM policy for Kafka consumers (if needed)
        self.kafka_consumer_policy = iam.ManagedPolicy(
            self,
            "KafkaConsumerPolicy",
            managed_policy_name=f"{kafka_config['cluster_name']}-consumer-policy",
            description="IAM policy for Kafka consumers to read messages",
            statements=[
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[
                        "kafka-cluster:Connect",
                        "kafka-cluster:DescribeCluster",
                    ],
                    resources=[self.kafka_cluster.attr_arn],
                ),
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[
                        "kafka-cluster:DescribeTopic",
                        "kafka-cluster:ReadData",
                    ],
                    resources=[
                        f"{self.kafka_cluster.attr_arn}/topic/*",
                    ],
                ),
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[
                        "kafka-cluster:AlterGroup",
                        "kafka-cluster:DescribeGroup",
                    ],
                    resources=[
                        f"{self.kafka_cluster.attr_arn}/group/*",
                    ],
                ),
            ],
        )

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)

    def _get_server_properties(self, kafka_config: dict) -> str:
        """Generate Kafka server properties configuration.

        Args:
            kafka_config: Kafka configuration dictionary

        Returns:
            Server properties as a string
        """
        # Extract topic configurations
        api_responses_topic = kafka_config["topics"]["api_responses"]
        etl_events_topic = kafka_config["topics"]["etl_events"]

        properties = f"""
# Auto-create topics when producers publish to non-existent topics
auto.create.topics.enable=true

# Default number of partitions for auto-created topics
num.partitions={api_responses_topic['partitions']}

# Default replication factor for auto-created topics
default.replication.factor={api_responses_topic['replication_factor']}

# Minimum in-sync replicas for producer acknowledgment
min.insync.replicas=2

# Log retention settings
log.retention.ms={api_responses_topic['retention_ms']}
log.retention.check.interval.ms=300000

# Log segment settings
log.segment.bytes=1073741824
log.segment.ms=604800000

# Compression settings
compression.type=snappy

# Message size limits
message.max.bytes=1048576
replica.fetch.max.bytes=1048576

# Network settings
socket.send.buffer.bytes=102400
socket.receive.buffer.bytes=102400
socket.request.max.bytes=104857600

# Replication settings
replica.lag.time.max.ms=30000
replica.socket.timeout.ms=30000
replica.socket.receive.buffer.bytes=65536

# Controller settings
controller.socket.timeout.ms=30000

# Group coordinator settings
group.min.session.timeout.ms=6000
group.max.session.timeout.ms=1800000
group.initial.rebalance.delay.ms=3000

# Transaction settings
transaction.state.log.replication.factor=3
transaction.state.log.min.isr=2

# Offset topic settings
offsets.topic.replication.factor=3
offsets.topic.num.partitions=50

# Allow delete topics
delete.topic.enable=true
"""
        return properties.strip()
