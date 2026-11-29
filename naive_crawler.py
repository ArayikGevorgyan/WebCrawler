from threading import Thread, Barrier

def demo():
    visited=set(); barrier=Barrier(2); fetched=[]
    def worker():
        url='https://host0.test/page/0'
        if url not in visited:
            barrier.wait() # force both threads past the unsafe check
            visited.add(url); fetched.append(url)
    workers=[Thread(target=worker) for _ in range(2)]
    for t in workers:t.start()
    for t in workers:t.join()
    print('Unique visited:',len(visited),'Fetches:',len(fetched))
if __name__=='__main__':demo()
