import urllib.request
import time
from concurrent.futures import ThreadPoolExecutor

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'application/json',
    'X-Requested-With': 'XMLHttpRequest'
}

test_pids = ['1837', '6471_m', '7391', '2179', '2054', '8656_m', '2071', '47_m', '16834_m', '5014_m',
             '5019', '7084', '9509', '9513', '7083', '2124', '2126', '5016', '5017', '16831']

def fetch_one(pid):
    url = f"https://www.superzoo.cl/on/demandware.store/Sites-SuperZoo-Site/es_CL/Product-Variation?pid={pid}"
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as r:
            code = r.getcode()
            elapsed = time.time() - t0
            return pid, code, elapsed, None
    except Exception as e:
        return pid, 0, time.time() - t0, str(e)

t_start = time.time()
with ThreadPoolExecutor(max_workers=5) as executor:
    results = list(executor.map(fetch_one, test_pids))

total_time = time.time() - t_start
print(f"Total time for {len(test_pids)} requests with 5 workers: {total_time:.2f}s")
for pid, code, el, err in results:
    print(f"  {pid:10s} -> Code: {code} ({el:.2f}s) {err or ''}")
