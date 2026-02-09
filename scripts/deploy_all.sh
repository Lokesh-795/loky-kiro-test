#!/bin/bash
# Deploy all infrastructure and Lambda functions

set -e

echo "🚀 Deploying Event-Driven ETL API System"
echo "=========================================="

# Check if environment is provided
ENV=${1:-dev}
echo "Environment: $ENV"

# Check AWS credentials
echo ""
echo "Checking AWS credentials..."
aws sts get-caller-identity || { echo "❌ AWS credentials not configured"; exit 1; }

# Get AWS account ID
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo "AWS Account ID: $ACCOUNT_ID"

# Update config file with account ID
echo ""
echo "Updating config/dev.yaml with your account ID..."
sed -i.bak "s/account_id: \".*\"/account_id: \"$ACCOUNT_ID\"/" ../config/$ENV.yaml
echo "✅ Config updated"

# Install Python dependencies
echo ""
echo "Installing Python dependencies..."
cd ..
if [ ! -d "venv" ]; then
    python3.11 -m venv venv
fi
source venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "✅ Dependencies installed"

# Run tests
echo ""
echo "Running tests..."
python -m pytest tests/unit/ -v --tb=short || { echo "❌ Tests failed"; exit 1; }
echo "✅ All tests passed"

# Bootstrap CDK (if needed)
echo ""
echo "Checking CDK bootstrap..."
cd infrastructure
cdk bootstrap --context env=$ENV 2>/dev/null || echo "CDK already bootstrapped"

# Synthesize CloudFormation templates
echo ""
echo "Synthesizing CloudFormation templates..."
cdk synth --context env=$ENV > /dev/null
echo "✅ Synthesis successful"

# Deploy stacks
echo ""
echo "Deploying infrastructure stacks..."
echo "This will create:"
echo "  - Network Stack (VPC, subnets, NAT Gateway, endpoints)"
echo "  - Storage Stack (S3 buckets, DynamoDB, Glue Catalog)"
echo "  - Event Stack (EventBridge, SQS, SNS)"
echo "  - Lambda Layers Stack (2 layers)"
echo "  - Lambda Functions Stack (4 functions)"
echo ""

cdk deploy --all --context env=$ENV --require-approval never

echo ""
echo "✅ Deployment complete!"
echo ""
echo "📊 Next steps:"
echo "1. Upload sample CSV to test:"
echo "   aws s3 cp ../sample_data/sales_data.csv s3://\$(aws cloudformation describe-stacks --stack-name ETL-Storage-$ENV --query 'Stacks[0].Outputs[?OutputKey==\`RawDataBucketName\`].OutputValue' --output text)/input/"
echo ""
echo "2. Monitor Lambda execution:"
echo "   aws logs tail /aws/lambda/sales-csv-extractor-$ENV --follow"
echo ""
echo "3. Check processed data:"
echo "   aws s3 ls s3://\$(aws cloudformation describe-stacks --stack-name ETL-Storage-$ENV --query 'Stacks[0].Outputs[?OutputKey==\`ProcessedDataBucketName\`].OutputValue' --output text)/sales/ --recursive"
echo ""
echo "4. Query with Athena:"
echo "   aws athena start-query-execution --query-string \"SELECT * FROM ${ENV}_catalog.sales LIMIT 10\" --result-configuration \"OutputLocation=s3://\$(aws cloudformation describe-stacks --stack-name ETL-Storage-$ENV --query 'Stacks[0].Outputs[?OutputKey==\`AthenaResultsBucketName\`].OutputValue' --output text)/\""
echo ""
echo "🎉 Your ETL pipeline is ready!"
