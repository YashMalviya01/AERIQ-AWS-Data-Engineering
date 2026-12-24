"""Run local regression tests with matching Spark workers and blocked WAN sockets."""
import os
import socket
import sys

import pytest

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
original_connect = socket.socket.connect


def local_only(connection, address):
    if isinstance(address, tuple) and address[0] not in {"127.0.0.1", "::1", "localhost"}:
        raise AssertionError("External network disabled during local regression tests")
    return original_connect(connection, address)


if __name__ == "__main__":
    socket.socket.connect = local_only
    raise SystemExit(pytest.main(sys.argv[1:] or ["-q"]))
