import random
import time
from threading import Lock
from urllib.parse import urlsplit

class FakeWeb:
    def __init__(self, pages=1000, hosts=20, seed=42, failure_rate=.03, delay=(.01,.3)):
        if pages < 1 or hosts < 1: raise ValueError('Positive pages and hosts required')
        rng = random.Random(seed)
        self.urls = [f'https://host{i%hosts}.test/page/{i}' for i in range(pages)]
        self.links = {u: list(dict.fromkeys(([self.urls[i+1]] if i+1<pages else []) + rng.sample(self.urls,min(4,pages)))) for i,u in enumerate(self.urls)}
        self.delays = {u:rng.uniform(*delay) for u in self.urls}
        self.failures = {u: rng.choice([1,2,3,4]) for u in self.urls if rng.random()<failure_rate}
        self.log=[]; self.attempts={}; self.lock=Lock()
    def fetch(self,url,on_start=None):
        with self.lock:
            start=time.monotonic(); n=self.attempts.get(url,0)+1; self.attempts[url]=n
        if on_start: on_start(start)
        try:
            time.sleep(self.delays[url])
            if n<=self.failures.get(url,0):
                if n%2: raise TimeoutError(url)
                raise OSError(url)
            return self.links[url]
        finally:
            with self.lock: self.log.append((url,start,time.monotonic()))
    def reachable(self,seeds,max_depth):
        seen=set(seeds); layer=set(seeds)
        for _ in range(max_depth):
            layer={v for u in layer for v in self.links.get(u,[])}-seen
            seen.update(layer)
            if not layer: break
        return seen
