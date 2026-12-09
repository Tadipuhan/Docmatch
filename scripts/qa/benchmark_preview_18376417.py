"""Portable synthetic preview benchmark; no customer documents required."""
import argparse, hashlib, json, statistics, tempfile, time, sys, platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"))
import pymupdf as fitz
from docmatch_app.annotations import inline_correction_callouts as engine
from docmatch_app.utils.render_resolution import preview_pixel_ratio

def benchmark(repeats=5):
    results={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        source=root/"source.pdf"
        with fitz.open() as doc:
            for i in range(3):
                page=doc.new_page(width=641,height=828)
                page.insert_text((200,200),"904 PIECES")
            doc.save(source)
        digest=hashlib.sha256(source.read_bytes()).hexdigest()
        with fitz.open(source) as doc:
            groups=[dict(page=i,key="qty",field="Quantity",text="549 PIECES",numbers=[i+1],anchor=list(doc[i].search_for("904 PIECES")[0]),profile="waybill_meratus",leader_style="hybrid") for i in range(3)]
            def run(cache):
                start=time.perf_counter()
                engine.write_inline_corrections(doc,groups,[],root/"out.pdf",layout_target=root/"out.json",preview_only=True,source_digest=digest,page_cache_dir=cache)
                elapsed=time.perf_counter()-start
                with fitz.open(root/"out.pdf") as out:
                    pixels=[hashlib.sha256(p.get_pixmap().samples).hexdigest() for p in out]
                return elapsed,(pixels,json.loads((root/"out.json").read_text()))
            for style in ("hybrid","curved"):
                for g in groups:g["leader_style"]=style
                samples={k:[] for k in ("uncached","warm_cache","one_page_changed")}
                for i in range(repeats):
                    groups[1]["text"]="549 PIECES"
                    cache=root/f"{style}-{i}"
                    t,ref=run(None);samples["uncached"].append(t)
                    run(cache)
                    t,actual=run(cache);samples["warm_cache"].append(t)
                    assert actual==ref,"Warm cache mismatch"
                    groups[1]["text"]="550 PIECES"
                    t,actual=run(cache);samples["one_page_changed"].append(t)
                    _,ref=run(None)
                    assert actual==ref,"Incremental mismatch"
                results[style]={k:{"median_ms":round(statistics.median(v)*1000,3),"samples_ms":[round(x*1000,3) for x in v]} for k,v in samples.items()}
            raster={}
            for name,ratio in (("fixed",2),("adaptive",preview_pixel_ratio(641,828,1,1))):
                times=[]
                for i in range(repeats):
                    t=time.perf_counter(); pix=doc[0].get_pixmap(matrix=fitz.Matrix(ratio,ratio));times.append(time.perf_counter()-t)
                raster[name]={"median_ms":round(statistics.median(times)*1000,3),"pixels":pix.width*pix.height,"raw_bytes":pix.stride*pix.height}
    return {"environment":{"platform":platform.platform(),"python":platform.python_version(),"pymupdf":fitz.VersionBind},"repeats":repeats,"annotation":results,"raster":raster,"visual_and_metadata_equivalence":True,"scope":"Synthetic three-page Meratus; engine only; not GUI or historical version comparison"}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repeats",type=int,default=5)
    parser.add_argument("--output",type=Path,default=Path("benchmark_results.json"))
    args=parser.parse_args()
    if args.repeats<1:parser.error("repeats must be positive")
    result=benchmark(args.repeats)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
