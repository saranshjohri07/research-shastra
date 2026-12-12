import requests, time

url = 'http://127.0.0.1:8000/papers/upload'

for fname in ['evaluation/corpus/qasper.pdf', 'evaluation/corpus/paperqa.pdf']:
    print('Uploading {}...'.format(fname))
    start = time.perf_counter()
    with open(fname, 'rb') as f:
        files = {'file': (fname, f, 'application/pdf')}
        resp = requests.post(url, files=files)
    elapsed = time.perf_counter() - start
    
    if resp.status_code == 200:
        result = resp.json()
        print('  Success: id={}, title={}, pages={}, chunks={}, status={}, time={:.1f}s'.format(
            result['id'], result['title'], result['page_count'], 
            result['chunk_count'], result['indexing_status'], elapsed
        ))
    else:
        print('  Failed: {} - {}'.format(resp.status_code, resp.text))