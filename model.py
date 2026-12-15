"""Install the frozen SPECTER2 document encoder, checking all model files."""
from pathlib import Path
import hashlib, json, urllib.request, time
versions={'specter2_base':'3447645e1def9117997203454fa4495937bfbd83','specter2':'2081559630a80fc5851d8f798a05ba81e9468089'}
for rel,checksum in json.loads(Path('checksums.json').read_text()).items():
    directory,filename=rel.split('/')
    path=Path('experiment/models')/rel
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==checksum:continue
    url=f'https://huggingface.co/allenai/{directory}/resolve/{versions[directory]}/{filename}'
    for attempt in range(4):
        try:
            tmp=path.with_name(filename+'.part')
            with urllib.request.urlopen(url,timeout=150) as result,tmp.open('wb') as f:
                while chunk:=result.read(1048576):f.write(chunk)
            if hashlib.sha256(tmp.read_bytes()).hexdigest()!=checksum:raise ValueError(rel)
            tmp.replace(path)
            break
        except Exception:
            if attempt==3:raise
            time.sleep(5*2**attempt)
