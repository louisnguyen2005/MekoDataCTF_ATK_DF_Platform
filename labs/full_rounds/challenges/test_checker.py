"""Offline tests: real flag agent + real Rev binary behind serve.py-like stub (no Docker)."""
import socketserver
import tempfile
import threading
import unittest
from pathlib import Path

import checker
import flag_agent

ROOT = Path(__file__).resolve().parent
FLAG = 'MekoDataCTF{abc123}'


def serve(handler_cls):
    server = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler_cls)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Banner(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.sendall(b'welcome\n')


class RevStub(socketserver.BaseRequestHandler):
    """Runs the real binary with the flag from the agent's file."""
    flag_file = None

    def handle(self):
        import shutil
        import subprocess
        data = b''
        while data.count(b'\n') < 4:
            chunk = self.request.recv(4096)
            if not chunk:
                break
            data += chunk
        with tempfile.TemporaryDirectory() as work:
            shutil.copy2(ROOT / 'rev/string-cheese/challenge', work + '/challenge')
            shutil.copy2(self.flag_file, work + '/flag.txt')
            out = subprocess.run([work + '/challenge'], input=data, capture_output=True,
                                 cwd=work, timeout=3).stdout
        self.request.sendall(out)


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        targets = {name: str(base / (name + '.flag')) for name in ('veighty', 'treasury', 'rev')}
        self.targets = targets
        self.agent = flag_agent.make_server({'token': 't' * 16, 'targets': targets})
        threading.Thread(target=self.agent.serve_forever, daemon=True).start()
        self.banner = serve(Banner)
        RevStub.flag_file = Path(targets['rev'])
        self.rev = serve(RevStub)
        self.config = {'timeout': 3, 'teams': {'10.0.0.1': {
            'host': '127.0.0.1', 'agent_port': self.agent.server_address[1], 'token': 't' * 16,
            'ports': {'veighty_machinery': self.banner.server_address[1],
                      'treasury': self.banner.server_address[1],
                      'string_cheese': self.rev.server_address[1]}}}}

    def tearDown(self):
        for s in (self.agent, self.banner, self.rev):
            s.shutdown(); s.server_close()
        self.tmp.cleanup()

    def request(self, task, action, flag=FLAG):
        return checker.run({'task': task, 'action': action, 'ip': '10.0.0.1', 'flag': flag}, self.config)['status']

    def test_pwn_put_get(self):
        for task in ('veighty_machinery', 'treasury'):
            self.assertEqual(self.request(task, 'check'), checker.UP)
            self.assertEqual(self.request(task, 'put'), checker.UP)
            self.assertEqual(self.request(task, 'get'), checker.UP)
            self.assertEqual(self.request(task, 'get', 'MekoDataCTF{other}'), checker.CORRUPT)

    def test_rev_put_get_follows_tick(self):
        self.assertEqual(self.request('string_cheese', 'put'), checker.UP)
        self.assertEqual(self.request('string_cheese', 'get'), checker.UP)
        self.assertEqual(self.request('string_cheese', 'put', 'MekoDataCTF{tick2}'), checker.UP)
        self.assertEqual(self.request('string_cheese', 'get', FLAG), checker.CORRUPT)

    def test_rev_check_after_competition_reset(self):
        self.assertEqual(self.request('string_cheese', 'put'), checker.UP)
        self.assertEqual(self.request('string_cheese', 'prune'), checker.UP)
        self.assertEqual(self.request('string_cheese', 'check'), checker.UP)

    def test_down_and_auth(self):
        self.config['teams']['10.0.0.1']['ports']['treasury'] = 1
        self.assertEqual(self.request('treasury', 'check'), checker.DOWN)
        self.config['teams']['10.0.0.1']['token'] = 'x' * 16
        self.assertEqual(self.request('veighty_machinery', 'put'), checker.MUMBLE)

    def test_agent_rejects_bad_flag(self):
        self.assertEqual(self.request('veighty_machinery', 'put', 'not a flag'), checker.MUMBLE)

    def test_prune_removes_tick_flags_for_every_challenge(self):
        for task, target in (('veighty_machinery', 'veighty'), ('treasury', 'treasury'), ('string_cheese', 'rev')):
            self.assertEqual(self.request(task, 'put'), checker.UP)
            result = checker.run({'task': task, 'action': 'prune', 'ip': '10.0.0.1'}, self.config)
            self.assertEqual(result['status'], checker.UP)
            self.assertEqual(Path(self.targets[target]).read_text(), '')


if __name__ == '__main__':
    unittest.main()
