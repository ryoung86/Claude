"""
Command-line interface for the ArcGIS Pro Map Image Layer publisher.

Single-map usage
----------------
    python cli.py --project MyProject.aprx \
                  --map "Main Map" \
                  --service MyService \
                  --config config.json

Batch usage (multiple maps defined in config)
---------------------------------------------
    python cli.py --batch --config config.json

All arguments can also be supplied via the config JSON file; CLI flags
take precedence.

Run inside the ArcGIS Pro conda environment:
    "C:/Program Files/ArcGIS/Pro/bin/Python/envs/arcgispro-py3/python.exe" cli.py ...
"""

import argparse
import logging
import sys

from publisher import load_config, publish_map, publish_batch


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Publish ArcGIS Pro maps as Map Image Layers to ArcGIS Enterprise."
    )
    p.add_argument(
        "--project", "-p",
        metavar="APRX",
        help="Path to the ArcGIS Pro project file (.aprx). Used in single-map mode.",
    )
    p.add_argument(
        "--map", "-m",
        metavar="MAP_NAME",
        dest="map_name",
        help="Name of the map inside the project to publish. Used in single-map mode.",
    )
    p.add_argument(
        "--service", "-s",
        metavar="SERVICE_NAME",
        dest="service_name",
        help="Name for the published service. Used in single-map mode.",
    )
    p.add_argument(
        "--overwrite",
        action="store_true",
        default=None,
        help="Overwrite an existing service with the same name (default: true).",
    )
    p.add_argument(
        "--no-overwrite",
        action="store_true",
        default=False,
        help="Fail if a service with the same name already exists.",
    )
    p.add_argument(
        "--batch",
        action="store_true",
        help="Publish all maps listed under the 'maps' key in the config file.",
    )
    p.add_argument(
        "--config", "-c",
        metavar="CONFIG_JSON",
        default="config.json",
        help="Path to the JSON configuration file (default: config.json).",
    )
    p.add_argument(
        "--sd-folder",
        metavar="DIR",
        default=None,
        help="Directory to write staging files (.sddraft, .sd). Defaults to a temp dir.",
    )
    p.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging.",
    )
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    # Load config file.
    try:
        config = load_config(args.config)
    except FileNotFoundError:
        logging.error("Config file not found: %s", args.config)
        sys.exit(1)
    except Exception as exc:
        logging.error("Failed to load config: %s", exc)
        sys.exit(1)

    # Resolve overwrite flag: CLI > config > default True.
    if args.no_overwrite:
        overwrite = False
    elif args.overwrite:
        overwrite = True
    else:
        overwrite = config.get("overwrite", True)

    # ------------------------------------------------------------------
    # Batch mode: publish all maps from config["maps"].
    # ------------------------------------------------------------------
    if args.batch or config.get("maps"):
        config["overwrite"] = overwrite
        results = publish_batch(config, sd_folder=args.sd_folder)
        print()
        any_error = False
        for r in results:
            if r["error"]:
                print(f"  FAILED  {r['service_name']} ({r['map']}): {r['error']}")
                any_error = True
            else:
                print(f"  OK      {r['service_name']}  ->  {r['url']}")
        print()
        sys.exit(1 if any_error else 0)

    # ------------------------------------------------------------------
    # Single-map mode.
    # ------------------------------------------------------------------
    aprx_path = args.project or config.get("project")
    map_name = args.map_name or config.get("map")
    service_name = args.service_name or config.get("service_name")

    missing = [
        name for name, val in [
            ("--project", aprx_path),
            ("--map", map_name),
            ("--service", service_name),
        ]
        if not val
    ]
    if missing:
        parser.error(f"Missing required values: {', '.join(missing)}")

    try:
        url = publish_map(
            aprx_path=aprx_path,
            map_name=map_name,
            service_name=service_name,
            config=config,
            sd_folder=args.sd_folder,
            overwrite=overwrite,
        )
        print(f"\nSuccess! Service URL:\n  {url}\n")
    except Exception as exc:
        logging.error("Publishing failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
