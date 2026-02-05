#!/usr/bin/env python3
"""
QUADS CLI Application - Python version with Rich TUI
A command-line interface for interacting with the QUADS API.
"""

import warnings

# Suppress ALL urllib3 warnings BEFORE importing requests/urllib3
# This catches warnings raised during module import
warnings.filterwarnings('ignore', module='urllib3')
warnings.filterwarnings('ignore', message='.*urllib3.*')
warnings.filterwarnings('ignore', message='.*OpenSSL.*')
warnings.filterwarnings('ignore', message='.*LibreSSL.*')
warnings.filterwarnings('ignore', message='.*Unverified HTTPS.*')
warnings.filterwarnings('ignore', message='.*certificate verification.*')

import argparse
import json
import os
import sys
import threading
from typing import Optional, List, Dict, Any
from urllib.parse import urljoin

# Suppress warnings during requests import
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    import requests
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.text import Text
from rich import box
from rich.prompt import Prompt
from textual.app import App, SystemCommand
from textual.widgets import Header, Footer, Static, ListView, ListItem, Label, Log, DataTable, TabbedContent, TabPane, Button, RichLog, Input, TextArea
from textual.containers import Container, ScrollableContainer
from textual.screen import ModalScreen
from textual.containers import Horizontal, Vertical
from textual import events
from textual.screen import Screen
from collections import defaultdict
from typing import Iterable

# Additional urllib3 warning suppression after imports
try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    try:
        urllib3.disable_warnings(urllib3.exceptions.NotOpenSSLWarning)
    except AttributeError:
        pass  # NotOpenSSLWarning may not exist in older urllib3 versions
except ImportError:
    pass

try:
    from urllib3.exceptions import InsecureRequestWarning, NotOpenSSLWarning
    warnings.filterwarnings('ignore', category=InsecureRequestWarning)
    warnings.filterwarnings('ignore', category=NotOpenSSLWarning)
except ImportError:
    pass

# Import quads_lib - required dependency
from quads_lib import QuadsApi


