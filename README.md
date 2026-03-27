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
# Windows (typical path to ArcGIS Pro's Python)
"C:/Program Files/ArcGIS/Pro/bin/Python/envs/arcgispro-py3/python.exe" cli.py --batch

# Batch: publish all maps defined in config.json (overwrites existing services)
python cli.py --batch

# Single map
python cli.py --project MyProject.aprx --map "Parcels" --service Parcels_MIL

# Overwrite an existing service explicitly
python cli.py --overwrite --project MyProject.aprx --map "Roads" --service Roads_MIL

# Prevent overwrite (fail if service already exists)
python cli.py --no-overwrite --project MyProject.aprx --map "Roads" --service Roads_MIL

# Verbose output
python cli.py --batch --verbose
```

### CLI flags

| Flag | Short | Description |
|------|-------|-------------|
| `--batch` | | Publish all maps listed in `config["maps"]` |
| `--project` | `-p` | Path to `.aprx` file |
| `--map` | `-m` | Map name in the project (single-map mode) |
| `--service` | `-s` | Published service name (single-map mode) |
| `--overwrite` | | Overwrite existing service (default: `true` from config) |
| `--no-overwrite` | | Fail if a service with the same name exists |
| `--config` | `-c` | Config JSON file (default: `config.json`) |
| `--sd-folder` | | Directory for staging files |
| `--verbose` | `-v` | Verbose logging |

### Batch config (multiple maps)

Add a `"maps"` list to `config.json`. Each entry can override the global
`project`, `overwrite`, and `service_properties`:

```json
{
  "project": "C:/GIS/Projects/MyProject.aprx",
  "server_url": "https://gis.example.com/server",
  "overwrite": true,
  "maps": [
    { "map": "Parcels",   "service_name": "Parcels_MIL" },
    { "map": "Roads",     "service_name": "Roads_MIL" },
    { "map": "Hydrology", "service_name": "Hydrology_MIL",
      "project": "C:/GIS/Projects/Hydrology.aprx",
      "service_properties": { "folder": "Hydrology" } }
  ]
}
```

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
