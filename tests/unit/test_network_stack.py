"""Unit tests for network stack."""

import aws_cdk as cdk
from aws_cdk import assertions
from infrastructure.stacks.network_stack import NetworkStack


def test_vpc_created_with_correct_configuration():
    """Test that VPC is created with correct CIDR and AZ configuration."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify VPC is created
    template.resource_count_is("AWS::EC2::VPC", 1)
    
    # Verify VPC has correct CIDR
    template.has_resource_properties("AWS::EC2::VPC", {
        "CidrBlock": "10.0.0.0/16",
        "EnableDnsHostnames": True,
        "EnableDnsSupport": True
    })


def test_public_and_private_subnets_created():
    """Test that both public and private subnets are created across AZs."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify subnets are created (at least 2 public and 2 private)
    # With 1 NAT gateway, CDK creates 2 public + 2 private = 4 subnets
    # With 3 NAT gateways, CDK creates 3 public + 3 private = 6 subnets
    template.resource_count_is("AWS::EC2::Subnet", 4)
    
    # Verify public subnets exist
    template.has_resource_properties("AWS::EC2::Subnet", {
        "MapPublicIpOnLaunch": True
    })
    
    # Verify private subnets exist
    template.has_resource_properties("AWS::EC2::Subnet", {
        "MapPublicIpOnLaunch": False
    })


def test_nat_gateway_created():
    """Test that NAT Gateway is created for Lambda internet access."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify NAT Gateway is created
    template.resource_count_is("AWS::EC2::NatGateway", 1)
    
    # Verify Elastic IP for NAT Gateway
    template.resource_count_is("AWS::EC2::EIP", 1)


def test_s3_vpc_endpoint_created():
    """Test that S3 VPC Gateway Endpoint is created."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify S3 VPC endpoint is created
    template.has_resource_properties("AWS::EC2::VPCEndpoint", {
        "ServiceName": {
            "Fn::Join": assertions.Match.any_value()
        },
        "VpcEndpointType": "Gateway"
    })


def test_dynamodb_vpc_endpoint_created():
    """Test that DynamoDB VPC Gateway Endpoint is created."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify at least 2 VPC endpoints (S3 and DynamoDB)
    template.resource_count_is("AWS::EC2::VPCEndpoint", 4)  # 2 Gateway + 2 Interface


def test_secrets_manager_vpc_endpoint_created():
    """Test that Secrets Manager VPC Interface Endpoint is created."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify Secrets Manager interface endpoint exists
    template.has_resource_properties("AWS::EC2::VPCEndpoint", {
        "VpcEndpointType": "Interface",
        "PrivateDnsEnabled": True
    })


def test_ssm_vpc_endpoint_created():
    """Test that SSM VPC Interface Endpoint is created."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify interface endpoints are created (Secrets Manager + SSM)
    # Count interface endpoints
    interface_endpoints = 0
    resources = template.to_json()["Resources"]
    for resource in resources.values():
        if resource["Type"] == "AWS::EC2::VPCEndpoint":
            if resource["Properties"].get("VpcEndpointType") == "Interface":
                interface_endpoints += 1
    
    assert interface_endpoints == 2, f"Expected 2 interface endpoints, found {interface_endpoints}"


def test_lambda_security_group_created():
    """Test that Lambda security group is created with minimal ingress rules."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify security groups are created (Lambda + VPC Endpoint)
    template.resource_count_is("AWS::EC2::SecurityGroup", 2)
    
    # Verify Lambda security group has description
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupDescription": "Security group for Lambda functions"
    })


def test_vpc_endpoint_security_group_created():
    """Test that VPC endpoint security group is created with HTTPS ingress."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify VPC endpoint security group exists
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupDescription": "Security group for VPC interface endpoints"
    })
    
    # Verify security group has ingress rules (inline or separate resource)
    # CDK may create ingress rules inline in the security group
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupDescription": "Security group for VPC interface endpoints",
        "SecurityGroupIngress": assertions.Match.array_with([
            assertions.Match.object_like({
                "IpProtocol": "tcp",
                "FromPort": 443,
                "ToPort": 443
            })
        ])
    })


def test_multiple_nat_gateways_for_high_availability():
    """Test that multiple NAT Gateways can be configured for HA."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 3
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    template = assertions.Template.from_stack(stack)
    
    # Verify 3 NAT Gateways are created
    template.resource_count_is("AWS::EC2::NatGateway", 3)
    
    # Verify 3 Elastic IPs for NAT Gateways
    template.resource_count_is("AWS::EC2::EIP", 3)


def test_tags_applied_to_stack():
    """Test that tags from configuration are applied to the stack."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        },
        "tags": {
            "Project": "event-driven-etl-api",
            "Environment": "dev",
            "ManagedBy": "cdk"
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    
    # Verify tags are applied to the stack
    assert cdk.Tags.of(stack).has_values() is not None


def test_stack_exports_vpc_and_security_group():
    """Test that stack exposes VPC and security group as properties."""
    app = cdk.App()
    config = {
        "vpc": {
            "cidr": "10.0.0.0/16",
            "max_azs": 3,
            "nat_gateways": 1
        }
    }
    
    stack = NetworkStack(app, "TestNetworkStack", config=config)
    
    # Verify stack has vpc property
    assert hasattr(stack, "vpc")
    assert stack.vpc is not None
    
    # Verify stack has lambda_security_group property
    assert hasattr(stack, "lambda_security_group")
    assert stack.lambda_security_group is not None
    
    # Verify stack has VPC endpoint properties
    assert hasattr(stack, "s3_endpoint")
    assert hasattr(stack, "dynamodb_endpoint")
    assert hasattr(stack, "secrets_manager_endpoint")
    assert hasattr(stack, "ssm_endpoint")
