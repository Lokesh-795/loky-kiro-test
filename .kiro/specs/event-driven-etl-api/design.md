# Design Document: Event-Driven ETL API

## Overview

This document describes the design for an event-driven ETL (Extract, Transform, Load) API system built on AWS serverless architecture. The system processes data through automated workflows triggered by events from multiple sources (S3, EventBridge, SQS, SNS), with REST API endpoints for programmatic control.

### Key Design Principles

1. **Event-Driven Architecture**: All ETL stages communicate through EventBridge events, enabling loose coupling and independent scaling
2. **Serverless-First**: Leverage AWS Lambda for compute, eliminating server management and enabling automatic scaling
3. **Code Reusability**: Extensive use of Lambda layers (15+) to share common code and dependencies across functions
4. **Dual Storage Strategy**: DynamoDB for operational queries, S3 for archival and analytics
5. **Observability**: Comprehensive CloudWatch logging and metrics at every stage
6. **Security**: Encryption at rest (KMS), in transit (TLS), IAM-based authorization, and secret management


### Architecture Style

The system follows a **microservices event-driven architecture** where:
- Each Lambda function is a microservice responsible for a single concern
- EventBridge acts as the central event bus for inter-service communication
- Services are stateless and idempotent
- State is externalized to DynamoDB and S3

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph "Data Sources"
        S3[S3 Raw Data]
        API[External APIs]
        DB[(Databases)]
    end
    
    subgraph "Event Sources"
        S3Events[S3 Events]
        EB[EventBridge]
        SQS[SQS Queues]
        SNS[SNS Topics]
    end
    
    subgraph "API Layer"
        APIGW[API Gateway]
        Auth[Authorizer Lambda]
    end
    
    subgraph "ETL Pipeline"
        Extract[Extract Lambda]
        Validate[Validate Lambda]
        Transform[Transform Lambda]
        Load[Load Lambda]
    end
    
    subgraph "Orchestration"
        SF[Step Functions]
    end
    
    subgraph "Storage Layer"
        DDB[(DynamoDB)]
        S3Proc[S3 Processed]
        Glue[Glue Catalog]
    end
    
    subgraph "Analytics"
        Athena[Athena]
        GlueJob[Glue Jobs]
    end
    
    subgraph "Streaming"
        Kafka[Kafka Topics]
    end
    
    S3 --> S3Events
    S3Events --> Extract
    APIGW --> Auth
    Auth --> SF
    SF --> Extract
    EB --> Extract
    EB --> Validate
    EB --> Transform
    EB --> Load
    Extract --> EB
    Validate --> EB
    Transform --> EB
    Load --> DDB
    Load --> S3Proc
    Load --> Kafka
    S3Proc --> Glue
    Glue --> Athena
    S3Proc --> GlueJob
```

### ETL Pipeline Flow

```mermaid
sequenceDiagram
    participant S3 as S3 Bucket
    participant Extract as Extract Lambda
    participant EB as EventBridge
    participant Validate as Validate Lambda
    participant Transform as Transform Lambda
    participant Load as Load Lambda
    participant DDB as DynamoDB
    participant Kafka as Kafka Topic
    
    S3->>Extract: S3 Event (Object Created)
    Extract->>Extract: Read CSV/JSON
    Extract->>EB: Publish "Extraction Completed"
    EB->>Validate: Trigger Validation
    Validate->>Validate: Schema & Quality Checks
    Validate->>EB: Publish "Validation Completed"
    EB->>Transform: Trigger Transformation
    Transform->>Transform: Apply Business Rules
    Transform->>EB: Publish "Transformation Completed"
    EB->>Load: Trigger Load
    Load->>DDB: Batch Write Items
    Load->>S3: Write JSON (Archive)
    Load->>Kafka: Publish Response
    Load->>EB: Publish "Load Completed"
```

## Components and Interfaces

### 1. Lambda Layers (Shared Dependencies)

The system provides 17 Lambda layers for code reusability:

#### Core Data Processing Layers
1. **pandas-numpy-layer**: Data manipulation libraries (pandas, numpy)
2. **boto3-aws-sdk-layer**: AWS SDK and utilities
3. **requests-http-layer**: HTTP client libraries (requests, urllib3)

#### Database and Storage Layers
4. **database-connectors-layer**: Database drivers (psycopg2, pymysql, pymongo)
5. **data-serialization-layer**: Format handlers (avro, parquet, pyarrow)

#### Validation and Quality Layers
6. **data-validation-layer**: Schema validation (pydantic, jsonschema, cerberus)

#### Utility Layers
7. **etl-utilities-layer**: Common ETL functions (data cleaning, type conversion)
8. **api-utilities-layer**: API helpers (pagination, rate limiting, retry logic)
9. **event-handling-layer**: Event parsing and routing utilities
10. **logging-monitoring-layer**: Structured logging and metrics emission
11. **auth-authz-layer**: Authentication and authorization utilities
12. **config-management-layer**: Configuration loading from Parameter Store
13. **error-retry-layer**: Error handling, exponential backoff, circuit breakers
14. **encryption-security-layer**: Encryption utilities, secret management
15. **testing-mocking-layer**: Test fixtures and mocks for local development

#### Integration Layers
16. **kafka-client-layer**: Kafka producers and consumers (kafka-python, confluent-kafka)
17. **glue-utilities-layer**: AWS Glue helpers and PyGlue

**Layer Interface Pattern**:
```python
# Each layer exposes a consistent interface
from layer_name import initialize, get_client, execute

# Initialize with configuration
initialize(config: dict) -> None

# Get configured client/utility
get_client() -> Client

