#!/usr/bin/env python3
import json
import logging
import logging.handlers
import os
import sys
from elasticsearch import Elasticsearch
from elasticsearch.exceptions import ApiError

# ---------- Logging configuration ----------
def setup_logging(
   level=logging.INFO,
    #level=logging.DEBUG,
    log_file="bulk_demo.log",
    max_bytes=5 * 1024 * 1024,  # 5 MB
    backup_count=5
):
    logger = logging.getLogger("bulk_demo")
    logger.setLevel(level)
    logger.propagate = False  # prevent double logging if root handlers exist

    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(name)s - %(message)s")

    # Console handler
    ch = logging.StreamHandler(stream=sys.stdout)
    ch.setLevel(level)
    ch.setFormatter(fmt)

    # Ensure directory exists for log file
    log_dir = os.path.dirname(os.path.abspath(log_file))
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)

    # Rotating file handler
    fh = logging.handlers.RotatingFileHandler(
        filename=log_file, mode="a", maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
    )
    fh.setLevel(level)
    fh.setFormatter(fmt)

    # Clear existing handlers if re-run in same interpreter session
    logger.handlers.clear()
    
    #### comment out the following line to prevent logging to console
    logger.addHandler(ch)

    #### log to file handler - logfile
    logger.addHandler(fh)
    return logger

logger = setup_logging()



INDEX_NAME = "bulk_demo_index"

# ---------- Cluster connection and auth configuration ----------

# *** IMPORTANT: Don't commit these credentials into any version control/git/github, 
# this is a very basic example script for demo purposes only and 
# a better example would externalise sensitive secrets like these

# Replace these placeholders with your Elastic Cloud details or local cluster

ES_ENDPOINT = "https://test-python-8-15-2-5d01e1.es.us-central1.gcp.cloud.es.io"

# Auth Option 1: API key auth
API_KEY = "your_api_key=="
API_KEY = "MnctdHJaMEJ0THlGNDFtYlRHX2I6RS00cGVRT3ZTeS1jX09PdDBOOWlKQQ=="

# Option 2: Username/password (comment out API key above and uncomment below)
# USERNAME = "elastic"
# PASSWORD = "YOUR_PASSWORD"

def get_client():
    logger.debug("Instantiating Elasticsearch client for %s", ES_ENDPOINT)
    # API key auth:
    client = Elasticsearch(
        ES_ENDPOINT,
        api_key=API_KEY,
        # If using self-managed TLS with custom certs, set ca_certs and verify_certs appropriately.
    )
    # For username/password auth instead:
    # client = Elasticsearch(ES_ENDPOINT, basic_auth=(USERNAME, PASSWORD))
    return client

# set up test index to send bulks into
def ensure_index(client):
    # Explicit mapping to trigger some failures on bad data
    mappings = {
        "properties": {
            "user_id": {"type": "integer"},
            "created_at": {"type": "date"},
            "message": {"type": "text"},
        }
    }
    try:
        exists = client.indices.exists(index=INDEX_NAME)
        exists_body = getattr(exists, "body", exists)  # bool or response object
        if not exists_body:
            client.indices.create(index=INDEX_NAME, mappings=mappings)
            logger.info("Created index '%s' with mapping.", INDEX_NAME)
        else:
            logger.info("Index '%s' already exists.", INDEX_NAME)
    except ApiError as e:
        logger.error(
            "Index setup failed - error_type=ApiError, payload=%s",
            _exception_to_json(e),
        )
        sys.exit(1)

def _exception_to_json(exc):
    # Safely convert ApiError to JSON-like string with as much detail as possible
    try:
        if hasattr(exc, "meta") and hasattr(exc, "body"):
            return json.dumps(
                {
                    "status": getattr(exc.meta, "status", None),
                    "url": getattr(exc.meta, "url", None),
                    "method": getattr(exc.meta, "method", None),
                    "headers": getattr(exc.meta, "headers", None),
                    "body": exc.body,
                },
                default=str,
            )
        # Fallback: stringified exception
        return json.dumps({"error": str(exc)}, default=str)
    except Exception as inner:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}", "marshal_error": str(inner)})

def main():
    client = get_client()
    ensure_index(client)

    # Mixed bulk operations with intentional failures
    operations = [
        # Valid index
        {"index": {"_index": INDEX_NAME}},
        {"user_id": 123, "created_at": "2024-10-15T12:34:56Z", "message": "Hello world"},

        # Invalid: user_id wrong type (string instead of integer)
        {"index": {"_index": INDEX_NAME}},
        {"user_id": "not_an_int", "created_at": "2024-10-15", "message": "This will fail"},

        # Valid index with explicit ID
        {"index": {"_index": INDEX_NAME, "_id": "doc-1"}},
        {"user_id": 42, "created_at": "2024-10-16T08:00:00Z", "message": "Doc with explicit ID"},

        # Update non-existent doc (no upsert) -> 404 document_missing_exception
        {"update": {"_index": INDEX_NAME, "_id": "missing-doc"}},
        {"doc": {"message": "Try to update a non-existent doc"}},

        # Create with explicit ID (succeeds first run; subsequent runs will fail with version conflict)
        {"create": {"_index": INDEX_NAME, "_id": "create-once"}},
        {"user_id": 7, "created_at": "2024-10-17T00:00:00Z", "message": "Created via create op"},

        # Invalid date
        {"index": {"_index": INDEX_NAME}},
        {"user_id": 555, "created_at": "not_a_date", "message": "Bad date"},
    ]

    try:
        resp = client.bulk(operations=operations, refresh=True)
    except ApiError as e:
        logger.error(
            "Bulk request failed | error_type=ApiError | payload=%s",_exception_to_json(e)
        )
        sys.exit(1)

    took = resp.get("took")
    errors_flag = resp.get("errors")
    logger.info("Bulk completed - took_ms=%s - errors=%s", took, errors_flag)

    # get the returned response from the bulk so we can parse errors from it to log any failure payloads
    items = resp.get("items", [])
    succeeded = 0
    failed = 0

    # Iterate items and log failures with full payload
    for idx, action in enumerate(items):
        op_type = next(iter(action))
        result = action[op_type]
        status = result.get("status")
        error = result.get("error")

        if error:
            failed += 1
            # Include full error payload and type
            logger.error(
                "Bulk item failed - op=%s, index=%s, id=%s, status=%s, error_type=%s, full_error=%s",
                op_type,
                result.get("_index"),
                result.get("_id"),
                status,
                error.get("type"),
                json.dumps(error, default=str),
            )
        else:
            succeeded += 1
            logger.debug(
                "Bulk item succeeded - op=%s, index=%s, id=%s, status=%s result=%s",
                op_type,
                result.get("_index"),
                result.get("_id"),
                status,
                result.get("result"),
            )

    logger.info("Bulk summary - succeeded=%d - failed=%d", succeeded, failed)

    # Exit non-zero if any failures occurred so this can be caught by CI/automation/scripting
    if errors_flag:
        sys.exit(2)

if __name__ == "__main__":
    # Example: to change log file or level, call setup_logging with different args:
    # logger = setup_logging(level=logging.DEBUG, log_file="/var/log/bulk_demo.log")
    main()
