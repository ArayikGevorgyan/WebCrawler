from fake_web import FakeWeb
from crawler import WebCrawler
if __name__=='__main__':
    for hosts in (3,30):
        for threads in (1,4,8,16,32):
            web=FakeWeb(120,hosts,failure_rate=0)
            r=WebCrawler(web).crawl([web.urls[0]],120,30,threads)
            print(f'hosts={hosts:2} threads={threads:2} pages/s={len(r.fetched)/r.elapsed:.2f} seconds={r.elapsed:.2f}')
