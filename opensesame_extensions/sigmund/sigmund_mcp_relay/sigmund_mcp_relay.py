"""Host OpenSesame MCP tools for the Sigmund relay and optional local clients.
"""
import logging
from pathlib import Path
from qtpy.QtCore import Qt
from qtpy.QtWidgets import QDockWidget
from libopensesame.oslogging import oslogger
from libopensesame.exceptions import UserAborted
from libqtopensesame.extensions import BaseExtension
from libqtopensesame.misc.config import cfg
from libqtopensesame.misc.translate import translation_context
from .sigmund_mcp_relay_widget import SigmundMCPRelayWidget
from .local_mcp_server import start_local_mcp_server
from .servers import mcp_opensesame

_ = translation_context('sigmund_mcp_relay', category='extension')
logger = logging.getLogger(__name__)


class SigmundMcpRelay(BaseExtension):
    """Expose the in-process OpenSesame tools through one or two entrances.

    The dock widget retains the existing cloud-relay connection. Independently,
    ``sigmund_mcp_relay_local_enabled`` starts a loopback-only Streamable HTTP
    server for local MCP clients. Both are configured at startup; changing
    either setting requires restarting OpenSesame.
    """

    def event_startup(self):
        self._dock_widget = None
        self._relay_widget = None
        self._local_mcp_server = None
        self._visible = False
        self.action.setVisible(cfg.sigmund_mcp_relay_enabled)
        if cfg.sigmund_mcp_relay_local_enabled:
            try:
                self._local_mcp_server = start_local_mcp_server(
                    self, port=cfg.sigmund_mcp_relay_local_port)
            except Exception as exc:
                logger.exception('failed to start the local MCP server')
                self.notify(
                    _('Could not start the local Sigmund MCP server: {}')
                    .format(exc), category='warning')
        if cfg.sigmund_mcp_relay_enabled and cfg.sigmund_mcp_relay_visible:
            self.activate()

    def event_end_experiment(self, ret_val):
        if not (cfg.sigmund_mcp_relay_enabled
                or cfg.sigmund_mcp_relay_local_enabled):
            return
        mcp_opensesame.last_ret_val = ret_val
        if ret_val is None or isinstance(ret_val, UserAborted):
            return
        ret_val._read_more += '<p>💡 You can ask Sigmund to fix this error</p>'
        
    def event_close(self):
        """Stop the local HTTP server and relay agent when OpenSesame closes."""
        # Do not join the HTTP thread on the GUI thread: an active tool may be
        # waiting for this thread in call_on_gui_thread(). A daemon cleanup
        # thread finishes the join after event_close() returns.
        self._stop_local_mcp_server(wait=False)
        if self._relay_widget is not None:
            try:
                self._relay_widget.disconnect_agent()
            except Exception:
                logger.exception('failed to stop the MCP relay agent')

    def _stop_local_mcp_server(self, wait=True):
        server = self._local_mcp_server
        if server is None:
            return
        self._local_mcp_server = None
        try:
            server.stop(wait=wait)
        except Exception:
            logger.exception('failed to stop the local MCP server')

    @property
    def local_mcp_url(self):
        """The local MCP endpoint for clients, or None when it is not running."""
        server = self._local_mcp_server
        return None if server is None else server.url

    def _switch_to_sigmund_2(self):
        self.activate()
        self._stop_local_mcp_server(wait=False)
        cfg.sigmund_mcp_relay_local_enabled = False
        cfg.sigmund_mcp_relay_enabled = False

    def activate(self, *dummy):
        """Called when the extension is activated (toolbar/ menu). Toggles
        the dock widget's visibility.
        """
        # Toggle off
        if self._visible:
            cfg.sigmund_mcp_relay_visible = self._visible = False
            self.set_checked(False)
            if self._dock_widget is not None:
                self._dock_widget.hide()
            return
        # Toggle on
        cfg.sigmund_mcp_relay_visible = self._visible = True
        self.set_checked(True)
        # Create the dock widget if it doesn't exist yet
        if self._dock_widget is None:
            self._dock_widget = QDockWidget(_('Sigmund'), self.main_window)
            self._dock_widget.setObjectName('sigmund_mcp_relay')            
            self._relay_widget = SigmundMCPRelayWidget(self._dock_widget, self)
            if cfg.sigmund_mcp_relay_show_version_toggle:
                self._relay_widget.switch_to_sigmund_2.connect(
                    self._switch_to_sigmund_2)
            else:
                self._relay_widget._switch_version_button.hide()
            self._dock_widget.setWidget(self._relay_widget)
            self.main_window.addDockWidget(Qt.RightDockWidgetArea,
                                           self._dock_widget)
            self._dock_widget.visibilityChanged.connect(
                self._on_visibility_changed)
        # Show
        self._dock_widget.show()
        self._dock_widget.raise_()

    def _on_visibility_changed(self, visible):
        """Keep the toolbar button and the setting in sync when the user
        closes/ opens the dock widget directly.
        """
        if visible == self._visible:
            return
        self._visible = visible
        cfg.sigmund_mcp_relay_visible = visible
        self.set_checked(visible)

    def icon(self):
        """Return the icon for the extension."""
        return str(Path(__file__).parent / 'sigmund.png')
