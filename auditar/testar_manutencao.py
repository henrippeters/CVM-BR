"""Teste de integração em repositório descartável com duas edições controladas da fonte."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import conferir
import conversor

FICHA = conferir.BASE + "/legislacao/resolucoes/resol99999.html"
DOCUMENTO = conferir.BASE + "/legislacao/resolucoes/anexos/resol99999.htm"


def ficha(revogada):
    nota = "<p>REVOGADA pela Resolução de teste.</p>" if revogada else ""
    return f"""<article class="contentTextoGeral"><h2>Resolução CVM 99999</h2>
      <section class="contentArticle"><p>Thu Dec 10 00:00:00 BRST 2026</p>
      <p>Documento de teste.</p><div class="contentVejaMais"><div class="boxVejaMais">
      <a href="{DOCUMENTO}">Texto integral</a></div></div>{nota}</section></article>""".encode()


def documento(texto):
    return ("<html><body><p>Art. 1º " + texto + "</p><p>Art. 2º Esta resolução entra\nem vigor na data de sua publicação.</p></body></html>").encode("utf8")


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def executar():
    assert conferir.clausulas_temporais("Art. 2º Esta Resolução entra\nem vigor na data de sua publicação.")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "--bare", "-q", str(root / "remoto")], check=True)
        (root / "trabalho").mkdir()
        anterior = Path.cwd()
        os.chdir(root / "trabalho")
        try:
            git("init", "-q", "-b", "main")
            git("config", "user.name", "Teste")
            git("config", "user.email", "teste@example.invalid")
            git("remote", "add", "origin", str(root / "remoto"))
            Path("auditoria").mkdir()
            # A primeira listagem encontra um ato que ainda não tem arquivo.
            fontes = {FICHA: ficha(False), DOCUMENTO: documento("Primeira redação do documento de teste.")}
            def verificar():
                with patch.object(conferir, "download", side_effect=fontes.__getitem__), patch.object(
                    conferir, "list_series", return_value={FICHA: "Resolução CVM 99999"}
                ), patch.dict(conversor.CATEGORIAS, {"resolucoes": ("Resolução CVM", "resolucoes")}, clear=True):
                    conferir.main(manter=True)
            def publicar():
                git("add", ".")
                git("commit", "-qm", "Publicação de teste")
                git("push", "-q", "origin", "HEAD:main")
                assert git("rev-parse", "HEAD") == git("ls-remote", "origin", "refs/heads/main").split()[0]
            verificar()
            publicar()
            path = Path("acervo/resolucoes/2026/resol99999.md")
            local = conferir.read_item(path)
            assert not local["revogada_acervo"] and "Primeira redação" in local["texto"]
            fontes[FICHA] = ficha(True)
            fontes[DOCUMENTO] = documento("Segunda redação do documento de teste.")
            verificar()
            publicar()
            local = conferir.read_item(path)
            assert local["revogada_acervo"] and "Segunda redação" in local["texto"]
            row = json.loads(Path("auditoria/conferencia-individual.jsonl").read_text(encoding="utf8"))
            assert row["mesmo_binario"] and row["clausulas_temporais"] and row["revogada_por"]
            assert len(list(Path("anexos/manutencao").glob("*.htm"))) == 2
            verificar()
            assert not git("status", "--porcelain"), "Reexecução gerou diferenças"
            del fontes[DOCUMENTO]
            try:
                verificar()
            except ValueError:
                pass
            else:
                raise AssertionError("Publicação aceita com o original indisponível")
            assert git("rev-parse", "HEAD") == git("ls-remote", "origin", "refs/heads/main").split()[0]
        finally:
            os.chdir(anterior)
    print("Inclusão, revisão, revogação, cláusula temporal, push, idempotência e falha de fonte conferidos.")


if __name__ == "__main__":
    import portal_cvm as portal
    req = portal.urllib.request.Request(FICHA)
    denied = portal.urllib.error.HTTPError(FICHA,403,"Forbidden",{},None)
    with patch.object(portal.urllib.request,"urlopen",side_effect=denied) as op:
        for expected in (portal.urllib.error.HTTPError,PermissionError):
            try:
                portal.baixar(req)
            except expected:
                pass
            else:
                raise AssertionError("Recusa ignorada")
        assert op.call_count == 1
    portal.bloqueio.clear()
    executar()