# Execute primary operation
execute(input: dict) -> dict
```


### 2. Extract Layer

**Purpose**: Read data from various sources and emit extraction events

**Lambda Functions**:
- `sales-csv-extractor`: Reads CSV files from S3
- `api-extractor`: Pulls data from REST APIs with pagination
- `database-extractor`: Queries relational databases

**Interface**:
```python
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    """
    Input Event:
        - S3 event notification, or
        - EventBridge scheduled event, or
        - API Gateway request
    
    Output Event (published to EventBridge):
        {
            "source": "etl.extraction",
            "detail-type": "Extraction Completed",
            "detail": {
                "workflow_id": str,
                "source_type": "s3" | "api" | "database",
                "source_uri": str,
                "record_count": int,
                "data_location": str,  # S3 URI or inline data
                "extraction_timestamp": str,
                "metadata": dict
            }
        }
    
    Error Handling:
        - Retries: 3 attempts with exponential backoff
        - On failure: Send to DLQ and publish error event
    """
```

**Key Features**:
- Supports multiple data formats (CSV, JSON, Parquet)
- Handles pagination for API sources
- Connection pooling for database sources
- Automatic retry with exponential backoff
- Emits CloudWatch metrics (records extracted, duration)

### 3. Validate Layer

**Purpose**: Ensure data quality and schema compliance

**Lambda Functions**:
- `sales-validator`: Validates sales data schema and business rules
- `generic-validator`: Configurable validation for any schema

**Interface**:
```python
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    """
    Input Event (from EventBridge):
        {
            "source": "etl.extraction",
            "detail-type": "Extraction Completed",
            "detail": {
                "workflow_id": str,
                "data_location": str,
                "schema_name": str
            }
        }
    
    Output Event (published to EventBridge):
        {
            "source": "etl.validation",
            "detail-type": "Validation Completed",
            "detail": {
                "workflow_id": str,
                "valid_record_count": int,
                "invalid_record_count": int,
                "validation_errors": list[dict],
                "data_location": str,
                "validation_timestamp": str
            }
        }
    
    Validation Rules:
        - Schema compliance (required fields, data types)
        - Business rules (value ranges, relationships)
        - Data quality (null checks, format validation)
    """
```

**Validation Engine**:
- Uses Pydantic models for schema validation
- Configurable validation rules from Parameter Store
- Separates valid and invalid records
- Invalid records sent to DLQ with error details

### 4. Transform Layer

**Purpose**: Apply business logic and data transformations

**Lambda Functions**:
- `sales-transformer`: Transforms sales data (currency conversion, aggregation)
- `generic-transformer`: Configurable transformation pipeline

**Interface**:
```python
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    """
    Input Event (from EventBridge):
        {
            "source": "etl.validation",
            "detail-type": "Validation Completed",
            "detail": {
                "workflow_id": str,
                "data_location": str,
                "transformation_rules": list[str]
            }
        }
    
    Output Event (published to EventBridge):
        {
            "source": "etl.transformation",
            "detail-type": "Transformation Completed",
            "detail": {
                "workflow_id": str,
                "transformed_record_count": int,
                "data_location": str,
                "transformation_timestamp": str,
                "transformations_applied": list[str]
            }
        }
    
    Transformation Types:
        - Field mapping and renaming
        - Data type conversion
        - Calculated fields
        - Aggregation and grouping
        - Enrichment from external sources
    """
```

**Transformation Pipeline**:
- Chain of transformation functions
- Each transformation is idempotent
- Supports custom Python transformation functions
- Maintains data lineage metadata

### 5. Load Layer

**Purpose**: Write transformed data to destination systems

**Lambda Functions**:
- `sales-dynamodb-loader`: Loads data to DynamoDB with GSI support
- `s3-loader`: Writes partitioned data to S3
- `athena-loader`: Registers data in Glue Catalog for Athena queries

**Interface**:
```python
def lambda_handler(event: dict, context: LambdaContext) -> dict:
    """
    Input Event (from EventBridge):
        {
            "source": "etl.transformation",
            "detail-type": "Transformation Completed",
            "detail": {
                "workflow_id": str,
                "data_location": str,
                "destinations": list[str]  # ["dynamodb", "s3", "athena"]
            }
        }
    
    Output Event (published to EventBridge):
        {
            "source": "etl.load",
            "detail-type": "Load Completed",
            "detail": {
                "workflow_id": str,
                "destinations": dict[str, dict],  # destination -> metadata
                "record_count": int,
                "load_timestamp": str
            }
        }
    
    Loading Strategies:
        - DynamoDB: Batch write (25 items per batch)
        - S3: Partitioned by date (year/month/day)
        - Athena: Register partitions in Glue Catalog
        - Kafka: Publish to configured topics
    """
```

**Load Optimizations**:
- Batch operations for efficiency
- Parallel writes to multiple destinations
- Automatic partition management for S3
- Idempotency using DynamoDB idempotency table


### 6. API Gateway Layer

**Purpose**: Provide REST API for workflow management

**Endpoints**:

```
POST /workflows
  - Trigger new ETL workflow
  - Request body: { "source_uri": str, "workflow_type": str, "config": dict }
  - Response: { "workflow_id": str, "status": "initiated" }

GET /workflows/{workflow_id}
  - Get workflow status and execution details
  - Response: { "workflow_id": str, "status": str, "stages": list[dict], "metrics": dict }

GET /workflows
  - List workflows with filtering
  - Query params: status, start_date, end_date, limit
  - Response: { "workflows": list[dict], "next_token": str }

DELETE /workflows/{workflow_id}
  - Cancel running workflow
  - Response: { "workflow_id": str, "status": "cancelled" }
