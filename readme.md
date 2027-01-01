# SigmundAI copilot extension for OpenSesame and Sigmund Analyst

Copyright 2025-2026 Sebastiaan Mathôt (@smathot)


## About

An extension that integrates with <https://sigmundai.eu>, and allows you to work with SigmundAI directly from the user interfaces of OpenSesame and Sigmund Analyst.

## Optional local MCP server

The Sigmund 3 extension can additionally expose the OpenSesame MCP tools to a
local client, such as Claude Code, while retaining the existing cloud relay.
This server is disabled by default. To enable it, set the following OpenSesame
configuration values and restart OpenSesame:

~~~python
cfg.sigmund_mcp_relay_local_enabled = True
cfg.sigmund_mcp_relay_local_port = 8765
~~~

The MCP Streamable HTTP endpoint is then `http://127.0.0.1:8765/mcp`. It binds
to loopback only and starts independently of the cloud connection and dock
visibility. Changes to these settings require an OpenSesame restart.

See also:

- <https://github.com/open-cogsci/sigmund-ai>
- <https://github.com/open-cogsci/sigmund-analyst>
- <https://github.com/open-cogsci/opensesame>


## License

This code is distributed under the terms of the GNU General Public License 3. The full license should be included in the file COPYING, or can be obtained from:

- <http://www.gnu.org/licenses/gpl.txt>
