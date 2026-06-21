import socket  # noqa: F401
import struct
from dataclasses import dataclass
from typing import Callable

VALID_API_VERSIONS = [0, 1, 2, 3, 4]
API_KEY_API_VERSIONS = 18
REQUEST_HEADER_FIXED_FIELDS_LEN = 8

@dataclass
class RequestHeader:
    request_api_key: int
    request_api_version: int
    correlation_id: int
    client_id: str | None

@dataclass
class ApiKeysEntry:
    api_key: int
    min_version: int
    max_version: int


@dataclass
class ApiVersionsResponse:
    error_code: int
    api_keys: list[ApiKeysEntry]
    throttle_time_ms: int

def handle_api_versions(header: RequestHeader, error_code: int) -> bytes:
    if header.request_api_version not in VALID_API_VERSIONS:
        resp = ApiVersionsResponse(
            error_code=35,
            api_keys=[],
            throttle_time_ms=0,
        )
    else:
        resp = ApiVersionsResponse(
            error_code=error_code,
            api_keys=[
                ApiKeysEntry(api_key=18, min_version=VALID_API_VERSIONS[0], max_version=VALID_API_VERSIONS[-1]),
            ],
            throttle_time_ms=0,
        )
    return encode_api_versions_response(resp, header.request_api_version)

# this should be encapsulated elsewhere, will move as we handle additional api keys
HANDLERS: dict[int, Callable] = {
    API_KEY_API_VERSIONS: handle_api_versions,
}

def encode_api_versions_response(resp: ApiVersionsResponse, version: int) -> bytes:
    parts = []
    parts.append(struct.pack(">h", resp.error_code))
    parts.append(struct.pack(">B", len(resp.api_keys) + 1))

    for entry in resp.api_keys:
        parts.append(struct.pack(">hhh", entry.api_key, entry.min_version, entry.max_version))
        parts.append(struct.pack(">B", 0)) # per entry tag buffer
    
    parts.append(struct.pack(">i", resp.throttle_time_ms))
    parts.append(struct.pack(">B", 0)) # response tag buffer
    return b"".join(parts)

def encode_response(correlation_id: int, body: bytes) -> bytes:
    payload = struct.pack(">i", correlation_id) + body
    return struct.pack(">i", len(payload)) + payload


def generate_response_body(header: RequestHeader, error_code: int) -> bytes:
    handler = HANDLERS.get(header.request_api_key)
    if handler is None:
        return b"" # unsupported API key code for current stage

    return handler(header, error_code)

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

def parse_nullable_string(buff, offset: int) -> tuple[str | None, int]:
    length = struct.unpack(">h", buff[offset:offset+2])[0]
    offset += 2
    if length == -1:
        return None, offset

    return str(buff[offset:offset+length]), offset+length

def parse_request_header(buff, offset) -> tuple[RequestHeader, int]:
    request_api_key, request_api_version, correlation_id = struct.unpack(">hhI", buff[offset:offset+REQUEST_HEADER_FIXED_FIELDS_LEN])
    offset += REQUEST_HEADER_FIXED_FIELDS_LEN
    client_id, offset = parse_nullable_string(buff, offset)
    # hardcoded to empty tag buffer for now will have to break parsing out for later tests
    tag_buffer = buff[offset:offset+1]
    offset += 1
    return RequestHeader(request_api_key, request_api_version, correlation_id, client_id), offset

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

    with socket.create_server(("localhost", 9092), reuse_port=True) as server_socket:
        while True:

            conn, addr = server_socket.accept()
            print(f"accepted conn on address: {addr}")

            with conn:
                while True:
                    try:
                        # read request size
                        msg_size = recvn(conn, 4)
                        print(f"msg_size: {int.from_bytes(msg_size, 'big')}")
                        # create a buffer holding the full length of the current request
                        # helps with sequential request handling if we don't actively
                        # parse all bytes from request to build our response
                        buff = recvn(conn, int.from_bytes(msg_size, 'big'))
                        # hold an offset to track position in buffer after parsing bytes
                        offset = 0
                        
                        # Parse request header
                        header, offset = parse_request_header(buff, offset)

                        # Compute error code from API version
                        error_code = is_valid_api_version(header.request_api_version)
                        print(f"request_api_version: {header.request_api_version}\nerror_code: {error_code}\nclient_id: {header.client_id}")

                        # --- Build response ---
                        # Response header: [correlation_id: int32] [error_code: int16]
                        resp_body = generate_response_body(header, error_code)
                        resp = encode_response(header.correlation_id, resp_body)

                        #resp = struct.pack(">IIh", int.from_bytes(msg_size, "big"), header.correlation_id, error_code)

                        conn.sendall(resp)
                        

                    except ConnectionError:
                        print("connection closed early")
                        break

if __name__ == "__main__":
    main()
