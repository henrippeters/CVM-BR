"""Transporte oficial com falha explícita. Nunca substitui conteúdo por cache."""
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

bloqueio = threading.Event()

def validar(link):
    u = urllib.parse.urlsplit(link)
    if u.scheme != "https" or u.hostname != "conteudo.cvm.gov.br":
        raise ValueError("URL fora da fonte HTTPS da CVM")

def baixar(req, timeout=35, limite=None):
    validar(req.full_url)
    for i in range(3):
        if bloqueio.is_set():
            raise PermissionError("Coleta suspensa após recusa do portal CVM")
        try:
            with urllib.request.urlopen(req, timeout=timeout+10*i) as res:
                validar(res.geturl())
                return res.read() if limite is None else res.read(limite)
        except urllib.error.HTTPError as e:
            espera = e.headers.get("Retry-After", "") if e.headers else ""
            print(f"CVM HTTP {e.code} {req.full_url} tentativa={i+1} retry-after={espera!r}",flush=True)
            e.close()
            if e.code in (403,429):
                if i or not espera.isdigit() or int(espera)>120:
                    bloqueio.set()
                    raise
                time.sleep(max(1,int(espera)))
            elif e.code in (500,502,503,504) and i<2:
                if espera and (not espera.isdigit() or int(espera)>120):
                    raise
                time.sleep(max(2**i,int(espera or 0)))
            else:
                raise
        except (TimeoutError,urllib.error.URLError) as e:
            if i==2 or not isinstance(getattr(e,"reason",e),TimeoutError):
                raise
            time.sleep(2**i)
