"""End-to-end test of the test_run tool through a real MCP ClientSession.

The client and server communicate over in-memory streams, as they do in the
production in-process relay provider. The tool itself runs on a worker thread
and marshals experiment startup to the GUI thread; the harness pumps the GUI
event loop while the experiment runs in a fresh Jupyter kernel.
"""
import json
import os
from pathlib import Path
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QTWEBENGINE_DISABLE_SANDBOX', '1')
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

from config.harness import harness


PASS_SCRIPT = """
# Use the software-rendered legacy canvas. The default PsychoPy canvas can
# block while creating an OpenGL window under the offscreen Qt platform.
set canvas_backend legacy

define sequence experiment
\trun welcome always
\trun response always
\trun text_input always
\trun check_text always
\trun joystick always
\trun check_joystick always
\trun srbox always
\trun check_srbox always
\trun logger always

define sketchpad welcome
\tset duration "keypress"
\tdraw textline 0 0 "Hello" center=1 color=white

define keyboard_response response
\tset timeout "infinite"

define form_text_input text_input

define inline_script check_text
\t___run__
\tassert var.response == 'test'
\tassert var.form_response == 'test'
\t__end__

define joystick joystick
\tset allowed_responses "1;2"
\tset timeout "infinite"
\tset _dummy "yes"

define inline_script check_joystick
\t___run__
\tassert var.response in (1, 2)
\tvar.joystick_response = var.response
\t__end__

define srbox srbox
\tset allowed_responses "1;2"
\tset timeout "infinite"
\tset _dummy "yes"

define inline_script check_srbox
\t___run__
\tassert var.response in (1, 2)
\t__end__

define logger logger
\tlog
"""

class check_test_run(unittest.TestCase):

    def runTest(self):
        h = harness()
        error = h.win.regenerate(PASS_SCRIPT)
        self.assertIsNone(error)
        console = h.win.extension_manager['JupyterConsole']
        original_subject_nr = h.win.experiment.var.subject_nr
        original_add_tab = console._add_experiment_tab
        kernel_origins = []

        def add_tab_and_check_environment(*args, **kwargs):
            tab = original_add_tab(*args, **kwargs)
            if tab is not None and kwargs.get('test_run'):
                self.assertEqual(console._test_run['timeout_s'], 30)
                import openexp
                import libopensesame
                manager = tab.kernel_manager
                self.assertEqual(manager.kernel_name,
                                 console._kernel_spec['kernel_name'])
                self.assertTrue(manager.kernel_spec.resource_dir.startswith(
                    console._kernel_spec['temporary_spec_dir']))
                expression = (
                    "dict(openexp=__import__('openexp').__file__, "
                    "libopensesame=__import__('libopensesame').__file__, "
                    "keyboard=__import__('importlib').import_module("
                    "'openexp._keyboard.auto_response').__file__, "
                    "mouse=__import__('importlib').import_module("
                    "'openexp._mouse.auto_response').__file__)"
                )
                origins = tab.query_json(expression, timeout=20)
                self.assertIsInstance(origins, dict, origins)
                kernel_origins.append(origins)
                self.assertEqual(origins, {
                    'openexp': openexp.__file__,
                    'libopensesame': libopensesame.__file__,
                    'keyboard': str(Path(openexp.__file__).parent /
                                    '_keyboard' / 'auto_response.py'),
                    'mouse': str(Path(openexp.__file__).parent /
                                 '_mouse' / 'auto_response.py'),
                })
            return tab

        console._add_experiment_tab = add_tab_and_check_environment

        async def main(session):
            tools = await session.list_tools()
            self.assertIn('test_run', {tool.name for tool in tools.tools})
            result = await session.call_tool('test_run', {
                'log': True,
                'variables': ['response', 'response_time', 'subject_nr',
                       'form_response', 'joystick_response'],
            })
            self.assertFalse(result.is_error, result)
            text = result.content[0].text
            self.assertIn('**Test run: PASSED**', text)
            # The Markdown response ends with the complete JSON result.
            payload = text.rsplit('```json\n', 1)[1].split('\n```', 1)[0]
            data = json.loads(payload)
            self.assertEqual(data['status'], 'PASSED')
            self.assertTrue(data['auto_response'])
            self.assertIsNone(data['exception'])
            self.assertIn('response', data['variables'])
            self.assertIn('response_time', data['variables'])
            self.assertIn(data['variables']['response'], (1, 2))
            self.assertEqual(data['variables']['form_response'], 'test')
            self.assertIn(data['variables']['joystick_response'], (1, 2))
            self.assertEqual(data['variables']['subject_nr'], 999)
            self.assertIn('log.csv', data['log'])
            self.assertIn('opensesame_test_run_', data['log'])

        try:
            h.run_session(main)
        finally:
            console._add_experiment_tab = original_add_tab
        self.assertEqual(len(kernel_origins), 1)
        # Test-run settings apply only to the runtime experiment in the
        # kernel, not to the experiment that remains open in the GUI.
        self.assertEqual(h.win.experiment.var.subject_nr, original_subject_nr)
        self.assertNotIn('keyboard_backend', h.win.experiment.var)
        self.assertNotIn('mouse_backend', h.win.experiment.var)
        self.assertFalse(h.win.experiment.auto_response)
        self.assertIsNone(console._experiment_tab)
        self.assertIsNone(console._test_run)


if __name__ == '__main__':
    unittest.main()
