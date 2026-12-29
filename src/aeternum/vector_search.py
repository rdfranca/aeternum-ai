"""Índice vetorial local de testes com provedores de embeddings intercambiáveis."""
import argparse
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path
import sys
from typing import Protocol

from .__main__ import load_records, tokens, record_hash

# Baseline lexical de teste: palavras funcionais não bastam para recuperar uma fonte.
PT_STOPWORDS=frozenset("a as o os de da das do dos em no na nos nas e ou que se um uma uns umas por para com sem ao aos aonde onde como qual quais quem".split())

class Embedder(Protocol):
    name: str
    identity: str
    def encode(self, texts: list[str]) -> list[list[float]]: ...

class HashingEmbedder:
    """Baseline lexical determinístico; NÃO é um modelo semântico."""
    name = "lexical-hash"
    def __init__(self, dimension=512):
        if type(dimension) is not int or not 16 <= dimension <= 8192:
            raise ValueError("dimensão inválida")
        self.dimension = dimension
        self.identity = f"sha256-token-hash-v1:{dimension}"

    def encode(self, texts):
        output=[]
        for text in texts:
            vector=[0.0]*self.dimension
            for token in sorted(tokens(text)):
                digest=hashlib.sha256(token.encode("utf-8")).digest()
                slot=int.from_bytes(digest[:8],"big") % self.dimension
                vector[slot]+=1.0 if digest[8] & 1 else -1.0
            output.append(vector)
        return output

class LocalSentenceTransformer:
    """Adaptador neural local; sem baixar pesos automaticamente."""
    name="sentence-transformer-local"
    def __init__(self, directory, revision):
        location=Path(directory).resolve()
        if not location.is_dir() or not revision.strip():
            raise ValueError("informe diretório do modelo local e identificador da revisão")
        self.identity=revision
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ValueError("dependência opcional ausente: requirements-embeddings.txt") from exc
        # Identidade inclui hash dos arquivos do modelo; impede reuso de índice com pesos diferentes.
        digest=hashlib.sha256()
        for path in sorted(location.rglob("*")):
            if path.is_file():
                rel=path.relative_to(location).as_posix().encode("utf-8")
                digest.update(len(rel).to_bytes(8,"big"))
                digest.update(rel)
                content=hashlib.sha256()
                with path.open("rb") as source:
                    for block in iter(lambda:source.read(1024*1024),b""):
                        content.update(block)
                digest.update(content.digest())
        self.identity=f"{revision}:{digest.hexdigest()}"
        self.model=SentenceTransformer(str(location),local_files_only=True,trust_remote_code=False)

    def encode(self,texts):
        return self.model.encode(texts,normalize_embeddings=True,convert_to_numpy=True,
                                 show_progress_bar=False).tolist()

def normalized(vector):
    if not isinstance(vector,list) or not vector or any(type(x) not in (float,int) or not math.isfinite(x) for x in vector):
        raise ValueError("vetor inválido")
    norm=math.hypot(*vector)
    if not math.isfinite(norm) or norm==0:
        raise ValueError("vetor nulo ou norma inválida")
    return [x/norm for x in vector]

PILOT_FINGERPRINTS={
    "kardec-1860-pilot-q0001":"9b41d44de99192a255c8b2ce5d874bd6b2ebc2d4e586667c40762e01f34e1c7c",
    "kardec-1860-pilot-q0002":"5a04e79b29d9a89efc9c6740270c7a09ac16bb6af855ad7014ed28d6b21db601",
    "kardec-1860-pilot-q0003":"eefc0bd8b273ca2feccabc8a621ca814f023dd2273486826759fa4539b649e32",
}

# Temporário: piloto pequeno, com cobertura explícita por intenção.
# Não usar esta lista como mecanismo de busca do futuro acervo completo.
PILOT_INTENTS={
    "kardec-1860-pilot-q0001": {
        "deus","o que e deus","quem e deus","que e deus","defina deus",
        "qual a definicao de deus","qual e a definicao de deus",
        "questao 1","questao 1 de o livro dos espiritos",
    },
    "kardec-1860-pilot-q0002": {
        "infinito","o que e o infinito","o que e infinito","o que se entende por infinito",
        "defina infinito","qual o significado de infinito","questao 2",
    },
    "kardec-1860-pilot-q0003": {
        "podemos dizer que deus e o infinito","deus e o infinito","deus e infinito",
        "deus e o mesmo que o infinito","questao 3",
    },
}

def pilot_source_id(query):
    folded="".join(c for c in unicodedata.normalize("NFD",query.casefold())
                   if not unicodedata.combining(c))
    normalized_query=" ".join(re.findall(r"\w+",folded))
    return next((sid for sid,phrases in PILOT_INTENTS.items()
                 if normalized_query in phrases),None)

def corpus_profile(records,allow_pilot=False):
    if records and all(r.get("rights")=="synthetic" for r in records):
        return "synthetic"
    if allow_pilot and len(records)==len(PILOT_FINGERPRINTS):
        actual={r.get("id"):record_hash(r) for r in records}
        if actual==PILOT_FINGERPRINTS and all(
            r.get("record_sha256")==PILOT_FINGERPRINTS.get(r.get("id")) for r in records
        ):
            return "kardec-pilot"
    raise ValueError("esta versão permite somente dados sintéticos ou piloto doutrinário fixo explicitamente ativado; acervo real depende de aprovação e controle de direitos")

