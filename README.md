# Podracer: Analyze and "lint" a data.json resource

## Installation

Requires Python 3.12 or later, and pip 19.2 or later.

```
$ pip install git+https://github.com/woodt/podracer.git#egg=podracer
```

OR

```
$ docker build -t podracer:latest .
$ docker run podracer:latest ...
```

## Usage

Supports both **DCAT-US v1.1** and **DCAT-US v3.0** `data.json` catalogs (auto-detected by default).

```
$ podracer --url https://healthdata.gov/data.json
$ podracer --file path/to/data.json
$ podracer --schema v3.0 --file path/to/data.json

$ podracer --help
Usage: podracer [OPTIONS]

Options:
  --verbose                  Show more details about datasets and
                             distributions
  --link-check               Check dataset landing page and distribution URLs
  --keyword-cluster          Enable (VERY) experimental keyword clustering.
                             Not great, and slow for large # of keywords.
  --no-verify                Disable SSL verification
  --url TEXT                 URL to data.json endpoint
  --schema [auto|v1.1|v3.0]  DCAT-US schema version to use when analyzing
                             data.json  [default: auto]
  -f, --file FILENAME        Path to local data.json format file
  --help                     Show this message and exit.
```
