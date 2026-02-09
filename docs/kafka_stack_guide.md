# Kafka Stack Guide

## Overview

The Kafka stack provisions an Amazon Managed Streaming for Apache Kafka (MSK) cluster for the event-driven ETL API system. This document provides information about the Kafka infrastructure, configuration, and usage.

## Architecture

### MSK Cluster Configuration

- **Cluster Name**: `etl-kafka-{env}` (e.g., `etl-kafka-dev`)
- **Kafka Version**: 3.5.1
- **Broker Count**: 3 (one per availability zone)
- **Instance Type**: kafka.t3.small (configurable per environment)
- **Storage**: 100 GB EBS volume per broker
- **Availability**: Multi-AZ deployment across 3 availability zones

### Security Configuration

#### Encryption
- **In-Transit Encryption**: TLS enabled for all client-broker and broker-broker communication
- **At-Rest Encryption**: EBS volumes encrypted with AWS-managed keys

#### Authentication
- **IAM Authentication**: Enabled for client authentication
- **SASL/IAM**: Clients authenticate using AWS IAM credentials
- **No Username/Password**: More secure than traditional SASL/SCRAM

#### Network Security
- **VPC**: Deployed in private subnets with no public access
- **Security Group**: Restricts access to VPC CIDR range
- **Ports**:
  - 9098: Kafka with IAM authentication (primary)
  - 9094: Kafka with TLS (internal)
  - 9092: Kafka plaintext (internal only)
  - 2181: Zookeeper (internal only)

### Monitoring

#### CloudWatch Metrics
- **Enhanced Monitoring**: PER_TOPIC_PER_BROKER level
- **Broker Logs**: Streamed to CloudWatch Logs
- **Metrics Available**:
  - Broker CPU and memory utilization
  - Disk usage per broker
  - Network throughput
  - Topic-level metrics (bytes in/out, messages in/out)
  - Consumer lag
  - Under-replicated partitions

#### Log Group
- **Name**: `/aws/msk/{cluster_name}/broker`
- **Retention**: Configurable per environment (7 days for dev)

## Kafka Topics

### api-responses Topic

**Purpose**: Stream API responses to downstream consumers in real-time

**Configuration**:
- **Name**: `api-responses-{env}`
- **Partitions**: 10 (configurable)
- **Replication Factor**: 3
- **Retention**: 7 days (604800000 ms)
- **Compression**: Snappy
- **Min In-Sync Replicas**: 2

**Message Format**:
```json
{
  "workflow_id": "wf-123456",
  "correlation_id": "corr-789012",
  "timestamp": "2024-01-15T10:30:45.123Z",
  "source": "api-gateway",
  "response": {
    "status": "success",
    "data": {...}
  },
  "metadata": {
    "duration_ms": 1234,
    "region": "us-east-1"
  }
}
```

### etl-events Topic

**Purpose**: Stream ETL pipeline events for monitoring and downstream processing

**Configuration**:
- **Name**: `etl-events-{env}`
- **Partitions**: 10 (configurable)
- **Replication Factor**: 3
- **Retention**: 7 days (604800000 ms)
- **Compression**: Snappy
- **Min In-Sync Replicas**: 2

**Message Format**:
```json
{
  "workflow_id": "wf-123456",
  "correlation_id": "corr-789012",
  "timestamp": "2024-01-15T10:30:45.123Z",
  "event_type": "extraction_completed",
  "stage": "extraction",
  "status": "success",
  "metadata": {
    "record_count": 1000,
    "data_location": "s3://bucket/path"
  }
}
```

## IAM Policies

### Producer Policy

Lambda functions that publish to Kafka topics need the `KafkaProducerPolicy`:

**Permissions**:
- `kafka-cluster:Connect` - Connect to the cluster
- `kafka-cluster:DescribeCluster` - Get cluster metadata
- `kafka-cluster:CreateTopic` - Create topics (if auto-create is enabled)
- `kafka-cluster:DescribeTopic` - Get topic metadata
- `kafka-cluster:WriteData` - Publish messages to topics
- `kafka-cluster:AlterGroup` - Manage consumer groups
- `kafka-cluster:DescribeGroup` - Get consumer group metadata

