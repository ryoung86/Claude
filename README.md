# ArcGIS Map Publisher

A Python tool for publishing ArcGIS Pro maps as **Map Image Layers** to an **ArcGIS Enterprise** portal.

## Requirements

- ArcGIS Pro (provides the `arcpy` environment)
- Publisher or Administrator role on the target ArcGIS Enterprise

## Setup

1. Copy the example config and fill in your values:

   ```bash
   cp config.example.json config.json
   ```

2. Edit `config.json`:

   | Key | Description |
   |-----|-------------|
   | `project` | Path to your `.aprx` file |
   | `map` | Name of the map inside the project |
   | `service_name` | Name for the published service |
   | `server_url` | ArcGIS Server REST URL (e.g. `https://gis.example.com/server`) |
   | `portal_url` | ArcGIS Enterprise Portal URL |
   | `username` / `password` | Enterprise credentials |
   | `server_connection_file` | Path to a pre-made `.ags` file (alternative to username/password) |
   | `service_properties.folder` | Server folder (leave blank for root) |

## Usage

Run inside the ArcGIS Pro Python environment:

```bash
# Windows (typical path)
"C:/Program Files/ArcGIS/Pro/bin/Python/envs/arcgispro-py3/python.exe" cli.py

# With explicit arguments (override config.json values)
python cli.py --project MyProject.aprx --map "Main Map" --service MyService --config config.json

# Verbose output
python cli.py --verbose
```

### CLI flags

| Flag | Short | Description |
|------|-------|-------------|
| `--project` | `-p` | Path to `.aprx` file |
| `--map` | `-m` | Map name in the project |
| `--service` | `-s` | Published service name |
| `--config` | `-c` | Config JSON file (default: `config.json`) |
| `--sd-folder` | | Directory for staging files |
| `--verbose` | `-v` | Verbose logging |

## How it works

1. Opens the `.aprx` project with `arcpy.mp.ArcGISProject`
2. Creates a `MapImageSharingDraft` via `map.getWebLayerSharingDraft()`
3. Exports to `.sddraft`, then stages to `.sd` with `arcpy.server.StageService`
4. Uploads and publishes with `arcpy.server.UploadServiceDefinition`

## Files

| File | Purpose |
|------|---------|
| `publisher.py` | Core publishing logic |
| `cli.py` | Command-line interface |
| `config.example.json` | Example configuration |
