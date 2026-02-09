# Architecture Change: Athena → DynamoDB

## Summary

The data warehousing layer has been changed from **Athena/Glue Catalog/Parquet** to **DynamoDB** for simpler querying and lower operational complexity.

## What Changed

### Before (Athena-based)
- **Loader**: `sales_parquet_loader.py`
  - Converted data to Parquet format using PyArrow
  - Partitioned by year/month/day
  - Uploaded to S3
  - Registered tables and partitions in Glue Catalog
  - Queried with Athena SQL

### After (DynamoDB-based)
- **Loader**: `sales_dynamodb_loader.py`
  - Converts data to DynamoDB format (Decimal for numbers)
  - Batch writes to DynamoDB table
  - Uses composite sort key for efficient queries
  - Queried with AWS SDK or Python script

## Infrastructure Changes

### Storage Stack (`infrastructure/stacks/storage_stack.py`)

**Added**:
- New DynamoDB table: `sales-data-{environment}`
  - Partition key: `order_id` (STRING)
  - Sort key: `date_order_id` (STRING) - Format: YYYY-MM-DD#ORDER_ID
  - 4 Global Secondary Indexes (GSIs):
    1. `customer-name-index` - Query by customer
    2. `product-index` - Query by product
    3. `date-index` - Query by year/date range
    4. (Existing) `workflow-id-index` - For idempotency table

**Kept**:
- Glue Catalog database (marked as optional for future use)
- All S3 buckets (including Athena results bucket for potential future use)

### Lambda Functions Stack (`infrastructure/stacks/lambda_functions_stack.py`)

**Changed**:
- Loader function name: `SalesDynamoDBLoader` (was `SalesParquetLoader`)
- Handler: `sales_dynamodb_loader.lambda_handler`
- Memory: 512 MB (reduced from 1024 MB - DynamoDB writes need less memory)
- Environment variable: `SALES_TABLE_NAME` (replaced `GLUE_DATABASE`)
- Removed Glue IAM permissions (no longer needed)

## Query Changes

### Before (Athena SQL)
```sql
SELECT customer_name, product, total_amount 
FROM dev_catalog.sales 
WHERE year = 2024 AND month = 1
ORDER BY total_amount DESC;
```

### After (Python Script)
```bash
# Scan all records
python scripts/query_sales_data.py --env dev --scan

# Query by customer
python scripts/query_sales_data.py --env dev --customer "John Doe"

# Query by product
python scripts/query_sales_data.py --env dev --product "Widget A"

# Query by year
python scripts/query_sales_data.py --env dev --year 2024

# Query high-value orders
python scripts/query_sales_data.py --env dev --high-value 200
```

### After (AWS CLI)
```bash
# Scan all records
aws dynamodb scan --table-name sales-data-dev --limit 10

# Query by order ID
aws dynamodb query \
  --table-name sales-data-dev \
  --key-condition-expression "order_id = :oid" \
  --expression-attribute-values '{":oid":{"S":"1001"}}'

# Query by customer (using GSI)
aws dynamodb query \
  --table-name sales-data-dev \
  --index-name customer-name-index \
  --key-condition-expression "customer_name = :name" \
  --expression-attribute-values '{":name":{"S":"John Doe"}}'
```

## Benefits of DynamoDB

### Advantages
1. **Simpler Architecture**: No need for Parquet conversion, Glue Catalog management, or partition registration
2. **Lower Latency**: Sub-millisecond queries vs. seconds for Athena
3. **Real-time Access**: Immediate data availability after write
4. **Predictable Performance**: Consistent query performance with GSIs
5. **Lower Operational Overhead**: No Glue Catalog maintenance, no partition management
6. **Better for Small-Medium Datasets**: More cost-effective for datasets < 100GB

### Trade-offs
1. **Cost at Scale**: DynamoDB can be more expensive for very large datasets (>100GB)
2. **Query Flexibility**: Less flexible than SQL for ad-hoc analytics
3. **No SQL**: Requires SDK/CLI or custom scripts instead of SQL
4. **Storage Costs**: DynamoDB storage is more expensive than S3

## When to Use Each

### Use DynamoDB When:
- Dataset size < 100GB
- Need low-latency queries (< 10ms)
- Need real-time data access
- Query patterns are known and can be indexed
- Operational simplicity is important

### Use Athena When:
- Dataset size > 100GB
- Need ad-hoc SQL analytics
- Query patterns are unpredictable
- Cost optimization for large datasets is critical
- Integration with BI tools (Tableau, QuickSight) is needed

## Migration Path

If you need to switch back to Athena or use both:

1. **Keep both loaders**: Deploy both `sales_dynamodb_loader.py` and `sales_parquet_loader.py`
2. **Parallel loading**: Configure EventBridge to trigger both loaders
3. **Use DynamoDB for operational queries**: Low-latency, real-time access
4. **Use Athena for analytics**: Complex SQL queries, historical analysis

## Files Changed

### New Files
- `lambda_functions/load/sales_dynamodb_loader.py` - DynamoDB loader Lambda
- `scripts/query_sales_data.py` - Python script to query DynamoDB
- `ARCHITECTURE_CHANGE_DYNAMODB.md` - This document

### Modified Files
- `infrastructure/stacks/storage_stack.py` - Added sales DynamoDB table
- `infrastructure/stacks/lambda_functions_stack.py` - Updated loader function
- `scripts/test_pipeline.sh` - Updated to query DynamoDB
- `READY_TO_DEPLOY.md` - Updated documentation
- `QUICK_START.md` - Updated documentation

### Unchanged Files
- `lambda_functions/extract/sales_csv_extractor.py` - No changes
- `lambda_functions/validate/sales_validator.py` - No changes
- `lambda_functions/transform/sales_transformer.py` - No changes
- All infrastructure stacks except storage and lambda functions

## Testing

After deployment, test the new DynamoDB loader:

```bash
# Deploy updated stacks
cd infrastructure
cdk deploy ETL-Storage-dev ETL-LambdaFunctions-dev --context env=dev

# Test the pipeline
cd ..
./scripts/test_pipeline.sh dev

# Query the data
python scripts/query_sales_data.py --env dev --scan
```

## Rollback Plan

If you need to rollback to Athena/Parquet:

1. Restore `sales_parquet_loader.py` as the loader
2. Update Lambda Functions Stack to use Parquet loader
3. Restore Glue IAM permissions
4. Redeploy: `cdk deploy ETL-LambdaFunctions-dev --context env=dev`

The Glue Catalog database is still present, so no infrastructure changes needed.

## Cost Comparison

### DynamoDB (for 10,000 records/day)
- **Storage**: 10,000 records × 1KB = 10MB = $0.0025/month
- **Writes**: 10,000 writes/day × 30 days = 300K writes = $0.38/month
- **Reads**: 1,000 reads/day × 30 days = 30K reads = $0.0075/month
- **Total**: ~$0.40/month

### Athena (for 10,000 records/day)
- **S3 Storage**: 10MB Parquet = $0.0023/month
- **Glue Catalog**: $0 (free tier)
- **Athena Queries**: $5/TB scanned = ~$0.00005/query
- **Total**: ~$0.01/month + query costs

**Conclusion**: For small datasets, costs are similar. DynamoDB provides better performance and simpler operations.

## Next Steps

1. Deploy the updated infrastructure
2. Test the pipeline with sample data
3. Verify DynamoDB queries work as expected
4. Update any monitoring dashboards to track DynamoDB metrics
5. Consider adding DynamoDB Streams for real-time processing (future enhancement)

