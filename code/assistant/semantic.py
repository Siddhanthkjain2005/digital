"""Pinned MiniLM embeddings for cosine retrieval. Weights remain in the user's cache."""
import hashlib
from pathlib import Path
import os
import shutil
import tempfile
from urllib.request import urlopen

REV="1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
CACHE=Path.home()/"Library/Caches/PoME-RAG"/REV
FILES=("tokenizer.json","onnx/model_qint8_arm64.onnx")

def prepare():
    CACHE.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        path=CACHE/Path(name).name
        if path.exists():continue
        url="https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/"+REV+"/"+name
        with urlopen(url,timeout=120) as src,tempfile.NamedTemporaryFile(dir=CACHE,delete=False) as out:
            shutil.copyfileobj(src,out)
        os.replace(out.name,path)

class Dense:
    def __init__(self,texts):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.np=np
        opts=ort.SessionOptions(); opts.intra_op_num_threads=2; opts.inter_op_num_threads=1
        self.model=ort.InferenceSession(str(CACHE/Path(FILES[1]).name),opts,providers=["CPUExecutionProvider"])
        self.tokenizer=Tokenizer.from_file(str(CACHE/FILES[0]))
        self.tokenizer.enable_truncation(max_length=256); self.tokenizer.enable_padding(pad_id=0,pad_token="[PAD]")
        fingerprint=hashlib.sha256("\n".join(texts).encode()).hexdigest()
        p=CACHE/(fingerprint+".npy")
        if p.exists():self.matrix=np.load(p,allow_pickle=False)
        else:
            self.matrix=np.vstack([self.embed(texts[i:i+16]) for i in range(0,len(texts),16)])
            with tempfile.NamedTemporaryFile(dir=CACHE,delete=False) as out:
                np.save(out,self.matrix)
            os.replace(out.name,p)
    def embed(self,texts):
        np=self.np
        batch=self.tokenizer.encode_batch(texts)
        ids=np.array([b.ids for b in batch],dtype=np.int64)
        mask=np.array([b.attention_mask for b in batch],dtype=np.int64)
        hidden=self.model.run(None,dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids)))[0]
        summed=(hidden*mask[:,:,None]).sum(axis=1)
        return (summed/np.maximum(np.linalg.norm(summed,axis=1,keepdims=True),1e-12)).astype('float32')
    def order(self,q):
        scores=self.matrix@self.embed([q])[0]
        return self.np.argsort(-scores,kind="stable").tolist()

if __name__=="__main__":prepare()