```

**Authentication**:
- JWT token validation via Lambda authorizer
- API key support for service-to-service calls
- IAM authorization for AWS service principals

**Rate Limiting**:
- API Gateway usage plans: 1000 requests/second per API key
- Burst limit: 2000 requests
- Returns 429 status code when exceeded

### 7. Workflow Orchestration (Step Functions)

**Purpose**: Coordinate complex multi-step ETL workflows

**State Machine Definition**:
```json
{
  "Comment": "ETL Workflow Orchestration",
  "StartAt": "Extract",
  "States": {
    "Extract": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:function:extractor",
      "Retry": [
        {
          "ErrorEquals": ["RetryableError"],
          "IntervalSeconds": 2,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        }
      ],
      "Catch": [
        {
          "ErrorEquals": ["States.ALL"],
          "Next": "HandleError"
        }
      ],
      "Next": "Validate"
    },
    "Validate": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:function:validator",
      "Next": "CheckValidation"
    },
    "CheckValidation": {
      "Type": "Choice",
      "Choices": [
        {
          "Variable": "$.valid_record_count",
          "NumericGreaterThan": 0,
          "Next": "Transform"
        }
      ],
      "Default": "NoValidRecords"
    },
    "Transform": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:function:transformer",
      "Next": "Load"
    },
    "Load": {
      "Type": "Parallel",
      "Branches": [
        {
          "StartAt": "LoadDynamoDB",
          "States": {
            "LoadDynamoDB": {
              "Type": "Task",
              "Resource": "arn:aws:lambda:...:function:dynamodb-loader",
              "End": true
            }
          }
        },
        {
          "StartAt": "LoadS3",
          "States": {
            "LoadS3": {
              "Type": "Task",
              "Resource": "arn:aws:lambda:...:function:s3-loader",
              "End": true
            }
          }
        }
      ],
      "Next": "PublishToKafka"
    },
    "PublishToKafka": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:function:kafka-publisher",
      "End": true
    },
    "HandleError": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:...:function:error-handler",
      "End": true
    },
    "NoValidRecords": {
      "Type": "Fail",
      "Error": "ValidationError",
      "Cause": "No valid records after validation"
    }
  }
}
```

### 8. Event Infrastructure

**EventBridge Event Bus**:
- Custom event bus: `etl-event-bus`
- Event patterns for routing between stages
- Archive enabled for replay capability (7 days retention)
- Dead letter queue for failed event deliveries

**SQS Queues**:
- `extraction-dlq`: Failed extraction messages (retention: 14 days)
- `validation-dlq`: Failed validation messages (retention: 14 days)
- `transformation-dlq`: Failed transformation messages (retention: 14 days)
- `load-dlq`: Failed load messages (retention: 14 days)

**SNS Topics**:
- `etl-errors`: Critical error notifications (email, SMS subscriptions)
- `etl-completions`: Workflow completion notifications

### 9. Storage Infrastructure

**DynamoDB Tables**:

1. **idempotency-table**:
   - Partition key: `idempotency_key` (string)
   - GSI: `workflow-id-index` on `workflow_id`
   - TTL: 7 days on `ttl` attribute
   - Purpose: Prevent duplicate processing
   - Billing: Pay-per-request

2. **sales-data-table**:
   - Partition key: `order_id` (string)
   - Sort key: `date_order_id` (string, format: YYYY-MM-DD#ORDER_ID)
   - GSI: `customer-name-index` on `customer_name` + `order_date`
   - GSI: `product-index` on `product` + `order_date`
   - GSI: `date-index` on `year` + `order_date`
   - Purpose: Operational queries on sales data
   - Billing: Pay-per-request
   - Point-in-time recovery: Enabled

**S3 Buckets**:

1. **raw-data-bucket**: 
   - Incoming data files
   - Versioning: Enabled
   - Encryption: KMS
   - Lifecycle: Transition to IA after 30 days

2. **processed-data-bucket**: 
   - Transformed data (partitioned by date: year/month/day)
   - Versioning: Enabled
   - Encryption: KMS
   - Lifecycle: Transition to IA after 90 days

3. **athena-results-bucket**: 
   - Athena query results
   - Encryption: KMS
   - Lifecycle: Delete after 30 days

4. **logs-bucket**: 
   - Application and access logs
   - Encryption: KMS
   - Lifecycle: Delete after 90 days

**Glue Data Catalog**:
- Database: `etl-database`
- Tables: Registered automatically by load functions
- Partitions: Managed automatically (year/month/day)
- Schema evolution: Supported via Glue crawlers

### 10. Kafka Integration

**Kafka Topics**:
- `api-responses`: API response streaming (retention: 7 days, partitions: 6)
- `etl-events`: Real-time ETL event stream (retention: 3 days, partitions: 3)
- `data-changes`: Change data capture events (retention: 7 days, partitions: 6)

**Kafka Producer Configuration**:
```python
{
    "bootstrap_servers": ["broker1:9092", "broker2:9092"],
    "acks": "all",  # Wait for all replicas
    "retries": 3,
    "compression_type": "snappy",
    "batch_size": 16384,
    "linger_ms": 10,
    "buffer_memory": 33554432,
    "max_in_flight_requests_per_connection": 5
}
```

**Message Format**:
```python
{
    "key": str,  # Partition key (e.g., workflow_id)
    "value": dict,  # JSON payload
    "headers": {
        "correlation_id": str,
        "timestamp": str,
        "source": str
    }
}
```

### 11. AWS Glue Integration

**Glue Jobs**:
- `large-dataset-processor`: Spark-based processing for datasets > 1GB
- Triggered by EventBridge when file size exceeds threshold
- Writes results to S3 and updates Glue Catalog
- Worker type: G.1X (4 vCPU, 16 GB memory)
- Max capacity: 10 DPUs

**Glue Crawlers**:
- `processed-data-crawler`: Discovers schema in processed-data-bucket
- Schedule: Daily at 2 AM UTC
- Updates Glue Catalog tables automatically
- Handles schema evolution (add columns, change types)


## Data Models

### Event Schema

All EventBridge events follow this structure:

```python
{
    "version": "0",
    "id": str,  # UUID
    "detail-type": str,  # Event type
    "source": str,  # Source service
    "account": str,
    "time": str,  # ISO 8601 timestamp
    "region": str,
    "resources": list[str],
    "detail": {
        "workflow_id": str,  # Required for all ETL events
        "correlation_id": str,  # For tracing
        "timestamp": str,
        # Stage-specific fields
    }
}
```

### Sales Data Model

```python
from pydantic import BaseModel, Field, validator
from datetime import date
from decimal import Decimal
from typing import Optional

