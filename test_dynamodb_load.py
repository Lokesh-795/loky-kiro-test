#!/usr/bin/env python3
"""Test loading transformed data to DynamoDB."""

import json
import boto3
from datetime import datetime
from decimal import Decimal
from botocore.exceptions import ClientError


def transform_sales_record(record):
    """Transform a single sales record."""
    quantity = int(record['quantity'])
    price = float(record['price'])
    total_amount = round(quantity * price, 2)
    
    order_date = datetime.strptime(record['order_date'], '%Y-%m-%d')
    
    return {
        'order_id': record['order_id'],
        'customer_name': record['customer_name'].title(),
        'product': record['product'],
        'quantity': quantity,
        'price': price,
        'total_amount': total_amount,
        'order_date': order_date.isoformat(),
        'year': order_date.year,
        'month': order_date.month,
        'day': order_date.day,
        'date_order_id': f"{order_date.date()}#{record['order_id']}",
        'transformed_at': datetime.utcnow().isoformat()
    }


def convert_to_dynamodb_format(record):
    """Convert to DynamoDB format (floats → Decimal)."""
    dynamodb_record = {}
    for key, value in record.items():
        if isinstance(value, float):
            dynamodb_record[key] = Decimal(str(value))
        else:
            dynamodb_record[key] = value
    return dynamodb_record


# Sample data
sample_records = [
    {
        'order_id': '1001',
        'customer_name': 'john doe',
        'product': 'Widget A',
        'quantity': '5',
        'price': '29.99',
        'order_date': '2024-01-15'
    },
    {
        'order_id': '1002',
        'customer_name': 'jane smith',
        'product': 'Widget B',
        'quantity': '3',
        'price': '49.99',
        'order_date': '2024-01-15'
    },
    {
        'order_id': '1003',
        'customer_name': 'bob johnson',
        'product': 'Widget C',
        'quantity': '10',
        'price': '19.99',
        'order_date': '2024-01-16'
    }
]

print("="*70)
print("DYNAMODB LOAD TEST")
print("="*70)

# Check if DynamoDB is available
try:
    dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
    table_name = 'sales-data-dev'
    
    print(f"\n🔍 Checking if table '{table_name}' exists...")
    
    try:
        table = dynamodb.Table(table_name)
        table.load()  # This will raise an exception if table doesn't exist
        print(f"✓ Table '{table_name}' found!")
        
        # Transform and load records
        print(f"\n⚙️  Transforming {len(sample_records)} records...")
        transformed_records = [transform_sales_record(r) for r in sample_records]
        
        print(f"\n💾 Loading to DynamoDB...")
        loaded_count = 0
        
        with table.batch_writer() as batch:
            for record in transformed_records:
                dynamodb_record = convert_to_dynamodb_format(record)
                dynamodb_record['loaded_at'] = datetime.utcnow().isoformat()
                
                batch.put_item(Item=dynamodb_record)
                loaded_count += 1
                print(f"  ✓ Loaded order {record['order_id']}: {record['customer_name']} - {record['product']}")
        
        print(f"\n✅ Successfully loaded {loaded_count} records to DynamoDB!")
        
        # Query the data back
        print(f"\n🔎 Querying data back from DynamoDB...")
        response = table.get_item(Key={'order_id': '1001', 'date_order_id': '2024-01-15#1001'})
        
        if 'Item' in response:
            print(f"\n📄 Retrieved record:")
            print(json.dumps(response['Item'], indent=2, default=str))
        
        # Show query examples
        print(f"\n" + "="*70)
        print("QUERY EXAMPLES")
        print("="*70)
        print(f"\n1. Get specific order:")
        print(f"   aws dynamodb get-item --table-name {table_name} \\")
        print(f"     --key '{{\"order_id\": {{\"S\": \"1001\"}}, \"date_order_id\": {{\"S\": \"2024-01-15#1001\"}}}}'")
        
        print(f"\n2. Query by customer name (using GSI):")
        print(f"   aws dynamodb query --table-name {table_name} \\")
        print(f"     --index-name customer-name-index \\")
        print(f"     --key-condition-expression 'customer_name = :name' \\")
        print(f"     --expression-attribute-values '{{\":name\": {{\"S\": \"John Doe\"}}}}'")
        
        print(f"\n3. Query by product (using GSI):")
        print(f"   aws dynamodb query --table-name {table_name} \\")
        print(f"     --index-name product-index \\")
        print(f"     --key-condition-expression 'product = :prod' \\")
        print(f"     --expression-attribute-values '{{\":prod\": {{\"S\": \"Widget A\"}}}}'")
        
        print(f"\n4. Scan all records:")
        print(f"   aws dynamodb scan --table-name {table_name}")
        
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            print(f"✗ Table '{table_name}' does not exist!")
            print(f"\n💡 To create the table, deploy the storage stack:")
            print(f"   cd infrastructure")
            print(f"   cdk deploy ETL-Storage-dev")
        else:
            raise
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    print(f"\n💡 Make sure:")
    print(f"   1. AWS credentials are configured (aws configure)")
    print(f"   2. DynamoDB table 'sales-data-dev' exists")
    print(f"   3. You have permissions to write to DynamoDB")
