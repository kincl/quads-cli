# QUADS Python CLI

A Python command-line interface for interacting with the QUADS API, featuring a beautiful Rich TUI (Text User Interface).

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

Or install directly:
```bash
pip install quads-lib rich requests
```

## Configuration

You can configure the application in three ways:

1. **Environment variables** (recommended):
```bash
export QUADS_API=quads2.rdu2.scalelab.redhat.com
export QUADS_EMAIL=your.email@example.com
export QUADS_PASSWORD=yourpassword
```

2. **Command-line arguments**:
```bash
python quads.py --api-url quads2.rdu2.scalelab.redhat.com --email your.email@example.com --password yourpassword <command>
```

3. **Config file** (optional):
Create `~/.quads/config.json`:
```json
{
  "api_url": "quads2.rdu2.scalelab.redhat.com",
  "email": "your.email@example.com",
  "password": "yourpassword"
}
```

## Usage

### Interactive TUI Mode

Launch the interactive Text User Interface:

```bash
python quads.py --tui
```

Or simply run without any arguments:

```bash
python quads.py
```

The TUI provides a menu-driven interface where you can:
- Navigate through options using numbers
- Enter required parameters interactively
- View results in beautifully formatted tables
- Return to the main menu after each operation

### Command-Line Mode

You can also use the traditional CLI mode with commands:

- `register` - Register a new user
- `available` - List available hosts
- `create_assignment` - Create a new assignment
- `get_assignments` - List assignments owned by current user
- `get_hosts [filter]` - List hosts, optionally filtered by cloud_id or hostname
- `add_host <cloud> <hostname>` - Add host to assignment
- `add_hosts <cloud> <count>` - Add multiple available hosts to assignment
- `inventory <cloud>` - Get inventory for cloud
- `terminate_assignment <id>` - Terminate an assignment

### Examples

```bash
# Register a new user
python quads.py register

# Show available hosts
python quads.py available

# Create a new assignment
python quads.py create_assignment

# List assignments
python quads.py get_assignments

# List all hosts
python quads.py get_hosts

# List hosts in cloud02
python quads.py get_hosts cloud02

# List hosts matching hostname
python quads.py get_hosts myserver

# Add a host to assignment
python quads.py add_host cloud02 host1.example.com

# Add 3 available hosts to assignment
python quads.py add_hosts cloud02 3

# Get inventory for cloud
python quads.py inventory cloud17

# Terminate an assignment
python quads.py terminate_assignment 100
```

## Features

- **Interactive TUI**: Menu-driven interface for easy navigation and operation
- **Rich TUI**: Beautiful terminal interface with tables, panels, and progress indicators
- **Dual Mode**: Both interactive TUI and traditional CLI modes supported
- **Error Handling**: Clear error messages and graceful error handling
- **Progress Indicators**: Visual feedback for long-running operations
- **Formatted Output**: Clean, readable tables and JSON output
- **Flexible Configuration**: Multiple ways to configure credentials
- **SSL Verification**: Certificate verification enabled by default for secure connections

## Requirements

- Python 3.7+
- quads-lib
- rich
- requests