class SalesRecord(BaseModel):
    """Sales data model."""
    
    order_id: str = Field(..., description="Unique order identifier")
    order_date: date = Field(..., description="Order date")
    customer_name: str = Field(..., min_length=1, max_length=200)
    product: str = Field(..., min_length=1, max_length=200)
    quantity: int = Field(..., gt=0, description="Quantity must be positive")
    unit_price: Decimal = Field(..., gt=0, decimal_places=2)
    total_amount: Decimal = Field(..., gt=0, decimal_places=2)
    region: str = Field(..., description="Sales region")
    
    # Computed fields
    date_order_id: str = Field(default="", description="Composite key for DynamoDB")
    year: int = Field(default=0, description="Year for partitioning")
    
    @validator('total_amount')
    def validate_total(cls, v, values):
        """Validate total_amount = quantity * unit_price."""
        if 'quantity' in values and 'unit_price' in values:
            expected = values['quantity'] * values['unit_price']
            if abs(v - expected) > Decimal('0.01'):
                raise ValueError(f'total_amount {v} does not match quantity * unit_price {expected}')
        return v
    
    def __init__(self, **data):
        super().__init__(**data)
        self.date_order_id = f"{self.order_date.isoformat()}#{self.order_id}"
        self.year = self.order_date.year
    
    class Config:
        json_encoders = {
            Decimal: str,
            date: lambda v: v.isoformat()
        }
```

### Workflow State Model

```python
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime

class WorkflowStatus(str, Enum):
    INITIATED = "initiated"
    EXTRACTING = "extracting"
    VALIDATING = "validating"
    TRANSFORMING = "transforming"
    LOADING = "loading"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class StageExecution(BaseModel):
    """Individual stage execution details."""
    stage: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    metadata: Dict[str, Any] = {}
    error: Optional[str] = None

class WorkflowState(BaseModel):
    """Workflow execution state."""
    
    workflow_id: str
    status: WorkflowStatus
    source_uri: str
    workflow_type: str
    initiated_at: datetime
    completed_at: Optional[datetime] = None
    
    stages: List[StageExecution] = []
    metrics: Dict[str, Any] = {}
    error: Optional[Dict[str, str]] = None
    
    def add_stage(self, stage_name: str, status: str, metadata: dict):
        """Add stage execution details."""
        self.stages.append(StageExecution(
            stage=stage_name,
            status=status,
            started_at=datetime.utcnow(),
            metadata=metadata
        ))
    
    def complete_stage(self, stage_name: str, status: str, metadata: dict = None):
        """Mark stage as completed."""
        for stage in reversed(self.stages):
            if stage.stage == stage_name and stage.completed_at is None:
                stage.completed_at = datetime.utcnow()
                stage.status = status
                stage.duration_ms = int((stage.completed_at - stage.started_at).total_seconds() * 1000)
                if metadata:
                    stage.metadata.update(metadata)
                break
```

### Idempotency Record Model

```python
import hashlib
import json
from datetime import datetime, timedelta

class IdempotencyRecord(BaseModel):
    """Idempotency tracking record."""
    
    idempotency_key: str  # Hash of input event
    workflow_id: str
    result: dict  # Cached result
    created_at: datetime
    ttl: int  # Unix timestamp for DynamoDB TTL
    
    @staticmethod
    def generate_key(event: dict) -> str:
        """Generate idempotency key from event.
        
        Args:
            event: Input event dictionary
            
        Returns:
            SHA-256 hash of the event
        """
        # Remove non-deterministic fields
        event_copy = event.copy()
        event_copy.pop('timestamp', None)
        event_copy.pop('correlation_id', None)
        
        # Sort keys for consistent hashing
        event_str = json.dumps(event_copy, sort_keys=True)
        return hashlib.sha256(event_str.encode()).hexdigest()
    
    @staticmethod
    def create(event: dict, workflow_id: str, result: dict, ttl_days: int = 7) -> 'IdempotencyRecord':
        """Create new idempotency record.
        
        Args:
            event: Input event
            workflow_id: Workflow identifier
            result: Result to cache
            ttl_days: Days until record expires
            
        Returns:
            IdempotencyRecord instance
        """
        now = datetime.utcnow()
        ttl = int((now + timedelta(days=ttl_days)).timestamp())
        
        return IdempotencyRecord(
            idempotency_key=IdempotencyRecord.generate_key(event),
            workflow_id=workflow_id,
            result=result,
            created_at=now,
            ttl=ttl
        )
```

### Configuration Model

```python
class ETLConfig(BaseModel):
    """ETL workflow configuration."""
    
    workflow_type: str
    source_config: Dict[str, Any]
    validation_rules: List[str]
    transformation_rules: List[str]
    destination_config: Dict[str, Any]
    
    # Retry configuration
    max_retries: int = 3
    retry_backoff_base: float = 2.0
    retry_initial_interval: int = 2
    
    # Timeout configuration
    extraction_timeout: int = 300
    validation_timeout: int = 180
    transformation_timeout: int = 300
    load_timeout: int = 300
    
    # Batch configuration
    batch_size: int = 100
    max_batch_size: int = 1000
    
    # Feature flags
    enable_kafka_publishing: bool = True
    enable_athena_registration: bool = True
    enable_glue_catalog: bool = True
```

### Error Model

```python
class ETLError(BaseModel):
    """Standardized error model."""
    
    error_code: str
    error_message: str
    error_type: str  # "validation", "transformation", "load", "system"
    workflow_id: str
    stage: str
    timestamp: datetime
    stack_trace: Optional[str] = None
    context: Dict[str, Any] = {}
    
    def to_dlq_message(self) -> dict:
        """Convert to DLQ message format."""
        return {
            "error": {
                "code": self.error_code,
                "message": self.error_message,
                "type": self.error_type,
                "stage": self.stage
            },
            "workflow_id": self.workflow_id,
            "timestamp": self.timestamp.isoformat(),
            "context": self.context
        }
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Event-Driven Architecture Properties

**Property 1: S3 Event Triggering**
*For any* S3 object creation event in the raw-data bucket, the extraction Lambda function should be invoked with the correct S3 object metadata.
**Validates: Requirements 1.1**

