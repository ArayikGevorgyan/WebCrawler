from fake_web import FakeWeb
from crawler import WebCrawler
from threading import Thread
import time
if __name__=='__main__':
    web=FakeWeb(pages=1000,hosts=30)
    crawler=WebCrawler(web)
    def run():
        result=crawler.crawl([web.urls[0]],1000,30,32)
        print('Unique:',len(result.fetched),'Success:',len(result.successful),'Failed:',len(result.failed),'Attempts:',result.attempts,'Seconds:',round(result.elapsed,2))
    t=Thread(target=run); t.start()
    try:
        while t.is_alive():
            t.join(1); print(crawler.stats())
    except KeyboardInterrupt: crawler.stop(); t.join()
