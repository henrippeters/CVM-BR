"""Captura a planilha oficial de estoque regulatório e associa as linhas aos atos."""
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re
import unicodedata
import urllib.request
from openpyxl import load_workbook

url="https://conteudo.cvm.gov.br/legislacao/resolucoes/anexos/Estoque_Regulatorio_CVM.xlsx"
p=Path("auditoria/estoque-regulatorio")
p.mkdir(parents=True,exist_ok=True)
request=urllib.request.Request(url,headers={"User-Agent":"Pesquisa documental publica CVM-BR/1.0 (+https://github.com/henrippeters/CVM-BR)"})
with urllib.request.urlopen(request,timeout=90) as response:
    raw=response.read()
book=load_workbook(BytesIO(raw),read_only=False,data_only=True)
(p/"estoque-oficial.xlsx").write_bytes(raw)
records=[]
def plain(value):
    if isinstance(value,(date,datetime)):return value.isoformat()
    return value
def fold(text):
    return "".join(ch for ch in unicodedata.normalize("NFD",text.casefold()) if not unicodedata.combining(ch))
catalog={}
for path in Path("acervo").glob("*/*/*.md"):
    with path.open(encoding="utf8") as f:
        title=""
        for line in f:
            if line.startswith("titulo: "):title=line;break
    match=re.search(r"(resolucao|instrucao|deliberacao|parecer de orientacao)\s+(?:cvm\s*)?(?:n[ºo°.]*\s*)?(\d+)",fold(title))
    if match:catalog.setdefault((match[1],int(match[2])),[]).append(path.as_posix())
for sheet in book:
    for row in sheet:
        cells={c.column_letter:plain(c.value) for c in row if c.value is not None and str(c.value).strip()}
        if not cells:continue
        record={"aba":sheet.title,"linha":row[0].row,"celulas":cells}
        # Associa apenas identificações explícitas; referências cruzadas continuam identificáveis pela coluna.
        links=[]
        for col,value in cells.items():
            for match in re.finditer(r"\b(resolucao|instrucao|deliberacao|parecer de orientacao)\s+(?:cvm\s*)?(?:n[ºo°.]*\s*)?(\d+)",fold(str(value))):
                links.append(dict(coluna=col,especie=match[1],numero=int(match[2]),arquivos=catalog.get((match[1],int(match[2])),[])))
        if links:record["mencoes"]=links
        records.append(record)
with (p/"linhas.jsonl").open("w",encoding="utf8") as out:
    for record in records:out.write(json.dumps(record,ensure_ascii=False)+"\n")
(p/"fonte.json").write_text(json.dumps(dict(fonte=url,consulta=date.today().isoformat(),sha256=sha256(raw).hexdigest(),
   linhas_por_aba=dict(Counter(r["aba"] for r in records)),linhas_com_mencoes=sum("mencoes" in r for r in records)),indent=2,ensure_ascii=False),encoding="utf8")
