import pytest

from app.video_sources import UnsafeUrlError, validate_public_url


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=abc",
        "https://youtu.be/abc",
        "http://vimeo.com/123",
        "https://www.tiktok.com/@user/video/123",
    ],
)
def test_validate_public_url_allows_public_links(url):
    # Should not raise for ordinary public video URLs.
    validate_public_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/clip",          # unsupported scheme
        "file:///etc/passwd",              # unsupported scheme
        "http://localhost/secret",         # local host
        "http://127.0.0.1/secret",         # loopback ip
        "http://0.0.0.0/secret",           # all-interfaces
        "http://192.168.0.10/admin",       # private network
        "http://10.0.0.5/admin",           # private network
        "http://nas.local/share",          # .local mdns
        "https://",                        # no hostname
    ],
)
def test_validate_public_url_rejects_unsafe_links(url):
    with pytest.raises(UnsafeUrlError):
        validate_public_url(url)
