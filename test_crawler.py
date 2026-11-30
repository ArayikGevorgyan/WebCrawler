import unittest
from collections import defaultdict
from urllib.parse import urlsplit
from fake_web import FakeWeb
from crawler import WebCrawler,normalize
class Tests(unittest.TestCase):
    def test_reachable_and_politeness(self):
        sets=[]
        for threads in (1,32):
            w=FakeWeb(60,20,failure_rate=0,delay=(.01,.02)); r=WebCrawler(w).crawl([w.urls[0]],60,4,threads)
            self.assertEqual(r.fetched,w.reachable([w.urls[0]],4)); sets.append(r.fetched)
            self.assertEqual(len(w.log),len(r.fetched))
            hosts=defaultdict(list)
            for u,s,e in w.log: hosts[urlsplit(u).hostname].append((s,e))
            for entries in hosts.values():
                entries.sort()
                for i,(s,e) in enumerate(entries):
                    if i:self.assertGreaterEqual(s-entries[i-1][0],.1)
                    self.assertLess(sum(a<=s<b for a,b in entries),3)
        self.assertEqual(*sets)
    def test_exact_limit(self):
        w=FakeWeb(1200,100,failure_rate=0,delay=(.001,.002)); r=WebCrawler(w).crawl([w.urls[0]],1000,30,32)
        self.assertEqual(len(r.fetched),1000); self.assertEqual(len(w.log),1000)
    def test_retries(self):
        w=FakeWeb(2,2,failure_rate=0,delay=(.001,.002)); w.failures={w.urls[0]:2,w.urls[1]:4}
        r=WebCrawler(w).crawl(w.urls,2,0,8)
        self.assertEqual(r.attempts,7); 
        self.assertEqual(r.failed,{w.urls[1]}); 
        self.assertEqual(r.successful,{w.urls[0]})
    def test_normalize(self):self.assertEqual(normalize('HTTPS://HOST0.TEST:443/page/0#x'),'https://host0.test/page/0')
if __name__=='__main__':unittest.main()
