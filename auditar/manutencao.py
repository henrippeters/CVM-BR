"""Atualização das nove séries oficiais após a conferência do catálogo completo."""
import datetime
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import conferir
import conversor


ACEITOS = {"texto_coincidente", "ocr_conferido_visualmente"}
CAMPOS_FICHA = ("titulo", "notas", "publicacao", "revogada_por", "vigencia")


def atualizar_cabecalho(original, campos):
    partes = re.match(r"\A(\ufeff?---[^\S\n]*\n)(.*?)^---[ \t]*\n", original, re.M | re.S)
    if not partes:
        raise ValueError("Cabeçalho documental inválido")
    linhas = partes[2].splitlines()
    for chave, valor in campos.items():
        linhas = [linha for linha in linhas if not linha.startswith(chave + ":")]
        if valor is not None:
            linhas.append(chave + ": " + json.dumps(valor, ensure_ascii=False))
    return partes[1] + "\n".join(linhas) + "\n---\n"


def aplicar(row, antes, anterior):
    fonte = row["fonte"]
    nova = not antes
    mudou_arquivo = nova or not (row["mesmo_binario"] and row["mesmo_link"])
    mudou_ficha = row.get("divergencia_marcador_revogacao") or any(
        row.get(k) != anterior.get(k) for k in CAMPOS_FICHA
    )
    mudou_ficha = mudou_ficha or any(k in anterior and row.get(k) != anterior[k] for k in ("data_ato", "ementa", "temas"))
    if not (mudou_arquivo or mudou_ficha):
        if row["redacao"] not in ACEITOS:
            raise ValueError("Transcrição existente exige revisão: " + fonte)
        return row
    if row.get("extracao_ocr") or (antes.get("ocr") and mudou_arquivo):
        raise ValueError("Nova digitalização exige revisão visual: " + fonte)
    if not mudou_arquivo and row["redacao"] not in ACEITOS:
        raise ValueError("Redação divergente exige conferência: " + fonte)
    if nova:
        serie = urlsplit(fonte).path.split("/")[2]
        tipo, pasta = conversor.CATEGORIAS[serie]
        ano = datetime.date.fromisoformat(row["data_ato"]).year
        nome = conversor.slug(fonte, serie)
        if not nome or nome in {".", ".."}:
            raise ValueError("Nome do ato inválido")
        path = Path("acervo") / pasta / str(ano) / (nome + ".md")
        if path.exists():
            raise ValueError("Colisão de arquivo: " + str(path))
        original = "---\n---\n"
        campos = dict(tipo=tipo, orgao=conversor.ORGAO, numero=conversor.numero_de(row["titulo"]), fonte=fonte)
    else:
        path = Path(antes["path"])
        original = path.read_text(encoding="utf8")
        campos = {}
    campos.update(titulo=row["titulo"], revogada=row["vigencia"] == "revogacao_indicada_na_ficha",
                  revogada_por=row["revogada_por"] or None, notas=row["notas"] or None,
                  publicacao=row["publicacao"] or None, conferido_em=conferir.TODAY)
    if row.get("data_ato"):
        campos["data"] = row["data_ato"]
    if row.get("ementa"):
        campos["ementa"] = row["ementa"]
    if row.get("temas"):
        campos["temas"] = row["temas"]
    corpo = antes.get("texto", "")
    if mudou_arquivo:
        url = row["arquivo_conferido"]
        dados = conferir.download(url)
        digest = hashlib.sha256(dados).hexdigest()
        if digest != row["sha256_oficial"]:
            raise ValueError("O arquivo oficial mudou durante a coleta: " + fonte)
        corpo, ocr = conversor.converter(url, dados)
        if ocr or len("".join(corpo.split())) < 40:
            raise ValueError("Texto novo requer revisão: " + fonte)
        ext = Path(urlsplit(url).path).suffix.lower()
        if ext not in conversor.EXT_TEXTO:
            raise ValueError("Formato oficial desconhecido")
        copia = Path("anexos/manutencao") / (digest + ext)
        copia.parent.mkdir(parents=True, exist_ok=True)
        copia.write_bytes(dados)
        campos.update(arquivo=url, sha256_arquivo=digest, ocr=None, baixado_em=conferir.TODAY,
                      versao_texto=row["rotulo"], rotulo_arquivo_conferido=row["rotulo"],
                      arquivo_local=copia.as_posix(), nota_transcricao=None)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(atualizar_cabecalho(original, campos) + "# " + row["titulo"] + "\n\n" + corpo.strip() + "\n", encoding="utf8")
    resultado = conferir.verify((fonte, conferir.read_item(path)))
    if (resultado["redacao"] not in ACEITOS or not resultado.get("mesmo_binario")
            or not resultado.get("mesmo_link") or resultado.get("divergencia_marcador_revogacao")
            or resultado.get("hash_ficha") != row["hash_ficha"]):
        raise ValueError("Releitura oficial não confirmou a atualização: " + fonte)
    return resultado


def sincronizar(rows, local, indexed, diagnostics, invalid):
    if invalid or any("erro" in d for d in diagnostics.values()) or local.keys() - indexed.keys():
        raise ValueError("Índice incompleto ou acervo com identificação pendente")
    arquivo = conferir.OUT / "conferencia-individual.jsonl"
    anteriores = {}
    if arquivo.exists():
        for linha in arquivo.read_text(encoding="utf8").splitlines():
            registro = json.loads(linha)
            anteriores[registro["fonte"]] = registro
    saida = []
    for row in rows:
        if row.get("pendencia") or row["vigencia"] == "indeterminada":
            raise ValueError("Conferência pendente: " + row["fonte"])
        fonte = row["fonte"]
        saida.append(aplicar(row, local.get(fonte, {}), anteriores.get(fonte, {})))
    return saida
