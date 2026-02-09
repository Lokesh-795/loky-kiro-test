"""Unit tests for DynamoDB loader Lambda function."""

import json
import os
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def lambda_context():
    """Create mock Lambda context."""
    context = MagicMock()
    context.function_name = "sales-dynamodb-loader-dev"
    context.memory_limit_in_mb = 512
    context.invoked_function_arn = "arn:aws:lambda:us-east-1:123456789012:function:sales-dynamodb-loader-dev"
    return context


@pytest.fixture
def sample_event():
    """Create sample EventBridge event."""
    return {
        "version": "0",
        "id": "test-event-id",
        "detail-type": "Transformation Completed",
        "source": "etl.transformation",
        "account": "123456789012",
        "time": "2024-01-15T10:30:00Z",
        "region": "us-east-1",
        "detail": {
            "temp_location": "s3://test-bucket/temp/transformed/test-file.json",
            "record_count": 2,
            "metadata": {
                "source": "test",
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }
    }


@pytest.fixture
def sample_transformed_data():
    """Create sample transformed data."""
    return {
        "records": [
            {
                "order_id": "1001",
                "customer_name": "John Doe",
                "product": "Widget A",
                "quantity": 5,
                "price": 29.99,
                "total_amount": 149.95,
                "order_date": "2024-01-15",
                "year": 2024,
                "month": 1,
                "day": 15,
                "validated_at": "2024-01-15T10:25:00Z",
                "transformed_at": "2024-01-15T10:30:00Z"
            },
            {
                "order_id": "1002",
                "customer_name": "Jane Smith",
                "product": "Widget B",
                "quantity": 3,
                "price": 49.99,
                "total_amount": 149.97,
                "order_date": "2024-01-15",
                "year": 2024,
                "month": 1,
                "day": 15,
                "validated_at": "2024-01-15T10:25:00Z",
                "transformed_at": "2024-01-15T10:30:00Z"
            }
        ],
        "metadata": {
            "source": "test",
            "timestamp": "2024-01-15T10:30:00Z"
        }
    }


@patch.dict(os.environ, {
    "SALES_TABLE_NAME": "sales-data-dev",
    "EVENT_BUS_NAME": "etl-event-bus-dev",
    "PROCESSED_BUCKET": "test-processed-bucket",
    "LOG_LEVEL": "INFO"
})
@patch("sales_dynamodb_loader.boto3")
@patch("sales_dynamodb_loader.read_s3_object")
@patch("sales_dynamodb_loader.publish_event")
@patch("sales_dynamodb_loader.publish_metric")
def test_dynamodb_loader_success(
    mock_publish_metric,
    mock_publish_event,
    mock_read_s3,
    mock_boto3,
    sample_event,
    sample_transformed_data,
    lambda_context
):
    """Test successful DynamoDB loading."""
    # Import here to ensure environment variables are set
    from lambda_functions.load import sales_dynamodb_loader
    
    # Mock S3 read
    mock_read_s3.return_value = json.dumps(sample_transformed_data).encode('utf-8')
    
    # Mock DynamoDB
    mock_table = MagicMock()
    mock_batch_writer = MagicMock()
    mock_table.batch_writer.return_value.__enter__.return_value = mock_batch_writer
    
    mock_dynamodb = MagicMock()
    mock_dynamodb.Table.return_value = mock_table
    mock_boto3.resource.return_value = mock_dynamodb
    
    # Execute Lambda
    result = sales_dynamodb_loader.lambda_handler(sample_event, lambda_context)
    
    # Verify result
    assert result['statusCode'] == 200
    body = json.loads(result['body'])
    assert body['loaded_count'] == 2
    assert body['failed_count'] == 0
    assert body['table_name'] == 'sales-data-dev'
    
    # Verify S3 read was called
    mock_read_s3.assert_called_once_with('test-bucket', 'temp/transformed/test-file.json')
    
    # Verify DynamoDB batch write was called
    assert mock_batch_writer.put_item.call_count == 2
    
    # Verify first record was written correctly
    first_call_args = mock_batch_writer.put_item.call_args_list[0]
    first_item = first_call_args[1]['Item']
    assert first_item['order_id'] == '1001'
    assert first_item['customer_name'] == 'John Doe'
    assert first_item['total_amount'] == Decimal('149.95')
    assert first_item['date_order_id'] == '2024-01-15#1001'
    assert 'loaded_at' in first_item
    
    # Verify event was published
    mock_publish_event.assert_called_once()
    event_args = mock_publish_event.call_args[0]
    assert event_args[0] == 'etl-event-bus-dev'
    assert event_args[1] == 'etl.loading'
    assert event_args[2] == 'Loading Completed'
    assert event_args[3]['record_count'] == 2
    
    # Verify metrics were published
    assert mock_publish_metric.call_count == 1
    metric_call = mock_publish_metric.call_args_list[0]
    assert metric_call[0][0] == 'RecordsLoaded'
    assert metric_call[0][1] == 2


@patch.dict(os.environ, {
    "SALES_TABLE_NAME": "sales-data-dev",
    "EVENT_BUS_NAME": "etl-event-bus-dev",
    "PROCESSED_BUCKET": "test-processed-bucket",
    "LOG_LEVEL": "INFO"
})
@patch("sales_dynamodb_loader.boto3")
@patch("sales_dynamodb_loader.read_s3_object")
def test_dynamodb_loader_empty_records(
    mock_read_s3,
    mock_boto3,
    sample_event,
    lambda_context
):
    """Test DynamoDB loader with empty records."""
    from lambda_functions.load import sales_dynamodb_loader
    
    # Mock S3 read with empty records
    empty_data = {
        "records": [],
        "metadata": {"source": "test"}
    }
    mock_read_s3.return_value = json.dumps(empty_data).encode('utf-8')
    
    # Execute Lambda
    result = sales_dynamodb_loader.lambda_handler(sample_event, lambda_context)
    
    # Verify result
    assert result['statusCode'] == 200
    body = json.loads(result['body'])
    assert body['message'] == 'No records to load'


@patch.dict(os.environ, {
    "SALES_TABLE_NAME": "sales-data-dev",
    "EVENT_BUS_NAME": "etl-event-bus-dev",
    "PROCESSED_BUCKET": "test-processed-bucket",
    "LOG_LEVEL": "INFO"
})
def test_convert_to_dynamodb_format():
    """Test conversion to DynamoDB format."""
    from lambda_functions.load.sales_dynamodb_loader import convert_to_dynamodb_format
    
    record = {
        "order_id": "1001",
        "customer_name": "John Doe",
        "quantity": 5,
        "price": 29.99,
        "total_amount": 149.95
    }
    
    result = convert_to_dynamodb_format(record)
    
    # Verify conversions
    assert result['order_id'] == '1001'  # String stays string
    assert result['customer_name'] == 'John Doe'  # String stays string
    assert result['quantity'] == 5  # Int stays int
    assert result['price'] == Decimal('29.99')  # Float converted to Decimal
    assert result['total_amount'] == Decimal('149.95')  # Float converted to Decimal


@patch.dict(os.environ, {
    "SALES_TABLE_NAME": "sales-data-dev",
    "EVENT_BUS_NAME": "etl-event-bus-dev",
    "PROCESSED_BUCKET": "test-processed-bucket",
    "LOG_LEVEL": "INFO"
})
@patch("sales_dynamodb_loader.boto3")
@patch("sales_dynamodb_loader.read_s3_object")
@patch("sales_dynamodb_loader.publish_event")
def test_dynamodb_loader_s3_error(
    mock_publish_event,
    mock_read_s3,
    mock_boto3,
    sample_event,
    lambda_context
):
    """Test DynamoDB loader with S3 read error."""
    from lambda_functions.load import sales_dynamodb_loader
    
    # Mock S3 read error
    mock_read_s3.side_effect = Exception("S3 read failed")
    
    # Execute Lambda and expect exception
    with pytest.raises(Exception) as exc_info:
        sales_dynamodb_loader.lambda_handler(sample_event, lambda_context)
    
    assert "S3 read failed" in str(exc_info.value)
    
    # Verify error event was published
    mock_publish_event.assert_called_once()
    event_args = mock_publish_event.call_args[0]
    assert event_args[1] == 'etl.error'
    assert event_args[2] == 'Critical Error'
