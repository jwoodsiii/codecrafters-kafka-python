import socket  # noqa: F401
import struct

def recvn(conn, n):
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
        header = recvn(conn, 4) # read 32-bit kafka v0 header
        print(f"header: {header}")

        # write back msg size (any value) and correlation_id of 7
        resp = struct.pack(">II", int.from_bytes(msg_size, "big"), 7)
        conn.sendall(resp)

if __name__ == "__main__":
    main()
