#!/usr/bin/env python3
"""Complete ETL flow test: CSV → Validate → Transform → DynamoDB format."""

import json
from datetime import datetime
from decimal import Decimal


def validate_record(record):
    """Validate a sales record."""
    errors = []
    
    # Check required fields
    required_fields = ['order_id', 'customer_name', 'product', 'quantity', 'price', 'order_date']
    for field in required_fields:
        if field not in record or not record[field]:
            errors.append(f"Missing required field: {field}")
    
    # Validate data types
    try:
        int(record['quantity'])
    except (ValueError, KeyError):
        errors.append("Invalid quantity: must be a number")
    
    try:
        float(record['price'])
    except (ValueError, KeyError):
        errors.append("Invalid price: must be a number")
    
    try:
        datetime.strptime(record['order_date'], '%Y-%m-%d')
    except (ValueError, KeyError):
        errors.append("Invalid order_date: must be YYYY-MM-DD format")
    
    return len(errors) == 0, errors


def transform_sales_record(record):
    """Transform a validated sales record."""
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
        'validated_at': record.get('validated_at', datetime.utcnow().isoformat()),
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
    dynamodb_record['loaded_at'] = datetime.utcnow().isoformat()
    return dynamodb_record


# Sample CSV data
csv_data = """order_id,customer_name,product,quantity,price,order_date
1001,john doe,Widget A,5,29.99,2024-01-15
1002,jane smith,Widget B,3,49.99,2024-01-15
1003,bob johnson,Widget C,10,19.99,2024-01-16"""

print("="*80)
print("COMPLETE ETL FLOW TEST")
print("="*80)

# Step 1: Parse CSV
print("\n" + "="*80)
print("STEP 1: EXTRACT (Parse CSV)")
print("="*80)
lines = csv_data.strip().split('\n')
headers = lines[0].split(',')
raw_records = []

for line in lines[1:]:
    values = line.split(',')
    record = dict(zip(headers, values))
    raw_records.append(record)

print(f"✓ Extracted {len(raw_records)} records from CSV")
print(f"\nSample raw record:")
print(json.dumps(raw_records[0], indent=2))

# Step 2: Validate
print("\n" + "="*80)
print("STEP 2: VALIDATE")
print("="*80)
validated_records = []
validation_errors = []

for record in raw_records:
    is_valid, errors = validate_record(record)
    if is_valid:
        record['validated_at'] = datetime.utcnow().isoformat()
        validated_records.append(record)
        print(f"✓ Order {record['order_id']}: Valid")
    else:
        validation_errors.append({'record': record, 'errors': errors})
        print(f"✗ Order {record['order_id']}: Invalid - {', '.join(errors)}")

print(f"\n✓ Validated {len(validated_records)} records")
print(f"✗ Failed {len(validation_errors)} records")

# Step 3: Transform
print("\n" + "="*80)
print("STEP 3: TRANSFORM")
print("="*80)
transformed_records = []

for record in validated_records:
    transformed = transform_sales_record(record)
    transformed_records.append(transformed)
    print(f"✓ Transformed order {transformed['order_id']}: " +
          f"{transformed['customer_name']} - ${transformed['total_amount']}")

print(f"\n✓ Transformed {len(transformed_records)} records")
print(f"\nSample transformed record:")
print(json.dumps(transformed_records[0], indent=2, default=str))

# Step 4: Convert to DynamoDB format
print("\n" + "="*80)
print("STEP 4: LOAD (Convert to DynamoDB format)")
print("="*80)
dynamodb_records = []

for record in transformed_records:
    dynamodb_record = convert_to_dynamodb_format(record)
    dynamodb_records.append(dynamodb_record)

print(f"✓ Converted {len(dynamodb_records)} records to DynamoDB format")
print(f"\nSample DynamoDB record:")
print(json.dumps(dynamodb_records[0], indent=2, default=str))

# Summary
print("\n" + "="*80)
print("ETL FLOW SUMMARY")
print("="*80)
print(f"📥 Extracted:   {len(raw_records)} records")
print(f"✓ Validated:   {len(validated_records)} records")
print(f"⚙️  Transformed: {len(transformed_records)} records")
print(f"💾 Ready to load: {len(dynamodb_records)} records")

print(f"\n" + "="*80)
print("TRANSFORMATIONS APPLIED")
print("="*80)
for i, (raw, transformed) in enumerate(zip(raw_records[:3], transformed_records[:3]), 1):
    print(f"\n{i}. Order {raw['order_id']}:")
    print(f"   Customer: '{raw['customer_name']}' → '{transformed['customer_name']}'")
    print(f"   Total: {raw['quantity']} × ${raw['price']} = ${transformed['total_amount']}")
    print(f"   Partition: year={transformed['year']}, month={transformed['month']}, day={transformed['day']}")
    print(f"   Sort key: {transformed['date_order_id']}")

print(f"\n" + "="*80)
print("DYNAMODB TABLE STRUCTURE")
print("="*80)
print(f"Table name: sales-data-dev")
print(f"Primary key: order_id (String)")
print(f"Sort key: date_order_id (String)")
print(f"\nGlobal Secondary Indexes:")
print(f"  1. customer-name-index: customer_name + order_date")
print(f"  2. product-index: product + order_date")
print(f"  3. date-index: year + order_date")

print(f"\n✅ ETL flow completed successfully!")
print(f"\n💡 To load this data to actual DynamoDB:")
print(f"   1. Deploy storage stack: cd infrastructure && cdk deploy ETL-Storage-dev")
print(f"   2. Run: python test_dynamodb_load.py")
