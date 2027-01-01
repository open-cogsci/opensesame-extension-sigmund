#-*- coding:utf-8 -*-
"""Shared pytest configuration for the extension test suite."""
import os
import sys
import pytest

TESTS_PATH = os.path.dirname(os.path.abspath(__file__))
PROJECT_PATH = os.path.dirname(TESTS_PATH)

# These settings must be in place before qtpy imports Qt, so they are
# configured here rather than inside the tests.
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QTWEBENGINE_DISABLE_SANDBOX', '1')

# IMPORTANT: neutralize stored relay credentials before any RelayWidget is
# constructed (i.e. before the extension is activated). Without this, tests
# running on a machine that is paired with the production relay would dial
# out to the relay as soon as OpenSesame starts up.
import mcp_relay.agent.widget as _agent_widget
_agent_widget.load_state = lambda state_file: None

# The GUI harness repeats this before constructing OpenSesame, so that the
# guarantee also holds when the harness is used outside pytest.
from libqtopensesame.misc.config import cfg as _cfg
_cfg.register('sigmund_mcp_relay_enabled', False)
_cfg.sigmund_mcp_relay_enabled = False
# Never open a loopback listening socket implicitly during the test suite.
_cfg.register('sigmund_mcp_relay_local_enabled', False)
_cfg.sigmund_mcp_relay_local_enabled = False


@pytest.fixture(scope='session', autouse=True)
def _shutdown_opensesame():
    """Releases process-wide resources that keep pytest alive after the tests.

    The GUI harness intentionally shares one OpenSesame window. Its Jupyter
    kernels, editor workers, and watchdog otherwise survive pytest's summary.
    """
    yield
    from config import harness as harness_module
    h = harness_module._instance
    if h is None:
        return
    from pyqt_code_editor.worker import manager
    from pyqt_code_editor import watchdog
    try:
        # Close the shared window only now, after all GUI test modules have
        # finished. The regular close event shuts down every extension once;
        # closing it in an individual test would invalidate the Jupyter
        # console and its temporary kernelspec for all subsequent tests.
        # Do not save the user's settings as a side effect of the test run.
        h.win.unsaved_changes = False
        h.win.block_close_event = False
        h.win.save_unsaved_changes = lambda: True
        h.win.save_state = lambda *args, **kwargs: None
        h.win.close()
        h.app.processEvents()
    finally:
        manager.stop_all_workers()
        watchdog.shutdown()
        h.app.quit()
        h.app.processEvents()
