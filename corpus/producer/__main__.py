"""Producer entry point: python3 -m corpus.producer <command>.

Commands: build (catalog rows to a local corpus directory), publish
(a built directory to its bucket). The build's fetcher is local
(a directory by accession) or archives (the production form, venue
work only).
"""

import argparse
import json

from . import build as build_mod
from . import catalog as catalog_mod
from . import fetch as fetch_mod
from . import publish as publish_mod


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

    args = parser.parse_args(argv)
    if args.command == "build":
        fetcher = (
            fetch_mod.LocalFetcher(args.src)
            if args.fetcher == "local"
            else fetch_mod.ArchivesFetcher()
        )
        manifest = build_mod.build_corpus(
            catalog_mod.read_catalog_rows(args.catalog), fetcher, args.out
        )
        out = {"built": args.out, "rows": manifest["total_rows"],
               "parts": len(manifest["parts"])}
    else:
        manifest = publish_mod.publish_dir(args.dir, args.bucket or None)
        out = {"published": manifest["bucket"], "rows": manifest["total_rows"],
               "parts": len(manifest["parts"])}
    print(json.dumps(out, indent=1, sort_keys=True))
    return out


if __name__ == "__main__":
    main()