**Usage**:
```python
# Attach to Lambda execution role
from aws_cdk import aws_iam as iam

lambda_role.add_managed_policy(
    iam.ManagedPolicy.from_managed_policy_name(
        self, "KafkaProducerPolicy",
        f"{cluster_name}-producer-policy"
    )
)
```

### Consumer Policy

Applications that consume from Kafka topics need the `KafkaConsumerPolicy`:

**Permissions**:
- `kafka-cluster:Connect` - Connect to the cluster
- `kafka-cluster:DescribeCluster` - Get cluster metadata
- `kafka-cluster:DescribeTopic` - Get topic metadata
- `kafka-cluster:ReadData` - Consume messages from topics
- `kafka-cluster:AlterGroup` - Manage consumer groups
- `kafka-cluster:DescribeGroup` - Get consumer group metadata

## Deployment

### Prerequisites

1. Network stack must be deployed (VPC, subnets, security groups)
2. AWS CDK installed and configured
3. Sufficient AWS service quotas for MSK

### Deploy Kafka Stack

```bash
# Deploy to dev environment
cdk deploy ETL-Kafka-dev --context env=dev

# Deploy to staging environment
cdk deploy ETL-Kafka-staging --context env=staging

# Deploy to production environment
cdk deploy ETL-Kafka-prod --context env=prod
```

### Post-Deployment Steps

1. **Wait for Cluster to be Active** (10-15 minutes):
   ```bash
   aws kafka describe-cluster-v2 \
     --cluster-arn <cluster-arn> \
     --region us-east-1
   ```

2. **Get Bootstrap Brokers**:
   ```bash
   aws kafka get-bootstrap-brokers \
     --cluster-arn <cluster-arn> \
     --region us-east-1
   ```

3. **Create Kafka Topics** (optional - topics auto-create on first publish):
   ```bash
   python scripts/create_kafka_topics.py --env dev
   ```

4. **Verify Topics**:
   ```bash
   python scripts/create_kafka_topics.py --env dev --verify-only
   ```

## Usage

### Publishing Messages (Python)

```python
from kafka import KafkaProducer
import json
import boto3

# Get bootstrap brokers from MSK
kafka_client = boto3.client('kafka', region_name='us-east-1')
response = kafka_client.get_bootstrap_brokers(ClusterArn=cluster_arn)
bootstrap_servers = response['BootstrapBrokerStringSaslIam']

# Create producer with IAM authentication
producer = KafkaProducer(
    bootstrap_servers=bootstrap_servers.split(','),
    security_protocol='SASL_SSL',
    sasl_mechanism='AWS_MSK_IAM',
    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
    compression_type='snappy',
    acks='all',  # Wait for all replicas
    retries=3
)

# Publish message
message = {
    'workflow_id': 'wf-123456',
    'timestamp': '2024-01-15T10:30:45.123Z',
    'data': {...}
}

future = producer.send('api-responses-dev', value=message)
record_metadata = future.get(timeout=10)

print(f"Message sent to {record_metadata.topic} partition {record_metadata.partition}")

producer.close()
```

### Consuming Messages (Python)

```python
from kafka import KafkaConsumer
import json
import boto3

# Get bootstrap brokers
kafka_client = boto3.client('kafka', region_name='us-east-1')
response = kafka_client.get_bootstrap_brokers(ClusterArn=cluster_arn)
bootstrap_servers = response['BootstrapBrokerStringSaslIam']

# Create consumer with IAM authentication
consumer = KafkaConsumer(
    'api-responses-dev',
    bootstrap_servers=bootstrap_servers.split(','),
    security_protocol='SASL_SSL',
    sasl_mechanism='AWS_MSK_IAM',
    value_deserializer=lambda m: json.loads(m.decode('utf-8')),
    auto_offset_reset='earliest',
    enable_auto_commit=True,
    group_id='my-consumer-group'
)

# Consume messages
for message in consumer:
    print(f"Received message: {message.value}")
    # Process message...

consumer.close()
```

