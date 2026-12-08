import json
import os
from pathlib import Path

import engine

CONTAINER = "nearmiss"
BLOB = "state.json"


class Conflict(Exception):
    pass


class FileStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        if self.path.exists():
            return json.loads(self.path.read_text()), None
        return engine.new_state(), None

    def save(self, state, etag=None):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(state, indent=1))

    def _photo(self, key):
        return self.path.parent / "photos" / f"{key}.txt"

    def put_photo(self, key, data_url):
        self._photo(key).parent.mkdir(parents=True, exist_ok=True)
        self._photo(key).write_text(data_url)

    def get_photo(self, key):
        return self._photo(key).read_text() if self._photo(key).exists() else None


class BlobStore:
    def __init__(self, connection_string):
        from azure.storage.blob import BlobServiceClient
        service = BlobServiceClient.from_connection_string(connection_string)
        self.container = service.get_container_client(CONTAINER)
        self.blob = self.container.get_blob_client(BLOB)

    def load(self):
        from azure.core.exceptions import ResourceNotFoundError
        try:
            data = self.blob.download_blob()
            return json.loads(data.readall()), data.properties.etag
        except ResourceNotFoundError:
            return engine.new_state(), None

    def save(self, state, etag=None):
        from azure.core import MatchConditions
        from azure.core.exceptions import ResourceExistsError, ResourceModifiedError, ResourceNotFoundError
        body = json.dumps(state)
        try:
            if etag:
                self.blob.upload_blob(body, overwrite=True, etag=etag, match_condition=MatchConditions.IfNotModified)
            else:
                try:
                    self.blob.upload_blob(body, overwrite=False)
                except ResourceNotFoundError:
                    self.container.create_container()
                    self.blob.upload_blob(body, overwrite=False)
        except (ResourceModifiedError, ResourceExistsError) as e:
            raise Conflict(str(e)) from e

    def put_photo(self, key, data_url):
        self.container.get_blob_client(f"photos/{key}.txt").upload_blob(data_url, overwrite=True)

    def get_photo(self, key):
        from azure.core.exceptions import ResourceNotFoundError
        try:
            return self.container.get_blob_client(f"photos/{key}.txt").download_blob().readall().decode()
        except ResourceNotFoundError:
            return None


def get_store():
    conn = os.getenv("NEARMISS_STATE_CONNECTION")
    if conn:
        return BlobStore(conn)
    default = Path(__file__).parent / "runs" / "state.json"
    return FileStore(os.getenv("NEARMISS_STATE_FILE", default))
