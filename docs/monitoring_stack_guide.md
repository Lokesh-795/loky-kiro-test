# Monitoring Stack Guide

## Overview

The monitoring stack provides comprehensive CloudWatch dashboards and alarms for the ETL system. It monitors Lambda functions, SQS queues, Dead Letter Queues, and SNS topics.

## Components

### CloudWatch Dashboards

The monitoring stack creates four dashboards:

#### 1. Overview Dashboard (`ETL-Overview-{environment}`)
- **Lambda Invocations**: Total invocations for all Lambda functions
- **Lambda Errors**: Total errors for all Lambda functions
- **Queue Depth**: Number of messages in each SQS queue
- **DLQ Depth**: Number of messages in each Dead Letter Queue

#### 2. Performance Dashboard (`ETL-Performance-{environment}`)
- **Lambda Duration**: Average and maximum execution time for each function
- **Lambda Concurrent Executions**: Number of concurrent executions
- **Queue Message Age**: Age of oldest message in each queue
- **Lambda Throttles**: Number of throttled invocations

#### 3. Error Dashboard (`ETL-Error-{environment}`)
- **Lambda Errors**: Error count for each function
- **Lambda Invocations**: Invocation count for context
- **DLQ Messages**: Messages sent to Dead Letter Queues
- **SNS Notifications**: Error notifications published to SNS topics

#### 4. Cost Dashboard (`ETL-Cost-{environment}`)
- **Lambda Invocations**: Total invocations (cost driver)
- **Lambda Duration**: Total execution time (cost driver)
- **Queue Messages**: Messages processed through queues
- **SNS Notifications**: Notifications sent (cost driver)

### CloudWatch Alarms

The monitoring stack creates the following alarms:

#### Lambda Function Alarms (per function)
1. **Error Alarm**: Triggers when more than 5 errors occur in 5 minutes
   - Threshold: 5 errors
   - Evaluation periods: 2
   - Period: 5 minutes

2. **Duration Alarm**: Triggers when average duration exceeds 80% of timeout
   - Threshold: 80% of configured timeout
   - Evaluation periods: 2
   - Period: 5 minutes

3. **Throttle Alarm**: Triggers when any throttles are detected
   - Threshold: 1 throttle
   - Evaluation periods: 1
   - Period: 5 minutes

#### SQS Queue Alarms (per queue)
1. **Queue Age Alarm**: Triggers when messages are older than 5 minutes
   - Threshold: 300 seconds
   - Evaluation periods: 2
   - Period: 5 minutes

#### Dead Letter Queue Alarms (per DLQ)
1. **DLQ Depth Alarm**: Triggers when any message appears in DLQ
   - Threshold: 1 message
   - Evaluation periods: 1
   - Period: 1 minute
   - **Critical**: Requires immediate investigation

### Alarm Actions

All alarms send notifications to the `etl-alarms-{environment}` SNS topic. You can subscribe to this topic to receive:
- Email notifications
- SMS notifications
- Lambda function triggers
- Integration with incident management systems

### X-Ray Tracing

X-Ray tracing is enabled for all Lambda functions to provide:
- End-to-end request tracing
- Service map visualization
- Performance bottleneck identification
- Error and exception tracking

## Deployment

The monitoring stack is automatically deployed when you deploy the CDK application:

```bash
cd infrastructure
cdk deploy ETL-Monitoring-dev
```

## Accessing Dashboards

1. Open the AWS CloudWatch console
2. Navigate to "Dashboards" in the left menu
3. Select one of the ETL dashboards:
   - `ETL-Overview-dev`
   - `ETL-Performance-dev`
   - `ETL-Error-dev`
   - `ETL-Cost-dev`

## Configuring Alarm Notifications

To receive alarm notifications:

1. Open the AWS SNS console
2. Find the topic `etl-alarms-dev`
3. Click "Create subscription"
4. Choose protocol (Email, SMS, Lambda, etc.)
5. Enter endpoint (email address, phone number, etc.)
6. Confirm subscription

