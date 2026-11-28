import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import unquote

from codex_subs.cli import worker


class ConnectionTests(unittest.TestCase):
    def run_check(self, command, *, backend_name="LLM"):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            (job / 'request.json').write_text(json.dumps({
                'action': 'check', 'model': 'selected-model', 'profile': 'careful'
            }))
            worker(job, {
                'backend': 'command', 'backend_name': backend_name,
                'backend_command': command, 'model': 'config-model',
            })
            lines = [unquote(line) for line in (job / 'status.txt').read_text().splitlines()]
            self.assertFalse((job / 'Russian.srt').exists())
            return lines[1], lines[4]

    def test_probe_sends_no_media_and_checks_selected_model(self):
        state, message = self.run_check([sys.executable, '-c', '''
import json, sys
request = json.load(sys.stdin)
assert request["model"] == "selected-model"
assert request["reasoning"] == "medium"
assert request["images"] == []
assert request["prompt"] == 'Connection check. Return exactly the JSON object {"ok":true}.'
assert request["schema"]["required"] == ["ok"]
print('{"ok":true}')
'''])
        self.assertEqual(state, 'done')
        self.assertIn('Connected · LLM / selected-model', message)

    def test_authentication_failure_hides_cli_output(self):
        state, message = self.run_check([sys.executable, '-c',
            'import sys; sys.stderr.write("401 Unauthorized SENTINEL"); sys.exit(1)'])
        self.assertEqual(state, 'error')
        self.assertIn('Authorization failed', message)
        self.assertNotIn('SENTINEL', message)

    def test_command_must_return_the_expected_response(self):
        for reply in ('{"ok":1}', '{"ok":false}', 'logged in'):
            with self.subTest(reply=reply):
                state, message = self.run_check([sys.executable, '-c', f'print({reply!r})'])
                self.assertEqual(state, 'error')
                self.assertIn('required JSON', message)
