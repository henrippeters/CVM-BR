"""Auditoria das fichas e dos arquivos publicados pela CVM. Executar na raiz de CVM-BR."""
import argparse
import datetime as dt
import hashlib
import json
import re
import time
import subprocess
import urllib.parse as url
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup
import conversor

OUT = Path("auditoria")
OUT.mkdir(exist_ok=True)
BASE = "https://conteudo.cvm.gov.br"
TODAY = dt.date.today().isoformat()

def download(address):
    if url.urlsplit(address).hostname != "conteudo.cvm.gov.br":
        raise ValueError("Endereço fora do portal oficial")
    req = urllib.request.Request(address, headers={"User-Agent":"Pesquisa documental publica CVM-BR/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=35 + 10 * attempt) as response:
                return response.read()
        except (TimeoutError, urllib.error.URLError) as exc:
            if not isinstance(getattr(exc, "reason", exc), TimeoutError) or attempt == 2:
                raise
            time.sleep(2 ** attempt)

def write(name, obj):
    path = OUT / name
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf8")
    tmp.replace(path)

def read_item(path):
    raw = path.read_text(encoding="utf8")
    metadata=re.match(r"\A\ufeff?---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)",raw,re.M|re.S)
    if not metadata:raise ValueError("Cabeçalho documental ausente ou sem delimitador final")
    head=metadata[1]
    text=raw[metadata.end():]
    def field(k):
        m = re.search(r"(?m)^"+k+r": (.*)$", head)
        if not m: return ""
        try: return json.loads(m[1])
        except ValueError: return m[1]
    return {"fonte":field("fonte"),"arquivo":field("arquivo"),"hash_acervo":field("sha256_arquivo"),
            "revogada_acervo":field("revogada"),"ocr":field("ocr"),"texto":text.partition("\n")[2].strip(),"path":path.as_posix()}

def normalized(s):
    return " ".join(s.split())

def clausulas_temporais(texto):
    # PDFs e HTML convertido podem quebrar linhas no meio de "entra em vigor".
    padrao = re.compile(r"\b(?:entra(?:rá|m|rão)? em vigor|produz(?:em|irá|irão)? efeitos|fica(?:m)? revogad)", re.I)
    resultado = []
    for bloco in re.split(r"\n\s*\n|\n(?=\s*Art\.\s*\d)", texto):
        paragrafo = normalized(bloco)
        for match in padrao.finditer(paragrafo):
            trecho = paragrafo[max(0, match.start() - 200):match.end() + 850]
            if trecho not in resultado:
                resultado.append(trecho)
    return resultado

def list_series(series):
    page = 1
    result = {}
    while True:
        params = dict(buscado="true", filtro="todos", contCategoriasCheck="1", itensPagina="500",
                      pasta=series, vimDaCategoria="/legislacao/"+series+"/", searchPage=page)
        endpoint=BASE+"/legislacao/index.html?"+url.urlencode(params)
        raw=download(endpoint).decode("utf8")
        items, pages=conversor.ler_listagem(raw)
        if not items: raise ValueError("Sem itens na página "+str(page))
        for item in items:
            result[conversor.url_abs(item["href"])]=item["titulo"]
        if page>=pages: return result
        page+=1

def verify(item):
    address, local = item
    row={"fonte":address,"consulta":TODAY,"arquivo_acervo":local.get("path"),
         "redacao":"pendente","vigencia":"indeterminada"}
    try:
        page=download(address)
        detail=conversor.ler_detalhe(page.decode("utf8"),address)
        if not detail or not detail["titulo"]: raise ValueError("Ficha oficial sem identificação")
        row.update(titulo=detail["titulo"],data_ato=detail["data"],ementa=detail["ementa"],temas=detail["temas"],hash_ficha=hashlib.sha256(page).hexdigest(),
                   publicacao=detail["publicacao"],notas=detail["notas"],revogada_por=detail["revogada_por"],
                   arquivos_oficiais=detail["arquivos"],revogada_acervo=local.get("revogada_acervo"))
        explicit=detail["revogada"]
        row["vigencia"]="revogacao_indicada_na_ficha" if explicit else "sem_revogacao_expressa_identificada_na_ficha"
        if local: row["divergencia_marcador_revogacao"]=local["revogada_acervo"]!=explicit
        if not detail["arquivos"]: raise ValueError("Ficha sem arquivo textual reconhecido")
        candidates=detail["arquivos"]
        selected=candidates[0]
        if re.search(r"justificativa|dispensa de an.lise|relat.rio de audi.ncia",selected["rotulo"],re.I):
            number=re.fullmatch(r"Resolução CVM (\d+)",detail["titulo"])
            if not number:raise ValueError("Documento auxiliar exige identificação do ato")
            anchors=BeautifulSoup(page,"html.parser").select("a[href]")
            urls=[url.urljoin(address,a["href"]) for a in anchors]
            primary=next((x for ext in ["htm","pdf","docx"] for x in urls if re.search(r"/resol0*"+number[1]+r"\."+ext+r"$",x,re.I)),None)
            if not primary:raise ValueError("Texto da resolução não identificado na ficha")
            selected={"url":primary,"rotulo":"Texto do ato publicado pela CVM"}
            row["arquivos_oficiais"]=[selected]+candidates
        if re.match(r"anexo|manual",selected["rotulo"],re.I):
            stem=url.urlsplit(address).path.rsplit("/",1)[-1].removesuffix(".html")
            anchors=BeautifulSoup(page,"html.parser").select("a[href]")
            primary={url.urljoin(address,a["href"]) for a in anchors if a["href"].endswith("/"+stem+".pdf")}
            if len(primary)!=1:raise ValueError("Ato principal exige conferência na ficha com anexos")
            selected={"url":primary.pop(),"rotulo":detail["titulo"]}
            row["arquivos_oficiais"]=[selected]+[c for c in candidates if c["url"]!=selected["url"]]
        if detail["titulo"]=="Resolução CVM 175":
            versions=[a for a in candidates if re.search(r"consolid_Atualizacao\d+\.pdf$",a["url"],re.I)]
            if versions:selected=max(versions,key=lambda a:int(re.search(r"Atualizacao(\d+)",a["url"],re.I)[1]))
        file=download(selected["url"])
        digest=hashlib.sha256(file).hexdigest()
        row.update(arquivo_conferido=selected["url"],rotulo=selected["rotulo"],sha256_oficial=digest,
                   mesmo_binario=digest==local.get("hash_acervo"),mesmo_link=selected["url"]==local.get("arquivo"))
        review_file = OUT / "ocr" / "revisoes" / (digest + ".json")
        if local.get("ocr") and review_file.is_file():
            review = json.loads(review_file.read_text(encoding="utf8"))
            if (review.get("sha256_pdf") == digest and review.get("fonte") == address
                    and review.get("arquivo_oficial") == selected["url"]
                    and review.get("transcricao_conferida") == local.get("texto")
                    and review.get("total_paginas", 0) > 0
                    and review.get("paginas_conferidas") == list(range(1, review["total_paginas"] + 1))):
                body = local["texto"]
                row["redacao"] = "ocr_conferido_visualmente"
                row["evidencia_revisao"] = review_file.as_posix()
                row["clausulas_temporais"] = clausulas_temporais(body)
                return row
        body,ocr=conversor.converter(selected["url"],file)
        if len(normalized(body))<40: raise ValueError("Arquivo sem texto comparável")
        row["extracao_ocr"] = ocr
        row["clausulas_temporais"] = clausulas_temporais(body)
        row["redacao"]=("ausente_no_acervo" if not local else "ocr_requer_revisao_visual" if ocr or local.get("ocr")
                        else "texto_coincidente" if normalized(body)==normalized(local["texto"])
                        else "texto_divergente")
        if (row["redacao"] == "texto_divergente" and row["mesmo_binario"] and row["mesmo_link"]
                and url.urlsplit(selected["url"]).path.lower().endswith(".pdf")):
            # A leitura por posição preserva tabelas e hifens suprimidos pela leitura contínua.
            result = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
                                    input=file, capture_output=True, timeout=300, check=True)
            layout = conversor.limpar_md(result.stdout.decode("utf8"))
            if normalized(layout) == normalized(local["texto"]):
                row["redacao"] = "texto_coincidente"
                row["extracao_conferida"] = "pdftotext -layout"
                row["clausulas_temporais"] = clausulas_temporais(local["texto"])
        if not local or row["redacao"]=="texto_divergente":
            name=hashlib.sha256(address.encode()).hexdigest()[:20]
            p=OUT/"redacoes"/(name+".md");p.parent.mkdir(exist_ok=True)
            p.write_text("# "+detail["titulo"]+"\n\n"+address+"\n\n"+body,encoding="utf8");row["redacao_oficial_extraida"]=p.as_posix()
    except Exception as ex:
        row["pendencia"]=str(ex)
    return row

def main(manter=False):
    local={}; invalid=[]
    for path in Path("acervo").glob("*/*/*.md"):
        try:
            r=read_item(path)
            if not r["fonte"]:raise ValueError("Ficha sem URL de origem")
            if r["fonte"] in local:raise ValueError("Fonte duplicada: "+r["fonte"])
        except (UnicodeError,ValueError) as exc:
            invalid.append({"arquivo":path.as_posix(),"erro":str(exc)})
            continue
        local[r["fonte"]]=r
    write("arquivos-para-reparo.json",invalid)
    if not local and not manter: raise ValueError("Acervo vazio")
    indexed={}; diagnostics={}
    for series in conversor.CATEGORIAS:
        try:
            found=list_series(series);indexed.update(found);diagnostics[series]={"quantidade":len(found)}
        except Exception as ex:diagnostics[series]={"erro":str(ex)}
    write("cobertura-categorias.json",diagnostics)
    write("faltantes.json",{k:v for k,v in indexed.items() if k not in local})
    write("sem-correspondencia-no-indice.json",sorted(local.keys()-indexed.keys()))
    keys=sorted(local.keys()|indexed.keys()); rows=[]
    # Uma falha geral de acesso exige nova consulta, sem repetir milhares de pedidos recusados.
    if not indexed and not local: raise ValueError("Índice e acervo vazios")
    if not indexed:
        try:download(next(iter(local)))
        except Exception as ex:
            rows=[{"fonte":k,"arquivo_acervo":local[k]["path"],"redacao":"pendente","vigencia":"indeterminada","consulta":TODAY,"pendencia":"Portal indisponível na coleta: "+str(ex)} for k in keys]
    if not rows:
        with ThreadPoolExecutor(3) as pool: rows=list(pool.map(verify,((k,local.get(k,{})) for k in keys)))
    if manter:
        from manutencao import sincronizar
        anterior=OUT/"conferencia-individual.jsonl"
        base={r["fonte"]:r for r in map(json.loads, anterior.read_text(encoding="utf8").splitlines())} if anterior.exists() else {}
        rows = sincronizar(rows, local, indexed, diagnostics, invalid)
        campos=("sha256_oficial","hash_ficha","arquivo_conferido","vigencia","redacao")
        mudancas=[]
        for r in rows:
            antes=base.get(r["fonte"],{})
            dif=[k for k in campos if antes.get(k)!=r.get(k)]
            if not antes or dif:
                mudancas.append(dict(fonte=r["fonte"],consulta=TODAY,campos=dif,
                                      anterior={k:antes.get(k) for k in campos},
                                      atual={k:r.get(k) for k in campos},
                                      revisao_efeitos="pendente"))
        if mudancas:
            (OUT/"mudancas").mkdir(exist_ok=True)
            chave=hashlib.sha256(json.dumps(mudancas,sort_keys=True).encode()).hexdigest()[:16]
            write("mudancas/"+TODAY+"-"+chave+".json",mudancas)
        write("faltantes.json", {r["fonte"]: indexed.get(r["fonte"]) for r in rows if not r.get("arquivo_acervo")})
    with (OUT/"conferencia-individual.jsonl").open("w",encoding="utf8") as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False)+"\n")
    report=dict(consulta=TODAY,arquivos=sum(bool(r.get("arquivo_acervo")) for r in rows)+len(invalid),arquivos_para_reparo=len(invalid),fichas_indexadas=len(indexed),faltantes=sum(r["fonte"] in indexed and not r.get("arquivo_acervo") for r in rows),
                por_redacao=dict(Counter(r["redacao"] for r in rows)),por_vigencia=dict(Counter(r["vigencia"] for r in rows)),categorias=diagnostics)
    write("resultado.json",report)
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manter", action="store_true")
    main(parser.parse_args().manter)
