from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi import HTTPException, Response
from fastapi.responses import HTMLResponse


class AssetBundle:
    """A consistent snapshot of an HTML entry point and its local assets."""

    def __init__(self, directory: Path, asset_directory: Path, prefix: str, extra: dict[str, bytes] | None = None):
        self.prefix = prefix
        self.assets = {path.name: path.read_bytes() for path in sorted(asset_directory.iterdir())
                       if path.is_file() and path.suffix in {".css", ".js", ".woff2"}}
        self.assets.update(extra or {})
        html = (directory / "index.html").read_bytes()
        digest = hashlib.sha256(html)
        for name, content in sorted(self.assets.items()):
            digest.update(name.encode())
            digest.update(hashlib.sha256(content).digest())
        self.version = digest.hexdigest()
        self.html = html.decode("utf-8").replace(prefix + "/", f"{prefix}/{self.version}/")

    def page(self) -> HTMLResponse:
        return HTMLResponse(self.html, headers={"Cache-Control": "no-store"})

    def asset(self, version: str, filename: str) -> Response:
        if version != self.version or filename not in self.assets:
            raise HTTPException(status_code=404, detail="Версия ресурса устарела")
        media = {".css": "text/css", ".js": "text/javascript", ".woff2": "font/woff2"}[Path(filename).suffix]
        return Response(self.assets[filename], media_type=media,
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})