class QuadsClient:
    """Client for interacting with the QUADS API."""

    def __init__(self, api_url: str, email: str, password: str, verify_ssl: bool = False):
        self.api_url = api_url.rstrip('/')
        self.email = email
        self.password = password
        self.verify_ssl = verify_ssl
        self.token: Optional[str] = None
        self.session = requests.Session()
        self.session.verify = verify_ssl

        # Disable SSL warnings if verification is disabled
        if not verify_ssl:
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        # Initialize quads_lib - required
        try:
            self.quads_api = QuadsApi(
                username=email,
                password=password,
                base_url=f"https://{api_url}" if not api_url.startswith('http') else api_url
            )
        except Exception as e:
            # If initialization fails, we'll still have the API client methods
            # but quads_api will be None
            self.quads_api = None

    def _get_token(self) -> str:
        """Get authentication token, caching it."""
        if self.token:
            return self.token

        try:
            url = f"https://{self.api_url}/api/v3/login/"
            response = self.session.post(
                url,
                auth=(self.email, self.password),
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()

            # Extract token from response
            data = response.json()
            self.token = data.get('auth_token', '')
            if self.token == '':
                raise Exception("Failed to authenticate: Invalid credentials")
            return self.token
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to authenticate: {e}")
        except Exception as e:
            raise Exception(f"Error getting token: {e}")

    def _get_headers(self, authenticated: bool = True) -> Dict[str, str]:
        """Get request headers."""
        headers = {"Content-Type": "application/json"}
        if authenticated:
            try:
                headers["Authorization"] = f"Bearer {self._get_token()}"
            except Exception as e:
                raise Exception(f"Failed to get authentication headers: {e}")
        return headers

    def register(self) -> Dict[str, Any]:
        """Register a new user."""
        try:
            url = f"https://{self.api_url}/api/v3/register"
            response = self.session.post(
                url,
                json={"email": self.email, "password": self.password},
                headers=self._get_headers(authenticated=False)
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to register user: {e}")
        except Exception as e:
            raise Exception(f"Error registering user: {e}")

    def get_available_hosts(self) -> List[str]:
        """Get list of available hosts."""
        try:
            url = f"https://{self.api_url}/api/v3/available"
            response = self.session.get(
                url,
                params={"can_self_schedule": "true"},
                headers=self._get_headers(authenticated=False)
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to get available hosts: {e}")
        except Exception as e:
            raise Exception(f"Error getting available hosts: {e}")

    def create_assignment(self, description: str = "self-service test",
                         owner: str = None, qinq: int = 0, wipe: str = "true") -> Dict[str, Any]:
        """Create a new assignment."""
        try:
            if owner is None:
                owner = self.email.split('@')[0]

            url = f"http://{self.api_url}/api/v3/assignments/self"
            response = self.session.post(
                url,
                json={
                    "description": description,
                    "owner": owner,
                    "qinq": qinq,
                    "wipe": wipe
                },
                headers=self._get_headers()
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to create assignment: {e} response: {response.text}")
        except Exception as e:
            raise Exception(f"Error creating assignment: {e}")

    def get_assignments(self, owner: str = None, all_assignments: bool = False) -> List[Dict[str, Any]]:
        """Get assignments for a user or all assignments.

        Args:
            owner: Owner username to filter by. If None and all_assignments is False, uses current user.
            all_assignments: If True, returns all assignments regardless of owner.
        """
        try:
            url = f"https://{self.api_url}/api/v3/assignments"
            response = self.session.get(url, headers=self._get_headers())
            response.raise_for_status()
            assignments = response.json()

            # Return all assignments if requested
            if all_assignments:
                return assignments

            # Filter by owner if specified
            if owner is None:
                owner = self.email.split('@')[0]

            return [a for a in assignments if a.get('owner') == owner]
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to get assignments: {e}")
        except Exception as e:
            raise Exception(f"Error getting assignments: {e}")

    def terminate_assignment(self, assignment_id: int) -> Dict[str, Any]:
        """Terminate an assignment."""
        try:
            url = f"http://{self.api_url}/api/v3/assignments/terminate/{assignment_id}"
            response = self.session.post(url, headers=self._get_headers())
            response.raise_for_status()
            return response.json() if response.content else {}
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to terminate assignment: {e}")
        except Exception as e:
            raise Exception(f"Error terminating assignment: {e}")

    def add_host(self, cloud: str, hostname: str) -> Dict[str, Any]:
        """Add a host to an assignment."""
        try:
            url = f"http://{self.api_url}/api/v3/schedules"
            response = self.session.post(
                url,
                json={"cloud": cloud, "hostname": hostname},
                headers=self._get_headers()
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to add host: {e}")
        except Exception as e:
            raise Exception(f"Error adding host: {e}")

    def get_hosts(self, filter_value: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get hosts, optionally filtered by cloud or hostname."""
        url = f"https://{self.api_url}/api/v3/hosts"
        response = self.session.get(url, headers=self._get_headers())
        response.raise_for_status()
        hosts = response.json()

        if not filter_value:
            return hosts

        # Filter by cloud if filter starts with "cloud"
        if filter_value.startswith("cloud"):
            return [h for h in hosts if h.get('cloud', {}).get('name') == filter_value]
        else:
            # Filter by hostname
            return [h for h in hosts if filter_value.lower() in h.get('name', '').lower()]

    def get_inventory(self, cloud: str) -> Dict[str, Any]:
        """Get inventory for a cloud."""
        try:
            url = f"https://{self.api_url}/instack/{cloud}_ocpinventory.json"
            response = self.session.get(url, headers=self._get_headers(authenticated=False))
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to get inventory: {e}")
        except Exception as e:
            raise Exception(f"Error getting inventory: {e}")

    def get_vlans(self) -> List[Dict[str, Any]]:
        """Get list of VLANs."""
        try:
            url = f"https://{self.api_url}/api/v3/vlans"
            response = self.session.get(url, headers=self._get_headers())
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to get VLANs: {e}")
        except Exception as e:
            raise Exception(f"Error getting VLANs: {e}")


class QuadsTextualApp(App):
    """Textual-based TUI application."""

    # Enable mouse support for text selection
    ENABLE_MOUSE_SUPPORT = True

    BINDINGS = [
        ("d", "show_details", "Show Details"),
        ("/", "filter", "Filter"),
        ("q", "quit", "Quit"),
    ]

    CSS = """
    Screen {
        background: $surface;
    height: 100%;
    width: 100%;
    }

    .left-panel {
        border: solid $primary;
        padding: 1;
        width: 30%;
        height: 1fr;
    }

    .right-panel {
        border: solid $primary;
        padding: 1;
        width: 70%;
        height: 1fr;
    }

    .full-panel {
        border: solid $primary;
        padding: 1;
        width: 100%;
        height: 1fr;
    }

    #clouds-list {
        height: 1fr;
    }

    #assignments-table {
        height: 1fr;
    }

    DataTable {
        /* Allow key bindings to work */
        /* Enable text selection for copy/paste */
    }

    #modal-content {
        width: 1fr;
        height: 1fr;
    }

    #available-table {
        height: 1fr;
    }

    #hosts-table {
        height: 1fr;
    }

    #schedules-table {
        height: 1fr;
    }

    #vlans-table {
        height: 1fr;
    }

    TabbedContent {
        height: 1fr;
    }

    #notification-tray {
        height: 8;
        border: solid $primary;
        background: $surface;
        scrollbar-size: 1 1;
    }

    #modal-container {
        width: 80%;
        height: 80%;
        border: solid $primary;
        background: $surface;
    }

    #modal-title {
        text-style: bold;
        padding: 1;
        border-bottom: solid $primary;
    }

    #modal-content {
        width: 1fr;
        height: 1fr;
        padding: 1;
    }

    #close-button {
        margin: 1;
    }

    #filter-input {
        width: 1fr;
        margin: 1;
    }

    #apply-button, #cancel-button {
        margin: 1;
    }
    """

    def __init__(self, app: 'QuadsApp' = None):
        super().__init__()
        self.quads_app = app
        self.clouds_data = {}
        self.all_clouds_data = {}  # Store all clouds data
        self.selected_cloud = None
        self.available_hosts = []
        self.assignments_data = []
        self.all_assignments_data = []  # Store all assignments data
        self.vlans_data = []  # Store VLANs data
        self.filter_text = None  # Filter text (None means use current user, empty string means show all)
        self.quit_confirmed = False  # Track if quit has been confirmed

    def show_notification(self, message: str, severity: str = "info", timeout: float = 3, title: str = None) -> None:
        """Send notification to both toast and bottom tray."""
        # Call parent notify for toast
        super().notify(message, severity=severity, timeout=timeout, title=title)
        # Also add to notification tray
        try:
            notification_tray = self.query_one("#notification-tray")
            severity_colors = {
                "error": "ERROR",
                "warning": "WARNING",
                "success": "SUCCESS",
                "info": "INFO"
            }
            severity_label = severity_colors.get(severity, "INFO")
            # Write plain text to Log widget with newline - each message on its own line
            # Log widget automatically handles scrolling
            notification_tray.write(f"{severity_label}: {message}\n")
        except Exception:
            # If notification tray isn't ready, just use parent notify
            pass

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle cloud selection from the ListView."""
        if event.item:
            # Get the label from the ListItem
            try:
                # ListItem contains a Label widget - query for it
                label_widget = event.item.query_one(Label)
                if label_widget:
                    # Get the text from the label - render() returns a Text object
                    rendered_text = label_widget.render()
                    # Convert Text object to plain string
                    label_text = str(rendered_text).strip()

                    # Extract cloud name from label text (format: "cloud01 (10)")
                    cloud_name = label_text.split(' (')[0]  # Extract cloud name before the count

                    self.selected_cloud = cloud_name
                    self.show_hosts_for_cloud(cloud_name)
            except Exception as e:
                self.show_notification(f"Error handling cloud selection: {e}", severity="error", timeout=5)

    def show_hosts_for_cloud(self, cloud_name: str) -> None:
        """Display hosts for the selected cloud in a table."""
        try:
            hosts_table = self.query_one("#hosts-table")

            # Clear existing data (columns are already set in on_mount)
            hosts_table.clear()

            # Store host data indexed by row number for easy lookup
            if not hasattr(hosts_table, '_host_data'):
                hosts_table._host_data = {}
            hosts_table._host_data.clear()

            # Get hosts for this cloud
            if cloud_name in self.clouds_data:
                hosts = self.clouds_data[cloud_name]

                for idx, host in enumerate(hosts):
                    hostname = host.get('name', 'unknown')
                    model = host.get('model', 'unknown')
                    validated = str(host.get('validated', 'unknown'))

                    # Format interfaces
                    interfaces = host.get('interfaces', [])
                    interface_str = ", ".join([iface.get('name', 'unknown') for iface in interfaces[:3]])
                    if len(interfaces) > 3:
                        interface_str += f" (+{len(interfaces) - 3} more)"
                    if not interface_str:
                        interface_str = "None"

                    # Format disks
                    disks = host.get('disks', [])
                    disk_str = ", ".join([f"{disk.get('count', 1)}x {disk.get('disk_type', 'unknown')}" for disk in disks[:2]])
                    if len(disks) > 2:
                        disk_str += f" (+{len(disks) - 2} more)"
                    if not disk_str:
                        disk_str = "None"

                    # Add row to table and store host data by row index
                    hosts_table.add_row(hostname, model, validated, interface_str, disk_str)
                    hosts_table._host_data[idx] = host

                # self.show_notification(f"Displaying {len(hosts)} hosts for {cloud_name}", severity="info", timeout=2)
            else:
                hosts_table.clear()
                self.show_notification(f"No hosts found for {cloud_name}", severity="warning", timeout=3)
        except Exception as e:
            self.show_notification(f"Error displaying hosts: {e}", severity="error", timeout=5)

    def action_refresh(self) -> None:
        """Refresh all data from the API."""
        try:
            self.fetch_available_hosts()
            self.fetch_clouds_data()
            self.fetch_assignments()
            self.show_notification("Refreshing data...", severity="info", timeout=2)
        except Exception as e:
            self.show_notification(f"Error refreshing data: {e}", severity="error", timeout=5)

    def action_quit(self) -> None:
        """Quit the application with confirmation."""
        if not self.quit_confirmed:
            # First press - show confirmation
            self.quit_confirmed = True
            self.show_notification("Press 'q' again to quit", severity="warning", timeout=3)
            # Reset confirmation after 3 seconds
            self.set_timer(3.0, self._reset_quit_confirmation)
        else:
            # Second press - actually quit
            self.exit()

    def _reset_quit_confirmation(self) -> None:
        """Reset the quit confirmation state."""
        self.quit_confirmed = False

    def action_filter(self) -> None:
        """Show filter input dialog."""
        # Check if a modal is already open - if so, do nothing
        if hasattr(self, 'screen_stack') and self.screen_stack:
            for screen in self.screen_stack:
                if isinstance(screen, ModalScreen):
                    return  # Modal already open, do nothing

        # Get current user for default value
        current_user = None
        if self.quads_app and self.quads_app.client.email:
            current_user = self.quads_app.client.email.split('@')[0]

        # Default filter text is current user if filter_text is None
        default_filter = self.filter_text if self.filter_text is not None else (current_user if current_user else "")

        # Create filter input modal
        class FilterInputScreen(ModalScreen):
            BINDINGS = [("escape", "close", "Close"), ("enter", "apply_filter", "Apply")]

            def __init__(self, app_instance, default_value: str):
                super().__init__()
                self.app_instance = app_instance
                self.default_value = default_value

            def compose(self):
                yield Container(
                    Static("Filter by owner (leave empty for all, press Enter to apply)", id="modal-title"),
                    Input(value=self.default_value, placeholder="Enter owner username or leave empty for all", id="filter-input"),
                    Button("Apply", id="apply-button", variant="primary"),
                    Button("Cancel", id="cancel-button"),
                    id="modal-container"
                )

            def on_mount(self):
                # Focus the input field
                input_widget = self.query_one("#filter-input")
                input_widget.focus()

            def on_input_submitted(self, event: Input.Submitted) -> None:
                if event.input.id == "filter-input":
                    self.action_apply_filter()

            def on_button_pressed(self, event: Button.Pressed) -> None:
                if event.button.id == "apply-button":
                    self.action_apply_filter()
                elif event.button.id == "cancel-button":
                    self.dismiss()

            def action_apply_filter(self) -> None:
                input_widget = self.query_one("#filter-input")
                filter_text = input_widget.value.strip()
                # Empty string means show all, None means use current user
                if filter_text == "":
                    self.app_instance.filter_text = ""
                else:
                    self.app_instance.filter_text = filter_text
                self.dismiss()
                # Refresh data with new filter
                self.app_instance.fetch_clouds_data()
                self.app_instance.fetch_assignments()
                if filter_text == "":
                    self.app_instance.show_notification("Showing all items", severity="info", timeout=2)
                else:
                    self.app_instance.show_notification(f"Filtering by owner: {filter_text}", severity="info", timeout=2)

            def action_close(self) -> None:
                self.dismiss()

        # Push the modal screen
        self.push_screen(FilterInputScreen(self, default_filter))

    def action_show_details(self) -> None:
        """Show JSON details of selected item in a modal (bound to 'd' key)."""
        # Check if a modal is already open - if so, do nothing
        if hasattr(self, 'screen_stack') and self.screen_stack:
            # Check if any screen in the stack is a ModalScreen
            for screen in self.screen_stack:
                if isinstance(screen, ModalScreen):
                    return  # Modal already open, do nothing

        try:
            tabbed_content = self.query_one("#main-tabs")
            active_tab = tabbed_content.active
            active_pane = tabbed_content.active_pane

            # Determine which tab is active by checking the active_pane ID first (most reliable)
            # Tab order in compose: Clouds, Assignments, Available, Schedules, VLANs
            is_clouds_tab = False
            is_assignments_tab = False
            is_available_tab = False
            is_vlans_tab = False

            # Check by pane ID first (most reliable)
            # Check by pane ID first (most reliable)
            if active_pane and hasattr(active_pane, 'id') and active_pane.id == "assignments-tab":
                is_assignments_tab = True
            # Check by tab number - user reported tab-2 is Assignments
            elif active_tab == "tab-1":
                is_clouds_tab = True
            elif active_tab == "tab-2":
                is_assignments_tab = True
            elif active_tab == "tab-3":
                is_available_tab = True
            elif active_tab == "tab-4":
                is_vlans_tab = True

            # Handle different tabs
            if is_clouds_tab:  # Clouds tab
                # Check which widget has focus - hosts table or clouds list
                focused = self.focused

                # First, check if clouds list has focus - prioritize this
                try:
                    clouds_list = self.query_one("#clouds-list")
                    if focused == clouds_list:
                        # Get the highlighted item from the ListView
                        highlighted_index = clouds_list.highlighted
                        cloud_name = None

                        if highlighted_index is not None and highlighted_index >= 0:
                            # Try to get cloud name from the highlighted item in ListView
                            try:
                                # ListView stores items in _nodes list
                                if hasattr(clouds_list, '_nodes') and highlighted_index < len(clouds_list._nodes):
                                    item = clouds_list._nodes[highlighted_index]
                                    if item:
                                        label_widget = item.query_one(Label)
                                        if label_widget:
                                            rendered_text = label_widget.render()
                                            label_text = str(rendered_text).strip()
                                            cloud_name = label_text.split(' (')[0]  # Extract cloud name before the count
                            except Exception:
                                pass

                            # Fallback: get cloud name from sorted list using highlighted index
                            if not cloud_name:
                                sorted_clouds = sorted(self.clouds_data.keys())
                                if highlighted_index < len(sorted_clouds):
                                    cloud_name = sorted_clouds[highlighted_index]

                        # If we still don't have a cloud name, use selected_cloud
                        if not cloud_name:
                            cloud_name = self.selected_cloud

                        if cloud_name:
                            # Show cloud JSON
                            cloud_data = {
                                'name': cloud_name,
                                'hosts': self.clouds_data.get(cloud_name, [])
                            }
                            self.show_json_modal(cloud_data, f"Cloud: {cloud_name}")
                            return
                        else:
                            self.show_notification("Please select a cloud first", severity="warning", timeout=2)
                            return
                except Exception as e:
                    # If clouds list has focus but we hit an error, still try to use selected_cloud
                    if focused == clouds_list and self.selected_cloud:
                        cloud_data = {
                            'name': self.selected_cloud,
                            'hosts': self.clouds_data.get(self.selected_cloud, [])
                        }
                        self.show_json_modal(cloud_data, f"Cloud: {self.selected_cloud}")
                        return

                # If hosts table has focus, show the selected host's JSON
                try:
                    hosts_table = self.query_one("#hosts-table")
                    if focused == hosts_table and hasattr(hosts_table, '_host_data') and hosts_table._host_data:
                        cursor_row = hosts_table.cursor_row
                        if cursor_row is None or cursor_row < 0:
                            if hosts_table.row_count > 0:
                                hosts_table.cursor_row = 0
                                cursor_row = 0
                            else:
                                self.show_notification("No hosts available", severity="warning", timeout=2)
                                return

                        # Get host by row index
                        host = hosts_table._host_data.get(cursor_row)
                        if host:
                            self.show_json_modal(host, f"Host: {host.get('name', 'unknown')}")
                            return
                        else:
                            self.show_notification("Could not find host data", severity="warning", timeout=2)
                            return
                except Exception:
                    pass

                # Fallback: if hosts table has data and a cursor (but not focused), show that host
                # Only do this if clouds list is NOT focused
                try:
                    clouds_list = self.query_one("#clouds-list")
                    if focused != clouds_list:
                        hosts_table = self.query_one("#hosts-table")
                        if hasattr(hosts_table, '_host_data') and hosts_table._host_data:
                            cursor_row = hosts_table.cursor_row
                            if cursor_row is not None and cursor_row >= 0:
                                host = hosts_table._host_data.get(cursor_row)
                                if host:
                                    self.show_json_modal(host, f"Host: {host.get('name', 'unknown')}")
                                    return
                except Exception:
                    pass

                # Final fallback: show selected cloud if one exists
                if self.selected_cloud:
                    cloud_data = {
                        'name': self.selected_cloud,
                        'hosts': self.clouds_data.get(self.selected_cloud, [])
                    }
                    self.show_json_modal(cloud_data, f"Cloud: {self.selected_cloud}")
                    return
                else:
                    self.show_notification("Please select a cloud or host first", severity="warning", timeout=2)
                    return

            elif is_assignments_tab:  # Assignments tab
                assignments_table = self.query_one("#assignments-table")
                if not hasattr(assignments_table, '_assignment_data') or not assignments_table._assignment_data:
                    self.show_notification("No assignments loaded", severity="warning", timeout=2)
                    return

                # Get the currently selected/cursor row - DataTable uses cursor_row
                cursor_row = assignments_table.cursor_row

                # If no row is selected, try to select the first row
                if cursor_row is None or cursor_row < 0:
                    if assignments_table.row_count > 0:
                        assignments_table.cursor_row = 0
                        cursor_row = 0
                    else:
                        self.show_notification("No assignments available", severity="warning", timeout=2)
                        return

                # Ensure cursor_row is valid
                if cursor_row >= assignments_table.row_count:
                    cursor_row = assignments_table.row_count - 1
                    assignments_table.cursor_row = cursor_row

                # Get assignment by row index (we store them by index now)
                assignment = assignments_table._assignment_data.get(cursor_row)

                if not assignment:
                    # Fallback: try to get from assignments_data if not found
                    if cursor_row < len(self.assignments_data):
                        assignment = self.assignments_data[cursor_row]

                if not assignment:
                    self.show_notification(f"Could not find assignment data for row {cursor_row}. Total rows: {len(assignments_table._assignment_data)}", severity="error", timeout=3)
                    return

                # Show modal with JSON
                self.show_json_modal(assignment, f"Assignment (ID: {assignment.get('id', 'unknown')})")
                return

            elif is_vlans_tab:  # VLANs tab
                vlans_table = self.query_one("#vlans-table")
                if not hasattr(vlans_table, '_vlan_data') or not vlans_table._vlan_data:
                    self.show_notification("No VLANs loaded", severity="warning", timeout=2)
                    return

                # Get the currently selected/cursor row - DataTable uses cursor_row
                cursor_row = vlans_table.cursor_row

                # If no row is selected, try to select the first row
                if cursor_row is None or cursor_row < 0:
                    if vlans_table.row_count > 0:
                        vlans_table.cursor_row = 0
                        cursor_row = 0
                    else:
                        self.show_notification("No VLANs available", severity="warning", timeout=2)
                        return

                # Ensure cursor_row is valid
                if cursor_row >= vlans_table.row_count:
                    cursor_row = vlans_table.row_count - 1
                    vlans_table.cursor_row = cursor_row

                # Get VLAN by row index (we store them by index now)
                vlan = vlans_table._vlan_data.get(cursor_row)

                if not vlan:
                    # Fallback: try to get from vlans_data if not found
                    if cursor_row < len(self.vlans_data):
                        vlan = self.vlans_data[cursor_row]

                if not vlan:
                    self.show_notification(f"Could not find VLAN data for row {cursor_row}. Total rows: {len(vlans_table._vlan_data)}", severity="error", timeout=3)
                    return

                # Show modal with JSON
                vlan_id = vlan.get('vlanid', 'unknown')
                self.show_json_modal(vlan, f"VLAN (ID: {vlan_id})")
                return

            # elif is_available_tab:  # Available tab
            #     try:
            #         available_table = self.query_one("#available-table")
            #         cursor_row = available_table.cursor_row

            #         if cursor_row is None or cursor_row < 0:
            #             if available_table.row_count > 0:
            #                 available_table.cursor_row = 0
            #                 cursor_row = 0
            #             else:
            #                 self.show_notification("No available hosts", severity="warning", timeout=2)
            #                 return

            #         # Ensure cursor_row is valid
            #         if cursor_row >= available_table.row_count:
            #             cursor_row = available_table.row_count - 1
            #             available_table.cursor_row = cursor_row

            #         # Get hostname from stored data
            #         if hasattr(available_table, '_hostname_data'):
            #             hostname = available_table._hostname_data.get(cursor_row)
            #             if hostname:
            #                 # Fetch full host data from API
            #                 if self.quads_app:
            #                     all_hosts = self.quads_app.client.get_hosts()
            #                     host = next((h for h in all_hosts if h.get('name') == hostname), None)
            #                     if host:
            #                         self.show_json_modal(host, f"Host: {hostname}")
            #                         return

            #                 # If we can't find full data, show what we have
            #                 host_data = {'name': hostname}
            #                 self.show_json_modal(host_data, f"Host: {hostname}")
            #                 return
            #         else:
            #             # Fallback: try to get from available_hosts list
            #             if cursor_row < len(self.available_hosts):
            #                 hostname = self.available_hosts[cursor_row]
            #                 # Fetch full host data from API
            #                 if self.quads_app:
            #                     all_hosts = self.quads_app.client.get_hosts()
            #                     host = next((h for h in all_hosts if h.get('name') == hostname), None)
            #                     if host:
            #                         self.show_json_modal(host, f"Host: {hostname}")
            #                         return
            #                 host_data = {'name': hostname}
            #                 self.show_json_modal(host_data, f"Host: {hostname}")
            #                 return
            #             else:
            #                 self.show_notification("Could not find hostname data", severity="warning", timeout=2)
            #                 return
            #     except Exception as e:
            #         self.show_notification(f"Error showing available host details: {e}", severity="error", timeout=5)
            #         return
            else:
                # Debug: show what tab we think we're on
                self.show_notification(f"Unknown tab: active={active_tab}, pane={active_pane}", severity="warning", timeout=3)
                return

        except Exception as e:
            self.show_notification(f"Error showing details: {e}", severity="error", timeout=5)

    # def on_key(self, event: events.Key) -> None:
    #     """Handle key presses globally."""
    #     # If 'd' is pressed, show details for the current tab
    #     if event.key == "d":
    #         try:
    #             tabbed_content = self.query_one("#main-tabs")
    #             # Stop the event and show details regardless of focus
    #             event.stop()
    #             self.action_show_details()
    #             return
    #         except Exception:
    #             pass
    #     # Let other keys pass through - don't call super() as App doesn't have on_key

    def show_json_modal(self, data: Dict[str, Any], title: str) -> None:
        """Display a modal with the JSON representation of any data."""
        # Check if a modal is already open - if so, do nothing
        if hasattr(self, 'screen_stack') and self.screen_stack:
            # Check if any screen in the stack is a ModalScreen
            for screen in self.screen_stack:
                if isinstance(screen, ModalScreen):
                    return  # Modal already open, do nothing

        try:
            # Format JSON
            json_str = json.dumps(data, indent=2)

            # Create modal screen
            class JsonDetailScreen(ModalScreen):
                BINDINGS = [("escape", "close", "Close"), ("q", "close", "Close")]

                def __init__(self, data: Dict[str, Any], json_text: str, title_text: str):
                    super().__init__()
                    self.data = data
                    self.json_text = json_text
                    self.title_text = title_text

                def compose(self):
                    yield Container(
                        Static(self.title_text, id="modal-title"),
                        TextArea(self.json_text, id="modal-content", read_only=True),
                        Button("Close", id="close-button", variant="primary"),
                        id="modal-container"
                    )

                def on_button_pressed(self, event: Button.Pressed) -> None:
                    if event.button.id == "close-button":
                        self.dismiss()

                def action_close(self) -> None:
                    self.dismiss()

            # Push the modal screen
            self.push_screen(JsonDetailScreen(data, json_str, title))
        except Exception as e:
            self.show_notification(f"Error displaying JSON modal: {e}", severity="error", timeout=5)

    def show_assignment_json_modal(self, assignment: Dict[str, Any]) -> None:
        """Display a modal with the JSON representation of an assignment."""
        self.show_json_modal(assignment, f"Assignment Details (ID: {assignment.get('id', 'unknown')})")

    def get_system_commands(self, screen: Screen) -> Iterable[SystemCommand]:
        """Add custom commands to the command palette."""
        # Yield default commands first
        yield from super().get_system_commands(screen)
        # Then add our custom command
        yield SystemCommand(
            title="Refresh",
            help="Refresh the clouds data from the API",
            callback=self.action_refresh
        )

    def _fetch_available_hosts_thread(self):
        """Fetch available hosts from the API in a background thread."""
        if not self.quads_app:
            return

        try:
            self.call_from_thread(self.show_notification, "Fetching available hosts...", severity="info", timeout=2)
            available_hosts = self.quads_app.client.get_available_hosts()
            self.available_hosts = available_hosts

            # Update the available hosts table (must be called from main thread)
            def update_ui():
                try:
                    available_table = self.query_one("#available-table")
                    available_table.clear()

                    # Store hostname data indexed by row number for easy lookup
                    if not hasattr(available_table, '_hostname_data'):
                        available_table._hostname_data = {}
                    available_table._hostname_data.clear()

                    for idx, hostname in enumerate(available_hosts):
                        available_table.add_row(hostname)
                        available_table._hostname_data[idx] = hostname

                    self.show_notification(f"Loaded {len(available_hosts)} available hosts", severity="success", timeout=2)
                except Exception as e:
                    self.show_notification(f"Error updating available hosts table: {e}", severity="error", timeout=5)

            self.call_from_thread(update_ui)
        except Exception as e:
            self.call_from_thread(self.show_notification, f"Error fetching available hosts: {e}", severity="error", timeout=5)

    def fetch_available_hosts(self):
        """Start fetching available hosts in a background thread."""
        thread = threading.Thread(target=self._fetch_available_hosts_thread, daemon=True)
        thread.start()

    def _fetch_vlans_thread(self):
        """Fetch VLANs from the API in a background thread."""
        if not self.quads_app:
            return

        try:
            self.call_from_thread(self.show_notification, "Fetching VLANs...", severity="info", timeout=2)
            vlans = self.quads_app.client.get_vlans()
            self.vlans_data = vlans

            # Update the VLANs table (must be called from main thread)
            def update_ui():
                try:
                    vlans_table = self.query_one("#vlans-table")
                    vlans_table.clear()

                    # Store VLAN data indexed by row number for easy lookup
                    if not hasattr(vlans_table, '_vlan_data'):
                        vlans_table._vlan_data = {}
                    vlans_table._vlan_data.clear()

                    for idx, vlan in enumerate(vlans):
                        vlanid = str(vlan.get('vlan_id', 'unknown'))
                        iprange = str(vlan.get('ip_range', 'unknown'))
                        netmask = str(vlan.get('netmask', 'unknown'))
                        gateway = str(vlan.get('gateway', 'unknown'))
                        ipfree = str(vlan.get('ip_free', 'unknown'))
                        owner = str(vlan.get('user', 'unknown'))
                        ticket = str(vlan.get('ticket', 'unknown'))
                        cloud = vlan.get('cloud', {})
                        if isinstance(cloud, dict):
                            cloud_name = cloud.get('name', 'unknown')
                        else:
                            cloud_name = str(cloud) if cloud else 'unknown'

                        # Add row and store VLAN data by row index
                        vlans_table.add_row(vlanid, iprange, netmask, gateway, ipfree, owner, ticket, cloud_name)
                        # Store VLAN data indexed by row number (0-based)
                        vlans_table._vlan_data[idx] = vlan

                    self.show_notification(f"Loaded {len(vlans)} VLANs", severity="success", timeout=2)
                except Exception as e:
                    self.show_notification(f"Error updating VLANs table: {e}", severity="error", timeout=5)

            self.call_from_thread(update_ui)
        except Exception as e:
            self.call_from_thread(self.show_notification, f"Error fetching VLANs: {e}", severity="error", timeout=5)

    def fetch_vlans(self):
        """Start fetching VLANs in a background thread."""
        thread = threading.Thread(target=self._fetch_vlans_thread, daemon=True)
        thread.start()

    def _fetch_assignments_thread(self):
        """Fetch assignments from the API in a background thread."""
        if not self.quads_app:
            return

        try:
            # Determine filter text - None means use current user, empty string means show all
            if self.filter_text is None:
                # Default to current user
                current_user = self.quads_app.client.email.split('@')[0] if self.quads_app.client.email else None
                filter_text = current_user
                self.call_from_thread(self.show_notification, f"Fetching assignments for {filter_text}...", severity="info", timeout=2)
            elif self.filter_text == "":
                filter_text = None  # Show all
                self.call_from_thread(self.show_notification, "Fetching all assignments...", severity="info", timeout=2)
            else:
                filter_text = self.filter_text
                self.call_from_thread(self.show_notification, f"Fetching assignments for {filter_text}...", severity="info", timeout=2)

            # Get all assignments
            all_assignments = self.quads_app.client.get_assignments(all_assignments=True)
            self.all_assignments_data = all_assignments

            # Filter assignments by owner if filter_text is set
            if filter_text:
                # Filter assignments by owner
                assignments = [a for a in all_assignments if a.get('owner') == filter_text]
            else:
                # Show all assignments
                assignments = all_assignments

            self.assignments_data = assignments

            # Update the assignments table (must be called from main thread)
            def update_ui():
                try:
                    assignments_table = self.query_one("#assignments-table")
                    assignments_table.clear()

                    # Store assignment data indexed by row number for easy lookup
                    if not hasattr(assignments_table, '_assignment_data'):
                        assignments_table._assignment_data = {}
                    assignments_table._assignment_data.clear()

                    for idx, assignment in enumerate(assignments):
                        assignment_id = str(assignment.get('id', 'unknown'))
                        owner = assignment.get('owner', 'unknown')
                        description = assignment.get('description', 'unknown')
                        cloud = assignment.get('cloud', {}).get('name', 'unknown') if isinstance(assignment.get('cloud'), dict) else str(assignment.get('cloud', 'unknown'))
                        # Convert boolean 'active' to readable string
                        active = assignment.get('active', 'unknown')
                        if isinstance(active, bool):
                            status = 'Active' if active else 'Inactive'
                        else:
                            status = str(active)
                        # Add row and store assignment data by row index
                        assignments_table.add_row(assignment_id, owner, description, cloud, status)
                        # Store assignment data indexed by row number (0-based)
                        assignments_table._assignment_data[idx] = assignment

                    if filter_text:
                        self.show_notification(f"Loaded {len(assignments)} assignments for {filter_text}. Press '/' to change filter.", severity="success", timeout=2)
                    else:
                        self.show_notification(f"Loaded {len(assignments)} assignments (all). Press '/' to filter.", severity="success", timeout=2)
                except Exception as e:
                    self.show_notification(f"Error updating assignments table: {e}", severity="error", timeout=5)

            self.call_from_thread(update_ui)
        except Exception as e:
            self.call_from_thread(self.show_notification, f"Error fetching assignments: {e}", severity="error", timeout=5)

    def fetch_assignments(self):
        """Start fetching assignments in a background thread."""
        thread = threading.Thread(target=self._fetch_assignments_thread, daemon=True)
        thread.start()

    def _fetch_data(self):
        """Fetch all data after widgets are ready."""
        # Fetch data - widgets are mounted
        if self.quads_app:
            try:
                self.show_notification(f"Fetching data...", severity="error", timeout=5)
                # Fetch all data
                self.fetch_available_hosts()
                self.fetch_clouds_data()
                self.fetch_assignments()
                self.fetch_vlans()
            except Exception as e:
                self.show_notification(f"Error fetching data: {e}", severity="error", timeout=5)
        else:
            try:
                hosts_table = self.query_one("#hosts-table")
                hosts_table.clear()
                self.show_notification("No QUADS app provided!", severity="error", timeout=5)
            except Exception as e:
                self.show_notification(f"Error: {e}", severity="error", timeout=5)

    def _fetch_clouds_data_thread(self):
        """Fetch clouds data in a background thread."""
        if not self.quads_app:
            # If no quads app, show toast and placeholder
            self.call_from_thread(self.show_notification, "No QUADS app connection", severity="error", timeout=5)
            def update_ui():
                try:
                    clouds_list = self.query_one("#clouds-list")
                    clouds_list.append(ListItem(Label("No connection")))
                    hosts_table = self.query_one("#hosts-table")
                    hosts_table.clear()
                except Exception as e:
                    self.show_notification(f"Error displaying no connection message: {e}", severity="error", timeout=5)
            self.call_from_thread(update_ui)
            return

        try:
            # Determine filter text - None means use current user, empty string means show all
            if self.filter_text is None:
                # Default to current user
                current_user = self.quads_app.client.email.split('@')[0] if self.quads_app.client.email else None
                filter_text = current_user
                self.call_from_thread(self.show_notification, f"Fetching clouds for {filter_text}...", severity="info", timeout=2)
            elif self.filter_text == "":
                filter_text = None  # Show all
                self.call_from_thread(self.show_notification, "Fetching all clouds...", severity="info", timeout=2)
            else:
                filter_text = self.filter_text
                self.call_from_thread(self.show_notification, f"Fetching clouds for {filter_text}...", severity="info", timeout=2)

            # Update status before API call
            self.call_from_thread(self.show_notification, "Calling QUADS API...", severity="info", timeout=2)

            # Call the API
            all_hosts = self.quads_app.client.get_hosts()

            # Show status after API call
            self.call_from_thread(self.show_notification, f"Fetched {len(all_hosts)} hosts, processing...", severity="info", timeout=2)

            # Group hosts by cloud
            all_clouds_data = defaultdict(list)
            for host in all_hosts:
                cloud_name = "Unknown"
                if isinstance(host.get('cloud'), dict):
                    cloud_name = host.get('cloud', {}).get('name', 'Unknown')
                elif host.get('cloud'):
                    cloud_name = str(host.get('cloud'))
                all_clouds_data[cloud_name].append(host)

            # Store all clouds data
            self.all_clouds_data = all_clouds_data

            # Filter clouds based on filter_text
            if filter_text:
                # Get assignments to find which clouds are allocated to the filtered user
                try:
                    assignments = self.quads_app.client.get_assignments(all_assignments=True)
                    # Get clouds from active assignments for the filtered user
                    allocated_clouds = set()
                    for assignment in assignments:
                        if assignment.get('active') is True:
                            owner = assignment.get('owner', '')
                            if owner == filter_text:
                                cloud = assignment.get('cloud', {})
                                if isinstance(cloud, dict):
                                    cloud_name = cloud.get('name')
                                else:
                                    cloud_name = str(cloud) if cloud else None
                                if cloud_name:
                                    allocated_clouds.add(cloud_name)

                    # Filter clouds_data to only include allocated clouds for the filtered user
                    self.clouds_data = {k: v for k, v in all_clouds_data.items() if k in allocated_clouds}
                except Exception as e:
                    # If we can't get assignments, fall back to all clouds
                    self.call_from_thread(self.show_notification, f"Could not filter by user assignments: {e}. Showing all clouds.", severity="warning", timeout=3)
                    self.clouds_data = all_clouds_data
            else:
                # Show all clouds
                self.clouds_data = all_clouds_data

            # Update the clouds list (must be called from main thread)
            def update_ui():
                try:
                    # Query the widget using the correct selector - just the ID
                    clouds_list = self.query_one("#clouds-list")

                    # Always clear existing items first
                    clouds_list.clear()

                    # Update hosts panel - clear it when switching filters
                    hosts_table = self.query_one("#hosts-table")
                    hosts_table.clear()
                    # Clear selected cloud when switching filters
                    self.selected_cloud = None

                    # Check if we have clouds to display
                    if not self.clouds_data:
                        self.show_notification("No clouds found for current filter", severity="warning", timeout=3)
                        return

                    # Add each cloud as a ListItem
                    sorted_clouds = sorted(self.clouds_data.keys())
                    for cloud in sorted_clouds:
                        host_count = len(self.clouds_data[cloud])
                        item = ListItem(Label(f"{cloud} ({host_count})"))
                        clouds_list.append(item)

                    # Show success toast
                    if filter_text:
                        self.show_notification(f"Successfully loaded {len(self.clouds_data)} clouds for {filter_text} with {len(all_hosts)} total hosts. Press '/' to change filter.", severity="success", timeout=3)
                    else:
                        self.show_notification(f"Successfully loaded {len(self.clouds_data)} clouds (all) with {len(all_hosts)} total hosts. Press '/' to filter.", severity="success", timeout=3)
                except Exception as query_error:
                    # Show error toast
                    error_msg = f"Error updating clouds list: {query_error}"
                    self.show_notification(error_msg, severity="error", timeout=10)
                    try:
                        hosts_table = self.query_one("#hosts-table")
                        hosts_table.clear()
                    except Exception as e:
                        self.show_notification(f"Error updating error message: {e}", severity="error", timeout=5)

            self.call_from_thread(update_ui)
        except Exception as e:
            # Show error toast
            self.call_from_thread(self.show_notification, f"API Error: {e}", severity="error", timeout=5)
            def update_error_ui():
                try:
                    clouds_list = self.query_one("#clouds-list")
                    clouds_list.clear()
                    clouds_list.append(ListItem(Label("Error - see toast")))
                except Exception as e:
                    self.show_notification(f"Error displaying error in clouds list: {e}", severity="error", timeout=5)
                try:
                    hosts_table = self.query_one("#hosts-table")
                    hosts_table.clear()
                except Exception as e:
                    self.show_notification(f"Error updating hosts table with error message: {e}", severity="error", timeout=5)
            self.call_from_thread(update_error_ui)

    def fetch_clouds_data(self):
        """Start fetching clouds data in a background thread."""
        thread = threading.Thread(target=self._fetch_clouds_data_thread, daemon=True)
        thread.start()

    def compose(self):
        """Create child widgets for the app."""
        yield Header()
        with TabbedContent("Clouds", "Assignments", "Available", "Schedules", "VLANs", id="main-tabs"):
            # Clouds tab
            with TabPane("Clouds"):
                with Horizontal():
                    with Vertical(classes="left-panel"):
                        yield Label("Clouds", id="clouds-title")
                        yield ListView(id="clouds-list")
                    with Vertical(classes="right-panel"):
                        yield Label("Hosts", id="hosts-title")
                        yield DataTable(id="hosts-table")

            # Assignments tab - single panel showing active assignments
            with TabPane("Assignments", id="assignments-tab"):
                with Vertical(classes="full-panel"):
                    yield Label("Assignments", id="assignments-title")
                    yield DataTable(id="assignments-table")

            # Available tab - single panel showing available nodes
            with TabPane("Available"):
                with Vertical(classes="full-panel"):
                    yield Label("Available Hosts", id="available-title")
                    yield DataTable(id="available-table")

            # Schedules tab - single panel showing schedules
            with TabPane("Schedules", id="schedules-tab"):
                with Vertical(classes="full-panel"):
                    yield Label("Schedules", id="schedules-title")
                    yield DataTable(id="schedules-table")

            # VLANs tab - single panel showing VLANs
            with TabPane("VLANs", id="vlans-tab"):
                with Vertical(classes="full-panel"):
                    yield Label("VLANs", id="vlans-title")
                    yield DataTable(id="vlans-table")

        yield Log(id="notification-tray")
        yield Footer()

    def on_mount(self):
        """Called when app starts."""
        # Initialize UI immediately - setup tables
        try:
            hosts_table = self.query_one("#hosts-table")
            # Use add_column with keys to enable sorting
            hosts_table.add_column("Hostname", key="hostname")
            hosts_table.add_column("Model", key="model")
            hosts_table.add_column("Validated", key="validated")
            hosts_table.add_column("Interfaces", key="interfaces")
            hosts_table.add_column("Disks", key="disks")
            # Store sort state for hosts table
            hosts_table._sort_state = {}

            assignments_table = self.query_one("#assignments-table")
            # Use add_column with keys to enable sorting
            assignments_table.add_column("ID", key="id")
            assignments_table.add_column("Owner", key="owner")
            assignments_table.add_column("Description", key="description")
            assignments_table.add_column("Cloud", key="cloud")
            assignments_table.add_column("Status", key="status")
            # Store sort state for assignments table
            assignments_table._sort_state = {}

            available_table = self.query_one("#available-table")
            # Use add_column with keys to enable sorting
            available_table.add_column("Hostname", key="hostname")
            # Store sort state for available table
            available_table._sort_state = {}

            schedules_table = self.query_one("#schedules-table")
            # Use add_column with keys to enable sorting
            schedules_table.add_column("ID", key="id")
            schedules_table.add_column("Cloud", key="cloud")
            schedules_table.add_column("Hostname", key="hostname")
            schedules_table.add_column("Start", key="start")
            schedules_table.add_column("End", key="end")
            # Store sort state for schedules table
            schedules_table._sort_state = {}

            vlans_table = self.query_one("#vlans-table")
            # Use add_column with keys to enable sorting
            vlans_table.add_column("VLANID", key="vlanid")
            vlans_table.add_column("IPRange", key="iprange")
            vlans_table.add_column("NetMask", key="netmask")
            vlans_table.add_column("Gateway", key="gateway")
            vlans_table.add_column("IPFree", key="ipfree")
            vlans_table.add_column("Owner", key="owner")
            vlans_table.add_column("Ticket", key="ticket")
            vlans_table.add_column("Cloud", key="cloud")
            # Store sort state for vlans table
            vlans_table._sort_state = {}

        except Exception as e:
            # If we can't find the widget, something is wrong with the layout
            self.show_notification(f"Error initializing UI: {e}", severity="error", timeout=5)
            return

        # Use set_timer to ensure widgets are fully ready before fetching data
        # Use a longer delay to ensure all widgets are mounted
        self.set_timer(0.5, self._fetch_data)

    def on_data_table_header_selected(self, event) -> None:
        """Handle column header clicks to enable sorting."""
        table = event.data_table
        column_key = event.column_key

        # Get or initialize sort state for this column
        if not hasattr(table, '_sort_state'):
            table._sort_state = {}

        # Toggle sort order (True = descending, False = ascending)
        reverse = table._sort_state.get(column_key, False)
        table._sort_state[column_key] = not reverse

        # Sort the table by the clicked column
        table.sort(column_key, reverse=not reverse)





