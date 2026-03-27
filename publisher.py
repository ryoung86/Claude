"""
ArcGIS Pro Map Image Layer publisher.

Publishes a map from an ArcGIS Pro project (.aprx) to an ArcGIS Enterprise
portal as a Map Image Layer using arcpy.

Requires: ArcGIS Pro (arcpy available in its conda environment).
"""

import os
import json
import tempfile
import logging

logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load publisher configuration from a JSON file."""
    with open(config_path, "r") as f:
        return json.load(f)


def get_server_connection_file(config: dict) -> str:
    """
    Return the path to an ArcGIS Server connection file (.ags).

    The connection file can be pre-created in ArcGIS Pro (Catalog pane ->
    Servers -> Add ArcGIS Server) and its path supplied via config, or this
    function can create one on the fly using arcpy.
    """
    import arcpy

    ags_path = config.get("server_connection_file")
    if ags_path:
        if not os.path.exists(ags_path):
            raise FileNotFoundError(
                f"Server connection file not found: {ags_path}"
            )
        return ags_path

    # Build a temporary .ags connection file from connection parameters.
    server_url = config["server_url"]
    username = config.get("username", "")
    password = config.get("password", "")
    use_arcgis_token = config.get("use_arcgis_token", True)

    out_folder = tempfile.mkdtemp()
    out_name = "enterprise_connection.ags"

    arcpy.management.CreateGISServerConnectionFile(
        connection_type="PUBLISH_GIS_SERVICES",
        out_folder_path=out_folder,
        out_name=out_name,
        server_url=server_url,
        server_type="ARCGIS_SERVER",
        use_arcgis_token=use_arcgis_token,
        username=username,
        password=password,
        save_username_password=True,
    )

    return os.path.join(out_folder, out_name)


def publish_map(
    aprx_path: str,
    map_name: str,
    service_name: str,
    config: dict,
    sd_folder: str | None = None,
    overwrite: bool = True,
) -> str:
    """
    Publish a map from an ArcGIS Pro project as a Map Image Layer.

    Parameters
    ----------
    aprx_path : str
        Path to the ArcGIS Pro project file (.aprx).
    map_name : str
        Name of the map inside the project to publish.
    service_name : str
        Name for the published service on the Enterprise server.
    config : dict
        Publisher configuration (see config.example.json).
    sd_folder : str, optional
        Directory to write the .sddraft / .sd files.
        Defaults to a temporary directory.
    overwrite : bool
        If True (default), overwrite an existing service with the same name.

    Returns
    -------
    str
        URL of the published Map Image Layer.
    """
    import arcpy

    if sd_folder is None:
        sd_folder = tempfile.mkdtemp()

    sddraft_path = os.path.join(sd_folder, f"{service_name}.sddraft")
    sd_path = os.path.join(sd_folder, f"{service_name}.sd")

    # ------------------------------------------------------------------
    # 1. Open the project and get the target map.
    # ------------------------------------------------------------------
    logger.info("Opening project: %s", aprx_path)
    aprx = arcpy.mp.ArcGISProject(aprx_path)

    maps = {m.name: m for m in aprx.listMaps()}
    if map_name not in maps:
        available = ", ".join(maps.keys())
        raise ValueError(
            f"Map '{map_name}' not found in project. "
            f"Available maps: {available}"
        )

    target_map = maps[map_name]

    # ------------------------------------------------------------------
    # 2. Create the sharing draft.
    # ------------------------------------------------------------------
    logger.info("Creating sharing draft for service '%s'", service_name)
    sharing_draft = target_map.getWebLayerSharingDraft(
        server_type="FEDERATED_SERVER",
        service_type="MAP_IMAGE",
        service_name=service_name,
    )

    # Apply optional service properties from config.
    service_props = config.get("service_properties", {})
    if service_props.get("folder"):
        sharing_draft.serverFolder = service_props["folder"]
    if service_props.get("summary"):
        sharing_draft.summary = service_props["summary"]
    if service_props.get("tags"):
        sharing_draft.tags = service_props["tags"]
    if service_props.get("description"):
        sharing_draft.description = service_props["description"]
    if service_props.get("credits"):
        sharing_draft.credits = service_props["credits"]

    # Portal / federation settings.
    portal_url = config.get("portal_url")
    if portal_url:
        sharing_draft.portalFolder = service_props.get("portal_folder", "")

    server_connection = get_server_connection_file(config)
    sharing_draft.federatedServerUrl = config.get("server_url", "")

    # ------------------------------------------------------------------
    # 3. Export to .sddraft, then stage to .sd.
    # ------------------------------------------------------------------
    logger.info("Exporting service definition draft: %s", sddraft_path)
    sharing_draft.exportToSDDraft(sddraft_path)

    logger.info("Staging service definition: %s", sd_path)
    arcpy.server.StageService(sddraft_path, sd_path)

    # ------------------------------------------------------------------
    # 4. Upload and publish.
    # ------------------------------------------------------------------
    override_flag = "OVERRIDE_EXISTING_SERVICE" if overwrite else "NEW_SERVICE"
    action = "Overwriting" if overwrite else "Publishing"
    logger.info("%s service '%s' on Enterprise...", action, service_name)
    arcpy.server.UploadServiceDefinition(
        in_sd_file=sd_path,
        in_server=server_connection,
        in_service_name=service_name,
        in_cluster="default",
        in_folder_type="EXISTING" if service_props.get("folder") else "NEW",
        in_folder=service_props.get("folder", ""),
        in_startupType="STARTED",
        in_my_contents="NO_SHARE_ONLINE",
        in_public="PRIVATE",
        in_organization="NO_SHARE_ORGANIZATION",
        in_override=override_flag,
    )

    service_url = (
        f"{config['server_url']}/rest/services/"
        f"{service_props.get('folder', '')}"
        f"{'/' if service_props.get('folder') else ''}"
        f"{service_name}/MapServer"
    )
    logger.info("Published successfully: %s", service_url)
    return service_url


def publish_batch(config: dict, sd_folder: str | None = None) -> list[dict]:
    """
    Publish all maps listed under the ``maps`` key in the config.

    Each entry in ``config["maps"]`` can override the top-level ``project``,
    ``service_name``, and ``overwrite`` keys.  Example config shape::

        {
          "server_url": "...",
          "overwrite": true,
          "maps": [
            {"map": "Parcels",      "service_name": "Parcels_MIL"},
            {"map": "Roads",        "service_name": "Roads_MIL",  "project": "Roads.aprx"},
            {"map": "Hydrology",    "service_name": "Hydrology_MIL", "overwrite": false}
          ]
        }

    Returns a list of result dicts, one per map::

        [{"map": ..., "service_name": ..., "url": ..., "error": None}, ...]
    """
    entries = config.get("maps")
    if not entries:
        raise ValueError("No 'maps' list found in config.")

    results = []
    for entry in entries:
        map_name = entry["map"]
        service_name = entry.get("service_name") or map_name
        aprx_path = entry.get("project") or config.get("project")
        overwrite = entry.get("overwrite", config.get("overwrite", True))

        if not aprx_path:
            results.append({
                "map": map_name,
                "service_name": service_name,
                "url": None,
                "error": "No project (.aprx) path specified.",
            })
            continue

        # Per-map service_properties can override global ones.
        merged_config = dict(config)
        if "service_properties" in entry:
            merged_config["service_properties"] = {
                **config.get("service_properties", {}),
                **entry["service_properties"],
            }

        try:
            url = publish_map(
                aprx_path=aprx_path,
                map_name=map_name,
                service_name=service_name,
                config=merged_config,
                sd_folder=sd_folder,
                overwrite=overwrite,
            )
            results.append({"map": map_name, "service_name": service_name, "url": url, "error": None})
        except Exception as exc:
            logger.error("Failed to publish '%s': %s", map_name, exc)
            results.append({"map": map_name, "service_name": service_name, "url": None, "error": str(exc)})

    return results
