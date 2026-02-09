"""Lambda function to load transformed sales data to S3 as Parquet and register in Glue Catalog."""

import json
import os
from datetime import datetime
import boto3
import pyarrow as pa
import pyarrow.parquet as pq
import io

from aws_utils import read_s3_object, get_s3_client, publish_event
from logging_utils import log_info, log_error, publish_metric


def lambda_handler(event, context):
    """
    Load transformed sales data to S3 as Parquet and register in Glue Catalog.
    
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
        
        log_info("Starting load", temp_location=temp_location)
        
        # Read transformed data
        data_json = read_s3_object(bucket, key)
        transformed_data = json.loads(data_json.decode('utf-8'))
        
        records = transformed_data['records']
        metadata = transformed_data['metadata']
        
        if not records:
            log_info("No records to load")
            return {'statusCode': 200, 'body': json.dumps({'message': 'No records to load'})}
        
        # Group records by year/month/day for partitioning
        partitions = {}
        for record in records:
            partition_key = f"year={record['year']}/month={record['month']:02d}/day={record['day']:02d}"
            if partition_key not in partitions:
                partitions[partition_key] = []
            partitions[partition_key].append(record)
        
        log_info(f"Loading {len(records)} records across {len(partitions)} partitions")
        
        # Load each partition as Parquet
        s3_client = get_s3_client()
        processed_bucket = os.environ.get('PROCESSED_BUCKET')
        s3_uris = []
        
        for partition_key, partition_records in partitions.items():
            # Convert to PyArrow Table
            table = pa.Table.from_pylist(partition_records)
            
            # Write to Parquet in memory
            parquet_buffer = io.BytesIO()
            pq.write_table(table, parquet_buffer, compression='snappy')
            parquet_buffer.seek(0)
            
            # Upload to S3
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            parquet_key = f"sales/{partition_key}/data_{timestamp}.parquet"
            
            s3_client.put_object(
                Bucket=processed_bucket,
                Key=parquet_key,
                Body=parquet_buffer.getvalue(),
                ContentType='application/octet-stream',
                ServerSideEncryption='aws:kms'
            )
            
            s3_uri = f"s3://{processed_bucket}/{parquet_key}"
            s3_uris.append(s3_uri)
            
            log_info(f"Loaded partition {partition_key} with {len(partition_records)} records")
        
        # Register table in Glue Catalog (if not exists)
        glue_client = boto3.client('glue')
        database_name = os.environ.get('GLUE_DATABASE')
        table_name = 'sales'
        
        try:
            # Try to get existing table
            glue_client.get_table(DatabaseName=database_name, Name=table_name)
            log_info(f"Table {table_name} already exists in Glue Catalog")
        except glue_client.exceptions.EntityNotFoundException:
            # Create table
            log_info(f"Creating table {table_name} in Glue Catalog")
            
            glue_client.create_table(
                DatabaseName=database_name,
                TableInput={
                    'Name': table_name,
                    'StorageDescriptor': {
                        'Columns': [
                            {'Name': 'order_id', 'Type': 'string'},
                            {'Name': 'customer_name', 'Type': 'string'},
                            {'Name': 'product', 'Type': 'string'},
                            {'Name': 'quantity', 'Type': 'int'},
                            {'Name': 'price', 'Type': 'double'},
                            {'Name': 'total_amount', 'Type': 'double'},
                            {'Name': 'order_date', 'Type': 'string'},
                            {'Name': 'validated_at', 'Type': 'string'},
                            {'Name': 'transformed_at', 'Type': 'string'}
                        ],
                        'Location': f"s3://{processed_bucket}/sales/",
                        'InputFormat': 'org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat',
                        'OutputFormat': 'org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat',
                        'SerdeInfo': {
                            'SerializationLibrary': 'org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe'
                        }
                    },
                    'PartitionKeys': [
                        {'Name': 'year', 'Type': 'int'},
                        {'Name': 'month', 'Type': 'int'},
                        {'Name': 'day', 'Type': 'int'}
                    ],
                    'TableType': 'EXTERNAL_TABLE'
                }
            )
        
        # Add partitions to Glue Catalog
        for partition_key in partitions.keys():
            parts = partition_key.split('/')
            year = int(parts[0].split('=')[1])
            month = int(parts[1].split('=')[1])
            day = int(parts[2].split('=')[1])
            
            try:
                glue_client.create_partition(
                    DatabaseName=database_name,
                    TableName=table_name,
                    PartitionInput={
                        'Values': [str(year), str(month), str(day)],
                        'StorageDescriptor': {
                            'Columns': [
                                {'Name': 'order_id', 'Type': 'string'},
                                {'Name': 'customer_name', 'Type': 'string'},
                                {'Name': 'product', 'Type': 'string'},
                                {'Name': 'quantity', 'Type': 'int'},
                                {'Name': 'price', 'Type': 'double'},
                                {'Name': 'total_amount', 'Type': 'double'},
                                {'Name': 'order_date', 'Type': 'string'},
                                {'Name': 'validated_at', 'Type': 'string'},
                                {'Name': 'transformed_at', 'Type': 'string'}
                            ],
                            'Location': f"s3://{processed_bucket}/sales/{partition_key}/",
                            'InputFormat': 'org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat',
                            'OutputFormat': 'org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat',
                            'SerdeInfo': {
                                'SerializationLibrary': 'org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe'
                            }
                        }
                    }
                )
                log_info(f"Created partition {partition_key}")
            except glue_client.exceptions.AlreadyExistsException:
                log_info(f"Partition {partition_key} already exists")
        
        # Publish loading completed event
        event_bus_name = os.environ.get('EVENT_BUS_NAME')
        publish_event(
            event_bus_name,
            'etl.loading',
            'Loading Completed',
            {
                's3_uris': s3_uris,
                'record_count': len(records),
                'partition_count': len(partitions),
                'glue_database': database_name,
                'glue_table': table_name
            }
        )
        
        # Publish metrics
        publish_metric('RecordsLoaded', len(records), 'Count', Destination='S3')
        publish_metric('PartitionsCreated', len(partitions), 'Count')
        
        log_info("Load completed successfully", 
                 record_count=len(records),
                 partition_count=len(partitions))
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Load completed',
                'record_count': len(records),
                'partition_count': len(partitions),
                's3_uris': s3_uris,
                'athena_query': f"SELECT * FROM {database_name}.{table_name} LIMIT 10;"
            })
        }
        
    except Exception as e:
        log_error("Load failed", error=e)
        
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
