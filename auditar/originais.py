"""Arquiva os documentos vinculados às fichas oficiais das resoluções da CVM."""
from html.parser import HTMLParser
import re
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path("anexos/resolucoes")
MANIFEST = ROOT / "manifesto.json"
LIMIT = 48 * 1024 * 1024

class LegalText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

def is_legal_html(raw):
    parser = LegalText()
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("windows-1252", errors="replace")
    parser.feed(body)
    text = " ".join(" ".join(parser.parts).split()).casefold()
    return bool(re.search(r"<(?:html|body)\b", body, re.I)
                and re.search(r"resoluç[ãa]o\s+(?:da\s+)?cvm\b", text)
                and re.search(r"\bart(?:igo|\.)\s*1(?!\d)", text))

def collect(link, audited_hash=None):
    if urllib.parse.urlsplit(link).hostname != "conteudo.cvm.gov.br":
        raise ValueError("Host fora do portal CVM")
    req = urllib.request.Request(link, headers={"User-Agent": "Acervo publico CVM-BR/1.0"})
    with urllib.request.urlopen(req, timeout=50) as response:
        if urllib.parse.urlsplit(response.geturl()).hostname != "conteudo.cvm.gov.br":
            raise ValueError("Redirecionamento fora da fonte")
        raw = response.read(LIMIT + 1)
    if not raw or len(raw) > LIMIT:
        raise ValueError("Arquivo vazio ou maior que o limite por objeto")
    digest = hashlib.sha256(raw).hexdigest()
    ext = Path(urllib.parse.unquote(urllib.parse.urlsplit(link).path)).suffix.lower()
    if ext == ".pdf" and b"%PDF-" in raw[:1024]:
        pass
    elif ext in (".xlsx", ".docx") and raw.startswith(b"PK\x03\x04"):
        pass
    elif ext in (".xls", ".doc") and raw.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
        pass
    elif ext in (".htm", ".html") and (is_legal_html(raw) or digest == audited_hash):
        pass
    else:
        raise ValueError("Formato exige conferência individual")
    dest = ROOT / "originais" / digest[:2] / (digest + ext)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        dest.write_bytes(raw)
    return {"sha256": digest, "bytes": len(raw), "arquivo": dest.as_posix()}

def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    state = json.loads(MANIFEST.read_bytes()) if MANIFEST.exists() else {}
    links = {}
    audited = {}
    for line in Path("auditoria/conferencia-individual.jsonl").open(encoding="utf8"):
        row = json.loads(line)
        if "/legislacao/resolucoes/" not in row["fonte"]:
            continue
        if row.get("mesmo_binario") and row.get("redacao") in ("texto_coincidente", "texto_divergente"):
            audited[row["arquivo_conferido"]] = row["sha256_oficial"]
        for item in row.get("arquivos_oficiais", []):
            links.setdefault(item["url"], {})[row["fonte"]] = item.get("rotulo")
    if not links:
        sys.exit("Nenhum documento identificado nas fichas")
    today = date.today().isoformat()
    blocked = None
    for link, refs in links.items():
        info = state.setdefault(link, {})
        info["fichas"] = refs
        if info.get("erro") == "Formato exige conferência individual" and info.get("leitor_html", 0) < 2:
            if urllib.parse.urlsplit(link).path.lower().endswith((".html", ".htm")):
                info.pop("consulta", None)
                info["leitor_html"] = 2
    todo = sorted(links, key=lambda u: (bool(state[u].get("sha256")), state[u].get("consulta",""), u))
    for link in [u for u in todo if state[u].get("consulta") != today][:40]:
        info = state[link]
        try:
            info.update(collect(link, audited.get(link)))
            info.pop("erro", None)
        except (ValueError, OSError) as exc:
            info["erro"] = str(exc)
            if getattr(exc, "code", None) in (403, 429, 503):
                blocked = str(exc)
        info["consulta"] = today
        if blocked:
            break
        time.sleep(0.35)
    MANIFEST.write_text(json.dumps(state, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf8")
    print(sum(bool(v.get("sha256")) for v in state.values()), "arquivos com hash de", len(links), "URLs nas fichas")
    if blocked:
        sys.exit("Coleta interrompida pela fonte: " + blocked)

if __name__ == "__main__":
    main()
