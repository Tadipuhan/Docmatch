import json, re, statistics, time
from docmatch_app.core.comparison.cross_carrier import normalized_value, _normalized_text

def main():
    values = [" PT SAMPLE COMPANY " + str(i) for i in range(100)] * 100
    def baseline(v): return re.sub(r"\s+", "", str(v)).casefold()
    results = {}
    for name, fn in [("uncached", baseline), ("cached", normalized_value)]:
        samples=[]
        for _ in range(5):
            _normalized_text.cache_clear()
            start=time.perf_counter()
            output=[fn(v) for v in values]
            samples.append((time.perf_counter()-start)*1000)
            assert output == [baseline(v) for v in values]
        results[name]={"median_ms":statistics.median(samples),"samples_ms":samples}
    print(json.dumps(results,indent=2))
if __name__ == "__main__": main()
