#!/usr/bin/env python3
"""Simple ETL test - Transform sample data and show DynamoDB format."""

import json
from datetime import datetime
from decimal import Decimal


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
    }
]

print("="*70)
print("ETL TRANSFORMATION TEST")
print("="*70)

print("\n📥 INPUT (Raw CSV data):")
print(json.dumps(sample_records[0], indent=2))

print("\n⚙️  TRANSFORMATION:")
transformed = transform_sales_record(sample_records[0])
print(json.dumps(transformed, indent=2, default=str))

print("\n💾 DYNAMODB FORMAT:")
dynamodb_format = convert_to_dynamodb_format(transformed)
print(json.dumps(dynamodb_format, indent=2, default=str))

print("\n" + "="*70)
print("TRANSFORMATION SUMMARY")
print("="*70)
print(f"✓ Customer name: '{sample_records[0]['customer_name']}' → '{transformed['customer_name']}'")
print(f"✓ Total calculated: {transformed['quantity']} × ${transformed['price']} = ${transformed['total_amount']}")
print(f"✓ Date partitioning: year={transformed['year']}, month={transformed['month']}, day={transformed['day']}")
print(f"✓ Composite key: {transformed['date_order_id']}")
print(f"✓ DynamoDB format: floats converted to Decimal")

print("\n✅ Transformation successful!")
print("\n💡 This data is ready to be loaded into DynamoDB")
print("   Primary key: order_id")
print("   Sort key: date_order_id")
