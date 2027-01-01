"""Tests for the optional loopback-only OpenSesame MCP server.

The GUI event loop is pumped while the MCP client runs on a worker thread,
because the tools marshal live experiment access back to the GUI thread. No
cloud relay connection is involved.
"""

import asyncio
import socket
import unittest

from config.harness import harness
from opensesame_extensions.sigmund.sigmund_mcp_relay.local_mcp_server \
    import LocalMCPServer


class check_local_mcp_server(unittest.TestCase):
    """Checks the real Streamable HTTP transport and server lifecycle."""

    def runTest(self):
        h = harness()
        ext = h.ext
        # The shared application was booted with local access disabled.
        self.assertIsNone(ext._local_mcp_server)
        self.assertIsNone(ext.local_mcp_url)

        host = LocalMCPServer(h.server, port=0)
        try:
            host.start()
            self.assertTrue(host.is_running)
            self.assertGreater(host.port, 0)
            self.assertEqual(host.url,
                             f'http://127.0.0.1:{host.port}/mcp')
            # The local entrance is independent of dock visibility/cloud state.
            self.assertEqual(ext._relay_widget.state, 'disconnected')

            def client():
                async def main():
                    from mcp import ClientSession
                    from mcp.client.streamable_http import streamable_http_client

                    async with streamable_http_client(host.url) as streams:
                        read, write = streams[:2]
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            tools = await session.list_tools()
                            names = {tool.name for tool in tools.tools}
                            self.assertIn('get_general_script', names)
                            self.assertIn('test_run', names)
                            result = await session.call_tool(
                                'set_global_var',
                                {'var_name': 'local_http_var', 'value': 'ok'})
                            self.assertFalse(result.is_error)
                            self.assertEqual(
                                h.win.experiment.var.local_http_var, 'ok')

                asyncio.run(main())

            h.pump(client)

            # A second client gets its own MCP session on the same HTTP app.
            h.pump(client)
        finally:
            host.stop()
        self.assertFalse(host.is_running)
        self.assertIsNone(host.url)
        # Idempotent shutdown is important during OpenSesame teardown.
        host.stop()


class check_local_mcp_startup_error(unittest.TestCase):
    """An occupied port is reported synchronously and leaves no live thread."""

    def runTest(self):
        h = harness()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(('127.0.0.1', 0))
            sock.listen()
            port = sock.getsockname()[1]
            host = LocalMCPServer(h.server, port=port, startup_timeout=2)
            with self.assertRaises(OSError):
                host.start()
            self.assertFalse(host.is_running)
            self.assertIsNone(host.url)
        finally:
            sock.close()


if __name__ == '__main__':
    unittest.main()
