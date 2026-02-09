#!/usr/bin/env python3
"""Script to create Kafka topics in MSK cluster."""

import argparse
import json
import sys
import time
from typing import Dict, List

import boto3
import yaml


def load_config(env: str) -> dict:
    """Load configuration for the specified environment.
    
    Args:
        env: Environment name (dev, staging, prod)
        
    Returns:
        Configuration dictionary
    """
    config_path = f"config/{env}.yaml"
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def get_msk_cluster_arn(cluster_name: str, region: str) -> str:
    """Get MSK cluster ARN by cluster name.
    
    Args:
        cluster_name: Name of the MSK cluster
        region: AWS region
        
    Returns:
        Cluster ARN
        
    Raises:
        ValueError: If cluster not found
    """
    kafka_client = boto3.client("kafka", region_name=region)
    
    response = kafka_client.list_clusters_v2(ClusterNameFilter=cluster_name)
    
    if not response["ClusterInfoList"]:
        raise ValueError(f"MSK cluster '{cluster_name}' not found")
    
    return response["ClusterInfoList"][0]["ClusterArn"]


def get_bootstrap_brokers(cluster_arn: str, region: str) -> str:
    """Get bootstrap broker endpoints for MSK cluster.
    
    Args:
        cluster_arn: MSK cluster ARN
        region: AWS region
        
    Returns:
        Bootstrap broker connection string
    """
    kafka_client = boto3.client("kafka", region_name=region)
    
    response = kafka_client.get_bootstrap_brokers(ClusterArn=cluster_arn)
    
    # Use IAM authentication endpoints
    return response.get("BootstrapBrokerStringSaslIam", "")


def create_topics_using_kafka_admin(
    bootstrap_servers: str, topics_config: Dict[str, dict], region: str
) -> None:
    """Create Kafka topics using kafka-python admin client.
    
    Args:
        bootstrap_servers: Bootstrap broker connection string
        topics_config: Topic configuration dictionary
        region: AWS region
    """
    try:
        from kafka.admin import KafkaAdminClient, NewTopic
        from kafka.errors import TopicAlreadyExistsError
    except ImportError:
        print("Error: kafka-python library not installed")
        print("Install it with: pip install kafka-python")
        sys.exit(1)
    
    # Create admin client with IAM authentication
    admin_client = KafkaAdminClient(
        bootstrap_servers=bootstrap_servers.split(","),
        security_protocol="SASL_SSL",
        sasl_mechanism="AWS_MSK_IAM",
        sasl_oauth_token_provider=lambda: get_aws_msk_iam_token(region),
        client_id="kafka-topic-creator",
    )
    
    # Create topics
    topics_to_create = []
    for topic_key, topic_config in topics_config.items():
        topic = NewTopic(
            name=topic_config["name"],
            num_partitions=topic_config["partitions"],
            replication_factor=topic_config["replication_factor"],
            topic_configs={
                "retention.ms": str(topic_config["retention_ms"]),
                "compression.type": "snappy",
                "min.insync.replicas": "2",
            },
        )
        topics_to_create.append(topic)
    
    try:
        result = admin_client.create_topics(
            new_topics=topics_to_create, validate_only=False
        )
        
        for topic_name, future in result.items():
            try:
                future.result()  # Block until topic is created
                print(f"✓ Topic '{topic_name}' created successfully")
            except TopicAlreadyExistsError:
                print(f"⚠ Topic '{topic_name}' already exists")
            except Exception as e:
                print(f"✗ Failed to create topic '{topic_name}': {e}")
    
    finally:
        admin_client.close()


def get_aws_msk_iam_token(region: str) -> str:
    """Generate AWS MSK IAM authentication token.
    
    Args:
        region: AWS region
        
    Returns:
        IAM authentication token
    """
    # This is a placeholder - actual implementation would use AWS SDK
    # to generate IAM authentication token for MSK
    # For now, we'll use the AWS CLI approach
    import subprocess
    
    result = subprocess.run(
        ["aws", "kafka", "get-bootstrap-brokers", "--region", region],
        capture_output=True,
        text=True,
    )
    
    if result.returncode != 0:
        raise RuntimeError(f"Failed to get IAM token: {result.stderr}")
    
    return ""


def verify_topics(bootstrap_servers: str, expected_topics: List[str], region: str) -> None:
    """Verify that topics were created successfully.
    
    Args:
        bootstrap_servers: Bootstrap broker connection string
        expected_topics: List of expected topic names
        region: AWS region
    """
    try:
        from kafka.admin import KafkaAdminClient
    except ImportError:
        print("Warning: Cannot verify topics - kafka-python not installed")
        return
    
    admin_client = KafkaAdminClient(
        bootstrap_servers=bootstrap_servers.split(","),
        security_protocol="SASL_SSL",
        sasl_mechanism="AWS_MSK_IAM",
        sasl_oauth_token_provider=lambda: get_aws_msk_iam_token(region),
        client_id="kafka-topic-verifier",
    )
    
    try:
        metadata = admin_client.list_topics()
        existing_topics = set(metadata)
        
        print("\n=== Topic Verification ===")
        for topic in expected_topics:
            if topic in existing_topics:
                print(f"✓ Topic '{topic}' exists")
            else:
                print(f"✗ Topic '{topic}' not found")
    
    finally:
        admin_client.close()


def main():
    """Main function to create Kafka topics."""
    parser = argparse.ArgumentParser(
        description="Create Kafka topics in MSK cluster"
    )
    parser.add_argument(
        "--env",
        default="dev",
        choices=["dev", "staging", "prod"],
        help="Environment (default: dev)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify topics, don't create them",
    )
    
    args = parser.parse_args()
    
    # Load configuration
    print(f"Loading configuration for environment: {args.env}")
    config = load_config(args.env)
    
    kafka_config = config["kafka"]
    region = config["region"]
    
    # Get MSK cluster information
    print(f"Looking up MSK cluster: {kafka_config['cluster_name']}")
    try:
        cluster_arn = get_msk_cluster_arn(kafka_config["cluster_name"], region)
        print(f"Found cluster: {cluster_arn}")
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
    
    # Get bootstrap brokers
    print("Getting bootstrap broker endpoints...")
    bootstrap_servers = get_bootstrap_brokers(cluster_arn, region)
    
    if not bootstrap_servers:
        print("Error: Could not get bootstrap brokers")
        print("Make sure the MSK cluster is active and IAM authentication is enabled")
        sys.exit(1)
    
    print(f"Bootstrap servers: {bootstrap_servers}")
    
    # Get expected topic names
    expected_topics = [
        kafka_config["topics"]["api_responses"]["name"],
        kafka_config["topics"]["etl_events"]["name"],
    ]
    
    if args.verify_only:
        # Only verify topics
        verify_topics(bootstrap_servers, expected_topics, region)
    else:
        # Create topics
        print("\n=== Creating Kafka Topics ===")
        create_topics_using_kafka_admin(
            bootstrap_servers, kafka_config["topics"], region
        )
        
        # Wait a bit for topics to be fully created
        print("\nWaiting for topics to be fully created...")
        time.sleep(5)
        
        # Verify topics
        verify_topics(bootstrap_servers, expected_topics, region)
    
    print("\n✓ Done!")


if __name__ == "__main__":
    main()
