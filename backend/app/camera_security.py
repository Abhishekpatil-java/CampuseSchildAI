from urllib.parse import urlsplit


def validate_rtsp_uri(uri: str) -> None:
    try:
        parsed = urlsplit(uri)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Enter a valid RTSP URL, for example rtsp://192.168.1.50:554/stream.") from exc
    if parsed.scheme.lower() not in {"rtsp", "rtsps"} or not parsed.hostname:
        raise ValueError("Camera live input must be an rtsp:// or rtsps:// URL with a host.")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("RTSP port must be between 1 and 65535.")
