"""Producer entry point: python3 -m corpus.producer <command>.

Commands: build (catalog rows to a local corpus directory: the
local form, resuming from any standing manifest in the directory),
build-bucket (the bucket-cached form: resume from the bucket's
manifest in a cache directory, publish the new parts and the
manifest last), publish (a built directory to its bucket), intake
(catalog rows from the filing catalog's DAG snapshot, through the
remote root form, to a JSON-lines file the build commands read).
The builds' fetcher is local (a directory by accession) or archives
(the production form, venue work only).
"""

import argparse
import json
import pathlib

from . import build as build_mod
from . import cache as cache_mod
from . import catalog as catalog_mod
from . import catalog_intake as intake_mod
from . import fetch as fetch_mod
from . import publish as publish_mod


def _fetcher(args):
    return (
        fetch_mod.LocalFetcher(args.src)
        if args.fetcher == "local"
        else fetch_mod.ArchivesFetcher()
    )


def main(argv=None):
    parser = argparse.ArgumentParser(prog="corpus.producer")
    sub = parser.add_subparsers(dest="command", required=True)

    build_parser = sub.add_parser("build")
    build_parser.add_argument("--catalog", required=True)
    build_parser.add_argument("--out", required=True)
    build_parser.add_argument("--fetcher", choices=["local", "archives"],
                              default="local")
    build_parser.add_argument("--src", default="")

    publish_parser = sub.add_parser("publish")
    publish_parser.add_argument("--dir", required=True)
    publish_parser.add_argument("--bucket", default="")

    bucket_parser = sub.add_parser("build-bucket")
    bucket_parser.add_argument("--catalog", required=True)
    bucket_parser.add_argument("--cache-dir", required=True)
    bucket_parser.add_argument("--bucket", default="")
    bucket_parser.add_argument("--fetcher", choices=["local", "archives"],
                               default="local")
    bucket_parser.add_argument("--src", default="")

    intake_parser = sub.add_parser("intake")
    intake_parser.add_argument("--out", required=True)
    intake_parser.add_argument("--cache", required=True)
    intake_parser.add_argument("--source-dir", default="")
    intake_parser.add_argument("--bucket", default="")
    intake_parser.add_argument("--accessions", default="")

    args = parser.parse_args(argv)
    if args.command == "build":
        manifest = cache_mod.build_local(
            catalog_mod.read_catalog_rows(args.catalog),
            _fetcher(args), args.out,
        )
        out = {"built": args.out, "rows": manifest["total_rows"],
               "parts": len(manifest["parts"])}
    elif args.command == "build-bucket":
        manifest = cache_mod.build_bucket_cached(
            catalog_mod.read_catalog_rows(args.catalog),
            _fetcher(args), args.cache_dir, bucket=args.bucket or None,
        )
        out = {"built": args.cache_dir, "rows": manifest["total_rows"],
               "parts": len(manifest["parts"]),
               "bucket": args.bucket or manifest["bucket"]}
    elif args.command == "intake":
        if args.source_dir:
            provider = intake_mod.DirectoryProvider(args.source_dir)
        else:
            provider = intake_mod.BucketPrefixProvider(
                args.bucket or build_mod.schema()["bucket"]
            )
        intake = intake_mod.CatalogIntake(provider, args.cache)
        if args.accessions:
            rows = intake.rows_for_accessions(
                [a.strip() for a in args.accessions.split(",") if a.strip()]
            )
        else:
            rows = intake.all_rows()
        with pathlib.Path(args.out).open("w") as handle:
            handle.writelines(
                json.dumps(row, sort_keys=True) + "\n" for row in rows
            )
        out = {"intake": args.out, "rows": len(rows),
               "tip": intake.tip_snapshot_id()}
    else:
        manifest = publish_mod.publish_dir(args.dir, args.bucket or None)
        out = {"published": manifest["bucket"], "rows": manifest["total_rows"],
               "parts": len(manifest["parts"])}
    print(json.dumps(out, indent=1, sort_keys=True))
    return out


if __name__ == "__main__":
    main()
