"""One private lock per digest and one immutable document per successful scan."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from secrets import token_hex
from threading import Lock
from time import monotonic, sleep
import zlib

from reader import scan, moments, rank, PLACES


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pack(row):
    result = zlib.compress(json.dumps(row, ensure_ascii=False).encode())
    if len(result) > 720000:
        raise ValueError("Vocabulary too large to index. Split the draft.")
    return result


def unpack(data):
    record = json.loads(zlib.decompress(data))
    record["bins"] = {int(k): v for k, v in record["bins"].items()}
    return record


class Memory:
    def __init__(self):
        self.docs, self.snapshot, self.etag = {}, None, 0
        self.locks = [Lock() for i in range(257)]
        self.commit = Lock()

    def exclusive(self, key):
        return self.locks[int(key[:6], 16) % 257]

    def get(self, key):
        return self.docs.get(key)

    def add(self, key, row):
        return self.docs.setdefault(key, unpack(pack(row)))

    def records(self):
        return list(self.docs.values())

    def load(self):
        with self.commit:
            return self.snapshot, self.etag

    def swap(self, body, version):
        with self.commit:
            if self.etag != version:
                return False
            self.snapshot, self.etag = body, version + 1
            return True


class Azure:
    def __init__(self, account, client):
        from azure.identity import ManagedIdentityCredential
        from azure.data.tables import TableClient
        from azure.storage.blob import ContainerClient
        cred = ManagedIdentityCredential(client_id=client)
        url = "https://" + account
        self.docs = TableClient(url + ".table.core.windows.net", "RouteIndex", credential=cred)
        self.bucket = ContainerClient(url + ".blob.core.windows.net", "ledger", credential=cred)
        self.db = self.bucket.get_blob_client("v1.sqlite.z")

    @contextmanager
    def exclusive(self, key):
        from azure.core.exceptions import ResourceExistsError, HttpResponseError
        mutex = self.bucket.get_blob_client("claims/" + key)
        try:
            mutex.upload_blob(b"", overwrite=False)
        except ResourceExistsError:
            pass
        deadline = monotonic() + 12
        while True:
            try:
                lease = mutex.acquire_lease(lease_duration=45)
                break
            except HttpResponseError as exc:
                if exc.status_code != 409 or monotonic() >= deadline:
                    raise
                sleep(0.12)
        try:
            yield
        finally:
            lease.release()

    def decode(self, entity):
        return unpack(b"".join(entity[f"p{i}"] for i in range(entity["parts"])))

    def get(self, key):
        from azure.core.exceptions import ResourceNotFoundError
        try:
            return self.decode(self.docs.get_entity(key[:3], key))
        except ResourceNotFoundError:
            return None

    def add(self, key, row):
        from azure.core.exceptions import ResourceExistsError
        data = pack(row)
        blocks = {f"p{i//48000}": data[i:i+48000] for i in range(0, len(data), 48000)}
        try:
            self.docs.create_entity(dict(PartitionKey=key[:3], RowKey=key,
                                         parts=len(blocks), **blocks))
            return row
        except ResourceExistsError:
            return self.get(key)

    def records(self):
        for item in self.docs.list_entities():
            yield self.decode(item)

    def load(self):
        from azure.core.exceptions import ResourceNotFoundError
        try:
            response = self.db.download_blob()
            return response.readall(), response.properties.etag
        except ResourceNotFoundError:
            return None, None

    def swap(self, body, version):
        from azure.core import MatchConditions
        from azure.core.exceptions import ResourceExistsError, ResourceModifiedError
        conditions = dict(overwrite=False) if version is None else dict(
            overwrite=True, etag=version, match_condition=MatchConditions.IfNotModified)
        try:
            self.db.upload_blob(body, **conditions)
            return True
        except (ResourceExistsError, ResourceModifiedError):
            return False


def resolve(store, key, name, raw):
    start = monotonic()
    row = store.get(key)
    status, ticket = "Cached", None
    if row is None:
        with store.exclusive(key):
            row = store.get(key)
            if row is None:
                try:
                    text = raw.decode("utf-8-sig")
                except UnicodeError:
                    raise ValueError("Choose a UTF-8 text file.") from None
                if "\x00" in text:
                    raise ValueError("Binary data is not accepted.")
                profile = scan(text)
                if not profile["bins"]:
                    raise ValueError("Provide at least one word.")
                nonce = token_hex(24)
                draft = dict(profile, digest=key, name=name, created=utc(),
                             size=len(raw), permit=sha256(nonce.encode()).hexdigest())
                row = store.add(key, draft)
                if row is draft or row["permit"] == draft["permit"]:
                    status, ticket = "Analysed", key + "." + nonce
    return row, status, round((monotonic() - start) * 1000, 2), ticket


def project(row, chosen):
    result = {}
    if "words" in chosen:
        result["words"] = rank(row["words"], 50)
        result["places"] = [p for p in PLACES if p in row["words"]]
    if "starts" in chosen:
        result["starts"] = rank(row["starts"], 30)
    if "lengths" in chosen:
        result["lengths"] = moments(row["bins"])
        result["bins"] = sorted(row["bins"].items())
    return result