**Property 2: EventBridge Routing Correctness**
*For any* event published to the EventBridge event bus, if the event matches a configured event pattern, it should be routed to all Lambda functions subscribed to that pattern.
**Validates: Requirements 1.2**

**Property 3: SNS Fan-Out Completeness**
*For any* notification published to an SNS topic, all subscribed Lambda functions should receive the notification.
**Validates: Requirements 1.4**

### API Gateway Properties

**Property 4: Workflow Initiation**
*For any* valid POST request to /workflows with required fields (source_uri, workflow_type), a new workflow should be created and a workflow_id returned.
**Validates: Requirements 2.1**

**Property 5: Workflow Status Retrieval**
*For any* existing workflow_id, a GET request to /workflows/{workflow_id} should return the current workflow state including status, stages, and metrics.
**Validates: Requirements 2.2**

**Property 6: Invalid Request Rejection**
*For any* API request with invalid payload (missing required fields, invalid types, malformed JSON), the API Gateway should return a 400 status code with a descriptive error message.
**Validates: Requirements 2.3**

**Property 7: Authentication Validation**
*For any* API request, if valid authentication credentials (JWT token or API key) are provided, the request should be authorized and processed; if invalid or missing, a 401 status code should be returned.
**Validates: Requirements 2.4, 12.1, 12.2**

**Property 8: Authorization Enforcement**
*For any* API request from an authenticated user, if the user lacks permissions for the requested operation, a 403 status code should be returned.
**Validates: Requirements 12.3**

### Extraction Properties

**Property 9: S3 Data Extraction**
*For any* S3 object in a supported format (CSV, JSON, Parquet), the extraction Lambda should successfully read the object and emit an "Extraction Completed" event with record count and data location.
**Validates: Requirements 3.1**

**Property 10: Database Query Execution**
*For any* database extraction request with valid connection parameters, the extraction Lambda should execute the query and return results.
**Validates: Requirements 3.2**

**Property 11: API Pagination Handling**
*For any* paginated API response, the extraction Lambda should retrieve all pages until no next page token is available.
**Validates: Requirements 3.3**

**Property 12: Retry with Exponential Backoff**
*For any* retryable error (connection timeout, throttling, transient failure) in extraction, validation, transformation, or load stages, the system should retry up to 3 times with exponential backoff (base 2.0, starting at 2 seconds).
**Validates: Requirements 3.4, 5.5, 8.1, 18.3**

### Validation Properties

**Property 13: Schema Validation**
*For any* data record entering the validation stage, the record should be validated against the defined Pydantic schema, and validation results (pass/fail) should be recorded.
**Validates: Requirements 4.1, 9.1**

**Property 14: DLQ Routing for Invalid Data**
*For any* data record that fails validation or encounters an unrecoverable error, the record should be sent to the appropriate Dead Letter Queue with full error context (error message, stack trace, input data).
**Validates: Requirements 4.2, 8.2**

**Property 15: Null Value Rejection**
*For any* data record with null values in required fields, the validation engine should reject the record and include it in the invalid_record_count.
**Validates: Requirements 9.2**

**Property 16: Range Validation**
*For any* data record with numeric values, if a value falls outside the acceptable range defined in the schema, the record should be flagged for review.
**Validates: Requirements 9.3**

**Property 17: Validation Timestamp Attachment**
*For any* data record that passes validation, a validation_timestamp field should be added to the record.
**Validates: Requirements 9.4**

### Transformation Properties

**Property 18: Transformation Application**
*For any* valid data record and configured transformation rules, all transformation rules should be applied in order, and the result should match the expected output schema.
**Validates: Requirements 4.3**

**Property 19: Transformation Error Handling**
*For any* transformation error (division by zero, type conversion failure, missing enrichment data), the error context should be captured and error handling should be triggered (retry or DLQ routing).
**Validates: Requirements 4.5**

### Load Properties

**Property 20: Multi-Destination Loading**
*For any* transformed data and list of configured destinations, the data should be successfully written to all destinations, and the load completion event should include metadata for each destination.
**Validates: Requirements 5.1**

**Property 21: S3 Partitioned Loading**
*For any* data loaded to S3, the files should be organized in year/month/day partitions based on the record's date field, and written in JSON format.
**Validates: Requirements 5.2, 19.1, 19.2**

**Property 22: DynamoDB Batch Writing**
*For any* data loaded to DynamoDB, records should be written in batches of up to 25 items, and all batches should complete successfully or be retried.
**Validates: Requirements 5.4**

**Property 23: Glue Catalog Registration**
*For any* data loaded to S3 for Athena querying, the table schema and partition information should be registered in the Glue Catalog.
**Validates: Requirements 5.3, 16.2, 19.3**

**Property 24: Athena Queryability**
*For any* data registered in the Glue Catalog, the data should be immediately queryable via Athena SQL queries.
**Validates: Requirements 17.1, 19.4**

**Property 25: Event Emission Completeness**
*For any* completed ETL stage (extraction, validation, transformation, load), an event should be emitted to EventBridge containing the workflow_id, stage name, status, timestamp, and stage-specific metadata (record counts, data locations, etc.).
**Validates: Requirements 3.5, 4.4, 5.6, 7.5, 19.5**

### Workflow Orchestration Properties

**Property 26: State Machine Creation**
*For any* workflow initiation request, a Step Functions state machine execution should be created with a unique execution ARN.
**Validates: Requirements 7.1**

**Property 27: State Transition Correctness**
*For any* successful completion of a workflow step, the state machine should transition to the next step as defined in the state machine definition.
**Validates: Requirements 7.2**

**Property 28: Error Handling Strategy Execution**
*For any* workflow step failure, the configured error handling strategy (retry, catch, fail) should be executed according to the state machine definition.
**Validates: Requirements 7.3**

**Property 29: Workflow Pause for Approval**
*For any* workflow step requiring human approval, the state machine should pause execution and wait for approval before proceeding.
**Validates: Requirements 7.4**

