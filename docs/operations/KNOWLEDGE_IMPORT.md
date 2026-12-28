# Importing the library (AI-03, PO-06)

For the person who operates a copy of PreventVital. Imported documents stay `pending_review`: importing approves nothing, and production quotes only what clinicians approved.

## Import

```bash
flask --app preventvital_app preventvital knowledge import-corpus
```

* Vectors are calculated first, outside any database transaction, 64 passages at a time. Each portion is kept in `<knowledge folder>/vectors/`.
* Documents and their vectors are then written together and committed about every 200 passages.
* Progress goes to the error output: step, count, percent, seconds. No text of a document.
* **Stopped?** Run the same command again. Vectors already calculated are read from the portions, documents already written are skipped.
* Only new and changed documents are imported. Within a changed document only changed passages are calculated. An unchanged document whose vectors are missing (model change, model that was not there) gets them; the report counts it as `indexed_again`.
* At the end the word index is built and stored, so that a running server loads it instead of building it.

`knowledge reindex [--missing-only]` works the same way (calculate first, commit in portions).

## Make the vectors once and ship them

On a computer with the model:

```bash
flask --app preventvital_app preventvital knowledge vectors build --out vectors.npz    # every corpus passage; database untouched
flask --app preventvital_app preventvital knowledge vectors export --out vectors.npz   # or: what an index already holds
```

On the target computer:

```bash
flask --app preventvital_app preventvital knowledge vectors check vectors.npz
flask --app preventvital_app preventvital knowledge import-corpus --vectors vectors.npz   # also: reindex --vectors
```

The file (about 34 MB for 21,500 passages) is **not committed**; build it in the release step and carry it beside the release. It holds, per passage, the SHA-256 of the exact text the model reads and the vector, plus model name, dimension, three probe vectors and a SHA-256 over all of it. It is a numpy archive read with `allow_pickle=False`.

A file is refused, and nothing is imported, when the format, model name, dimension or checksum do not fit, or the model here gives other numbers for the probe sentences. A passage the file does not hold is calculated. The checksum finds damage, not forgery: take the file only from where you take the release.

The PyTorch and ONNX forms have different names, so each needs its own file.

## Search model

`PREVENTVITAL_EMBEDDING_BACKEND`: `sentence-transformers` (default), `onnx` (release image; files from `tools/fetch_emergency_model.py`), `hashing` (tests, keyword-like). Changing it means vectors are calculated again.

The ONNX form returned the same first ten hits as PyTorch for all 375 development questions ([measurement](../evaluation/ai03_import.json)).

## Start

`python run_preventvital.py`, `python app.py` and gunicorn load the search before the first visitor. A start never imports or calculates vectors of documents.

## Limits

After documents change on a running server, the next library question builds the word index again (seconds to most of a minute for the whole library). Other library questions that wait more than 3 seconds are told to try again; this keeps server threads free for emergency messages.
