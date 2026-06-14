import socket  # noqa: F401
import struct
from dataclasses import dataclass

VALID_API_VERSIONS = [0, 1, 2, 3, 4]

@dataclass
class RequestHeader:
    request_api_key: int
    request_api_version: int
    correlation_id: int
    client_id: str | None

def recvn(conn: socket.socket, n: int):
    """
        Given socket connection and number of bytes to read, continue reading chunks
        from socket until n bytes have been read
    """

    chunks = []
    tot = 0
    while tot < n:
        chunk = conn.recv(n - tot)
        if not chunk:
            raise ConnectionError("connection closed early")
        chunks.append(chunk)
        tot += len(chunk)

    return b"".join(chunks)

def parse_nullable_string(conn):
    length = struct.unpack(">h", recvn(conn, 2))[0]
    if length == -1:
        return None
    return recvn(conn, length).decode("utf-8")

def parse_request_header(conn) -> RequestHeader:
    request_api_key, request_api_version, correlation_id = struct.unpack(">hhI", recvn(conn, 8))
    client_id = parse_nullable_string(conn)
    return RequestHeader(request_api_key, request_api_version, correlation_id, client_id)

def is_valid_api_version(api_version: int) -> int:
    """
    Given request_api_version from current connection, determine if it is a supported version
    """
    if api_version in VALID_API_VERSIONS:
        return 0
    return 35

def main():
    # You can use print statements as follows for debugging,
    # they'll be visible when running tests.
    print("Logs from your program will appear here!")

    # TODO: Uncomment the code below to pass the first stage
    with socket.create_server(("localhost", 9092)) as server_socket:
        conn, addr = server_socket.accept()
        print(f"accepted conn on address: {addr}")
        msg_size = recvn(conn, 4)
        print(f"msg_size: {msg_size}")
        # we'll parse the entire header preemptively, even though we only need the correlation_id to start
        header = parse_request_header(conn)
        # write back msg size (any value) and correlation_id of 7
        error_code = is_valid_api_version(header.request_api_version)
        print(f"request_api_version: {header.request_api_version}\nerror_code: {error_code}")
        resp = struct.pack(">III", int.from_bytes(msg_size, "big"), header.correlation_id, error_code)
        conn.sendall(resp)

if __name__ == "__main__":
    main()
