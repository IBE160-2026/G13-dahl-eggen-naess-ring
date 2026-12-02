"""Where the content lives (AD-7).

The repo-root `content/`: four levels above this file's folder, both in the repo
(`<repo>/backend/app/shared/content/`) and in the image, which copies `content/` to
`/srv/content` next to `/srv/backend` (backend/Dockerfile).
"""

from pathlib import Path

CONTENT_ROOT = Path(__file__).resolve().parents[4] / "content"
