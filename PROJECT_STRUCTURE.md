# Project Structure

This document provides an overview of the project directory structure and the purpose of each component.

## Root Directory

```
event-driven-etl-api/
├── .github/                    # GitHub Actions CI/CD workflows
│   └── workflows/
│       └── ci.yml             # CI/CD pipeline configuration
├── .kiro/                     # Kiro specifications
│   └── specs/
│       └── event-driven-etl-api/
├── config/                    # Environment-specific configurations
│   ├── dev.yaml              # Development environment config
│   ├── staging.yaml          # Staging environment config
│   └── prod.yaml             # Production environment config
├── docs/                      # Documentation
│   └── architecture.md       # Architecture documentation
├── glue_jobs/                 # AWS Glue job scripts
│   └── large_dataset_processor.py
├── infrastructure/            # AWS CDK infrastructure code
│   ├── stacks/               # CDK stack definitions
│   │   ├── __init__.py
│   │   ├── network_stack.py
│   │   ├── storage_stack.py
│   │   ├── event_stack.py
│   │   ├── kafka_stack.py
│   │   ├── monitoring_stack.py
│   │   ├── lambda_layers_stack.py
│   │   ├── lambda_functions_stack.py
│   │   ├── api_gateway_stack.py
│   │   ├── step_functions_stack.py
│   │   └── glue_stack.py
│   ├── app.py                # CDK app entry point
│   ├── cdk.json              # CDK configuration
│   └── requirements.txt      # CDK dependencies
├── lambda_functions/          # Lambda function code
│   ├── __init__.py
│   ├── authorizer/           # API Gateway authorizer
│   │   └── handler.py
│   ├── extract/              # Data extraction functions
│   │   └── s3_extractor.py
│   ├── transform/            # Data transformation functions
│   │   └── transformer.py
│   ├── load/                 # Data loading functions
│   │   └── s3_loader.py
│   ├── api/                  # API endpoint handlers
│   │   └── workflow_create.py
│   ├── kafka/                # Kafka producer
│   └── glue/                 # Glue job handlers
├── lambda_layers/             # Lambda layer code (17 layers)
│   ├── pandas_numpy/         # Data processing libraries
│   │   └── python/
│   ├── boto3_aws_sdk/        # AWS SDK utilities
│   ├── requests_http/        # HTTP client libraries
│   ├── database_connectors/  # Database drivers
│   ├── validation/           # Data validation libraries
│   ├── etl_utilities/        # ETL helper functions
│   │   └── python/
│   │       └── etl_utils/
│   ├── api_utilities/        # API helper functions
│   ├── event_handling/       # Event parsing utilities
│   ├── logging_monitoring/   # Logging and metrics
│   ├── auth/                 # Authentication utilities
│   ├── config/               # Configuration management
│   │   └── python/
│   │       └── config_utils/
│   ├── error_retry/          # Error handling and retry
│   ├── serialization/        # Data format handlers
│   ├── security/             # Encryption utilities
│   ├── testing/              # Testing utilities
│   ├── kafka/                # Kafka client libraries
│   └── glue_utilities/       # Glue helper functions
├── scripts/                   # Utility scripts
│   ├── setup_venv.sh         # Virtual environment setup
│   ├── run_tests.sh          # Test execution script
│   └── deploy.sh             # Deployment script
├── tests/                     # Test files
│   ├── __init__.py
│   ├── conftest.py           # Pytest configuration and fixtures
│   ├── unit/                 # Unit tests
│   │   └── __init__.py
│   ├── integration/          # Integration tests
│   │   └── __init__.py
│   ├── property/             # Property-based tests
│   │   └── __init__.py
│   └── performance/          # Performance tests
│       └── __init__.py
├── .gitignore                 # Git ignore patterns
├── .pre-commit-config.yaml    # Pre-commit hooks configuration
├── docker-compose.yml         # Local development services
├── PROJECT_STRUCTURE.md       # This file
├── pyproject.toml             # Python project configuration
├── pytest.ini                 # Pytest configuration
├── README.md                  # Project overview
├── requirements.txt           # Python dependencies
├── requirements-dev.txt       # Development dependencies
├── setup.py                   # Package setup
└── SETUP.md                   # Setup guide
```

## Directory Purposes

### Infrastructure (`infrastructure/`)
Contains AWS CDK code for provisioning cloud resources. Each stack manages a specific aspect of the infrastructure:
- **network_stack**: VPC, subnets, security groups
- **storage_stack**: S3 buckets, DynamoDB tables, Glue Catalog
- **event_stack**: EventBridge, SQS queues, SNS topics
- **kafka_stack**: MSK cluster configuration
- **monitoring_stack**: CloudWatch dashboards and alarms
- **lambda_layers_stack**: Lambda layer definitions
- **lambda_functions_stack**: Lambda function definitions
- **api_gateway_stack**: REST API configuration
- **step_functions_stack**: Workflow orchestration
- **glue_stack**: Glue jobs and crawlers