### Error Handling Properties

**Property 30: Critical Error Notification**
*For any* critical error (data loss, security breach, system failure), an SNS notification should be sent to the etl-errors topic with full error details.
**Validates: Requirements 8.4**

**Property 31: Error Logging Completeness**
*For any* error occurring in any Lambda function, a structured log entry should be created containing error code, error message, error type, workflow_id, stage, timestamp, stack trace, and context.
**Validates: Requirements 8.3, 10.5**

**Property 32: DLQ Message Reprocessing**
*For any* message in a Dead Letter Queue, when reprocessing is triggered, the system should attempt to process the message with updated configuration.
**Validates: Requirements 8.5**

### Configuration Management Properties

**Property 33: Configuration Loading**
*For any* Lambda function invocation, configuration should be loaded from AWS Systems Manager Parameter Store at startup, and new invocations should use the latest configuration values.
**Validates: Requirements 11.1, 11.2**

**Property 34: Sensitive Data Encryption**
*For any* sensitive configuration value (database passwords, API keys, encryption keys), the value should be encrypted using AWS KMS before storage.
**Validates: Requirements 11.3, 20.3**

**Property 35: Default Configuration Fallback**
*For any* missing configuration parameter, the system should use a predefined default value and log a warning message.
**Validates: Requirements 11.4**

**Property 36: Configuration Validation**
*For any* Lambda function invocation, if configuration validation fails (invalid types, missing required fields, constraint violations), the function should not execute and should return an error.
**Validates: Requirements 11.5**

### Authentication and Authorization Properties

**Property 37: Secrets Manager Credential Retrieval**
*For any* external service access (database, API, Kafka), credentials should be retrieved from AWS Secrets Manager, not hardcoded or stored in environment variables.
**Validates: Requirements 12.5**

### Data Serialization Properties

**Property 38: JSON Round-Trip Consistency**
*For any* valid data record, serializing to JSON and then deserializing should produce an equivalent record (with appropriate type conversions for Decimal and date types).
**Validates: Requirements 13.1, 20.2**

**Property 39: CSV Parsing with Delimiters**
*For any* CSV file with a specified delimiter and header configuration, the parser should correctly parse all rows into records matching the expected schema.
**Validates: Requirements 13.2**

**Property 40: Parquet Round-Trip Consistency**
*For any* valid data record, writing to Parquet format and then reading should produce an equivalent record.
**Validates: Requirements 13.3**

**Property 41: Format-Specific Serialization**
*For any* data write operation with a specified format (JSON, CSV, Parquet), the data should be serialized in that format.
**Validates: Requirements 13.4**

**Property 42: Unsupported Format Error**
*For any* data operation with an unsupported format, the system should return a descriptive error message indicating the unsupported format and listing supported formats.
**Validates: Requirements 13.5**

### Idempotency Properties

**Property 43: Idempotency Key Generation**
*For any* event, an idempotency key should be generated as a SHA-256 hash of the event (excluding non-deterministic fields like timestamp and correlation_id).
**Validates: Requirements 14.1**

**Property 44: Duplicate Event Handling**
*For any* event with an idempotency key that has been processed before (exists in idempotency table), the system should skip processing and return the cached result from the idempotency table.
**Validates: Requirements 14.2**

**Property 45: Idempotency TTL Setting**
*For any* idempotency record stored in DynamoDB, a TTL value should be set to 7 days from creation time for automatic cleanup.
**Validates: Requirements 14.3**

**Property 46: Idempotency Check Failure Handling**
*For any* idempotency check failure (DynamoDB unavailable, timeout), the system should log the error and proceed with processing (fail open).
**Validates: Requirements 14.4**

**Property 47: Result Caching**
*For any* successfully completed processing, the result should be stored in the idempotency table with the idempotency key for future duplicate detection.
**Validates: Requirements 14.5**

### AWS Glue Integration Properties

**Property 48: Glue Job Triggering for Large Datasets**
*For any* dataset exceeding 1GB in size, an AWS Glue job should be triggered instead of Lambda processing.
**Validates: Requirements 16.1**

**Property 49: Glue Job Completion Handling**
*For any* Glue job completion event, the workflow state should be updated with the job status and output location.
**Validates: Requirements 16.3**

**Property 50: Glue Catalog Metadata Retrieval**
*For any* metadata query, schema information should be retrieved from the Glue Catalog.
**Validates: Requirements 16.4**

**Property 51: Glue Job Failure Retry**
*For any* Glue job failure, error logs should be captured and retry logic should be triggered.
**Validates: Requirements 16.5**

### Athena Data Warehouse Properties

**Property 52: Athena Table Creation**
*For any* new Athena table creation, the table schema should be defined using the Glue Catalog.
**Validates: Requirements 17.2**

**Property 53: Athena Query Result Storage**
*For any* Athena query execution, results should be stored in the designated athena-results S3 bucket.
**Validates: Requirements 17.3**

**Property 54: Partition Registration**
*For any* partitioned data loaded to S3, partition information should be registered in the Glue Catalog for query optimization.
**Validates: Requirements 17.4**

### Kafka Integration Properties

**Property 55: Kafka Message Publishing**
*For any* API response or ETL completion event, the message should be published to the configured Kafka topic with required metadata (timestamp, correlation_id, source).
**Validates: Requirements 18.1, 18.2, 20.1**

**Property 56: Kafka Batch Publishing**
*For any* set of multiple API responses ready simultaneously, the Kafka producer should batch them into a single publish operation for efficiency.
**Validates: Requirements 18.4**

**Property 57: Kafka Buffering on Unavailability**
*For any* Kafka topic unavailability, messages should be buffered temporarily in memory and retried when the topic becomes available.
**Validates: Requirements 18.5**


## Error Handling

### Error Classification

Errors are classified into four categories:

1. **Retryable Errors**: Transient failures that may succeed on retry
   - Connection timeouts
   - Throttling errors (429, 503)
   - Temporary service unavailability
   - Network errors

