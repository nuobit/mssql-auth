import argparse
import datetime
import decimal
import json
import sys

import pymssql

from . import __version__
from .client import ConfigError, connect


class _Encoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, (datetime.date, datetime.datetime)):
            return o.isoformat()
        if isinstance(o, decimal.Decimal):
            return float(o)
        if isinstance(o, bytes):
            return o.hex()
        return super().default(o)


def die(msg):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="MSSQL query proxy — injects credentials transparently",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--profile", required=True, help="profile name (matches <name>.conf)"
    )
    parser.add_argument("query", help="SQL query to execute")
    args = parser.parse_args()

    try:
        with connect(profile=args.profile) as conn:
            cursor = conn.cursor(as_dict=True)
            cursor.execute(args.query)
            rows = cursor.fetchall()
    except ConfigError as e:
        die(e)
    except pymssql.Error as e:
        die(e)
    except OSError as e:
        die(e)

    print(json.dumps(rows, cls=_Encoder))
