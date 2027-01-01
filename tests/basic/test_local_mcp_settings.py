"""Tests for the extension's local-MCP configuration and ownership."""

import unittest
from types import SimpleNamespace
from unittest import mock

from libqtopensesame.misc.config import cfg
from opensesame_extensions.sigmund.sigmund_mcp_relay.sigmund_mcp_relay \
    import SigmundMcpRelay


class check_local_mcp_settings(unittest.TestCase):

    def setUp(self):
        self.names = (
            'sigmund_mcp_relay_enabled',
            'sigmund_mcp_relay_visible',
            'sigmund_mcp_relay_local_enabled',
            'sigmund_mcp_relay_local_port',
        )
        self.missing = object()
        self.old = {name: cfg[name] if name in cfg else self.missing
                    for name in self.names}
        cfg.register('sigmund_mcp_relay_enabled', False)
        cfg.register('sigmund_mcp_relay_visible', False)
        cfg.register('sigmund_mcp_relay_local_enabled', False)
        cfg.register('sigmund_mcp_relay_local_port', 8765)
        cfg.sigmund_mcp_relay_enabled = False
        cfg.sigmund_mcp_relay_visible = False
        cfg.sigmund_mcp_relay_local_enabled = False
        cfg.sigmund_mcp_relay_local_port = 8765

    def tearDown(self):
        for name, value in self.old.items():
            if value is self.missing:
                cfg.config.pop(name, None)
            else:
                setattr(cfg, name, value)

    def extension(self):
        # Bypass BaseExtension's GUI construction; event_startup() only needs
        # these collaborators when the cloud dock is disabled.
        ext = SigmundMcpRelay.__new__(SigmundMcpRelay)
        ext.action = mock.Mock()
        ext.main_window = SimpleNamespace(notify=mock.Mock())
        ext.activate = mock.Mock()
        ext._relay_widget = None
        return ext

    def test_disabled_by_default(self):
        ext = self.extension()
        with mock.patch(
                'opensesame_extensions.sigmund.sigmund_mcp_relay.'
                'sigmund_mcp_relay.start_local_mcp_server') as start:
            ext.event_startup()
        start.assert_not_called()
        self.assertIsNone(ext.local_mcp_url)
        ext.activate.assert_not_called()

    def test_enabled_starts_and_close_stops_without_gui_join(self):
        cfg.sigmund_mcp_relay_local_enabled = True
        cfg.sigmund_mcp_relay_local_port = 0
        ext = self.extension()
        host = mock.Mock()
        host.url = 'http://127.0.0.1:12345/mcp'
        with mock.patch(
                'opensesame_extensions.sigmund.sigmund_mcp_relay.'
                'sigmund_mcp_relay.start_local_mcp_server',
                return_value=host) as start:
            ext.event_startup()
        start.assert_called_once_with(ext, port=0)
        self.assertEqual(ext.local_mcp_url, host.url)
        ext.event_close()
        host.stop.assert_called_once_with(wait=False)
        self.assertIsNone(ext.local_mcp_url)

    def test_startup_failure_does_not_disable_cloud_startup(self):
        cfg.sigmund_mcp_relay_local_enabled = True
        cfg.sigmund_mcp_relay_enabled = True
        cfg.sigmund_mcp_relay_visible = True
        ext = self.extension()
        with mock.patch(
                'opensesame_extensions.sigmund.sigmund_mcp_relay.'
                'sigmund_mcp_relay.start_local_mcp_server',
                side_effect=OSError('port occupied')):
            ext.event_startup()
        self.assertIsNone(ext.local_mcp_url)
        ext.main_window.notify.assert_called_once()
        ext.activate.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
