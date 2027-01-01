"""Connects MCP servers to the Sigmund 3 relay server"""

# When running OpenSesame >= 5 we don't show the option to switch back to
# Sigmund 2.
from libopensesame import metadata
only_sigmund3 = metadata.strict_version >= '5.0.0a0'

icon = 'help-faq'
label = "Sigmund 3"
tooltip = "Connect to Sigmund 3"
checkable = True
toolbar = {
    "index": 7,
    "separator_before": False,
    "separator_after": True
}
menu = {
    "index": 4,
    "submenu": "Tools"
}
settings = {
    "sigmund_mcp_relay_show_version_toggle": not only_sigmund3,
    "sigmund_mcp_relay_enabled": only_sigmund3,
    "sigmund_mcp_relay_visible": True,
    "sigmund_mcp_relay_review_actions": False,
    "sigmund_mcp_relay_url": "https://chat.sigmundai.eu:8080",
    # Optional second entrance for local MCP clients, such as Claude Code.
    # These settings are read at startup; restart OpenSesame after changing
    # them. The server binds to 127.0.0.1 only and has no authentication.
    "sigmund_mcp_relay_local_enabled": False,
    "sigmund_mcp_relay_local_port": 8765,
}
modes = ["default", "ide"]
priority = 1001
