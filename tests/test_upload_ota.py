import contextlib
import importlib.util
import io
from pathlib import Path
import socket
import types
import unittest
from unittest.mock import Mock, patch, sentinel


SCRIPT = Path(__file__).resolve().parents[1] / "NewYearPatterns" / "upload_ota.py"
SPEC = importlib.util.spec_from_file_location("upload_ota", SCRIPT)
upload_ota = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(upload_ota)


class UploadTests(unittest.TestCase):
    def test_resolution_failure_precedes_password_and_upload(self):
        error = io.StringIO()
        with (
            patch.object(upload_ota.sys, "argv", [
                str(SCRIPT), "--host", "diffusion_panel.local", "--espota", "espota.py",
                "--firmware", "fixture.bin",
            ]),
            patch.object(Path, "is_file", return_value=True),
            patch.object(upload_ota.sys.stdin, "isatty", return_value=True),
            patch.object(upload_ota.socket, "gethostbyname", side_effect=socket.gaierror(11001, "failed")),
            patch.object(upload_ota.getpass, "getpass") as password,
            patch.object(upload_ota.importlib.util, "spec_from_file_location") as load,
            contextlib.redirect_stderr(error),
        ):
            with self.assertRaises(SystemExit) as raised:
                upload_ota.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("Cannot resolve 'diffusion_panel.local'", error.getvalue())
        self.assertIn("IPv4 address", error.getvalue())
        self.assertNotIn("Traceback", error.getvalue())
        password.assert_not_called()
        load.assert_not_called()

    def test_ip_address_upload_passes_password_only_to_in_process_api(self):
        calls = []

        def serve(remote_addr, local_addr, remote_port, local_port, password, md5_target, filename):
            calls.append((remote_addr, remote_port, password, md5_target, filename))
            return 7

        uploader = types.SimpleNamespace(serve=serve)
        spec = types.SimpleNamespace(loader=Mock())
        with (
            patch.object(upload_ota.sys, "argv", [
                str(SCRIPT), "--host", "192.0.2.10", "--espota", "espota.py",
                "--firmware", "fixture.bin",
            ]),
            patch.object(Path, "is_file", return_value=True),
            patch.object(upload_ota.sys.stdin, "isatty", return_value=True),
            patch.object(upload_ota.socket, "gethostbyname", return_value="192.0.2.10") as resolve,
            patch.object(upload_ota.getpass, "getpass", return_value=sentinel.password) as password,
            patch.object(upload_ota.importlib.util, "spec_from_file_location", return_value=spec),
            patch.object(upload_ota.importlib.util, "module_from_spec", return_value=uploader),
        ):
            self.assertEqual(upload_ota.main(), 7)
        resolve.assert_called_once_with("192.0.2.10")
        password.assert_called_once()
        self.assertEqual(calls, [("192.0.2.10", 3232, sentinel.password, False, "fixture.bin")])


if __name__ == "__main__":
    unittest.main()
