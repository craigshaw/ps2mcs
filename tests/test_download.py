import hashlib
import io
import json
import os
import runpy
import stat
import sys
import tempfile
import unittest
from contextlib import ExitStack, asynccontextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'ps2mcs.py'
CARD = 'SLUS-10000-1.mc2'
OTHER_CARD = 'SLUS-10001-1.mc2'
LOCAL_IMAGE = b'original local image'
REMOTE_IMAGE = b'complete remote image'
REMOTE_MTIME = 1704067200  # 2024-01-01 00:00:00 UTC


class FakeFTP:
    def __init__(self, failure):
        self.failure = failure
        self.upload_attempts = []

    @asynccontextmanager
    async def connect(self, host, *, user, password):
        yield self

    async def command(self, command, expected_code):
        operation, remote_path = command.split(' ', 1)
        if expected_code == '213' and Path(remote_path).name in (CARD, OTHER_CARD):
            if operation.upper() == 'SIZE':
                return '213', [f' {len(REMOTE_IMAGE)}']
            if operation.upper() == 'MDTM':
                return '213', [' 20240101000000']
        raise AssertionError(f'Unexpected FTP command: {command}')

    @asynccontextmanager
    async def download_stream(self, remote_path):
        failure = self.failure if remote_path.name == CARD else None
        yield DownloadStream(failure)
        if failure == 'completion error':
            raise OSError('FTP rejected the transfer after receiving all blocks')

    def upload_stream(self, remote_path):
        self.upload_attempts.append(remote_path)
        raise AssertionError(f'Unexpected upload: {remote_path}')


class DownloadStream:
    def __init__(self, failure):
        self.failure = failure

    async def iter_by_block(self):
        yield REMOTE_IMAGE[:8]
        if self.failure == 'stream error':
            raise ConnectionResetError('FTP data connection closed mid-transfer')
        if self.failure != 'short transfer':
            yield REMOTE_IMAGE[8:]


class DownloadTests(unittest.TestCase):
    def run_sync(self, directory, ftp):
        targets = directory / 'targets.json'
        targets.write_text(json.dumps({'targets': [CARD, OTHER_CARD]}), encoding='utf-8')
        args = [str(SCRIPT), '-f', 'fake-ftp', '-l', str(directory), '-t', str(targets), '-b']
        credentials = {'MCP2_USER': 'test', 'MCP2_PWD': 'test'}
        with ExitStack() as stack:
            stack.enter_context(patch('aioftp.Client.context', ftp.connect))
            stack.enter_context(patch('dotenv.load_dotenv'))
            stack.enter_context(patch.dict(os.environ, credentials))
            stack.enter_context(patch.object(sys, 'argv', args))
            stack.enter_context(redirect_stdout(io.StringIO()))
            stack.enter_context(redirect_stderr(io.StringIO()))
            try:
                runpy.run_path(str(SCRIPT), run_name='__main__')
            except SystemExit as exit_status:
                return exit_status.code
        return 0

    def test_failed_download_preserves_image_and_allows_retry(self):
        for failure in ('stream error', 'short transfer', 'completion error'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                local_card = directory / 'SLUS-10000-1.bin'
                other_card = directory / 'SLUS-10001-1.bin'
                ftp = FakeFTP(failure)
                local_card.write_bytes(LOCAL_IMAGE)
                if os.name == 'posix':
                    local_card.chmod(0o640)
                local_mtime = (REMOTE_MTIME - 60) * 10**9 + 123456000
                os.utime(local_card, ns=(local_mtime, local_mtime))
                original_mtime = local_card.stat().st_mtime_ns
                original_checksum = hashlib.sha256(LOCAL_IMAGE).digest()

                failed_status = self.run_sync(directory, ftp)

                self.assertEqual(hashlib.sha256(local_card.read_bytes()).digest(), original_checksum)
                self.assertEqual(local_card.stat().st_mtime_ns, original_mtime)
                self.assertEqual(other_card.read_bytes(), REMOTE_IMAGE)
                self.assertNotEqual(failed_status, 0)
                self.assertCountEqual(directory.iterdir(), [local_card, other_card, directory / 'targets.json'])

                ftp.failure = None
                self.assertEqual(self.run_sync(directory, ftp), 0)
                self.assertEqual(ftp.upload_attempts, [])
                self.assertEqual(local_card.read_bytes(), REMOTE_IMAGE)
                self.assertEqual(local_card.stat().st_mtime_ns, REMOTE_MTIME * 10**9)
                if os.name == 'posix':
                    self.assertEqual(stat.S_IMODE(local_card.stat().st_mode), 0o640)
