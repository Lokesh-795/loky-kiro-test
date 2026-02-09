#!/bin/bash
# Test the ETL pipeline end-to-end

set -e

ENV=${1:-dev}

echo "🧪 Testing ETL Pipeline"
echo "======================="

# Get bucket names from CloudFormation
echo "Getting bucket names..."
RAW_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`RawDataBucketName`].OutputValue' \
    --output text)

PROCESSED_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`ProcessedDataBucketName`].OutputValue' \
    --output text)

echo "Raw Bucket: $RAW_BUCKET"
echo "Processed Bucket: $PROCESSED_BUCKET"

# Upload sample CSV
echo ""
echo "Uploading sample CSV file..."
aws s3 cp ../sample_data/sales_data.csv s3://$RAW_BUCKET/input/sales_data_$(date +%Y%m%d%H%M%S).csv
echo "✅ File uploaded"

# Wait for processing
echo ""
echo "Waiting for pipeline to process (30 seconds)..."
sleep 30

# Check for extracted data
echo ""
echo "Checking extracted data..."
aws s3 ls s3://$PROCESSED_BUCKET/temp/extracted/ --recursive | tail -5

# Check for validated data
echo ""
echo "Checking validated data..."
aws s3 ls s3://$PROCESSED_BUCKET/temp/validated/ --recursive | tail -5

# Check for transformed data
echo ""
echo "Checking transformed data..."
aws s3 ls s3://$PROCESSED_BUCKET/temp/transformed/ --recursive | tail -5

# Check for final Parquet files
echo ""
echo "Checking final data in S3..."
aws s3 ls s3://$PROCESSED_BUCKET/sales/ --recursive | tail -10

# Get DynamoDB table name
echo ""
echo "Getting DynamoDB table name..."
SALES_TABLE=$(aws cloudformation describe-stacks \
    --stack-name ETL-Storage-$ENV \
    --query 'Stacks[0].Outputs[?OutputKey==`SalesTableName`].OutputValue' \
    --output text)

echo "Sales Table: $SALES_TABLE"

# Check DynamoDB record count
echo ""
echo "Checking DynamoDB records..."
RECORD_COUNT=$(aws dynamodb scan \
    --table-name $SALES_TABLE \
    --select COUNT \
    --query 'Count' \
    --output text)

echo "Total records in DynamoDB: $RECORD_COUNT"

# Show sample records
echo ""
echo "Sample records from DynamoDB:"
aws dynamodb scan \
    --table-name $SALES_TABLE \
    --limit 3 \
    --output json | jq '.Items[] | {order_id: .order_id.S, customer: .customer_name.S, product: .product.S, total: .total_amount.N}'

# Check Lambda logs
echo ""
echo "Recent Lambda logs (extractor):"
aws logs tail /aws/lambda/sales-csv-extractor-$ENV --since 5m | tail -20

echo ""
echo "✅ Pipeline test complete!"
echo ""
echo "To query the data with Python:"
echo "python scripts/query_sales_data.py --env $ENV --scan"
echo ""
echo "Query examples:"
echo "  python scripts/query_sales_data.py --env $ENV --customer 'John Doe'"
echo "  python scripts/query_sales_data.py --env $ENV --product 'Widget A'"
echo "  python scripts/query_sales_data.py --env $ENV --year 2024"
echo "  python scripts/query_sales_data.py --env $ENV --high-value 200"