def test_corpus_only(records):
    return corpus_profile(records)

def provider_meta(embedder):
    return {"provider":embedder.name,"model_identity":embedder.identity}

def build_index(records,embedder,*,allow_pilot=False):
    profile=corpus_profile(records,allow_pilot)
    vectors=embedder.encode([r["text"] for r in records])
    if len(vectors)!=len(records):
        raise ValueError("quantidade de embeddings divergente")
    vectors=[normalized(v) for v in vectors]
    dimension=len(vectors[0])
    if any(len(v)!=dimension for v in vectors):
        raise ValueError("dimensões inconsistentes")
    return {"schema_version":"0.1","synthetic_only":profile=="synthetic","corpus_profile":profile,
            **provider_meta(embedder),"dimension":dimension,
            "entries":[{"id":r["id"],"record_sha256":r["record_sha256"],"vector":v}
                       for r,v in zip(records,vectors)]}

def retrieve(index,records,query,embedder,top_k=5,*,allow_pilot=False):
    profile=corpus_profile(records,allow_pilot)
    if not query.strip() or type(top_k) is not int or top_k<1:
        raise ValueError("consulta ou top_k inválido")
    if not isinstance(index,dict) or index.get("schema_version")!="0.1" or index.get("synthetic_only") is not (profile=="synthetic") or index.get("corpus_profile","synthetic")!=profile:
        raise ValueError("índice incompatível")
    if any(index.get(key)!=value for key,value in provider_meta(embedder).items()):
        raise ValueError("provedor ou modelo diferente do utilizado na indexação")
    entries=index.get("entries")
    if not isinstance(entries,list) or len(entries)!=len(records):
        raise ValueError("índice incompleto")
    indexed={e["id"]:e["record_sha256"] for e in entries}
    actual={r["id"]:r["record_sha256"] for r in records}
    if len(indexed)!=len(entries) or indexed!=actual:
        raise ValueError("índice desatualizado em relação ao corpus")
    pilot_id=pilot_source_id(query) if profile=="kardec-pilot" else None
    if profile=="kardec-pilot" and pilot_id is None:
        return []
    query_vectors=embedder.encode([query])
    if len(query_vectors)!=1:
        raise ValueError("quantidade de embeddings da consulta divergente")
    q=normalized(query_vectors[0])
    dimension=index.get("dimension")
    if type(dimension) is not int or len(q)!=dimension:
        raise ValueError("dimensão da consulta incompatível")
    by_id={r["id"]:r for r in records}
    informative_terms=tokens(query)-PT_STOPWORDS
    hits=[]
    for entry in entries:
        v=normalized(entry["vector"])
        if len(v)!=dimension:
            raise ValueError("dimensão de entrada incompatível")
        score=max(-1.0,min(1.0,math.fsum(a*b for a,b in zip(q,v))))
        hit=by_id[entry["id"]]
        if profile=="kardec-pilot" and hit["id"]!=pilot_id:
            continue
        if profile=="synthetic" and embedder.name=="lexical-hash" and (
            score<=0 or not informative_terms.intersection(tokens(hit["text"])-PT_STOPWORDS)
        ):
            continue
        hits.append({"id":hit["id"],"score":score,"record_sha256":hit["record_sha256"],
                     "reference":{"work":hit["work"],"edition":hit["edition"],"locator":hit["locator"],
                                  "language":hit["language"],"source":hit["source"]},
                     "text":hit["text"],"synthetic":profile=="synthetic"})
        if profile=="kardec-pilot":
            hits[-1]["reference"].update({"editorial_status":hit["editorial_status"],"content_type":hit["content_type"]})
    return sorted(hits,key=lambda item:(-item["score"],item["id"]))[:top_k]

def get_embedder(args):
    if args.model_dir is None and args.model_revision is None:
        return HashingEmbedder()
    if args.model_dir is None or args.model_revision is None:
        raise ValueError("use --model-dir e --model-revision juntos")
    return LocalSentenceTransformer(args.model_dir,args.model_revision)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir",type=Path)
    p.add_argument("--model-revision")
    commands=p.add_subparsers(dest="command",required=True)
    for cmd in ("index","search"):
        c=commands.add_parser(cmd)
        c.add_argument("corpus",type=Path)
        c.add_argument("index",type=Path)
        if cmd=="search":
            c.add_argument("query")
            c.add_argument("--top-k",type=int,default=5)
    a=p.parse_args()
    try:
        records=load_records(a.corpus)
        test_corpus_only(records)
        embedder=get_embedder(a)
        if a.command=="index":
            index=build_index(records,embedder)
            with a.index.open("x",encoding="utf-8") as out:
                json.dump(index,out,ensure_ascii=False,allow_nan=False)
                out.write("\n")
            print(json.dumps({k:v for k,v in index.items() if k!="entries"},ensure_ascii=False))
        else:
            index=json.loads(a.index.read_text(encoding="utf-8"))
            hits=retrieve(index,records,a.query,embedder,a.top_k)
            print(json.dumps({"provider":embedder.name,"hits":hits},ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        print(f"Erro: {exc}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
