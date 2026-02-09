"""Lambda function to transform sales data."""

import json
import os
from datetime import datetime
from typing import Dict, List, Any

from aws_utils import read_s3_object, write_s3_object, publish_event
from logging_utils import log_info, log_error, publish_metric


def transform_sales_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform a single sales record.
    
    Transformations:
    - Calculate total_amount = quantity * price
    - Parse and format order_date
    - Add year, month, day fields for partitioning
    - Convert customer_name to title case
    - Add transformed_at timestamp
    
    Args:
        record: Sales record to transform
        
    Returns:
        Transformed record
    """
    # Calculate total amount
    quantity = int(record['quantity'])
    price = float(record['price'])
    total_amount = round(quantity * price, 2)
    
    # Parse date
    order_date = datetime.strptime(record['order_date'], '%Y-%m-%d')
    
    # Create transformed record
    transformed = {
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
        'validated_at': record.get('validated_at'),
        'transformed_at': datetime.utcnow().isoformat()
    }
    
    return transformed


def lambda_handler(event, context):
    """
    Transform validated sales data.
    
    Args:
        event: EventBridge event with validation metadata
        context: Lambda context
        
    Returns:
        Transformation result
    """
    try:
        # Parse event
        detail = event['detail']
        temp_location = detail['temp_location']
        
        # Extract bucket and key from S3 URI
        temp_location = temp_location.replace('s3://', '')
        bucket, key = temp_location.split('/', 1)
        
        log_info("Starting transformation", temp_location=temp_location)
        
        # Read validated data
        data_json = read_s3_object(bucket, key)
        validated_data = json.loads(data_json.decode('utf-8'))
        
        records = validated_data['records']
        metadata = validated_data['metadata']
        
        # Transform each record
        transformed_records = []
        for record in records:
            try:
                transformed = transform_sales_record(record)
                transformed_records.append(transformed)
            except Exception as e:
                log_error(f"Failed to transform record", error=e, record=record)
                # Skip this record and continue
        
        log_info(f"Transformed {len(transformed_records)} records")
        
        # Store transformed records
        processed_bucket = os.environ.get('PROCESSED_BUCKET')
        transformed_key = key.replace('temp/validated/', 'temp/transformed/')
        
        transformed_data = {
            'records': transformed_records,
            'metadata': {
                **metadata,
                'transformed_at': datetime.utcnow().isoformat(),
                'transformed_count': len(transformed_records)
            }
        }
        
        write_s3_object(
            processed_bucket,
            transformed_key,
            json.dumps(transformed_data).encode('utf-8'),
            'application/json'
        )
        
        # Publish transformation completed event
        event_bus_name = os.environ.get('EVENT_BUS_NAME')
        publish_event(
            event_bus_name,
            'etl.transformation',
            'Transformation Completed',
            {
                'temp_location': f"s3://{processed_bucket}/{transformed_key}",
                'transformed_count': len(transformed_records)
            }
        )
        
        # Publish metrics
        publish_metric('RecordsTransformed', len(transformed_records), 'Count')
        
        log_info("Transformation completed successfully", 
                 record_count=len(transformed_records))
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Transformation completed',
                'transformed_count': len(transformed_records)
            })
        }
        
    except Exception as e:
        log_error("Transformation failed", error=e)
        
        # Publish error event
        try:
            event_bus_name = os.environ.get('EVENT_BUS_NAME')
            publish_event(
                event_bus_name,
                'etl.error',
                'Critical Error',
                {
                    'stage': 'transformation',
                    'error': str(e)
                }
            )
        except:
            pass
        
        raise