## Monitoring Best Practices

### 1. Regular Dashboard Review
- Check the Overview dashboard daily
- Review the Performance dashboard weekly
- Analyze the Cost dashboard monthly

### 2. Alarm Response
- **DLQ Alarms**: Investigate immediately - indicates failed processing
- **Error Alarms**: Review error logs and fix issues
- **Duration Alarms**: Optimize function performance or increase timeout
- **Throttle Alarms**: Increase reserved concurrency or optimize invocation rate

### 3. X-Ray Analysis
- Use X-Ray service map to understand request flow
- Identify slow operations using trace analysis
- Set up X-Ray sampling rules for cost optimization

### 4. Cost Optimization
- Monitor Lambda invocation counts
- Review duration metrics to identify inefficient functions
- Use the Cost dashboard to track spending trends

## Metrics Reference

### Lambda Metrics
- `Invocations`: Number of times function is invoked
- `Errors`: Number of invocations that result in errors
- `Duration`: Execution time in milliseconds
- `Throttles`: Number of throttled invocations
- `ConcurrentExecutions`: Number of concurrent executions

### SQS Metrics
- `ApproximateNumberOfMessagesVisible`: Messages available for retrieval
- `ApproximateAgeOfOldestMessage`: Age of oldest message in seconds
- `NumberOfMessagesReceived`: Messages received from queue
- `NumberOfMessagesSent`: Messages sent to queue

### SNS Metrics
- `NumberOfMessagesPublished`: Messages published to topic
- `NumberOfNotificationsFailed`: Failed notification deliveries

## Troubleshooting

### High Error Rate
1. Check Lambda function logs in CloudWatch Logs
2. Review X-Ray traces for failed requests
3. Check DLQ for failed messages
4. Verify configuration in Parameter Store

### High Latency
1. Review Lambda duration metrics
2. Check X-Ray traces for slow operations
3. Verify VPC configuration (NAT Gateway, VPC endpoints)
4. Check external service dependencies

### Messages in DLQ
1. Retrieve message from DLQ
2. Review error context in message attributes
3. Fix underlying issue (code bug, configuration, etc.)
4. Reprocess message using DLQ reprocessing Lambda

### Throttling
1. Check Lambda concurrent execution limits
2. Review reserved concurrency settings
3. Implement exponential backoff in callers
4. Consider increasing reserved concurrency

## Requirements Validation

This monitoring stack satisfies the following requirements:

- **Requirement 10.1**: Lambda execution duration and memory usage logging
- **Requirement 10.2**: Workflow throughput metrics recording
- **Requirement 10.3**: CloudWatch alarms for error rate thresholds
- **Requirement 10.4**: Metrics with 1-minute granularity
- **Requirement 10.5**: Structured log entries with error details

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    CloudWatch Dashboards                     │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│  Overview   │ Performance │    Error    │      Cost        │
└─────────────┴─────────────┴─────────────┴──────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    CloudWatch Alarms                         │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│   Lambda    │    Queue    │     DLQ     │   Throttle       │
│   Errors    │     Age     │    Depth    │                  │
└─────────────┴─────────────┴─────────────┴──────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      SNS Alarm Topic                         │
│                   etl-alarms-{env}                           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Notification Channels                     │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│    Email    │     SMS     │   Lambda    │   PagerDuty      │
└─────────────┴─────────────┴─────────────┴──────────────────┘
```

## X-Ray Tracing Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      API Gateway                             │
│                    (X-Ray enabled)                           │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                   Lambda Functions                           │
│                  (X-Ray enabled)                             │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│  Extractor  │  Validator  │ Transformer │     Loader       │
└─────────────┴─────────────┴─────────────┴──────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    X-Ray Service Map                         │
│              (Visualizes request flow)                       │
└─────────────────────────────────────────────────────────────┘
```

## Next Steps

1. Deploy the monitoring stack
2. Subscribe to the alarm topic
3. Review dashboards regularly
4. Set up X-Ray sampling rules
5. Configure custom metrics for business KPIs
