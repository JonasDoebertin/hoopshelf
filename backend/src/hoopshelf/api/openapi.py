import json
from pathlib import Path
from tempfile import TemporaryDirectory

from hoopshelf.config import Config
from hoopshelf.main import create_app


def render_openapi_json() -> str:
    with TemporaryDirectory() as scratch_dir:
        scratch = Path(scratch_dir)
        config = Config(
            data_dir=scratch / "data",
            library_dir=scratch / "library",
            frontend_dir=None,
            password=None,
            max_upload_bytes=0,
        )
        schema = create_app(config).openapi()
    return json.dumps(schema, indent=2, sort_keys=True)


if __name__ == "__main__":
    print(render_openapi_json())
