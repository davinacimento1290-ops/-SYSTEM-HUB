from pathlib import Path
import os
import boto3
from botocore.config import Config
from app.config import settings

class ObjectStorage:
    def __init__(self):
        self.backend = settings.storage_backend.lower()
        if self.backend == "s3":
            required = [settings.s3_bucket, settings.s3_access_key_id, settings.s3_secret_access_key]
            if not all(required):
                raise RuntimeError("Configuração S3 incompleta")
            self.bucket = settings.s3_bucket
            self.client = boto3.client("s3", endpoint_url=settings.s3_endpoint_url,
                aws_access_key_id=settings.s3_access_key_id,
                aws_secret_access_key=settings.s3_secret_access_key,
                config=Config(signature_version="s3v4"))
        elif self.backend == "local":
            self.root = Path(settings.storage_dir).resolve()
            self.root.mkdir(parents=True, exist_ok=True)
        else:
            raise RuntimeError("STORAGE_BACKEND deve ser local ou s3")

    def check(self):
        if self.backend == "s3":
            self.client.head_bucket(Bucket=self.bucket)
        else:
            self.root.mkdir(parents=True, exist_ok=True)
            if not os.access(self.root, os.W_OK):
                raise RuntimeError("Armazenamento local sem permissão de escrita")
        return True

    def put(self, key: str, data: bytes, content_type: str):
        if self.backend == "s3":
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        else:
            target = (self.root / key).resolve()
            if self.root not in target.parents:
                raise ValueError("Chave inválida")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

    def get(self, key: str) -> bytes:
        if self.backend == "s3":
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        target = (self.root / key).resolve()
        if self.root not in target.parents:
            raise ValueError("Chave inválida")
        return target.read_bytes()

    def delete(self, key: str):
        if self.backend == "s3":
            self.client.delete_object(Bucket=self.bucket, Key=key)
        else:
            target = (self.root / key).resolve()
            if self.root in target.parents and target.exists():
                target.unlink()

storage = ObjectStorage()
