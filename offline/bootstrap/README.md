# Bulk import of the Telegram resumes

`import_telegram.py` loads the collected PDFs into the platform: file to MinIO, row to Postgres
(`source = telegram`, no consent), job to the `ingest` queue. Re-running is safe: files already
imported are counted as duplicates. Original file names are never stored or printed.

## 1. Download the files to the disk first

With iCloud "Optimize Mac Storage" most of the files exist only in the cloud. Docker cannot read such
placeholders, so the script would skip them. Make the Mac download everything:

```
find resumes_pdfs -name '*.pdf' -exec cat {} + > /dev/null
```

Check it: this must print `0`.

```
ls -lO resumes_pdfs | grep -c dataless
```

## 2. Run the import inside the ingest container

First a test run with 20 files:

```
docker compose run --rm -v ./resumes_pdfs:/data/resumes_pdfs:ro -v ./offline/bootstrap:/bootstrap:ro ingest python /bootstrap/import_telegram.py /data/resumes_pdfs --limit 20
```

Then the same command without `--limit 20`.

## 3. Re-process scans after enabling OCR

OCR is on in the ingest worker (Tesseract `eng+rus`, up to 5 pages, 25 s per resume, `ocr_used` is saved). Resumes that failed with `needs_ocr` go back to the queue:

```
docker compose run --rm -v ./offline/bootstrap:/bootstrap:ro ingest python /bootstrap/requeue_failed.py
```
