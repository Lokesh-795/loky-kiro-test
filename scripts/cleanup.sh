#!/bin/bash
# Cleanup all AWS resources

set -e

ENV=${1:-dev}

echo "🧹 Cleaning up ETL Pipeline Resources"
echo "======================================"
echo "Environment: $ENV"
echo ""
echo "⚠️  WARNING: This will delete all resources and data!"
read -p "Are you sure? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "Cleanup cancelled"
    exit 0
fi

# Get bucket names
echo ""
echo "Getting bucket names..."
RAW_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`RawDataBucketName`].OutputValue' \
    --output text 2>/dev/null || echo "")

PROCESSED_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`ProcessedDataBucketName`].OutputValue' \
    --output text 2>/dev/null || echo "")

ATHENA_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`AthenaResultsBucketName`].OutputValue' \
    --output text 2>/dev/null || echo "")

LOGS_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`LogsBucketName`].OutputValue' \
    --output text 2>/dev/null || echo "")

# Empty S3 buckets
if [ -n "$RAW_BUCKET" ]; then
    echo "Emptying raw data bucket..."
    aws s3 rm s3://$RAW_BUCKET --recursive 2>/dev/null || true
fi

if [ -n "$PROCESSED_BUCKET" ]; then
    echo "Emptying processed data bucket..."
    aws s3 rm s3://$PROCESSED_BUCKET --recursive 2>/dev/null || true
fi

if [ -n "$ATHENA_BUCKET" ]; then
    echo "Emptying Athena results bucket..."
    aws s3 rm s3://$ATHENA_BUCKET --recursive 2>/dev/null || true
fi

if [ -n "$LOGS_BUCKET" ]; then
    echo "Emptying logs bucket..."
    aws s3 rm s3://$LOGS_BUCKET --recursive 2>/dev/null || true
fi

# Delete CDK stacks
echo ""
echo "Deleting CDK stacks..."
cd ../infrastructure
cdk destroy --all --context env=$ENV --force

echo ""
echo "✅ Cleanup complete!"
echo ""
echo "All resources have been deleted."
