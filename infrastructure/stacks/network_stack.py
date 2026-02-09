"""Network stack for VPC, subnets, and security groups."""

from aws_cdk import Stack, Tags, aws_ec2 as ec2
from constructs import Construct


class NetworkStack(Stack):
    """Network infrastructure stack."""

    def __init__(self, scope: Construct, construct_id: str, config: dict, **kwargs) -> None:
        """Initialize network stack.

        Args:
            scope: CDK scope
            construct_id: Stack identifier
            config: Configuration dictionary
            **kwargs: Additional stack arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        # Create VPC with public and private subnets across 3 AZs
        self.vpc = ec2.Vpc(
            self,
            "ETL-VPC",
            max_azs=config["vpc"]["max_azs"],
            ip_addresses=ec2.IpAddresses.cidr(config["vpc"]["cidr"]),
            nat_gateways=config["vpc"]["nat_gateways"],
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                )
            ],
            enable_dns_hostnames=True,
            enable_dns_support=True
        )

        # Create VPC Gateway Endpoints for S3 and DynamoDB (no additional cost)
        self.s3_endpoint = self.vpc.add_gateway_endpoint(
            "S3Endpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3
        )

        self.dynamodb_endpoint = self.vpc.add_gateway_endpoint(
            "DynamoDBEndpoint",
            service=ec2.GatewayVpcEndpointAwsService.DYNAMODB
        )

        # Create security group for VPC endpoints
        self.vpc_endpoint_security_group = ec2.SecurityGroup(
            self,
            "VPCEndpointSecurityGroup",
            vpc=self.vpc,
            description="Security group for VPC interface endpoints",
            allow_all_outbound=False
        )

        # Allow HTTPS traffic from within VPC to VPC endpoints
        self.vpc_endpoint_security_group.add_ingress_rule(
            peer=ec2.Peer.ipv4(self.vpc.vpc_cidr_block),
            connection=ec2.Port.tcp(443),
            description="Allow HTTPS from VPC"
        )

        # Create VPC Interface Endpoints for Secrets Manager
        self.secrets_manager_endpoint = ec2.InterfaceVpcEndpoint(
            self,
            "SecretsManagerEndpoint",
            vpc=self.vpc,
            service=ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER,
            private_dns_enabled=True,
            security_groups=[self.vpc_endpoint_security_group],
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)
        )

        # Create VPC Interface Endpoint for Systems Manager (SSM)
        self.ssm_endpoint = ec2.InterfaceVpcEndpoint(
            self,
            "SSMEndpoint",
            vpc=self.vpc,
            service=ec2.InterfaceVpcEndpointAwsService.SSM,
            private_dns_enabled=True,
            security_groups=[self.vpc_endpoint_security_group],
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)
        )

        # Security group for Lambda functions with minimal ingress rules
        self.lambda_security_group = ec2.SecurityGroup(
            self,
            "LambdaSecurityGroup",
            vpc=self.vpc,
            description="Security group for Lambda functions",
            allow_all_outbound=True
        )

        # No ingress rules by default - Lambda functions don't need to accept incoming connections
        # Outbound is allowed to all destinations for Lambda to access AWS services and internet

        # Apply tags from configuration
        if "tags" in config:
            for key, value in config["tags"].items():
                Tags.of(self).add(key, value)
