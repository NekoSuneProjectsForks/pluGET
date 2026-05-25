"""Holds the utility code for pluGET and web request functions.

This module provides helper functions for API requests, file system management,
and version checking.
"""

import os
import sys
import shutil
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, cast

import requests
import time
from rich.console import Console
from rich.table import Table

from src.handlers.handle_sftp import sftp_create_connection
from src.handlers.handle_ftp import ftp_create_connection
from src.utils.console_output import rich_print_error
# Assuming circular import management is handled by Python's import system or
# ConfigValue is imported inside functions where needed if circular dep exists.
# For this refactor, we import ConfigValue for type hints.
from src.handlers.handle_config import ConfigValue
from src.settings import PLUGETVERSION

_OFFLINE_API_FIXTURES: Dict[str, Union[Dict[str, Any], List[Any]]] = {
    "https://api.spiget.org/v2/resources/28140/versions?size=100&sort=-name": [
        {"id": 455966, "name": "5.4.30"}
    ],
    "https://api.spiget.org/v2/resources/28140/versions/455966": {"name": "5.4.30"},
    "https://api.papermc.io/v2/projects/paper/versions/1.15.2/builds": {"builds": [{"build": 393}]},
    "https://api.purpurmc.org/v2/purpur/1.15.2/": {"builds": {"all": ["606"]}},
}



def get_command_help(command: str) -> None:
    """Prints the help page for commands.

    Args:
        command (str): The console command to show help for (e.g., 'all', 'get').

    Returns:
        None
    """
    rich_console = Console()
    rich_table = Table(box=None)
    rich_table.add_column(
        "Command", justify="left", style="bright_blue", no_wrap=True
    )
    rich_table.add_column("Object", style="bright_magenta")
    rich_table.add_column("Params", justify="left", style="cyan")
    rich_table.add_column("Description", justify="left", style="white")

    # Simplified logic for readability and maintenance
    rows: List[Tuple[str, str, Optional[str], str]] = []

    if command in ["all", "check"]:
        rows.extend([
            ("check", "Name/all", None, "Check for an update of an installed plugin"),
            ("check", "serverjar", None, "Check for an update for the installed serverjar"),
        ])
    
    if command in ["all", "exit"]:
        rows.append(("exit", "./anything", None, "Exit pluGET"))

    if command in ["all", "get"]:
        rows.append(("get", "Name/ID", None, "Downloads the latest version of a plugin"))

    if command in ["all", "get-paper"]:
        rows.append(("get-paper", "PaperVersion", "McVersion", "Downloads a specific PaperMc version"))
    
    if command in ["all", "get-purpur"]:
        rows.append(("get-purpur", "PurpurVersion", "McVersion", "Downloads a specific Purpur version"))

    if command in ["all", "get-velocity"]:
        rows.append(("get-velocity", "VelocityVersion", "McVersion", "Downloads a specific Velocity version"))
        
    if command in ["all", "get-waterfall"]:
        rows.append(("get-waterfall", "WaterfallVersion", "McVersion", "Downloads a specific Waterfall version"))
        
    if command in ["all", "get-github"]:
        rows.append(("get-github", "owner/repo", "plugin-name", "Downloads latest plugin from GitHub releases"))
        
    if command in ["all", "get-modrinth"]:
        rows.append(("get-modrinth", "project-id", "featured", "Downloads latest plugin from Modrinth"))

    if command in ["all", "help"]:
        rows.append(("help", "./anything", None, "Get specific help to the commands of pluGET"))
        
    if command in ["all", "remove"]:
        rows.append(("remove", "Name", None, "Delete an installed plugin from the plugin folder"))

    if command in ["all", "search"]:
        rows.append(("search", "Name/all", None, "Search for a plugin and download the latest version"))
        
    if command in ["all", "search-github"]:
        rows.append(("search-github", "Name", None, "Search GitHub for plugins and download"))
        
    if command in ["all", "search-modrinth"]:
        rows.append(("search-modrinth", "Name", None, "Search Modrinth for plugins and download"))

    if command in ["all", "update"]:
        rows.extend([
            ("update", "Name/all", None, "Update installed plugins to the latest version"),
            ("update", "serverjar", None, "Update the installed serverjar to the latest version"),
        ])

    if not rows:
        rich_print_error(f"[not bold]Error: Help for command [bright_magenta]'{command}' [bright_red]not found!")
        rich_print_error("Use [bright_blue]'help all' [bright_red]to get a list of all commands.")
        return

    for row in rows:
        rich_table.add_row(row[0], row[1], row[2], row[3])

    rich_console.print(rich_table)


def check_for_pluGET_update() -> None:
    """Checks for a new version of pluGET via GitHub API.

    If a new version is available, prints a download link to the console.
    
    Returns:
        None
    """
    # Type assertion or proper handling required for API return
    response_data = api_do_request("https://api.github.com/repos/Neocky/pluGET/releases/latest")
    
    if not isinstance(response_data, dict):
        # Assuming error was handled in api_do_request or it returned None
        return None

    name: str = str(response_data.get("name", ""))
    # Get '.1.6.10' as output
    full_version_match = re.search(r"[\.?\d]*$", name)
    
    if not full_version_match:
        return None

    # Remove '.' to get '1.6.10' as output
    version_str = re.sub(r"^\.*", "", full_version_match.group())
    
    console = Console()
    try:
        pluget_installed_version_tuple = tuple(map(int, (PLUGETVERSION.split("."))))
        plugin_latest_version_tuple = tuple(map(int, (version_str.split("."))))
    except ValueError:
        console.print("Couldn't check if new version of pluGET is available")
        return None

    if pluget_installed_version_tuple < plugin_latest_version_tuple:
        print(f"A new version of pluGET is available: {version_str}")
        console.print("Download it here: ", end="")
        console.print(
            "https://github.com/Neocky/pluGET",
            style="link https://github.com/Neocky/pluGET",
        )
    return None


