"""Verify a built receiver with a simulated USB stream, no input emitted."""
from pathlib import Path
import runpy
import sys
from unittest.mock import patch


def main():
    archive = Path(sys.argv[1]).resolve()
    with patch.object(sys, "argv", [str(archive), "--dry-run"]), patch(
        "getpass.getpass", return_value="024681"
    ), patch("socket.create_connection") as connect, patch("builtins.print") as log:
        connection = connect.return_value.__enter__.return_value
        connection.recv.side_effect = [b"OK\nD KeyD\nD KeyF\nU KeyD\n", b""]
        try:
            runpy.run_path(str(archive), run_name="__main__")
        except SystemExit as exc:
            assert exc.code == 0, exc.code
        else:
            raise AssertionError("Archive did not return the receiver exit status.")
        connection.sendall.assert_called_once_with(b"OC1 024681\n")
        assert connect.call_args.args[0] == ("127.0.0.1", 47823)
        assert [call.args[0] for call in log.call_args_list] == [
            "down KeyD", "down KeyF", "up KeyD", "up KeyF",
        ]
    print("Packaged dry-run smoke test passed.")


if __name__ == "__main__":
    main()
