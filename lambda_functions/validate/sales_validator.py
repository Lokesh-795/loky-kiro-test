"""Lambda function to validate sales data."""

import json
import os
from datetime import datetime
from typing import Dict, List, Any

from aws_utils import read_s3_object, write_s3_object, publish_event
from logging_utils import log_info, log_error, log_warning, publish_metric


def validate_sales_record(record: Dict[str, Any]) -> tuple[bool, List[str]]:
    """
    Validate a single sales record.
    
    Args:
        record: Sales record to validate
        
    Returns:
        Tuple of (is_valid, list of error messages)
    """
    errors = []
    
    # Required fields
    required_fields = ['order_id', 'customer_name', 'product', 'quantity', 'price', 'order_date']
    for field in required_fields:
        if field not in record or not record[field]:
            errors.append(f"Missing required field: {field}")
    
    # Validate quantity is positive integer
    try:
        quantity = int(record.get('quantity', 0))
        if quantity <= 0:
            errors.append(f"Quantity must be positive: {quantity}")
    except ValueError:
        errors.append(f"Invalid quantity value: {record.get('quantity')}")
    
    # Validate price is positive number
    try:
        price = float(record.get('price', 0))
        if price <= 0:
            errors.append(f"Price must be positive: {price}")
    except ValueError:
        errors.append(f"Invalid price value: {record.get('price')}")
    
    # Validate date format
    try:
        datetime.strptime(record.get('order_date', ''), '%Y-%m-%d')
    except ValueError:
        errors.append(f"Invalid date format (expected YYYY-MM-DD): {record.get('order_date')}")
    
    return len(errors) == 0, errors


def lambda_handler(event, context):
    """
    Validate extracted sales data.
    
    Args:
        event: EventBridge event with extraction metadata
        context: Lambda context
        
    Returns:
        Validation result
    """
    try:
        # Parse event
        detail = event['detail']
        temp_location = detail['temp_location']
        
        # Extract bucket and key from S3 URI
        temp_location = temp_location.replace('s3://', '')
        bucket, key = temp_location.split('/', 1)
        
        log_info("Starting validation", temp_location=temp_location)
        
        # Read extracted data
        data_json = read_s3_object(bucket, key)
        extracted_data = json.loads(data_json.decode('utf-8'))
        
        records = extracted_data['records']
        metadata = extracted_data['metadata']
        
        # Validate each record
        valid_records = []
        invalid_records = []
        
        for record in records:
            is_valid, errors = validate_sales_record(record)
            
            if is_valid:
                # Add validation timestamp
                record['validated_at'] = datetime.utcnow().isoformat()
                valid_records.append(record)
            else:
                invalid_records.append({
                    'record': record,
                    'errors': errors
                })
        
        log_info(f"Validation complete: {len(valid_records)} valid, {len(invalid_records)} invalid")
        
        # Store valid records
        processed_bucket = os.environ.get('PROCESSED_BUCKET')
        validated_key = key.replace('temp/extracted/', 'temp/validated/')
        
        validated_data = {
            'records': valid_records,
            'metadata': {
                **metadata,
                'validated_at': datetime.utcnow().isoformat(),
                'valid_count': len(valid_records),
                'invalid_count': len(invalid_records)
            }
        }
        
        write_s3_object(
            processed_bucket,
            validated_key,
            json.dumps(validated_data).encode('utf-8'),
            'application/json'
        )
        
        # Handle invalid records
        if invalid_records:
            invalid_key = key.replace('temp/extracted/', 'invalid/')
            write_s3_object(
                processed_bucket,
                invalid_key,
                json.dumps(invalid_records).encode('utf-8'),
                'application/json'
            )
            
            log_warning(f"Found {len(invalid_records)} invalid records", 
                       invalid_location=invalid_key)
            
            # Publish validation error event
            event_bus_name = os.environ.get('EVENT_BUS_NAME')
            publish_event(
                event_bus_name,
                'etl.validation',
                'Validation Error',
                {
                    'invalid_count': len(invalid_records),
                    'invalid_location': f"s3://{processed_bucket}/{invalid_key}"
                }
            )
        
        # Publish validation completed event (if we have valid records)
        if valid_records:
            event_bus_name = os.environ.get('EVENT_BUS_NAME')
            publish_event(
                event_bus_name,
                'etl.validation',
                'Validation Completed',
                {
                    'temp_location': f"s3://{processed_bucket}/{validated_key}",
                    'valid_count': len(valid_records),
                    'invalid_count': len(invalid_records)
                }
            )
        
        # Publish metrics
        publish_metric('RecordsValidated', len(valid_records), 'Count', Status='Valid')
        publish_metric('RecordsValidated', len(invalid_records), 'Count', Status='Invalid')
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Validation completed',
                'valid_count': len(valid_records),
                'invalid_count': len(invalid_records)
            })
        }
        
    except Exception as e:
        log_error("Validation failed", error=e)
        
        # Publish error event
        try:
            event_bus_name = os.environ.get('EVENT_BUS_NAME')
            publish_event(
                event_bus_name,
                'etl.error',
                'Critical Error',
                {
                    'stage': 'validation',
                    'error': str(e)
                }
            )
        except:
            pass
        
        raise
