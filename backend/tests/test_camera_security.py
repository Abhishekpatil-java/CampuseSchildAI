import pytest
from fastapi import HTTPException

from app import camera_security
from app.api import camera_values
from app.schemas import CameraCreate


def test_rtsp_camera_payload_stores_local_url_without_encryption():
    source = "rtsp://operator:private-pass@192.168.1.40:554/live"
    payload = CameraCreate(name="Phone camera", location="North Hall", source_type="RTSP", source_uri=source)

    stored = camera_values(payload)["source_uri"]

    assert stored == source


def test_upload_camera_rejects_stream_url():
    payload = CameraCreate(name="Phone camera", location="North Hall", source_type="UPLOAD", source_uri="rtsp://192.168.1.40/live")
    with pytest.raises(HTTPException) as error:
        camera_values(payload)
    assert error.value.status_code == 422


@pytest.mark.parametrize("uri", ["http://192.168.1.40/live", "rtsp:///missing-host", "not-a-url"])
def test_live_camera_requires_a_valid_rtsp_url(uri):
    payload = CameraCreate(name="Phone camera", location="North Hall", source_type="RTSP", source_uri=uri)
    with pytest.raises(HTTPException) as error:
        camera_values(payload)
    assert error.value.status_code == 422