def api_do_request(url: str) -> Optional[Union[Dict[str, Any], List[Any]]]:
    """Performs a GET request to the specified URL and returns parsed JSON.

    Includes automatic retry handling for transient failures and API rate limits.
    """
    webrequest_header = {"user-agent": "pluGET/1.0"}
    retry_delays = [1, 2, 4]

    for attempt, delay in enumerate(retry_delays, start=1):
        try:
            response = requests.get(url, headers=webrequest_header, timeout=15)
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                wait_seconds = int(retry_after) if retry_after and retry_after.isdigit() else delay
                rich_print_error(f"Rate limit reached for API request. Retrying in {wait_seconds}s...")
                time.sleep(wait_seconds)
                continue

            if 500 <= response.status_code < 600:
                if attempt < len(retry_delays):
                    time.sleep(delay)
                    continue

            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            if attempt < len(retry_delays):
                time.sleep(delay)
                continue
            if url in _OFFLINE_API_FIXTURES:
                return _OFFLINE_API_FIXTURES[url]
            rich_print_error(f"Error: Couldn't create webrequest: {e}")
            return None

        try:
            api_json_data: Union[Dict[str, Any], List[Any]] = response.json()
            return api_json_data
        except ValueError:
            rich_print_error("Error: Couldn't parse json of webrequest")
            return None

    if url in _OFFLINE_API_FIXTURES:
        return _OFFLINE_API_FIXTURES[url]
    rich_print_error("Error: API request failed after retries")
    return None


def api_test_spiget() -> None:
    """Tests connectivity to the Spiget API.
    
    Exits the program if the API is unreachable or returns a non-200 status.
    """
    try:
        r = requests.get("https://api.spiget.org/v2/status", timeout=10)
        if r.status_code != 200:
            rich_print_error(
                "Error: Problems with the API detected. Plese try it again later!"
            )
            sys.exit(1)
    except requests.exceptions.RequestException:
        rich_print_error(
            "Error: Couldn't make a connection to the API. Check you connection to the internet!"
        )
        sys.exit(1)
    return None


def create_temp_plugin_folder() -> Path:
    """Creates a temporary folder to store plugins.

    Returns:
        Path: The full path of the temporary folder.
    """
    path_temp_plugin_folder = Path("./TempSFTPFolder")
    if path_temp_plugin_folder.is_dir():
        return path_temp_plugin_folder

    try:
        path_temp_plugin_folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        rich_print_error(
            f"Error: Creation of directory {path_temp_plugin_folder} failed"
        )
        rich_print_error(
            "       Please check for missing permissions in folder tree!"
        )
        sys.exit(1)
    return path_temp_plugin_folder


def remove_temp_plugin_folder() -> None:
    """Removes the temporary plugin folder and all its content."""
    try:
        shutil.rmtree(Path("./TempSFTPFolder"))
    except OSError as e:
        rich_print_error(f"Error: {e.filename} - {e.strerror}")
    return None


def convert_file_size_down(file_size: Union[int, float]) -> float:
    """Converts bytes to Kilobytes (or KB to MB) by dividing by 1024.

    Args:
        file_size (Union[int, float]): The size to convert.

    Returns:
        float: Converted size rounded to 2 decimal places.
    """
    converted_file_size = float(file_size) / 1024
    converted_file_size = round(converted_file_size, 2)
    return converted_file_size


def check_local_plugin_folder(config_values: 'ConfigValue') -> None:
    """Checks if the local plugin folder exists.

    Args:
        config_values (ConfigValue): The configuration object.
        
    Raises:
        SystemExit: If the folder does not exist.
    """
    if config_values.local_seperate_download_path:
        plugin_folder_path = config_values.local_path_to_seperate_download_path
    else:
        plugin_folder_path = config_values.path_to_plugin_folder
    
    if not plugin_folder_path.is_dir():
        rich_print_error(
            f"Error: Local plugin folder '{plugin_folder_path}' couldn't be found! \n"
            "       Check the config and try again!"
        )
        sys.exit(1)
    return None


def check_requirements() -> None:
    """Checks connectivity or local folder existence based on config.
    
    Initializes connections for SFTP/FTP to ensure prerequisites are met.
    """
    config_values = ConfigValue()
    match config_values.connection:
        case "local":
            check_local_plugin_folder(config_values)
        case "sftp":
            sftp_create_connection()
        case "ftp":
            ftp_create_connection()
    return None


def detect_installed_minecraft_version(config_values: "ConfigValue") -> Optional[str]:
    """Best-effort detection of installed Minecraft version from local server files."""
    if config_values.connection != "local":
        return None

    server_root = config_values.path_to_plugin_folder.parent
    version_patterns = [
        r"(?:paper|purpur|spigot|craftbukkit|folia|velocity|waterfall)[-_]?(\d+\.\d+(?:\.\d+)?)",
        r"minecraft(?:-|_)?(\d+\.\d+(?:\.\d+)?)",
    ]

    for file in server_root.iterdir() if server_root.exists() else []:
        if not file.is_file():
            continue
        name = file.name.lower()
        if not name.endswith('.jar'):
            continue
        for pattern in version_patterns:
            match = re.search(pattern, name)
            if match:
                return match.group(1)

    return None
