"""Verify that the attachment tool refuses unexpected response bytes."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastmcp import Client, FastMCP

from pararam_nexus_mcp.tools import posts


@pytest.mark.parametrize(
    ('reported_size', 'data', 'error'),
    [
        (3, b'abc', None),
        (3, b'<!doctype html>', 'Attachment size mismatch'),
        (3, b'ab', 'Attachment size mismatch'),
        (0, b'data', None),
        (0, b'x' * (1024 * 1024), None),
        (0, b'x' * (1024 * 1024 + 1), 'File size exceeds limit'),
    ],
    ids=['matching', 'mismatch', 'truncated', 'unknown-size', 'unknown-size-at-limit', 'unknown-size-over-limit'],
)
async def test_download_validates_size_before_replacing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reported_size: int, data: bytes, error: str | None
) -> None:
    """Keep the original file when the download fails validation."""
    monkeypatch.setattr(posts.config, 'pararam_max_attachment_size_mb', 1)
    attachment = SimpleNamespace(guid='file-guid', name='log.txt', size=reported_size, mime_type='text/plain')
    post = SimpleNamespace(
        is_loaded=True,
        is_file=True,
        file=attachment,
        load_attachments=AsyncMock(),
        attachment_files=AsyncMock(return_value=[]),
        download_file=AsyncMock(return_value=data),
    )
    chat = SimpleNamespace(load_posts=AsyncMock(return_value=[post]))
    client = SimpleNamespace(client=SimpleNamespace(get_chat_by_id=AsyncMock(return_value=chat)))
    output = tmp_path / 'log.txt'
    output.write_bytes(b'old')
    server = FastMCP('attachment-test')
    posts.register_post_tools(server)

    with (
        patch.object(posts, 'get_client', new=AsyncMock(return_value=client)),
        patch.object(posts, '_mark_internet_download') as mark_download,
    ):
        async with Client(server) as mcp:
            response = await mcp.call_tool(
                'download_post_attachment',
                {'chat_id': '1', 'post_no': '2', 'file_guid': 'file-guid', 'output_path': str(output)},
            )

    if error is None:
        assert response.structured_content['size'] == len(data)
        assert response.structured_content['downloaded_size'] == len(data)
        assert output.read_bytes() == data
        mark_download.assert_called_once_with(output)
    else:
        assert response.structured_content['error'] == error
        assert output.read_bytes() == b'old'
        mark_download.assert_not_called()
