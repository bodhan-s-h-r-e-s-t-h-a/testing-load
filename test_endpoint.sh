#!/bin/bash

# Quick test script for localhost:3002/api GraphQL endpoint
# Usage: ./test_endpoint.sh [concurrent] [requests_per_thread] [--interactive] [query_file1] [query_file2] ...
# Example: ./test_endpoint.sh 10 100 --interactive query1.json query2.json query3.json

ENDPOINT="http://localhost:3002/api"
CONCURRENT="${1:-10}"
REQUESTS="${2:-100}"
INTERACTIVE_FLAG=""
# Default query files (space or comma separated both work)
QUERY_FILES="resourceCategoryBySlug.json,trending.json,getresources.json"

# Parse remaining arguments
shift 2 2>/dev/null || true

# Track if files were passed via command line
FILES_FROM_CMD=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --interactive|-i)
            INTERACTIVE_FLAG="--interactive"
            shift
            ;;
        *)
            # Treat as query file
            if [ -z "$FILES_FROM_CMD" ]; then
                FILES_FROM_CMD="$1"
            else
                FILES_FROM_CMD="$FILES_FROM_CMD $1"
            fi
            shift
            ;;
    esac
done

# Use command line files if provided, otherwise use default
if [ -n "$FILES_FROM_CMD" ]; then
    QUERY_FILES="$FILES_FROM_CMD"
fi

# Convert space-separated to comma-separated for Python script
# Replace spaces with commas
QUERY_FILES=$(echo "$QUERY_FILES" | tr ' ' ',')

# Default to example_graphql_query.json if no files provided
if [ -z "$QUERY_FILES" ]; then
    QUERY_FILES="example_graphql_query.json"
fi

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 is not installed or not in PATH"
    exit 1
fi

# Check if aiohttp is installed
if ! python3 -c "import aiohttp" 2>/dev/null; then
    echo "aiohttp is not installed. Installing..."
    pip install aiohttp
    if [ $? -ne 0 ]; then
        echo "Error: Failed to install aiohttp. Please install manually: pip install aiohttp"
        exit 1
    fi
fi

# Check if query files exist
IFS=',' read -ra FILES <<< "$QUERY_FILES"
for file in "${FILES[@]}"; do
    if [ ! -f "$file" ]; then
        echo "Error: Query file '$file' not found"
        exit 1
    fi
done

# Check if load_test.py exists
if [ ! -f "load_test.py" ]; then
    echo "Error: load_test.py not found"
    exit 1
fi

echo "Testing GraphQL endpoint: $ENDPOINT"
echo "Concurrent threads: $CONCURRENT"
echo "Requests per thread: $REQUESTS"
echo "Query files: $QUERY_FILES"
if [ "$INTERACTIVE_FLAG" = "--interactive" ]; then
    echo "Mode: Interactive (will prompt after each thread)"
fi
echo "---"

# Build the command
CMD="python3 load_test.py \"$ENDPOINT\" --method POST --graphql-query \"$QUERY_FILES\" --concurrent \"$CONCURRENT\" --requests \"$REQUESTS\""

# Add interactive flag if provided
if [ "$INTERACTIVE_FLAG" = "--interactive" ]; then
    CMD="$CMD --interactive"
fi

# Run the Python load test
eval $CMD

