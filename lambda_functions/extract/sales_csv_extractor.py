"""Lambda function to extract sales data from CSV files in S3."""

import json
import csv
import io
import os
from datetime import datetime
from typing import Dict, List, Any

# Import from Lambda layers
from aws_utils import read_s3_object, write_s3_object, publish_event
from logging_utils import log_info, log_error, publish_metric


def lambda_handler(event, context):
    """
    Extract sales data from CSV file uploaded to S3.
    
    Expected S3 CSV format:
    order_id,customer_name,product,quantity,price,order_date
    1001,John Doe,Widget A,5,29.99,2024-01-15
    
    Args:
        event: S3 event notification
        context: Lambda context
        
    Returns:
        Extraction result with metadata
    """
    try:
        # Parse S3 event
        s3_event = event['Records'][0]['s3']
        bucket = s3_event['bucket']['name']
        key = s3_event['object']['key']
        
        log_info("Starting CSV extraction", bucket=bucket, key=key)
        
        # Read CSV from S3
        csv_data = read_s3_object(bucket, key)
        csv_text = csv_data.decode('utf-8')
        
        # Parse CSV
        csv_reader = csv.DictReader(io.StringIO(csv_text))
        records = list(csv_reader)
        
        log_info(f"Extracted {len(records)} records from CSV")
        
        # Infer schema from first record
        schema = {}
        if records:
            for field_name, field_value in records[0].items():
                # Simple type inference
                if field_value.replace('.', '').replace('-', '').isdigit():
                    if '.' in field_value:
                        schema[field_name] = 'float'
                    else:
                        schema[field_name] = 'integer'
                else:
                    schema[field_name] = 'string'
        
        # Store extracted data in temp location (processed bucket)
        processed_bucket = os.environ.get('PROCESSED_BUCKET')
        temp_key = f"temp/extracted/{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{key.split('/')[-1]}.json"
        
        extracted_data = {
            'records': records,
            'metadata': {
                'source_bucket': bucket,
                'source_key': key,
                'record_count': len(records),
                'schema': schema,
                'extracted_at': datetime.utcnow().isoformat()
            }
        }
        
        write_s3_object(
            processed_bucket,
            temp_key,
            json.dumps(extracted_data).encode('utf-8'),
            'application/json'
        )
        
        # Publish extraction completed event
        event_bus_name = os.environ.get('EVENT_BUS_NAME')
        publish_event(
            event_bus_name,
            'etl.extraction',
            'Extraction Completed',
            {
                'source_bucket': bucket,
                'source_key': key,
                'temp_location': f"s3://{processed_bucket}/{temp_key}",
                'record_count': len(records),
                'schema': schema
            }
        )
        
        # Publish metrics
        publish_metric('RecordsExtracted', len(records), 'Count', Source='S3')
        
        log_info("Extraction completed successfully", 
                 record_count=len(records),
                 temp_location=temp_key)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Extraction completed',
                'record_count': len(records),
                'temp_location': f"s3://{processed_bucket}/{temp_key}"
            })
        }
        
    except Exception as e:
        log_error("Extraction failed", error=e, bucket=bucket, key=key)
        
        # Publish error event
        try:
            event_bus_name = os.environ.get('EVENT_BUS_NAME')
            publish_event(
                event_bus_name,
                'etl.error',
                'Critical Error',
                {
                    'stage': 'extraction',
                    'error': str(e),
                    'source_bucket': bucket,
                    'source_key': key
                }
            )
        except:
            pass
        
        raise