2. **Non-Retryable Errors**: Permanent failures that won't succeed on retry
   - Invalid input data (400)
   - Authentication failures (401)
   - Authorization failures (403)
   - Resource not found (404)
   - Schema validation failures

3. **Critical Errors**: Errors requiring immediate attention
   - Data loss
   - Security breaches
   - System failures
   - Corruption detected

4. **Business Logic Errors**: Expected error conditions
   - No valid records after validation
   - Duplicate processing detected (idempotency)
   - Business rule violations

### Error Handling Strategy

```python
def handle_error(error: Exception, context: dict) -> ErrorResponse:
    """Centralized error handling logic.
    
    Args:
        error: The exception that occurred
        context: Error context (workflow_id, stage, input_data)
        
    Returns:
        ErrorResponse with appropriate action
    """
    error_type = classify_error(error)
    
    if error_type == ErrorType.RETRYABLE:
        if context['retry_count'] < MAX_RETRIES:
            return ErrorResponse(
                action=ErrorAction.RETRY,
                delay=calculate_backoff(context['retry_count']),
                message=f"Retrying after {delay}s"
            )
        else:
            return ErrorResponse(
                action=ErrorAction.SEND_TO_DLQ,
                message="Max retries exhausted"
            )
    
    elif error_type == ErrorType.NON_RETRYABLE:
        return ErrorResponse(
            action=ErrorAction.SEND_TO_DLQ,
            message="Non-retryable error"
        )
    
    elif error_type == ErrorType.CRITICAL:
        send_sns_notification(error, context)
        return ErrorResponse(
            action=ErrorAction.FAIL_WORKFLOW,
            message="Critical error - workflow failed"
        )
    
    elif error_type == ErrorType.BUSINESS_LOGIC:
        return ErrorResponse(
            action=ErrorAction.LOG_AND_CONTINUE,
            message="Business logic error handled"
        )
```

### Retry Configuration

```python
RETRY_CONFIG = {
    "max_retries": 3,
    "backoff_base": 2.0,
    "initial_interval": 2,  # seconds
    "max_interval": 60,  # seconds
    "jitter": True  # Add randomness to prevent thundering herd
}

def calculate_backoff(retry_count: int) -> int:
    """Calculate exponential backoff with jitter.
    
    Args:
        retry_count: Current retry attempt (0-indexed)
        
    Returns:
        Delay in seconds
    """
    delay = min(
        RETRY_CONFIG["initial_interval"] * (RETRY_CONFIG["backoff_base"] ** retry_count),
        RETRY_CONFIG["max_interval"]
    )
    
    if RETRY_CONFIG["jitter"]:
        import random
        delay = delay * (0.5 + random.random())  # 50-150% of calculated delay
    
    return int(delay)
```

### Dead Letter Queue Processing

```python
def process_dlq_message(message: dict) -> dict:
    """Process message from Dead Letter Queue.
    
    Args:
        message: DLQ message with error context
        
    Returns:
        Processing result
    """
    # Load updated configuration
    config = load_config()
    
    # Check if error condition has been fixed
    if is_error_condition_fixed(message['error'], config):
        # Retry processing with updated config
        return reprocess_message(message['original_event'], config)
    else:
        # Log for manual intervention
        logger.error(f"DLQ message still failing: {message}")
        return {"status": "manual_intervention_required"}
```

### Error Logging Format

All errors are logged in structured JSON format:

```json
{
  "timestamp": "2024-01-15T10:30:45.123Z",
  "level": "ERROR",
  "workflow_id": "wf-123456",
  "stage": "transformation",
  "error_code": "TRANSFORM_001",
  "error_message": "Failed to convert currency",
  "error_type": "transformation",
  "stack_trace": "...",
  "context": {
    "input_record": {...},
    "transformation_rule": "convert_currency",
    "retry_count": 2
  },
  "correlation_id": "corr-789012"
}
```

### Circuit Breaker Pattern

For external service calls, implement circuit breaker to prevent cascading failures:

```python
class CircuitBreaker:
    """Circuit breaker for external service calls."""
    
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        if self.state == "OPEN":
            if time.time() - self.last_failure_time > self.timeout:
                self.state = "HALF_OPEN"
            else:
                raise CircuitBreakerOpenError("Circuit breaker is OPEN")
        
        try:
            result = func(*args, **kwargs)
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
            
            raise e
```

## Testing Strategy

### Dual Testing Approach

The system uses both unit tests and property-based tests for comprehensive coverage:

- **Unit Tests**: Verify specific examples, edge cases, and error conditions
- **Property Tests**: Verify universal properties across all inputs

Both testing approaches are complementary and necessary. Unit tests catch concrete bugs in specific scenarios, while property tests verify general correctness across a wide range of inputs.

### Property-Based Testing

**Framework**: Hypothesis (Python)

**Configuration**:
```python
from hypothesis import given, settings, strategies as st

# Configure Hypothesis for thorough testing
settings.register_profile("ci", max_examples=100, deadline=None)
settings.register_profile("dev", max_examples=20, deadline=None)
settings.load_profile("ci")  # Use CI profile by default
```

**Test Structure**:
```python
@given(st.from_type(SalesRecord))
@settings(max_examples=100)
def test_property_N_description(sales_record):
    """
    Feature: event-driven-etl-api
    Property 38: JSON Round-Trip Consistency
    
    For any valid data record, serializing to JSON and then 
    deserializing should produce an equivalent record.
    """
    # Serialize to JSON
    json_str = sales_record.json()
    
    # Deserialize from JSON
    deserialized = SalesRecord.parse_raw(json_str)
    
    # Assert equivalence
    assert deserialized == sales_record
```