class QuadsApp:
    """Main application class with Rich TUI."""

    def __init__(self, client: QuadsClient):
        self.client = client
        self.console = Console()

    def show_available_hosts(self):
        """Display available hosts in a table."""
        with self.console.status("[bold green]Fetching available hosts..."):
            try:
                hosts = self.client.get_available_hosts()
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")
                return

        if not hosts:
            self.console.print("[yellow]No available hosts found.[/yellow]")
            return

        table = Table(title="Available Hosts", box=box.ROUNDED, show_header=True, header_style="bold magenta")
        table.add_column("NUM", justify="right", style="cyan", no_wrap=True)
        table.add_column("HOSTNAME", style="green")

        for idx, hostname in enumerate(hosts, 1):
            table.add_row(str(idx), hostname)

        self.console.print(table)
        self.console.print(f"\n[bold]Total available hosts:[/bold] {len(hosts)}")

    def show_hosts(self, filter_value: Optional[str] = None):
        """Display hosts in a detailed table."""
        filter_text = f" for {filter_value}" if filter_value else ""
        with self.console.status(f"[bold green]Fetching hosts{filter_text}..."):
            try:
                hosts = self.client.get_hosts(filter_value)
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")
                return

        if not hosts:
            self.console.print(f"[yellow]No hosts found{filter_text}.[/yellow]")
            return

        table = Table(title=f"Hosts{filter_text}", box=box.ROUNDED, show_header=True, header_style="bold magenta")
        table.add_column("NUM", justify="right", style="cyan", no_wrap=True)
        table.add_column("HOSTNAME", style="green", width=45)
        table.add_column("MODEL", style="yellow", width=10)
        table.add_column("DETAILS", style="white")

        for idx, host in enumerate(hosts, 1):
            name = host.get('name', 'unknown')
            model = host.get('model', 'unknown')

            # Format network interfaces
            interfaces = host.get('interfaces', [])
            interface_details = []
            if interfaces:
                for iface in sorted(interfaces, key=lambda x: x.get('name', '')):
                    if_name = iface.get('name', 'unknown')
                    if_mac = iface.get('mac_address', 'unknown')
                    if_speed = iface.get('speed', '0')
                    interface_details.append(f"{if_name}: MAC={if_mac}, Speed={if_speed}G")
            else:
                interface_details.append("None found")

            # Format disks
            disks = host.get('disks', [])
            disk_details = []
            if disks:
                for disk in disks:
                    disk_type = disk.get('disk_type', 'unknown')
                    disk_size = disk.get('size_gb', '0')
                    disk_count = disk.get('count', '1')
                    disk_details.append(f"{disk_count}x {disk_type}, {disk_size}GB")
            else:
                disk_details.append("None found")

            # Combine details
            details_lines = ["NETWORK INTERFACES:"] + [f"  {d}" for d in interface_details]
            details_lines.append("DISKS:")
            details_lines.extend([f"  {d}" for d in disk_details])
            details = "\n".join(details_lines)

            table.add_row(str(idx), name, model, details)

        self.console.print(table)
        self.console.print(f"\n[bold]Total hosts:[/bold] {len(hosts)}")

    def show_assignments(self):
        """Display assignments in a table."""
        username = self.client.email.split('@')[0]
        with self.console.status(f"[bold green]Fetching assignments for user {username}..."):
            try:
                assignments = self.client.get_assignments()
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")
                return

        if not assignments:
            self.console.print(f"[yellow]No assignments found for user {username}.[/yellow]")
            return

        table = Table(title=f"Assignments for {username}", box=box.ROUNDED, show_header=True, header_style="bold magenta")
        table.add_column("ID", justify="right", style="cyan", no_wrap=True)
        table.add_column("Owner", style="green")
        table.add_column("Description", style="yellow")
        table.add_column("Cloud", style="blue")
        table.add_column("Status", style="magenta")

        for assignment in assignments:
            assignment_id = str(assignment.get('id', 'unknown'))
            owner = assignment.get('owner', 'unknown')
            description = assignment.get('description', 'unknown')
            cloud = assignment.get('cloud', {}).get('name', 'unknown') if isinstance(assignment.get('cloud'), dict) else str(assignment.get('cloud', 'unknown'))
            # Use 'active' field to match TUI, convert boolean to readable string
            active = assignment.get('active', 'unknown')
            if isinstance(active, bool):
                status = 'Active' if active else 'Inactive'
            else:
                status = str(active)

            table.add_row(assignment_id, owner, description, cloud, status)

        self.console.print(table)
        self.console.print(f"\n[bold]Total assignments:[/bold] {len(assignments)}")

    def show_inventory(self, cloud: str):
        """Display inventory for a cloud."""
        with self.console.status(f"[bold green]Fetching inventory for {cloud}..."):
            try:
                inventory = self.client.get_inventory(cloud)
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")
                return

        # Display inventory as formatted JSON
        self.console.print(Panel(
            json.dumps(inventory, indent=2),
            title=f"Inventory for {cloud}",
            border_style="blue"
        ))

    def register_user(self):
        """Register a new user."""
        with self.console.status("[bold green]Registering user..."):
            try:
                result = self.client.register()
                self.console.print("[bold green]✓[/bold green] User registered successfully!")
                self.console.print(Panel(
                    json.dumps(result, indent=2),
                    title="Registration Result",
                    border_style="green"
                ))
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")

    def create_assignment(self):
        """Create a new assignment."""
        with self.console.status("[bold green]Creating assignment..."):
            try:
                result = self.client.create_assignment()
                self.console.print("[bold green]✓[/bold green] Assignment created successfully!")
                self.console.print(Panel(
                    json.dumps(result, indent=2),
                    title="Assignment Created",
                    border_style="green"
                ))
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")

    def add_host(self, cloud: str, hostname: str):
        """Add a host to an assignment."""
        with self.console.status(f"[bold green]Adding host {hostname} to {cloud}..."):
            try:
                result = self.client.add_host(cloud, hostname)
                self.console.print(f"[bold green]✓[/bold green] Host {hostname} added successfully!")
                self.console.print(Panel(
                    json.dumps(result, indent=2),
                    title="Host Added",
                    border_style="green"
                ))
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")

    def add_hosts(self, cloud: str, count: int):
        """Add multiple hosts to an assignment."""
        with self.console.status("[bold green]Fetching available hosts..."):
            try:
                available_hosts = self.client.get_available_hosts()
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")
                return

        if not available_hosts:
            self.console.print("[bold red]Error:[/bold red] No available hosts found")
            return

        actual_count = min(count, len(available_hosts))
        hosts_to_add = available_hosts[:actual_count]

        if actual_count < count:
            self.console.print(f"[yellow]Warning:[/yellow] Only {actual_count} hosts available (you requested {count})")

        self.console.print(f"[bold]Adding {actual_count} hosts to cloud {cloud}...[/bold]")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console
        ) as progress:
            task = progress.add_task(f"Adding hosts...", total=actual_count)

            for hostname in hosts_to_add:
                try:
                    result = self.client.add_host(cloud, hostname)
                    self.console.print(f"[green]✓[/green] Added host: {hostname}")
                except Exception as e:
                    self.console.print(f"[red]✗[/red] Failed to add {hostname}: {e}")
                progress.update(task, advance=1)

        self.console.print(f"[bold green]Completed adding hosts to cloud {cloud}[/bold green]")

    def terminate_assignment(self, assignment_id: int):
        """Terminate an assignment."""
        with self.console.status(f"[bold green]Terminating assignment {assignment_id}..."):
            try:
                result = self.client.terminate_assignment(assignment_id)
                self.console.print(f"[bold green]✓[/bold green] Assignment {assignment_id} terminated successfully!")
                if result:
                    self.console.print(Panel(
                        json.dumps(result, indent=2),
                        title="Termination Result",
                        border_style="green"
                    ))
            except Exception as e:
                self.console.print(f"[bold red]Error:[/bold red] {e}")


