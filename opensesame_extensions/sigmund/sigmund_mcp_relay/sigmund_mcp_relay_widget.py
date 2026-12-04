from mcp_relay.agent import InProcessServerProvider, RelayWidget, call_on_gui_thread
from pyqt_code_editor.components.sigmund_mcp_relay.sigmund_mcp_relay_widget \
    import pick_fs_root
from pyqt_code_editor.components.sigmund_mcp_relay.servers.mcp_filesystem \
    import make_mcp as make_mcp_filesystem
from pyqt_code_editor.components.sigmund_mcp_relay.servers.mcp_jasp \
    import make_mcp as make_mcp_jasp
from pyqt_code_editor.components.sigmund_mcp_relay.sigmund_mcp_relay_widget \
    import MCP_ARGS_SETTINGS, describe_fs_root
from libqtopensesame.misc.config import cfg
from .servers.mcp_opensesame import make_mcp as make_mcp_opensesame
import logging

logger = logging.getLogger(__name__)


class SigmundMCPRelayWidget(RelayWidget):
    """Relay widget exposing in-process MCP servers."""

    def __init__(self, parent, extension):
        self._extension = extension
        super().__init__(
            parent,
            relay_url=cfg.sigmund_mcp_relay_url,
            providers=self.providers()
        )
 
    def providers(self):
        providers = {
            'opensesame': InProcessServerProvider(
                'opensesame',
                make_mcp_opensesame(self._extension),
                display_name='Build Experiments',
            ),
            "files": InProcessServerProvider(
                "files",
                make_mcp_filesystem,
                args_provider=lambda: call_on_gui_thread(pick_fs_root),
                args_description=describe_fs_root,
                args_unresolved_description="No folder specified yet",
                args_settings=MCP_ARGS_SETTINGS,
                display_name="Access Files and Folders",
            ),
            "jasp": InProcessServerProvider(
                "jasp",
                make_mcp_jasp,
                display_name="Perform Statistics with JASP",
            )
        }
        return providers