## Monitoring and Troubleshooting

### CloudWatch Metrics

Key metrics to monitor:

1. **Broker Metrics**:
   - `CPUUser` - CPU utilization
   - `MemoryUsed` - Memory usage
   - `KafkaDataLogsDiskUsed` - Disk usage

2. **Topic Metrics**:
   - `BytesInPerSec` - Incoming data rate
   - `BytesOutPerSec` - Outgoing data rate
   - `MessagesInPerSec` - Message rate

3. **Consumer Metrics**:
   - `SumOffsetLag` - Consumer lag
   - `MaxOffsetLag` - Maximum lag across partitions

### Common Issues

#### Issue: Cannot connect to Kafka cluster

**Symptoms**: Connection timeout or authentication errors

**Solutions**:
1. Verify Lambda function is in the same VPC as MSK cluster
2. Check security group allows traffic on port 9098
3. Verify IAM role has KafkaProducerPolicy or KafkaConsumerPolicy attached
4. Ensure MSK cluster is in ACTIVE state

#### Issue: Messages not being delivered

**Symptoms**: Producer succeeds but consumer doesn't receive messages

**Solutions**:
1. Check topic exists: `aws kafka list-topics --cluster-arn <arn>`
2. Verify consumer is subscribed to correct topic name
3. Check consumer group offset: `aws kafka describe-consumer-group`
4. Review CloudWatch Logs for errors

#### Issue: High consumer lag

**Symptoms**: `SumOffsetLag` metric increasing

**Solutions**:
1. Scale up consumer instances
2. Increase partition count for better parallelism
3. Optimize consumer processing logic
4. Check for network or downstream service issues

### Viewing Logs

```bash
# View broker logs
aws logs tail /aws/msk/etl-kafka-dev/broker --follow

# Filter for errors
aws logs filter-log-events \
  --log-group-name /aws/msk/etl-kafka-dev/broker \
  --filter-pattern "ERROR"
```

## Cost Optimization

### Development Environment
- Use `kafka.t3.small` instances
- Reduce retention period to 3 days
- Use fewer partitions (6 instead of 10)

### Production Environment
- Use `kafka.m5.large` or larger for better performance
- Enable provisioned throughput for predictable performance
- Monitor and adjust partition count based on load
- Consider reserved capacity for cost savings

### Cost Breakdown (Approximate)
- **Broker Instances**: $0.10/hour × 3 brokers × 730 hours = ~$219/month
- **Storage**: $0.10/GB-month × 300 GB = ~$30/month
- **Data Transfer**: Variable based on usage
- **Total**: ~$250-300/month for dev environment

## Best Practices

1. **Partitioning Strategy**:
   - Use workflow_id as partition key for ordering guarantees
   - Start with 10 partitions, scale up as needed
   - More partitions = better parallelism but more overhead

2. **Message Size**:
   - Keep messages under 1 MB (default limit)
   - Use compression (snappy) for larger messages
   - Consider storing large payloads in S3 and sending references

3. **Error Handling**:
   - Implement retry logic with exponential backoff
   - Use dead letter queues for failed messages
   - Monitor consumer lag and alert on anomalies

4. **Security**:
   - Always use IAM authentication (no plaintext)
   - Rotate IAM credentials regularly
   - Use VPC endpoints for private connectivity
   - Enable encryption in transit and at rest

5. **Monitoring**:
   - Set up CloudWatch alarms for critical metrics
   - Monitor consumer lag and alert when > threshold
   - Track under-replicated partitions
   - Review broker logs regularly

## References

- [Amazon MSK Documentation](https://docs.aws.amazon.com/msk/)
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
- [AWS CDK MSK Module](https://docs.aws.amazon.com/cdk/api/v2/python/aws_cdk.aws_msk.html)
- [kafka-python Documentation](https://kafka-python.readthedocs.io/)
