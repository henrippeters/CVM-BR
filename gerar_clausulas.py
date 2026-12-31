"""Deriva o índice de cláusulas exclusivamente da conferência individual."""
import gzip
import json
from pathlib import Path

def gerar(root):
    origem = root / "conferencia-individual.jsonl"
    dados = [json.loads(l) for l in origem.read_bytes().splitlines()]
    resumo = json.loads((root/"resultado.json").read_bytes())
    if not dados or len(dados) != resumo["fichas_indexadas"] or len({d["fonte"] for d in dados}) != len(dados):
        raise ValueError("Índice de cláusulas incompleto ou duplicado")
    keys = ("fonte","consulta","arquivo_acervo","titulo","publicacao","revogada_por",
            "vigencia","sha256_oficial","clausulas_temporais")
    rows = []
    for d in dados:
        if d.get("pendencia") or not d.get("sha256_oficial") or d["consulta"] != resumo["consulta"]:
            raise ValueError("Ficha pendente ou sem prova do corte: "+d["fonte"])
        rows.append({k:d.get(k) for k in keys})
    body = "".join(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n" for r in rows).encode()
    arquivo = root/"clausulas-por-ato.jsonl.gz"
    tmp = arquivo.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(body,mtime=0))
    if [json.loads(l) for l in gzip.decompress(tmp.read_bytes()).splitlines()] != rows:
        raise ValueError("Falha de leitura do índice")
    tmp.replace(arquivo)
    com = sum(bool(r["clausulas_temporais"]) for r in rows)
    (root/"clausulas-por-ato.md").write_text(
        "# Cláusulas temporais da CVM\n\n"
        f"Corte de {resumo['consulta']}. O [índice](clausulas-por-ato.jsonl.gz) cobre {len(rows)} fichas. "
        f"Há trechos localizados em {com} e nenhuma ocorrência do padrão em {len(rows)-com}. "
        "Um trecho pode ser citação ou regra transitória. Ausência de trecho ou de revogação indicada não comprova vigência. "
        "O hash identifica o arquivo conferido na ficha. Portarias institucionais complementares estão em inventário próprio.\n",encoding="utf8")

if __name__ == "__main__":
    gerar(Path("auditoria"))
