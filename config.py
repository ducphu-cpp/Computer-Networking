UDP_PORT = 9999
DEFAULT_TCP_PORT = 5000
BROADCAST_ADDR = "255.255.255.255"
LOCAL_BROADCAST_ADDR = "127.255.255.255"

BROADCAST_INTERVAL = 3.0   # Send HELLO presence every 3 seconds
PEER_TIMEOUT = 10.0        # Remove peer after 10 seconds without HELLO
CHUNK_SIZE = 65536         # 64 KB chunks for file transfer
DOWNLOAD_DIR = "downloads"
