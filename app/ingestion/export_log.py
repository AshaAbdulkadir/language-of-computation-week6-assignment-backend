"""Export the stored ingestion runs as ingestion-log.json (decision A11).

The output has the Module 4 log format (a JSON list of run records, written
with indent 2 and a final newline), so module4/report.html can open it.

Usage, from the backend folder:
    docker compose exec api python -m app.ingestion.export_log --output /tmp/ingestion-log.json
    docker compose cp api:/tmp/ingestion-log.json ./ingestion-log.json

Writing through "docker compose cp" avoids shell redirection, which in Windows
PowerShell can change the file's encoding.
"""

import argparse
import json
import os
import sys

import psycopg


def fetch_runs(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT log_entry FROM ingestion_runs ORDER BY run_id")
        return [row[0] for row in cur]


def render(runs):
    return json.dumps(runs, ensure_ascii=False, indent=2) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export ingestion runs as ingestion-log.json")
    parser.add_argument("--output", help="file to write (default: standard output)")
    args = parser.parse_args(argv)

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 2
    with psycopg.connect(database_url) as conn:
        conn.read_only = True
        text = render(fetch_runs(conn))
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("Wrote {} ({} bytes)".format(args.output, len(text.encode("utf-8"))), file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
