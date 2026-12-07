
from app.ingestion.text_splitter import split_text


def test_text_splitter():
    text = " ".join(["company"] * 1200)

    chunks = split_text(text)

    assert len(chunks) > 1
    assert all(len(chunk.split()) <= 500 for chunk in chunks)

    print("Text splitting working successfully!")
