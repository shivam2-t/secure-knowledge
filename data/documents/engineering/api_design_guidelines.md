Version: 1.6
Date: 2024-12-10

# API Design Guidelines

## Versioning
Public APIs are versioned in the URL path, for example /v1/orders.

## Rate Limits
The default API rate limit is 100 requests per minute per API key.

## Error Format
Errors are returned as JSON with a code and a message field.
