#!/bin/bash
# Deploy infrastructure to specified environment

set -e

# Check if environment is provided
if [ -z "$1" ]; then
    echo "Usage: ./deploy.sh <environment>"
    echo "Example: ./deploy.sh dev"
    exit 1
fi

ENV=$1

echo "Deploying to $ENV environment..."

# Navigate to infrastructure directory
cd infrastructure

# Install CDK dependencies if needed
if [ ! -d "node_modules" ]; then
    echo "Installing CDK dependencies..."
    npm install -g aws-cdk
fi

# Bootstrap CDK (only needed once per account/region)
echo "Bootstrapping CDK..."
cdk bootstrap --context env=$ENV

# Synthesize CloudFormation templates
echo "Synthesizing CloudFormation templates..."
cdk synth --context env=$ENV

# Deploy all stacks
echo "Deploying stacks..."
cdk deploy --all --context env=$ENV --require-approval never

echo ""
echo "✅ Deployment to $ENV complete!"
