#!/usr/bin/env python3
"""
Query sales data from DynamoDB.

This script provides examples of querying the sales data table.
"""

import argparse
import boto3
from boto3.dynamodb.conditions import Key, Attr
from decimal import Decimal
import json
from datetime import datetime


class DecimalEncoder(json.JSONEncoder):
    """JSON encoder for Decimal types."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def get_table_name(environment):
    """Get the sales table name from CloudFormation outputs."""
    cf_client = boto3.client('cloudformation')
    
    try:
        response = cf_client.describe_stacks(
            StackName=f'ETL-Storage-{environment}'
        )
        
        outputs = response['Stacks'][0]['Outputs']
        for output in outputs:
            if output['OutputKey'] == 'SalesTableName':
                return output['OutputValue']
    except Exception as e:
        print(f"Error getting table name: {e}")
        return None


def query_by_order_id(table, order_id):
    """Query sales data by order ID."""
    print(f"\n=== Query by Order ID: {order_id} ===")
    
    response = table.query(
        KeyConditionExpression=Key('order_id').eq(order_id)
    )
    
    print(f"Found {response['Count']} items:")
    for item in response['Items']:
        print(json.dumps(item, indent=2, cls=DecimalEncoder))
    
    return response['Items']


def query_by_customer(table, customer_name):
    """Query sales data by customer name."""
    print(f"\n=== Query by Customer: {customer_name} ===")
    
    response = table.query(
        IndexName='customer-name-index',
        KeyConditionExpression=Key('customer_name').eq(customer_name)
    )
    
    print(f"Found {response['Count']} items:")
    for item in response['Items']:
        print(json.dumps(item, indent=2, cls=DecimalEncoder))
    
    return response['Items']


def query_by_product(table, product):
    """Query sales data by product."""
    print(f"\n=== Query by Product: {product} ===")
    
    response = table.query(
        IndexName='product-index',
        KeyConditionExpression=Key('product').eq(product)
    )
    
    print(f"Found {response['Count']} items:")
    for item in response['Items']:
        print(json.dumps(item, indent=2, cls=DecimalEncoder))
    
    return response['Items']


def query_by_year(table, year):
    """Query sales data by year."""
    print(f"\n=== Query by Year: {year} ===")
    
    response = table.query(
        IndexName='date-index',
        KeyConditionExpression=Key('year').eq(year)
    )
    
    print(f"Found {response['Count']} items:")
    for item in response['Items']:
        print(json.dumps(item, indent=2, cls=DecimalEncoder))
    
    return response['Items']


def scan_all(table, limit=10):
    """Scan all sales data (limited)."""
    print(f"\n=== Scan All (limit {limit}) ===")
    
    response = table.scan(Limit=limit)
    
    print(f"Found {response['Count']} items:")
    for item in response['Items']:
        print(json.dumps(item, indent=2, cls=DecimalEncoder))
    
    return response['Items']


def query_high_value_orders(table, min_amount=200):
    """Query high-value orders using filter."""
    print(f"\n=== High Value Orders (>= ${min_amount}) ===")
    
    response = table.scan(
        FilterExpression=Attr('total_amount').gte(Decimal(str(min_amount)))
    )
    
    print(f"Found {response['Count']} items:")
    for item in response['Items']:
        print(json.dumps(item, indent=2, cls=DecimalEncoder))
    
    return response['Items']


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description='Query sales data from DynamoDB')
    parser.add_argument('--env', default='dev', help='Environment (dev, staging, prod)')
    parser.add_argument('--order-id', help='Query by order ID')
    parser.add_argument('--customer', help='Query by customer name')
    parser.add_argument('--product', help='Query by product')
    parser.add_argument('--year', type=int, help='Query by year')
    parser.add_argument('--high-value', type=float, help='Query high-value orders (min amount)')
    parser.add_argument('--scan', action='store_true', help='Scan all records (limit 10)')
    
    args = parser.parse_args()
    
    # Get table name
    table_name = get_table_name(args.env)
    if not table_name:
        print(f"Could not find sales table for environment: {args.env}")
        return
    
    print(f"Using table: {table_name}")
    
    # Connect to DynamoDB
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table(table_name)
    
    # Execute queries based on arguments
    if args.order_id:
        query_by_order_id(table, args.order_id)
    elif args.customer:
        query_by_customer(table, args.customer)
    elif args.product:
        query_by_product(table, args.product)
    elif args.year:
        query_by_year(table, args.year)
    elif args.high_value:
        query_high_value_orders(table, args.high_value)
    elif args.scan:
        scan_all(table)
    else:
        print("\nNo query specified. Use --help for options.")
        print("\nExamples:")
        print(f"  python {__file__} --env dev --scan")
        print(f"  python {__file__} --env dev --order-id 1001")
        print(f"  python {__file__} --env dev --customer 'John Doe'")
        print(f"  python {__file__} --env dev --product 'Widget A'")
        print(f"  python {__file__} --env dev --year 2024")
        print(f"  python {__file__} --env dev --high-value 200")


if __name__ == '__main__':
    main()
