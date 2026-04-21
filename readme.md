 Readme

## Overview

A basic example to demonstrate that a bulk with some failing documents will still return a HTTP 200 OK status
and any errors will be surfaced in the body of the API response that any script will need to handle.

The purpose of this demo is as an example of basic error logging in a script not using the Bulk Helper.

The script will:
- connect to a cluster endpoint
- check if the demo index exists and create it if it doesn't
- peform a bulk request containing some documents that will intentially hit errors
- log any individual errors - (to both stdout/console as well as to the `bulk_demo.log` file, these are both configurable)

## Requirements and Versions

This was tested using:

- Elasticsearch python client 8.11.1
- Elasticsearch cluster version 8.15.2
- Python 3.14.4 (Python version should matter less than the other components, but this is what was available on my system)

You need:
- an Elasticsearch cluster (tested with 8.15.2), the url/address for this endpoint
- an API key or auth creds for that cluster to allow access to create a new index and write to it.

## Setup

Check the repo out locally.

```sh
git clone git@github.com:geekpete/python-basic-bulk-error-logging-example.git
```

Activate the virtual environment, this lets python libraries install into a sandboxed environment not install on the host OS:

```sh
source venv/bin/active
```

or if you use Fish shell rather than Bash, you can run the Fish-specfic activation:

```sh
source venv/bin/activate.fish
```

You should see a `(venv)` prefix on your shell prompt once the virtualenv activated.

Next install the python library requirements:

```
(venv) bash-5.3$ pip install -r requirements.txt 
```

Now edit the python script to switch in the cluster endpoint url and API key
Adjust logging to specific level if needed.

- `ES_ENDPOINT`
- `API_KEY`
- `level=logging.INFO,`

## Run the demo

```
(venv) bash-5.3$ python --version
```

Check the log file:

```
(venv) bash-5.3$ cat bulk_demo.log
```

and you should see a log line for individual errors that occurred for documents in the bulk.


## Troubleshooting

If you see a log/error like:

```
2026-04-21 21:36:57,909 - ERROR - bulk_demo - Index setup failed - error_type=ApiError, payload={"status": 401, "url": null, "method": null, "headers": "{'Www-Authenticate': 'Basic realm=\"security\", charset=\"UTF-8\", Bearer realm=\"security\", ApiKey', 'X-Cloud-Request-Id': 'gv5oxAvNQzaz12_jFRBSiA', 'X-Found-Handling-Cluster': '8bf6389e30cf4f139f8e41addab816dd', 'X-Found-Handling-Instance': 'instance-0000000001', 'Date': 'Tue, 21 Apr 2026 11:36:57 GMT'}", "body": null}
```

It means the API is failing to run requests, probably troubleshoot your endpoint configuration/url or credentials/apikey.
The status code will provide clues to what type of error this is.
