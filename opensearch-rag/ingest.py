"""Load the bundled sample knowledge base into OpenSearch."""
import json
from pathlib import Path

import requests

API_URL = "http://localhost:8000"


def main() -> None:
    documents = json.loads(Path(__file__).with_name("seed_documents.json").read_text(encoding="utf-8"))
    response = requests.post(f"{API_URL}/ingest", json={"documents": documents}, timeout=300)
    response.raise_for_status()
    print(f"Successfully indexed {response.json()['indexed']} documents into OpenSearch.")


if __name__ == "__main__":
    main()