### Lambda Functions (`lambda_functions/`)
Contains the business logic for data processing:
- **authorizer/**: JWT token validation for API Gateway
- **extract/**: Data extraction from various sources (S3, databases, APIs)
- **transform/**: Data transformation and enrichment
- **load/**: Data loading to destinations (S3, Athena, databases)
- **api/**: API endpoint handlers for workflow management
- **kafka/**: Kafka message publishing
- **glue/**: Glue job trigger and completion handlers

### Lambda Layers (`lambda_layers/`)
Shared code and dependencies organized into 17 layers:
1. **pandas_numpy**: Data processing with pandas and numpy
2. **boto3_aws_sdk**: AWS SDK and utilities
3. **requests_http**: HTTP client libraries
4. **database_connectors**: Database drivers (PostgreSQL, MySQL, MongoDB)
5. **validation**: Data validation libraries (pydantic, jsonschema)
6. **etl_utilities**: Custom ETL helper functions
7. **api_utilities**: API helper functions and decorators
8. **event_handling**: Event parsing and routing
9. **logging_monitoring**: Structured logging and metrics
10. **auth**: Authentication and authorization utilities
11. **config**: Configuration management (SSM, Secrets Manager)
12. **error_retry**: Error handling and retry logic
13. **serialization**: Data format handlers (JSON, CSV, Parquet)
14. **security**: Encryption and security utilities
15. **testing**: Testing utilities and mocks
16. **kafka**: Kafka client libraries
17. **glue_utilities**: AWS Glue helpers

### Configuration (`config/`)
Environment-specific configuration files:
- **dev.yaml**: Development environment settings
- **staging.yaml**: Staging environment settings
- **prod.yaml**: Production environment settings

Each file contains:
- AWS account and region
- VPC configuration
- Lambda settings (memory, timeout, concurrency)
- API Gateway throttling
- S3 bucket names
- DynamoDB table names
- Kafka cluster configuration
- CloudWatch settings
- Resource tags

### Tests (`tests/`)
Comprehensive test suite:
- **unit/**: Unit tests for individual functions
- **integration/**: End-to-end integration tests
- **property/**: Property-based tests using Hypothesis
- **performance/**: Load and performance tests
- **conftest.py**: Shared fixtures and test configuration

### Scripts (`scripts/`)
Utility scripts for common tasks:
- **setup_venv.sh**: Automated virtual environment setup
- **run_tests.sh**: Execute test suite with coverage
- **deploy.sh**: Deploy infrastructure to specified environment

### Documentation (`docs/`)
Project documentation:
- **architecture.md**: System architecture and design decisions
- Additional documentation to be added as needed

### Glue Jobs (`glue_jobs/`)
PySpark scripts for large-scale data processing:
- **large_dataset_processor.py**: Template for Glue ETL jobs

## Key Files

### Root Level Configuration

- **.gitignore**: Specifies files and directories to exclude from version control
- **.pre-commit-config.yaml**: Defines pre-commit hooks for code quality (black, flake8, mypy, bandit)
- **docker-compose.yml**: Local development services (LocalStack, Kafka, PostgreSQL)
- **pyproject.toml**: Python project metadata and tool configurations
- **pytest.ini**: Pytest configuration (test discovery, coverage, markers)
- **requirements.txt**: Production Python dependencies
- **requirements-dev.txt**: Development Python dependencies (testing, linting, documentation)
- **setup.py**: Python package setup configuration
- **README.md**: Project overview and quick start guide
- **SETUP.md**: Detailed setup instructions
- **PROJECT_STRUCTURE.md**: This file

### CI/CD

- **.github/workflows/ci.yml**: GitHub Actions workflow for automated testing and deployment

## Development Workflow

1. **Local Development**: Write code in `lambda_functions/` or `lambda_layers/`
2. **Testing**: Add tests in `tests/` directory
3. **Infrastructure**: Update CDK stacks in `infrastructure/stacks/`
4. **Configuration**: Modify environment configs in `config/`
5. **Documentation**: Update docs in `docs/`

## Naming Conventions

- **Python files**: snake_case (e.g., `s3_extractor.py`)
- **Python classes**: PascalCase (e.g., `NetworkStack`)
- **Python functions**: snake_case (e.g., `lambda_handler`)
- **AWS resources**: kebab-case with environment suffix (e.g., `etl-raw-data-dev`)
- **Environment variables**: UPPER_SNAKE_CASE (e.g., `AWS_REGION`)

## Best Practices

1. **Separation of Concerns**: Each Lambda function has a single responsibility
2. **Reusability**: Common code is extracted into Lambda layers
3. **Configuration**: Environment-specific settings are externalized
4. **Testing**: Comprehensive test coverage with unit, integration, and property tests
5. **Documentation**: Code is well-documented with docstrings and comments
6. **Security**: Secrets are stored in AWS Secrets Manager, not in code
7. **Monitoring**: All functions emit metrics and structured logs
8. **Error Handling**: Robust error handling with retry logic and DLQs

## Adding New Components

### Adding a New Lambda Function

1. Create a new directory in `lambda_functions/`
2. Add `handler.py` with `lambda_handler` function
3. Update `lambda_functions_stack.py` to define the function
4. Add tests in `tests/unit/` and `tests/integration/`
5. Update documentation

### Adding a New Lambda Layer

1. Create a new directory in `lambda_layers/`
2. Add code in `python/` subdirectory
3. Update `lambda_layers_stack.py` to define the layer
4. Add tests for layer utilities
5. Update documentation

### Adding a New CDK Stack

1. Create a new file in `infrastructure/stacks/`
2. Define the stack class inheriting from `Stack`
3. Import and instantiate in `infrastructure/app.py`
4. Add dependencies if needed
5. Update documentation

## Resource Naming

All AWS resources follow a consistent naming pattern:
```
<service>-<resource-type>-<environment>
```

Examples:
- S3 bucket: `etl-raw-data-dev`
- Lambda function: `etl-extract-s3-dev`
- DynamoDB table: `etl-idempotency-dev`
- EventBridge bus: `etl-event-bus-dev`

## Tags

All resources are tagged with:
- **Project**: event-driven-etl-api
- **Environment**: dev/staging/prod
- **ManagedBy**: cdk
- **CostCenter**: engineering

Additional tags can be added in environment configuration files.
