"""Build the search index.

python -m copilot.ingestion            # local index, or Azure AI Search when PROFILE=azure
python -m copilot.ingestion --upload   # azure only: first push data/ into Blob Storage
"""

import argparse
import json

from copilot.config import Settings, get_settings
from copilot.ingestion.chunking import Document, chunk_document
from copilot.providers.models import embedding_model

FOLDERS = ("runbooks", "incidents")


def read_local(settings: Settings) -> list[Document]:
    return [
        Document(f"{folder}/{path.name}", path.read_text(encoding="utf-8"))
        for folder in FOLDERS
        for path in sorted((settings.data_dir / folder).glob("*.md"))
    ]


def blob_container(settings: Settings):
    from azure.identity import DefaultAzureCredential
    from azure.storage.blob import ContainerClient

    return ContainerClient(
        settings.azure_storage_account_url,
        settings.azure_storage_container,
        DefaultAzureCredential(),
    )


def read_blobs(settings: Settings) -> list[Document]:
    container = blob_container(settings)
    return [
        Document(name, container.download_blob(name).readall().decode("utf-8"))
        for name in sorted(container.list_blob_names())
        if name.split("/")[0] in FOLDERS and name.endswith(".md")
    ]


def embed(settings: Settings, documents: list[Document]) -> list[dict]:
    chunks = [chunk for doc in documents for chunk in chunk_document(doc)]
    vectors = embedding_model(settings).embed_documents(
        [f"{c['title']}\n{c['section']}\n{c['content']}" for c in chunks]
    )
    return [{**c, "vector": v} for c, v in zip(chunks, vectors, strict=True)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Index runbooks and incidents")
    parser.add_argument("--upload", action="store_true", help="upload data/ to Blob first")
    args = parser.parse_args()
    settings = get_settings()

    if settings.profile == "azure":
        from copilot.ingestion.azure_index import publish

        if args.upload:
            container = blob_container(settings)
            for doc in read_local(settings):
                container.upload_blob(doc.name, doc.text.encode("utf-8"), overwrite=True)
        records = embed(settings, read_blobs(settings))
        publish(settings, records)
    else:
        records = embed(settings, read_local(settings))
        settings.state_dir.mkdir(parents=True, exist_ok=True)
        (settings.state_dir / "index.json").write_text(json.dumps(records), encoding="utf-8")
    print(f"Indexed {len(records)} chunks ({settings.profile} profile)")


if __name__ == "__main__":
    main()