**Custom Strategies**:
```python
# Strategy for generating valid sales records
@st.composite
def sales_record_strategy(draw):
    """Generate valid SalesRecord instances."""
    order_date = draw(st.dates(min_value=date(2020, 1, 1)))
    quantity = draw(st.integers(min_value=1, max_value=1000))
    unit_price = draw(st.decimals(min_value=Decimal("0.01"), max_value=Decimal("10000.00"), places=2))
    
    return SalesRecord(
        order_id=draw(st.uuids()).hex,
        order_date=order_date,
        customer_name=draw(st.text(min_size=1, max_size=200, alphabet=st.characters(blacklist_categories=('Cs',)))),
        product=draw(st.text(min_size=1, max_size=200)),
        quantity=quantity,
        unit_price=unit_price,
        total_amount=quantity * unit_price,
        region=draw(st.sampled_from(["North", "South", "East", "West"]))
    )

# Strategy for generating invalid sales records (for error testing)
@st.composite
def invalid_sales_record_strategy(draw):
    """Generate invalid SalesRecord data for error testing."""
    return {
        "order_id": draw(st.one_of(st.none(), st.text(max_size=0))),
        "order_date": draw(st.one_of(st.none(), st.text())),
        "quantity": draw(st.integers(max_value=0)),  # Invalid: must be positive
        "unit_price": draw(st.decimals(max_value=Decimal("0"))),  # Invalid: must be positive
    }
```

### Unit Testing

**Framework**: pytest

**Test Organization**:
```
tests/
├── unit/
│   ├── test_extraction.py
│   ├── test_validation.py
│   ├── test_transformation.py
│   ├── test_load.py
│   └── test_utils.py
├── integration/
│   ├── test_etl_pipeline.py
│   ├── test_api_gateway.py
│   └── test_step_functions.py
├── property/
│   ├── test_properties_extraction.py
│   ├── test_properties_validation.py
│   ├── test_properties_transformation.py
│   └── test_properties_load.py
└── conftest.py
```

**Unit Test Examples**:
```python
def test_extract_csv_from_s3():
    """Test CSV extraction from S3 - specific example."""
    # Arrange
    s3_client = boto3.client('s3')
    bucket = "test-bucket"
    key = "test-data.csv"
    
    # Act
    result = extract_csv_from_s3(bucket, key)
    
    # Assert
    assert result['record_count'] == 100
    assert result['status'] == 'success'

def test_validation_rejects_null_required_fields():
    """Test validation rejects records with null required fields - edge case."""
    # Arrange
    invalid_record = {
        "order_id": None,  # Required field
        "order_date": "2024-01-15",
        "customer_name": "Test Customer"
    }
    
    # Act
    result = validate_record(invalid_record, SalesRecord)
    
    # Assert
    assert result['valid'] == False
    assert 'order_id' in result['errors']

def test_transformation_handles_missing_enrichment_data():
    """Test transformation error handling - error condition."""
    # Arrange
    record = {"order_id": "123", "product": "Widget"}
    enrichment_service = Mock(side_effect=ConnectionError())
    
    # Act & Assert
    with pytest.raises(TransformationError) as exc_info:
        transform_with_enrichment(record, enrichment_service)
    
    assert exc_info.value.error_code == "ENRICHMENT_FAILED"
```

### Integration Testing

**Approach**: Test complete ETL pipeline end-to-end using LocalStack for AWS services

```python
@pytest.mark.integration
def test_complete_etl_pipeline():
    """Test complete ETL pipeline from S3 upload to DynamoDB load."""
    # Arrange
    s3_client = boto3.client('s3', endpoint_url='http://localhost:4566')
    dynamodb_client = boto3.client('dynamodb', endpoint_url='http://localhost:4566')
    
    # Upload test data to S3
    s3_client.put_object(
        Bucket='raw-data-bucket',
        Key='sales_data.csv',
        Body=generate_test_csv()
    )
    
    # Act - trigger pipeline
    trigger_etl_pipeline('s3://raw-data-bucket/sales_data.csv')
    
    # Wait for completion
    wait_for_workflow_completion(timeout=60)
    
    # Assert - verify data in DynamoDB
    response = dynamodb_client.scan(TableName='sales-data-table')
    assert response['Count'] > 0
    assert all(item['order_id'] for item in response['Items'])
```

### Performance Testing

**Approach**: Test system behavior under load

```python
@pytest.mark.performance
def test_concurrent_workflow_processing():
    """Test system handles concurrent workflows."""
    import concurrent.futures
    
    # Arrange
    num_workflows = 100
    
    # Act
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [
            executor.submit(trigger_workflow, f"workflow-{i}")
            for i in range(num_workflows)
        ]
        results = [f.result() for f in futures]
    
    # Assert
    assert len(results) == num_workflows
    assert all(r['status'] == 'success' for r in results)
```

### Test Coverage Requirements

- **Unit Test Coverage**: Minimum 80% code coverage
- **Property Test Coverage**: All 57 correctness properties must have corresponding property tests
- **Integration Test Coverage**: All critical paths (happy path + major error scenarios)
- **Performance Test Coverage**: Key performance indicators (throughput, latency, concurrency)

### Continuous Integration

All tests run automatically on:
- Pull request creation
- Commit to main branch
- Scheduled nightly runs (full test suite including performance tests)

**CI Pipeline**:
```yaml
test:
  stage: test
  script:
    - pytest tests/unit --cov=lambda_functions --cov-report=xml
    - pytest tests/property --hypothesis-profile=ci
    - pytest tests/integration -m integration
  coverage: '/TOTAL.*\s+(\d+%)$/'
```

### Test Data Management

**Approach**: Use factories and fixtures for test data generation

```python
# conftest.py
@pytest.fixture
def sample_sales_record():
    """Fixture providing a valid sales record."""
    return SalesRecord(
        order_id="ORD-001",
        order_date=date(2024, 1, 15),
        customer_name="Test Customer",
        product="Widget",
        quantity=10,
        unit_price=Decimal("99.99"),
        total_amount=Decimal("999.90"),
        region="North"
    )

@pytest.fixture
def mock_s3_client():
    """Fixture providing a mocked S3 client."""
    with mock_aws():
        s3 = boto3.client('s3', region_name='us-east-1')
        s3.create_bucket(Bucket='test-bucket')
        yield s3
```

