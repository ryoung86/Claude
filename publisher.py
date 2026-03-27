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
    logger.info("Uploading and publishing service to Enterprise...")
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
    )

    service_url = (
        f"{config['server_url']}/rest/services/"
        f"{service_props.get('folder', '')}"
        f"{'/' if service_props.get('folder') else ''}"
        f"{service_name}/MapServer"
    )
    logger.info("Published successfully: %s", service_url)
    return service_url
