# Rebuilding the Study 2 FRAMES and MultiHop-RAG corpora

Data-preparation code only: no PGER retrieval, selection or routing logic. Tested on 1 December 2026 by rebuilding both corpora from
the original downloads in a clean directory. **Every passage id and passage text, the passage-to-article maps, the test-question
ids and the gold labels matched the released files exactly** (MultiHop-RAG: 12,416 passages; FRAMES: 142,499 passages).

Requirements: Python 3.10+, `pip install pandas pyarrow beautifulsoup4 lxml`, `curl`, about 1 GB of disk. Run every command from one
working folder (called `RUN` below).

## Passage ids
`source_id = md5(title + "\n" + passage_text)` (hex), so identical sources and chunking reproduce identical ids.

## MultiHop-RAG (about 1 minute)
```
cd RUN && mkdir -p mhsrc
for f in MultiHopRAG.json corpus.json; do
  curl -L -o mhsrc/$f https://huggingface.co/datasets/yixuantt/MultiHopRAG/resolve/71ac0d0b/$f; done
python -I PACKAGE/study2/data_prep/mhrag/prepare_mhrag_v24.py mhsrc mhout
```
`prepare_mhrag_v24.py` loads `prepare_mhrag500.py` from its own folder; keep both files together. The script checks the SHA-256 of both
downloads against pinned values and stops if they differ. Output: `mhout/corpus.jsonl` (with `doc_id` = article), `queries.jsonl`
(test questions), `references.jsonl` (gold), plus calibration files. Reference record: `mhrag/corpus_manifest_reference.json`.

## FRAMES (about 10 minutes; downloads about 270 MB)
The scripts use paths relative to a folder literally named `WORKDIR` inside `RUN`:
```
cd RUN && mkdir -p WORKDIR/frames_src WORKDIR/mlc/dl/doc_html WORKDIR/mlc/ex
H=https://huggingface.co/datasets
curl -L -o WORKDIR/frames_src/frames_test.tsv $H/google/frames-benchmark/resolve/58d9fb6330f3ab1316d1eca12e5e8ef23dcc22ef/test.tsv
curl -L -o WORKDIR/frames_src/parasail.parquet \
  $H/parasail-ai/frames-benchmark-wikipedia/resolve/7aae7084416224f1530aaae5b6fda673787f4122/data/train-00000-of-00001.parquet
M=https://inference.mlcommons-storage.org/frames-benchmark-dataset/doc_html
curl -o WORKDIR/mlc/dl/doc_html/docs.tar.gz $M/docs.tar.gz
curl -o WORKDIR/mlc/dl/doc_html/url_mapping.json $M/url_mapping.json
tar -xzf WORKDIR/mlc/dl/doc_html/docs.tar.gz -C WORKDIR/mlc/ex        # 2,515 HTML files
python -I PACKAGE/study2/data_prep/frames/build.py          # step 1: questions, splits, gold articles, alias table
python -I PACKAGE/study2/data_prep/frames/build_hybrid.py   # step 2: final corpus (needs mlc_extract.py beside it)
```
Expected source hashes: `test.tsv` SHA-256 `4255093c93b595b5b04c7c8dde290b48ec87d72ca0fb0b760d9dd02740d669ff`; parquet SHA-256
`90a3b5bcec47a4f10ffbbe884844e191b83f8c610a3cfcab4793f5beff8f680b`; MLCommons MD5s in `frames/mlcommons_bundle.md5`
(`docs.tar.gz` 994551fd1a8455f22fa3b5f68f0d8d40, `url_mapping.json` abe078da480c5f3014f7f375dc9d396c).
Output: `WORKDIR/data/frames_hybrid/corpus.jsonl` and `provenance.json`; `WORKDIR/frames_work/evaluator_hybrid/` holds the gold
articles and article-to-passage map. Reference records: `frames/article_provenance_reference.json` (2,521 articles: 2,485 MLCommons,
36 Parasail), `frames/article_aliases_reference.json`, `frames/corpus_manifest_reference.json`.

## Checking a rebuild
Every passage id in `../gold/frames_passage_to_source.json` and `../gold/mhrag_passage_to_article.json` should appear in the rebuilt
corpus with the same source. Rebuilding depends on the three source snapshots above remaining available at those revisions; Wikipedia
text is not redistributed in this package.
