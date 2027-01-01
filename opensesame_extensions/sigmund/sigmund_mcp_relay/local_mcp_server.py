"""Optional loopback-only MCP access to the current OpenSesame GUI.

This is a second entrance to the same in-process MCP tools that the Sigmund
relay exposes. It is deliberately owned by the OpenSesame extension rather
than by :mod:`mcp_relay`: the cloud relay and its agent remain unchanged, and
the local server can run while the relay is disconnected or its dock is hidden.

The server listens only on 127.0.0.1 and is disabled by default through
``cfg.sigmund_mcp_relay_local_enabled``. There is no authentication in this
focused implementation: enabling it allows local processes to invoke the same
powerful tools as the cloud client, including experiment mutations and test
runs. Keep action review enabled when local access is enabled.
"""

import asyncio
import logging
import socket
import threading

import uvicorn

logger = logging.getLogger(__name__)

DEFAULT_PORT = 8765
_START_TIMEOUT_S = 10
_STOP_TIMEOUT_S = 10


class LocalMCPServer:
    """Host one OpenSesame MCP server over Streamable HTTP on loopback.

    ``server_factory`` is called once on the server thread. Uvicorn and the MCP
    SDK manage the individual HTTP/MCP sessions; tools still marshal live GUI
    access to OpenSesame's GUI thread through ``call_on_gui_thread``.

    Port 0 asks the operating system for a free port and is useful for tests.
    ``start()`` returns only after the socket is listening, or raises if the
    server could not start. ``stop()`` is idempotent.
    """

    def __init__(self, server_factory, port=DEFAULT_PORT,
                 startup_timeout=_START_TIMEOUT_S):
        if not 0 <= int(port) <= 65535:
            raise ValueError(f'Invalid local MCP port: {port!r}')
        self._server_factory = server_factory
        self._requested_port = int(port)
        self._startup_timeout = startup_timeout
        self._lock = threading.RLock()
        self._thread = None
        self._server = None
        self._start_error = None
        self._port = None

    @property
    def port(self):
        """The bound port, or None while the server is not running."""
        return self._port if self.is_running else None

    @property
    def url(self):
        """The Streamable HTTP endpoint, or None while not running."""
        port = self.port
        return None if port is None else f'http://127.0.0.1:{port}/mcp'

    @property
    def is_running(self):
        return (self._thread is not None and self._thread.is_alive()
                and self._port is not None)

    def start(self):
        """Start the local server, waiting until its socket is available."""
        with self._lock:
            if self.is_running:
                return
            if self._thread is not None:
                self.stop()

            # Bind before starting Uvicorn so that an occupied port is reported
            # to the caller instead of becoming a SystemExit in the thread.
            # Passing the socket to Uvicorn also lets port 0 select a free port.
            sock = None
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(('127.0.0.1', self._requested_port))
                sock.listen()
                sock.setblocking(False)
            except Exception:
                if sock is not None:
                    sock.close()
                raise

            self._start_error = None
            self._port = None
            ready = threading.Event()
            self._thread = threading.Thread(
                target=self._run, args=(sock, ready),
                name='OpenSesame-local-MCP', daemon=True)
            self._thread.start()
            if not ready.wait(self._startup_timeout):
                self.stop()
                raise TimeoutError('The local MCP server did not start in time')
            if self._start_error is not None:
                error = self._start_error
                self.stop()
                raise RuntimeError(
                    f'Could not start the local MCP server: {error}')
            if self._port is None:
                self.stop()
                raise RuntimeError('The local MCP server stopped during startup')
            logger.info('Local OpenSesame MCP server listening on %s', self.url)

    def _run(self, sock, ready):
        """Own the Uvicorn server and its asyncio loop on this thread."""
        try:
            asyncio.run(self._serve(sock, ready))
        except BaseException as exc:
            # SystemExit is how Uvicorn reports some startup failures.
            self._start_error = str(exc) or type(exc).__name__
            logger.exception('Local MCP server thread failed')
        finally:
            ready.set()
            try:
                sock.close()
            except OSError:
                pass
            self._server = None

    async def _serve(self, sock, ready):
        server = self._server_factory()
        app = server.streamable_http_app(
            streamable_http_path='/mcp', host='127.0.0.1')
        config = uvicorn.Config(
            app, host='127.0.0.1', port=self._requested_port,
            log_level='warning', access_log=False,
            timeout_graceful_shutdown=2)
        self._server = uvicorn.Server(config)
        uvicorn_server = self._server
        original_startup = uvicorn_server.startup

        async def startup(sockets=None):
            try:
                await original_startup(sockets=sockets)
                if uvicorn_server.started:
                    listeners = uvicorn_server.servers[0].sockets
                    self._port = listeners[0].getsockname()[1]
            finally:
                ready.set()

        # Wrap startup only to report the actual bound port and any failure to
        # start(); Uvicorn still owns the complete server lifecycle.
        uvicorn_server.startup = startup
        await uvicorn_server.serve(sockets=[sock])

    def stop(self, wait=True):
        """Request shutdown; optionally wait for the server thread to exit.

        The extension uses ``wait=False`` from the GUI thread. This matters
        when a tool is waiting for that same GUI thread: joining the server
        thread inline could otherwise deadlock until the join timeout.
        """
        with self._lock:
            thread = self._thread
            if thread is None:
                return
            if self._server is not None:
                self._server.should_exit = True
            if not wait and thread.is_alive():
                threading.Thread(
                    target=self._join, args=(thread,),
                    name='OpenSesame-local-MCP-shutdown', daemon=True).start()
                return
            if wait and thread is not threading.current_thread():
                thread.join(_STOP_TIMEOUT_S)
                if thread.is_alive():
                    logger.warning(
                        'Local MCP server thread did not stop in time')
                    return
            self._clear(thread)

    def _join(self, thread):
        thread.join()
        self._clear(thread)

    def _clear(self, thread):
        with self._lock:
            if self._thread is not thread:
                return
            self._thread = None
            self._server = None
            self._port = None
            self._start_error = None


def start_local_mcp_server(extension, port=DEFAULT_PORT):
    """Build and start the extension-owned local OpenSesame MCP server."""
    from .servers.mcp_opensesame import make_mcp

    host = LocalMCPServer(lambda: make_mcp(extension)(), port=port)
    try:
        host.start()
    except Exception:
        host.stop()
        raise
    return host
