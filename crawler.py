from collections import deque, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Condition
from urllib.parse import urlsplit, urlunsplit
import time


def normalize(url):
    p=urlsplit(url); scheme=p.scheme.lower(); host=p.hostname
    if scheme not in ('http','https') or not host or p.username is not None: raise ValueError(url)
    host=host.lower(); host=f'[{host}]' if ':' in host else host
    port=p.port
    if port is not None and (scheme,port) not in [('http',80),('https',443)]: host+=f':{port}'
    return urlunsplit((scheme,host,p.path or '/',p.query,''))

@dataclass
class CrawlResult:
    fetched: set
    successful: set
    failed: set
    attempts: int
    errors: int
    elapsed: float
    stopped: bool

class WebCrawler:
    def __init__(self, web):
        self.web=web; self.cv=Condition(); self.running=False
        self.paused=False; self.stopped=False; self.started=0; self.ended=0
        self.fetched=set(); self.successful=set(); self.failed=set(); self.errors=0; self.attempts=0; self.queues={}; self.active=0
    def pause(self):
        with self.cv: self.paused=True; self.cv.notify_all()
    def resume(self):
        with self.cv: self.paused=False; self.cv.notify_all()
    def stop(self):
        with self.cv: self.stopped=True; self.cv.notify_all()
    def stats(self):
        with self.cv:
            elapsed=(time.monotonic() if self.running else self.ended)-self.started
            return {'pages/s':len(self.successful)/max(elapsed,1e-9),'queue_length':sum(map(len,self.queues.values())), 'errors':self.errors,'active':self.active,'unique_started':len(self.fetched)}
    def crawl(self,seeds,maxPages,maxDepth,threads):
        if maxPages<0 or maxDepth<0 or threads<1: raise ValueError('Invalid limits')
        seeds=sorted({normalize(u) for u in seeds})
        with self.cv:
            if self.running: raise RuntimeError('Already crawling')
            self.running=True; self.paused=False; self.stopped=False; self.started=time.monotonic()
            self.fetched=set(); self.successful=set(); self.failed=set(); self.errors=0; self.attempts=0; self.active=0; self.queues={}
        seen=set(); last=defaultdict(lambda:float('-inf')); inflight=defaultdict(int)
        # Strict breadth-first layers make depth limits independent of thread timing.
        frontier=seeds; seen.update(seeds)
        def run(url,host,attempt):
            def on_start(t):
                with self.cv: last[host]=t; starting.discard(host); self.cv.notify_all()
            try: links=self.web.fetch(url,on_start=on_start); error=None
            except Exception as exc: links=[]; error=exc
            with self.cv:
                starting.discard(host); inflight[host]-=1; self.active-=1
                if error is None:
                    self.successful.add(url); discovered.update(links)
                else:
                    self.errors+=1
                    if attempt<3 and not self.stopped: self.queues[host].append((url,attempt+1,time.monotonic()+.1*2**attempt))
                    else: self.failed.add(url)
                self.cv.notify_all()
        starting=set()
        try:
            with ThreadPoolExecutor(max_workers=threads) as pool:
                for depth in range(maxDepth+1):
                    with self.cv:
                        if self.stopped or len(self.fetched)>=maxPages or not frontier: break
                        selected=frontier[:maxPages-len(self.fetched)]
                        self.queues={}; discovered=set()
                        for url in selected: self.queues.setdefault(urlsplit(url).hostname,deque()).append((url,0,0))
                        rotation=deque(self.queues)
                        while True:
                            if self.stopped:
                                for q in self.queues.values(): q.clear()
                                if not self.active: break
                                self.cv.wait(); continue
                            if not self.active and not any(self.queues.values()): break
                            now=time.monotonic(); wake=[]; dispatched=False
                            if not self.paused and self.active<threads:
                                for _ in range(len(rotation)):
                                    host=rotation[0]; rotation.rotate(-1); q=self.queues[host]
                                    if not q or inflight[host]>=2 or host in starting: continue
                                    gate=last[host]+.1
                                    # Scan past delayed retries so fresh URLs can proceed.
                                    idx=next((i for i,item in enumerate(q) if item[2]<=now),None)
                                    if idx is None: wake.append(max(gate,min(x[2] for x in q))); continue
                                    if gate>now: wake.append(gate); continue
                                    url,attempt,_=q[idx]; del q[idx]
                                    self.fetched.add(url); self.attempts+=1; self.active+=1; inflight[host]+=1; starting.add(host)
                                    pool.submit(run,url,host,attempt); dispatched=True; break
                            if not dispatched: self.cv.wait(timeout=max(.0001,min(wake)-time.monotonic()) if wake else None)
                        frontier=[]
                        if not self.stopped:
                            for link in discovered:
                                try: u=normalize(link)
                                except ValueError: continue
                                if u not in seen: seen.add(u); frontier.append(u)
                            frontier.sort()
        finally:
            with self.cv:
                self.ended=time.monotonic(); self.running=False; self.cv.notify_all()
        return CrawlResult(set(self.fetched),set(self.successful),set(self.failed),self.attempts,self.errors,self.ended-self.started,self.stopped)
