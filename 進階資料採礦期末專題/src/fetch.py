"""Download only the three new public OD releases with Azure range integrity checks."""
import hashlib,base64,sys,time,json,shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request,urlopen
from aggregate import TMP,SIZES,INPUT

def checksum(b):
    return base64.b64encode(hashlib.md5(b).digest()).decode('ascii')

def fetch(m,folder):
    size=SIZES[m]
    url='https://tcgmetro.blob.core.windows.net/stationod/'+quote('臺北捷運每日分時各站OD流量統計資料_'+m+'.csv')
    with urlopen(Request(url,method='HEAD'),timeout=30) as r:
        expected=r.headers['Content-MD5']
        etag=r.headers['ETag']
        if int(r.headers['Content-Length'])!=size: raise ValueError('different version')
    dest=folder/(m+'.csv')
    parts=folder/m
    parts.mkdir(parents=True,exist_ok=True)
    block=4*1024**2
    def get(i):
        stop=min(i+block,size)
        part=parts/str(i)
        marker=parts/(str(i)+'.md5')
        if part.exists() and marker.exists() and marker.read_text()==etag+' '+checksum(part.read_bytes()):return part
        for trial in range(5):
            try:
                req=Request(url,headers={'Range':f'bytes={i}-{stop-1}','x-ms-range-get-content-md5':'true',
                            'If-Match':etag,'x-ms-version':'2020-10-02'})
                with urlopen(req,timeout=45) as r:
                    b=r.read()
                    if (r.status!=206 or len(b)!=stop-i or checksum(b)!=r.headers['Content-MD5']
                         or r.headers['Content-Range']!=f'bytes {i}-{stop-1}/{size}'):
                        raise ValueError('incorrect bytes or transfer digest')
                part.write_bytes(b)
                marker.write_text(etag+' '+checksum(b))
                return part
            except (OSError,ValueError) as e:
                print(m,i,str(e),flush=True)
                if trial==4:raise
                time.sleep(2**trial)
    h=hashlib.md5()
    with ThreadPoolExecutor(max_workers=4) as pool, dest.with_suffix('.part').open('wb') as out:
        for j,p in enumerate(pool.map(get,range(0,size,block))):
            b=p.read_bytes()
            out.write(b)
            h.update(b)
            if j%10==0:print(m,out.tell(),flush=True)
    full=base64.b64encode(h.digest()).decode()
    print(m,full,expected,flush=True)
    with dest.with_suffix('.part').open('rb') as f:
        sha=hashlib.sha256()
        for b in iter(lambda:f.read(1048576),b''):sha.update(b)
    if expected!=full:
        # Only accept an independently reproduced payload with verified ranges.
        second=folder/(m+'.full')
        if not second.exists():
            with urlopen(Request(url,headers={'If-Match':etag}),timeout=90) as resp, second.with_suffix('.dup').open('wb') as out:
                shutil.copyfileobj(resp,out)
            second.with_suffix('.dup').replace(second)
        with second.open('rb') as f:
            other=hashlib.sha256()
            for b in iter(lambda:f.read(1048576),b''):other.update(b)
        if other.digest()!=sha.digest():raise ValueError('independent full download does not agree with ranges')
    record=dict(month=m,url=url,etag=etag,size=size,range_bytes=block,ranges_verified=j+1,
                sha256=sha.hexdigest(),server_md5=expected,actual_md5=full,
                method='verified ranges and matching second full download' if expected!=full else 'verified ranges and whole-object digest')
    (INPUT/(m+'.json')).write_text(json.dumps(record,indent=2)+'\n',encoding='utf8')
    dest.with_suffix('.part').replace(dest)
    for p in parts.iterdir():
        if p.stem.isdigit() and p.suffix in ('','.md5'):p.unlink()
    parts.rmdir()

if __name__=='__main__':
    for month in (sys.argv[1:] or list(SIZES)):
        fetch(month,TMP/'raw')
