# Setup Guide

This guide will help you set up the Event-Driven ETL API development environment.

## Prerequisites

Before you begin, ensure you have the following installed:

- **Python 3.11+**: [Download Python](https://www.python.org/downloads/)
- **AWS CLI**: [Install AWS CLI](https://aws.amazon.com/cli/)
- **Node.js 18+**: [Download Node.js](https://nodejs.org/) (required for AWS CDK)
- **Docker**: [Install Docker](https://www.docker.com/get-started) (for local testing)
- **Git**: [Install Git](https://git-scm.com/downloads)

## Step 1: Clone the Repository

```bash
git clone <repository-url>
cd event-driven-etl-api
```

## Step 2: Set Up Python Virtual Environment

### Option A: Using the setup script (Linux/Mac)

```bash
chmod +x scripts/setup_venv.sh
./scripts/setup_venv.sh
```

### Option B: Manual setup

```bash
# Create virtual environment
python3.11 -m venv venv

# Activate virtual environment
# On Linux/Mac:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Install pre-commit hooks
pre-commit install
```

## Step 3: Configure AWS Credentials

```bash
aws configure
```

Enter your AWS credentials when prompted:
- AWS Access Key ID
- AWS Secret Access Key
- Default region (e.g., us-east-1)
- Default output format (json)

## Step 4: Update Configuration Files

Edit the configuration files in the `config/` directory to match your AWS account:

```bash
# Edit dev.yaml
vim config/dev.yaml

# Update the account_id field with your AWS account ID
account_id: "YOUR_AWS_ACCOUNT_ID"
```

Repeat for `staging.yaml` and `prod.yaml` if needed.

## Step 5: Install AWS CDK

```bash
npm install -g aws-cdk
```

Verify installation:
```bash
cdk --version
```

## Step 6: Bootstrap AWS CDK

This step is required once per AWS account/region:

```bash
cd infrastructure
cdk bootstrap --context env=dev
```

## Step 7: Run Tests

Verify your setup by running the tests:

```bash
# From the project root
pytest tests/ -v
```

Or use the test script:
```bash
chmod +x scripts/run_tests.sh
./scripts/run_tests.sh
```

## Step 8: Start Local Services (Optional)

For local development and testing, start LocalStack and Kafka:

```bash
docker-compose up -d
```

Verify services are running:
```bash
docker-compose ps
```

## Step 9: Deploy to Dev Environment (Optional)

Deploy the infrastructure to your AWS dev environment:

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh dev
```

Or manually:
```bash
cd infrastructure
cdk deploy --all --context env=dev
```

## Verification

After setup, verify everything is working:

1. **Python environment**:
   ```bash
   python --version  # Should show Python 3.11+
   pip list  # Should show all installed packages
   ```

2. **Pre-commit hooks**:
   ```bash
   pre-commit run --all-files
   ```

3. **AWS credentials**:
   ```bash
   aws sts get-caller-identity
   ```

4. **CDK**:
   ```bash
   cd infrastructure
   cdk synth --context env=dev
   ```

## Troubleshooting

### Issue: Python version mismatch
**Solution**: Ensure you're using Python 3.11+. You may need to specify the version explicitly:
```bash
python3.11 -m venv venv
```

### Issue: AWS credentials not configured
**Solution**: Run `aws configure` and enter your credentials, or set environment variables:
```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-east-1
```

### Issue: CDK bootstrap fails
**Solution**: Ensure you have the necessary IAM permissions. You need administrator access or specific CDK permissions.

### Issue: Docker services won't start
**Solution**: Ensure Docker is running and you have sufficient resources allocated:
```bash
docker info
```

### Issue: Pre-commit hooks fail
**Solution**: Run the hooks manually to see detailed errors:
```bash
pre-commit run --all-files --verbose
```

## Next Steps

After completing the setup:

1. **Read the documentation**: Check `docs/architecture.md` for system architecture
2. **Review the code**: Explore `lambda_functions/` and `lambda_layers/`
3. **Run the tests**: Familiarize yourself with the test suite in `tests/`
4. **Start developing**: Create a new branch and start implementing features

## Development Workflow

1. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. Make your changes

3. Run tests:
   ```bash
   pytest tests/ -v
   ```

4. Run pre-commit hooks:
   ```bash
   pre-commit run --all-files
   ```

5. Commit and push:
   ```bash
   git add .
   git commit -m "Your commit message"
   git push origin feature/your-feature-name
   ```

6. Create a pull request

## Additional Resources

- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [AWS Lambda Documentation](https://docs.aws.amazon.com/lambda/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Hypothesis Documentation](https://hypothesis.readthedocs.io/)

## Support

For issues or questions:
- Check the [troubleshooting section](#troubleshooting)
- Review existing issues in the repository
- Contact the development team

---

**Note**: This setup guide assumes you have basic familiarity with Python, AWS, and command-line tools. If you're new to any of these technologies, please refer to their official documentation for more detailed information.
