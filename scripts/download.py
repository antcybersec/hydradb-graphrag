"""Download MultiHop-RAG (yixuantt/MultiHopRAG) parquet files from the Hugging Face datasets server."""
import json, urllib.request
from pathlib import Path
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
files = json.load(urllib.request.urlopen("https://datasets-server.huggingface.co/parquet?dataset=yixuantt/MultiHopRAG"))
for f in files["parquet_files"]:
    out = RAW / f"{f['config']}.parquet"
    urllib.request.urlretrieve(f["url"], out)
    print("wrote", out, out.stat().st_size)
