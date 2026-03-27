"""
Command-line interface for the ArcGIS Pro Map Image Layer publisher.

Usage
-----
    python cli.py --project MyProject.aprx \
                  --map "Main Map" \
                  --service MyService \
                  --config config.json

All arguments can also be supplied via the config JSON file; CLI flags
take precedence.

Run inside the ArcGIS Pro conda environment:
    "C:/Program Files/ArcGIS/Pro/bin/Python/envs/arcgispro-py3/python.exe" cli.py ...
"""

import argparse
import logging
import sys

from publisher import load_config, publish_map


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Publish an ArcGIS Pro map as a Map Image Layer to ArcGIS Enterprise."
    )
    p.add_argument(
        "--project", "-p",
        metavar="APRX",
        help="Path to the ArcGIS Pro project file (.aprx).",
    )
    p.add_argument(
        "--map", "-m",
        metavar="MAP_NAME",
        dest="map_name",
        help="Name of the map inside the project to publish.",
    )
    p.add_argument(
        "--service", "-s",
        metavar="SERVICE_NAME",
        dest="service_name",
        help="Name for the published service.",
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

    # CLI flags override config values.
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
        )
        print(f"\nSuccess! Service URL:\n  {url}\n")
    except Exception as exc:
        logging.error("Publishing failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
