#!/usr/bin/env python3
"""AWS CDK app entry point for event-driven ETL API."""

import os
import yaml
from aws_cdk import App, Environment, Tags

from stacks.network_stack import NetworkStack
from stacks.storage_stack import StorageStack
from stacks.event_stack import EventStack
from stacks.lambda_layers_stack import LambdaLayersStack
from stacks.lambda_functions_stack import LambdaFunctionsStack
from stacks.kafka_stack import KafkaStack
from stacks.monitoring_stack import MonitoringStack

# These stacks are defined but not yet implemented
# from stacks.api_gateway_stack import ApiGatewayStack
# from stacks.step_functions_stack import StepFunctionsStack
# from stacks.glue_stack import GlueStack


def load_config(env: str) -> dict:
    """Load configuration for the specified environment."""
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", f"{env}.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def main():
    """Create and deploy CDK stacks."""
    app = App()

    # Get environment from context or default to dev
    env_name = app.node.try_get_context("env") or "dev"
    config = load_config(env_name)

    # Define AWS environment
    aws_env = Environment(
        account=config["account_id"],
        region=config["region"]
    )

    # Create stacks
    network_stack = NetworkStack(
        app,
        f"ETL-Network-{env_name}",
        config=config,
        env=aws_env,
        description=f"Network infrastructure for ETL system ({env_name})"
    )

    storage_stack = StorageStack(
        app,
        f"ETL-Storage-{env_name}",
        config=config,
        env=aws_env,
        description=f"Storage infrastructure for ETL system ({env_name})"
    )

    event_stack = EventStack(
        app,
        f"ETL-Events-{env_name}",
        config=config,
        env=aws_env,
        description=f"Event infrastructure for ETL system ({env_name})"
    )

    kafka_stack = KafkaStack(
        app,
        f"ETL-Kafka-{env_name}",
        vpc=network_stack.vpc,
        config=config,
        env=aws_env,
        description=f"Kafka infrastructure for ETL system ({env_name})"
    )

    lambda_layers_stack = LambdaLayersStack(
        app,
        f"ETL-LambdaLayers-{env_name}",
        config=config,
        env=aws_env,
        description=f"Lambda layers for ETL system ({env_name})"
    )

    lambda_functions_stack = LambdaFunctionsStack(
        app,
        f"ETL-LambdaFunctions-{env_name}",
        vpc=network_stack.vpc,
        layers=lambda_layers_stack.layers,
        buckets=storage_stack.buckets,
        tables=storage_stack.tables,
        event_bus=event_stack.event_bus,
        queues=event_stack.queues,
        topics=event_stack.topics,
        glue_database=storage_stack.glue_database,
        config=config,
        env=aws_env,
        description=f"Lambda functions for ETL system ({env_name})"
    )

    # Monitoring stack
    monitoring_stack = MonitoringStack(
        app,
        f"ETL-Monitoring-{env_name}",
        lambda_functions=lambda_functions_stack.etl_functions,
        queues=event_stack.queues,
        dlqs=event_stack.dlqs,
        topics=event_stack.topics,
        event_bus=event_stack.event_bus,
        config=config,
        env=aws_env,
        description=f"Monitoring infrastructure for ETL system ({env_name})"
    )

    # API Gateway stack - not yet implemented
    # api_gateway_stack = ApiGatewayStack(
    #     app,
    #     f"ETL-ApiGateway-{env_name}",
    #     authorizer_function=lambda_functions_stack.authorizer_function,
    #     workflow_functions=lambda_functions_stack.workflow_functions,
    #     config=config,
    #     env=aws_env,
    #     description=f"API Gateway for ETL system ({env_name})"
    # )

    # Step Functions stack - not yet implemented
    # step_functions_stack = StepFunctionsStack(
    #     app,
    #     f"ETL-StepFunctions-{env_name}",
    #     lambda_functions=lambda_functions_stack.etl_functions,
    #     config=config,
    #     env=aws_env,
    #     description=f"Step Functions for ETL system ({env_name})"
    # )

    # Glue stack - not yet implemented
    # glue_stack = GlueStack(
    #     app,
    #     f"ETL-Glue-{env_name}",
    #     database=storage_stack.glue_database,
    #     buckets=storage_stack.buckets,
    #     config=config,
    #     env=aws_env,
    #     description=f"Glue infrastructure for ETL system ({env_name})"
    # )

    # Add tags to all stacks
    for key, value in config.get("tags", {}).items():
        Tags.of(app).add(key, value)

    # Add dependencies
    storage_stack.add_dependency(network_stack)
    event_stack.add_dependency(network_stack)
    kafka_stack.add_dependency(network_stack)
    lambda_layers_stack.add_dependency(network_stack)
    lambda_functions_stack.add_dependency(lambda_layers_stack)
    lambda_functions_stack.add_dependency(storage_stack)
    lambda_functions_stack.add_dependency(event_stack)
    monitoring_stack.add_dependency(lambda_functions_stack)
    monitoring_stack.add_dependency(event_stack)
    # api_gateway_stack.add_dependency(lambda_functions_stack)
    # step_functions_stack.add_dependency(lambda_functions_stack)
    # glue_stack.add_dependency(storage_stack)

    app.synth()


if __name__ == "__main__":
    main()
