"""Lambda function to load transformed sales data to DynamoDB."""

import json
import os
from datetime import datetime
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Key

from aws_utils import read_s3_object, publish_event
from logging_utils import log_info, log_error, publish_metric


def convert_to_dynamodb_format(record):
    """
    Convert record to DynamoDB-compatible format.
    
    DynamoDB doesn't support float types, so we convert to Decimal.
    
    Args:
        record: Record dictionary
        
    Returns:
        DynamoDB-compatible record
    """
    dynamodb_record = {}
    for key, value in record.items():
        if isinstance(value, float):
            dynamodb_record[key] = Decimal(str(value))
        elif isinstance(value, int):
            dynamodb_record[key] = value
        else:
            dynamodb_record[key] = str(value)
    return dynamodb_record


def lambda_handler(event, context):
    """
    Load transformed sales data to DynamoDB.
    
    Args:
        event: EventBridge event with transformation metadata
        context: Lambda context
        
    Returns:
        Load result
    """
    try:
        # Parse event
        detail = event['detail']
        temp_location = detail['temp_location']
        
        # Extract bucket and key from S3 URI
        temp_location = temp_location.replace('s3://', '')
        bucket, key = temp_location.split('/', 1)
        
        log_info("Starting DynamoDB load", temp_location=temp_location)
        
        # Read transformed data
        data_json = read_s3_object(bucket, key)
        transformed_data = json.loads(data_json.decode('utf-8'))
        
        records = transformed_data['records']
        metadata = transformed_data['metadata']
        
        if not records:
            log_info("No records to load")
            return {'statusCode': 200, 'body': json.dumps({'message': 'No records to load'})}
        
        log_info(f"Loading {len(records)} records to DynamoDB")
        
        # Get DynamoDB table
        dynamodb = boto3.resource('dynamodb')
        table_name = os.environ.get('SALES_TABLE_NAME')
        table = dynamodb.Table(table_name)
        
        # Batch write records to DynamoDB
        loaded_count = 0
        failed_count = 0
        
        with table.batch_writer() as batch:
            for record in records:
                try:
                    # Convert to DynamoDB format
                    dynamodb_record = convert_to_dynamodb_format(record)
                    
                    # Add load timestamp
                    dynamodb_record['loaded_at'] = datetime.utcnow().isoformat()
                    
                    # Add composite sort key for efficient querying
                    # Format: YYYY-MM-DD#ORDER_ID
                    dynamodb_record['date_order_id'] = f"{record['order_date']}#{record['order_id']}"
                    
                    # Write to DynamoDB
                    batch.put_item(Item=dynamodb_record)
                    loaded_count += 1
                    
                except Exception as e:
                    log_error(f"Failed to load record {record.get('order_id')}", error=e)
                    failed_count += 1
        
        log_info(f"Loaded {loaded_count} records to DynamoDB, {failed_count} failed")
        
        # Publish loading completed event
        event_bus_name = os.environ.get('EVENT_BUS_NAME')
        publish_event(
            event_bus_name,
            'etl.loading',
            'Loading Completed',
            {
                'table_name': table_name,
                'record_count': loaded_count,
                'failed_count': failed_count,
                'metadata': metadata
            }
        )
        
        # Publish metrics
        publish_metric('RecordsLoaded', loaded_count, 'Count', Destination='DynamoDB')
        if failed_count > 0:
            publish_metric('RecordsLoadFailed', failed_count, 'Count', Destination='DynamoDB')
        
        log_info("DynamoDB load completed successfully", 
                 loaded_count=loaded_count,
                 failed_count=failed_count)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Load completed',
                'loaded_count': loaded_count,
                'failed_count': failed_count,
                'table_name': table_name,
                'query_example': f"Use AWS SDK or CLI to query table: {table_name}"
            })
        }
        
    except Exception as e:
        log_error("DynamoDB load failed", error=e)
        
        # Publish error event
        try:
            event_bus_name = os.environ.get('EVENT_BUS_NAME')
            publish_event(
                event_bus_name,
                'etl.error',
                'Critical Error',
                {
                    'stage': 'loading',
                    'error': str(e)
                }
            )
        except:
            pass
        
        raise
