"""Lambda authorizer for API Gateway."""

import json
from typing import Dict, Any


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Validate JWT token and return IAM policy.

    Args:
        event: API Gateway authorizer event with token
        context: Lambda context

    Returns:
        IAM policy document allowing or denying access
    """
    # Placeholder implementation
    # TODO: Implement JWT validation logic
    return {
        "principalId": "user-123",
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Action": "execute-api:Invoke",
                    "Effect": "Allow",
                    "Resource": event["methodArn"]
                }
            ]
        },
        "context": {
            "user_id": "user-123",
            "roles": json.dumps(["data-engineer"])
        }
    }
