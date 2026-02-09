# Event-Driven ETL API

An event-driven ETL (Extract, Transform, Load) system built on AWS Lambda with comprehensive API capabilities. The architecture leverages serverless computing, event-driven patterns, and managed AWS services to create a scalable, maintainable data processing platform.

## Features

- **Event-Driven Architecture**: S3, EventBridge, SQS, and SNS event triggers
- **REST API**: API Gateway endpoints for workflow management
- **17 Lambda Layers**: Shared code and dependencies for efficient reuse
- **AWS Glue Integration**: Large-scale data processing
- **Athena Data Warehouse**: SQL-based analytics on processed data
- **Kafka Streaming**: Real-time API response distribution
- **Step Functions Orchestration**: Complex workflow coordination
- **Comprehensive Monitoring**: CloudWatch dashboards and alarms

## Project Structure

```
.
├── infrastructure/          # AWS CDK infrastructure code
│   ├── stacks/             # CDK stack definitions
│   ├── constructs/         # Reusable CDK constructs
│   └── app.py              # CDK app entry point
├── lambda_functions/        # Lambda function code
│   ├── authorizer/         # API Gateway authorizer
│   ├── extract/            # Data extraction functions
│   ├── transform/          # Data transformation functions
│   ├── load/               # Data loading functions
│   ├── api/                # API endpoint handlers
│   ├── kafka/              # Kafka producer
│   └── glue/               # Glue job handlers
├── lambda_layers/          # Lambda layer code
│   ├── pandas_numpy/       # Data processing libraries
│   ├── boto3_aws_sdk/      # AWS SDK utilities
│   ├── requests_http/      # HTTP client libraries
│   ├── database_connectors/# Database drivers
│   ├── validation/         # Data validation libraries
│   ├── etl_utilities/      # ETL helper functions
│   ├── api_utilities/      # API helper functions
│   ├── event_handling/     # Event parsing utilities
│   ├── logging_monitoring/ # Logging and metrics
│   ├── auth/               # Authentication utilities
│   ├── config/             # Configuration management
│   ├── error_retry/        # Error handling and retry
│   ├── serialization/      # Data format handlers
│   ├── security/           # Encryption utilities
│   ├── testing/            # Testing utilities
│   ├── kafka/              # Kafka client libraries
│   └── glue_utilities/     # Glue helper functions
├── glue_jobs/              # AWS Glue job scripts
├── tests/                  # Test files
│   ├── unit/               # Unit tests
│   ├── integration/        # Integration tests
│   ├── property/           # Property-based tests
│   └── performance/        # Performance tests
├── config/                 # Configuration files
│   ├── dev.yaml            # Development environment config
│   ├── staging.yaml        # Staging environment config
│   └── prod.yaml           # Production environment config
├── scripts/                # Utility scripts
├── docs/                   # Documentation
├── .github/                # GitHub Actions workflows
├── requirements.txt        # Python dependencies
├── requirements-dev.txt    # Development dependencies
├── setup.py                # Package setup
├── pytest.ini              # Pytest configuration
├── .pre-commit-config.yaml # Pre-commit hooks
├── .gitignore              # Git ignore patterns
└── README.md               # This file
```

## Prerequisites

- Python 3.11+
- AWS CLI configured with appropriate credentials
- Node.js 18+ (for AWS CDK)
- Docker (for local testing)

## Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd event-driven-etl-api
   ```

2. **Create and activate virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   ```

4. **Install pre-commit hooks**
   ```bash
   pre-commit install
   ```

5. **Configure AWS credentials**
   ```bash
   aws configure
   ```

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run unit tests only
pytest tests/unit/

# Run property tests only
pytest tests/property/

# Run with coverage
pytest --cov=lambda_functions --cov=lambda_layers --cov-report=html
```

### Deploying Infrastructure

```bash
# Deploy to dev environment
cd infrastructure
cdk deploy --all --context env=dev

# Deploy to staging
cdk deploy --all --context env=staging

# Deploy to production (requires approval)
cdk deploy --all --context env=prod
```

### Local Development

```bash
# Start LocalStack for local AWS services
docker-compose up -d

# Run Lambda function locally
sam local invoke ExtractLambda -e events/s3-event.json
```

## Architecture

See [docs/architecture.md](docs/architecture.md) for detailed architecture documentation.

## API Documentation

See [docs/api.md](docs/api.md) for API endpoint documentation.

## Contributing

See [docs/contributing.md](docs/contributing.md) for contribution guidelines.

## License

MIT License
