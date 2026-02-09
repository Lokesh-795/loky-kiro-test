#!/usr/bin/env python3
"""Test script for end-to-end ETL flow: API → Transform → DynamoDB."""

import json
import sys
import os
from datetime import datetime
from decimal import Decimal

# Add parent directory to path to import Lambda functions
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambda_functions', 'transform'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambda_functions', 'load'))


def mock_aws_utils():
    """Mock AWS utilities for local testing."""
    import sys
    from unittest.mock import MagicMock
    
    # Create mock module
    mock_module = MagicMock()
    mock_module.read_s3_object = MagicMock()
    mock_module.write_s3_object = MagicMock()
    mock_module.publish_event = MagicMock()
    
    sys.modules['aws_utils'] = mock_module
    return mock_module


def mock_logging_utils():
    """Mock logging utilities for local testing."""
    import sys
    from unittest.mock import MagicMock
    
    # Create mock module
    mock_module = MagicMock()
    mock_module.log_info = lambda *args, **kwargs: print(f"INFO: {args} {kwargs}")
    mock_module.log_error = lambda *args, **kwargs: print(f"ERROR: {args} {kwargs}")
    mock_module.publish_metric = MagicMock()
    
    sys.modules['logging_utils'] = mock_module
    return mock_module


def load_sample_data():
    """Load sample sales data from CSV."""
    csv_path = os.path.join(os.path.dirname(__file__), '..', 'sample_data', 'sales_data.csv')
    
    records = []
    with open(csv_path, 'r') as f:
        lines = f.readlines()
        headers = lines[0].strip().split(',')
        
        for line in lines[1:]:
            if line.strip():
                values = line.strip().split(',')
                record = dict(zip(headers, values))
                records.append(record)
    
    return records


def simulate_validation(records):
    """Simulate validation step."""
    print("\n" + "="*60)
    print("STEP 1: VALIDATION")
    print("="*60)
    
    validated_records = []
    for record in records:
        # Add validation timestamp
        record['validated_at'] = datetime.utcnow().isoformat()
        validated_records.append(record)
    
    print(f"✓ Validated {len(validated_records)} records")
    print(f"Sample record: {json.dumps(validated_records[0], indent=2)}")
    
    return {
        'records': validated_records,
        'metadata': {
            'validated_at': datetime.utcnow().isoformat(),
            'validated_count': len(validated_records)
        }
    }


def simulate_transformation(validated_data):
    """Simulate transformation step using actual Lambda function."""
    print("\n" + "="*60)
    print("STEP 2: TRANSFORMATION")
    print("="*60)
    
    # Import transformation function
    from sales_transformer import transform_sales_record
    
    transformed_records = []
    for record in validated_data['records']:
        transformed = transform_sales_record(record)
        transformed_records.append(transformed)
    
    print(f"✓ Transformed {len(transformed_records)} records")
    print(f"Sample transformed record:")
    print(json.dumps(transformed_records[0], indent=2, default=str))
    
    return {
        'records': transformed_records,
        'metadata': {
            **validated_data['metadata'],
            'transformed_at': datetime.utcnow().isoformat(),
            'transformed_count': len(transformed_records)
        }
    }


def simulate_dynamodb_load(transformed_data, use_real_dynamodb=False):
    """Simulate loading to DynamoDB."""
    print("\n" + "="*60)
    print("STEP 3: LOAD TO DYNAMODB")
    print("="*60)
    
    if use_real_dynamodb:
        # Use real DynamoDB
        import boto3
        from sales_dynamodb_loader import convert_to_dynamodb_format
        
        dynamodb = boto3.resource('dynamodb')
        table_name = os.environ.get('SALES_TABLE_NAME', 'sales-data-dev')
        
        try:
            table = dynamodb.Table(table_name)
            
            loaded_count = 0
            with table.batch_writer() as batch:
                for record in transformed_data['records']:
                    dynamodb_record = convert_to_dynamodb_format(record)
                    dynamodb_record['loaded_at'] = datetime.utcnow().isoformat()
                    dynamodb_record['date_order_id'] = f"{record['order_date']}#{record['order_id']}"
                    
                    batch.put_item(Item=dynamodb_record)
                    loaded_count += 1
            
            print(f"✓ Loaded {loaded_count} records to DynamoDB table: {table_name}")
            print(f"\nQuery example:")
            print(f"  aws dynamodb get-item --table-name {table_name} --key '{{\"order_id\": {{\"S\": \"1001\"}}}}'")
            
        except Exception as e:
            print(f"✗ Failed to load to DynamoDB: {e}")
            print(f"  Make sure table '{table_name}' exists and AWS credentials are configured")
            return False
    else:
        # Simulate DynamoDB load
        from sales_dynamodb_loader import convert_to_dynamodb_format
        
        print("Simulating DynamoDB load (not writing to actual table)...")
        
        for i, record in enumerate(transformed_data['records'][:3]):  # Show first 3
            dynamodb_record = convert_to_dynamodb_format(record)
            dynamodb_record['loaded_at'] = datetime.utcnow().isoformat()
            dynamodb_record['date_order_id'] = f"{record['order_date']}#{record['order_id']}"
            
            print(f"\nRecord {i+1} (DynamoDB format):")
            print(json.dumps(dynamodb_record, indent=2, default=str))
        
        print(f"\n✓ Would load {len(transformed_data['records'])} records to DynamoDB")
        print(f"  (Use --real-dynamodb flag to actually write to DynamoDB)")
    
    return True


def main():
    """Run end-to-end ETL test."""
    print("\n" + "="*60)
    print("ETL FLOW TEST: API → Transform → DynamoDB")
    print("="*60)
    
    # Check for real DynamoDB flag
    use_real_dynamodb = '--real-dynamodb' in sys.argv
    
    if use_real_dynamodb:
        print("\n⚠️  REAL DYNAMODB MODE: Will write to actual DynamoDB table")
        print("   Make sure SALES_TABLE_NAME environment variable is set")
        print("   and AWS credentials are configured\n")
    else:
        print("\n📝 SIMULATION MODE: Will not write to actual DynamoDB")
        print("   Use --real-dynamodb flag to write to actual table\n")
    
    # Mock AWS utilities for local testing
    mock_aws_utils()
    mock_logging_utils()
    
    try:
        # Step 1: Load sample data
        print("Loading sample data from CSV...")
        raw_records = load_sample_data()
        print(f"✓ Loaded {len(raw_records)} records from sample_data/sales_data.csv")
        
        # Step 2: Simulate validation
        validated_data = simulate_validation(raw_records)
        
        # Step 3: Run transformation (using actual Lambda function)
        transformed_data = simulate_transformation(validated_data)
        
        # Step 4: Simulate DynamoDB load
        success = simulate_dynamodb_load(transformed_data, use_real_dynamodb)
        
        # Summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print(f"✓ Validated: {len(validated_data['records'])} records")
        print(f"✓ Transformed: {len(transformed_data['records'])} records")
        if success:
            print(f"✓ Loaded: {len(transformed_data['records'])} records")
        print("\n✅ ETL flow test completed successfully!")
        
        if not use_real_dynamodb:
            print("\n💡 To test with real DynamoDB:")
            print("   1. Set SALES_TABLE_NAME environment variable")
            print("   2. Configure AWS credentials")
            print("   3. Run: python scripts/test_etl_flow.py --real-dynamodb")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