def load_config() -> Dict[str, str]:
    """Load configuration from environment variables or config file."""
    config = {
        'api_url': os.getenv('QUADS_API', 'quads2.rdu2.scalelab.redhat.com'),
        'email': os.getenv('QUADS_EMAIL', ''),
        'password': os.getenv('QUADS_PASSWORD', '')
    }

    # Try to load from config file
    config_file = os.path.expanduser('~/.quads/config.json')
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r') as f:
                file_config = json.load(f)
                config.update(file_config)
        except Exception:
            pass

    return config


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='QUADS CLI - Python version with Rich TUI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s register                   # Register a new user account
  %(prog)s available                  # Show available hosts
  %(prog)s create_assignment          # Create a new assignment
  %(prog)s get_assignments            # List assignments owned by current user
  %(prog)s get_hosts                  # List all hosts
  %(prog)s get_hosts cloud02          # List hosts in cloud02
  %(prog)s get_hosts myserver         # List hosts matching hostname 'myserver'
  %(prog)s add_host cloud02 host1.example.com  # Add host to your assignment
  %(prog)s add_hosts cloud02 3        # Add 3 available hosts to your assignment
  %(prog)s inventory cloud17          # Get inventory for cloud17
  %(prog)s terminate_assignment 100  # Terminate assignment with ID 100
        """
    )

    parser.add_argument('--api-url', help='QUADS API URL', default=None)
    parser.add_argument('--email', help='QUADS email', default=None)
    parser.add_argument('--password', help='QUADS password', default=None)
    parser.add_argument('--verify-ssl', action='store_true', default=True, help='Verify SSL certificates (default: True)')
    parser.add_argument('--no-verify-ssl', dest='verify_ssl', action='store_false', help='Disable SSL certificate verification')
    parser.add_argument('--tui', action='store_true', help='Launch interactive TUI mode')

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    subparsers.add_parser('register', help='Register a new user')
    subparsers.add_parser('available', help='List available hosts')
    subparsers.add_parser('create_assignment', help='Create assignment')
    subparsers.add_parser('get_assignments', help='List assignments owned by current user')

    get_hosts_parser = subparsers.add_parser('get_hosts', help='List hosts, optionally filtered by cloud_id or hostname')
    get_hosts_parser.add_argument('filter', nargs='?', help='Optional filter: cloud name or hostname')

    add_host_parser = subparsers.add_parser('add_host', help='Add host to assignment')
    add_host_parser.add_argument('cloud', help='Cloud environment (e.g., cloud01, cloud02)')
    add_host_parser.add_argument('hostname', help='Fully qualified hostname to add')

    add_hosts_parser = subparsers.add_parser('add_hosts', help='Add multiple available hosts to assignment')
    add_hosts_parser.add_argument('cloud', help='Cloud environment (e.g., cloud01, cloud02)')
    add_hosts_parser.add_argument('count', type=int, help='Number of hosts to add (integer)')

    inventory_parser = subparsers.add_parser('inventory', help='Get inventory for cloud')
    inventory_parser.add_argument('cloud', help='Cloud environment to get inventory for (e.g., cloud17)')

    terminate_parser = subparsers.add_parser('terminate_assignment', help='Terminate an assignment')
    terminate_parser.add_argument('assignment_id', type=int, help='Assignment ID to terminate')

    args = parser.parse_args()

    # Load configuration
    config = load_config()

    # Override with command line arguments
    api_url = args.api_url or config['api_url']
    email = args.email or config['email']
    password = args.password or config['password']

    # If TUI mode is requested or no command provided, launch TUI
    if args.tui or not args.command:
        # For TUI, prompt for credentials if not provided
        console = Console()
        if not email:
            email = Prompt.ask("QUADS Email")
        if not password:
            password = Prompt.ask("QUADS Password", password=True)

        if not email or not password:
            console.print("[bold red]Error:[/bold red] QUADS email and password are required")
            sys.exit(1)

        # Create client and app
        client = QuadsClient(api_url, email, password, verify_ssl=args.verify_ssl)
        app = QuadsApp(client)

        # Use Textual-based TUI
        textual_app = QuadsTextualApp(app)
        try:
            textual_app.run()
        except KeyboardInterrupt:
            console.print("\n[yellow]Goodbye![/yellow]")
            sys.exit(0)
        except Exception as e:
            console.print(f"[bold red]Unexpected error:[/bold red] {e}")
            sys.exit(1)
        return

    # CLI mode - command is required
    if not args.command:
        parser.print_help()
        sys.exit(1)

    if not email or not password:
        console = Console()
        console.print("[bold red]Error:[/bold red] QUADS email and password must be provided")
        console.print("Set QUADS_EMAIL and QUADS_PASSWORD environment variables, or use --email and --password flags")
        sys.exit(1)

    # Create client and app
    client = QuadsClient(api_url, email, password, verify_ssl=args.verify_ssl)
    app = QuadsApp(client)

    # Execute command
    try:
        if args.command == 'register':
            app.register_user()
        elif args.command == 'available':
            app.show_available_hosts()
        elif args.command == 'create_assignment':
            app.create_assignment()
        elif args.command == 'get_assignments':
            app.show_assignments()
        elif args.command == 'get_hosts':
            app.show_hosts(args.filter if hasattr(args, 'filter') else None)
        elif args.command == 'add_host':
            app.add_host(args.cloud, args.hostname)
        elif args.command == 'add_hosts':
            app.add_hosts(args.cloud, args.count)
        elif args.command == 'inventory':
            app.show_inventory(args.cloud)
        elif args.command == 'terminate_assignment':
            app.terminate_assignment(args.assignment_id)
    except KeyboardInterrupt:
        console = Console()
        console.print("\n[yellow]Operation cancelled by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console = Console()
        console.print(f"[bold red]Unexpected error:[/bold red] {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
