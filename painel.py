import json
import os
import re
import time
import unicodedata
from html.parser import HTMLParser
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

PANEL = "http://pandenor.ddns.net:9010/Autoload/AutoloadMonitorChamadas"
RECIFE = timezone(timedelta(hours=-3))


def write(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")
    temp.replace(path)


class UnsupportedPanel(ValueError):
    pass


def panel_host(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Cole o endereço completo do painel (http ou https).")
    return parsed.hostname.lower()


def read_panel(url):
    req = Request(url, headers={"Cache-Control": "no-cache"})
    with urlopen(req, timeout=12) as response:
        return response.geturl(), response.read().decode(response.headers.get_content_charset() or "utf-8-sig")


def field_name(value):
    text = unicodedata.normalize("NFKD", str(value)).casefold()
    return "".join(c for c in text if c.isalnum())


FIELDS = {
    "IdentificacaoVeiculo": ("placa", "placadoveiculo", "placaveiculo", "identificacaoveiculo"),
    "Observacao": ("observacao", "situacao", "status"),
    "Agendamento": ("agendamento", "agenda", "datahora", "horario"),
    "CodigoProgramacao": ("codigoprogramacao", "protocolo", "senha", "id"),
    "Portao": ("portao", "patio"),
    "Natureza": ("natureza", "operacao"),
}


def map_fields(record):
    values = {field_name(k): v for k, v in record.items()}
    mapped = {}
    for key, aliases in FIELDS.items():
        for alias in aliases:
            if alias in values:
                mapped[key] = str(values[alias] or "").strip()
                break
    if "IdentificacaoVeiculo" in mapped and "Observacao" in mapped:
        return mapped
    raise UnsupportedPanel("Painel sem colunas reconhecidas de placa e situação.")


class PanelTables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.depth = 0
        self.row = self.cell = None
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("template", "script", "style"):
            self.hidden += 1
        if self.hidden:
            return
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.tables.append([])
        elif self.depth == 1:
            if tag == "tr":
                self.row = []
            elif tag in ("td", "th") and self.row is not None:
                self.cell = []
            elif tag == "br" and self.cell is not None:
                self.cell.append(" ")

    def handle_data(self, data):
        if self.depth == 1 and self.cell is not None and not self.hidden:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag in ("template", "script", "style"):
                self.hidden -= 1
            return
        if tag == "table":
            self.depth = max(0, self.depth - 1)
            if not self.depth:
                self.row = self.cell = None
        elif self.depth == 1 and self.row is not None:
            if tag in ("td", "th") and self.cell is not None:
                self.row.append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "tr":
                self.tables[-1].append(self.row)
                self.row = self.cell = None


def table_records(html):
    parser = PanelTables()
    parser.feed(html)
    records = []
    for table in parser.tables:
        headers = None
        for cells in table:
            names = {field_name(c) for c in cells}
            if names.intersection(FIELDS["IdentificacaoVeiculo"]) and names.intersection(FIELDS["Observacao"]):
                headers = cells
            elif headers and len(cells) == len(headers):
                row = map_fields(dict(zip(headers, cells)))
                if re.fullmatch(r"[A-Z]{3}\d[A-Z0-9]\d{2}", clean_plate(row["IdentificacaoVeiculo"])):
                    records.append(row)
    if not records:
        raise UnsupportedPanel("Tabela sem chamadas legíveis. Tentando novamente.")
    return records


def clean_plate(value):
    return re.sub(r"[\s-]", "", str(value)).upper()


def fetch_rows(panel, endpoint=None):
    final_url, body = read_panel(endpoint or panel)
    if body.lstrip().startswith("<"):
        match = re.search(r"""["']url["']\s*:\s*["']([^"']*/Monitoramento(?:\?[^"']*)?)["']""", body, re.I)
        if not match:
            return None, table_records(body)
        endpoint = urljoin(final_url, match[1])
        if urlsplit(endpoint).netloc != urlsplit(final_url).netloc:
            raise UnsupportedPanel("Fonte de dados externa ainda sem suporte.")
        _, body = read_panel(endpoint)
    try:
        rows = json.loads(body)
    except ValueError as exc:
        raise UnsupportedPanel("O painel não retornou a lista de chamadas.") from exc
    if isinstance(rows, dict):
        rows = next((rows[k] for k in ("rows", "data", "items", "registros") if isinstance(rows.get(k), list)), None)
    if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
        raise UnsupportedPanel("Formato da lista de chamadas ainda sem suporte.")
    result = []
    for row in rows:
        if row.get("Vazio"):
            continue
        if {"IdentificacaoVeiculo", "Observacao"} <= row.keys():
            result.append(row)
        else:
            result.append(map_fields(row))
    return endpoint or final_url, result


def selected(rows, plate):
    if not isinstance(rows, list):
        raise ValueError("Resposta inesperada")
    result = []
    for item in rows:
        if clean_plate(item.get("IdentificacaoVeiculo", "")) != clean_plate(plate):
            continue
        raw = str(item.get("Agendamento", ""))
        stamp = re.search(r"/Date\((\d+)", raw)
        agenda = datetime.fromtimestamp(int(stamp[1])/1000, RECIFE).strftime("%d/%m %H:%M") if stamp else raw
        status = str(item.get("Observacao") or "").strip()
        kind = str(item.get("EstadoProgramacaoClasseCSS") or "")
        result.append(dict(key=str(item.get("CodigoProgramacao") or "")+"|"+raw,
                           agenda=agenda, status=status, kind=kind,
                           yard=item.get("Portao") or "", nature=item.get("Natureza") or "",
                           authorized=(not kind or kind=="EntradaAutorizada") and " ".join(status.casefold().split())=="entrada autorizada"))
    return result


def run():
    from jnius import autoclass
    args = json.loads(os.environ["PYTHON_SERVICE_ARGUMENT"])
    folder, plate = Path(args["folder"]), args["plate"]
    service = autoclass("org.kivy.android.PythonService").mService
    lock = service.getSystemService("power").newWakeLock(1, "MonitorPatio:painel")
    player = None
    rows, pending, acknowledged = [], {}, set()
    endpoint = None
    last, error, due = "", "", 0
    try:
        lock.acquire()
        while not (folder/"stop").exists():
            ack = folder/"ack.json"
            if ack.exists():
                for key in json.loads(ack.read_text()):
                    acknowledged.add(key)
                    pending.pop(key, None)
                ack.unlink(missing_ok=True)
                if not pending and player:
                    player.release()
                    player = None
            if time.monotonic() >= due:
                try:
                    endpoint, records = fetch_rows(args.get("url", PANEL), endpoint)
                    rows = selected(records, plate)
                    last = datetime.now(RECIFE).strftime("%H:%M:%S")
                    error = ""
                    for r in rows:
                        if r["authorized"] and r["key"] not in acknowledged:
                            pending[r["key"]] = r
                except UnsupportedPanel as exc:
                    endpoint = None
                    error = str(exc)
                except Exception:
                    endpoint = None
                    error = "Painel indisponível. Tentando novamente."
                due = time.monotonic()+10
            if pending and player is None:
                manager = autoclass("android.media.RingtoneManager")
                player = autoclass("android.media.MediaPlayer")()
                player.setAudioStreamType(4)
                player.setDataSource(service, manager.getDefaultUri(manager.TYPE_ALARM))
                player.setLooping(True)
                player.prepare()
                player.start()
            write(folder/"status.json", dict(rows=rows, pending=pending, last=last, error=error, beat=time.time()))
            for _ in range(4):
                if ack.exists() or (folder/"stop").exists():
                    break
                time.sleep(.25)
    except Exception as exc:
        write(folder/"status.json", dict(rows=rows,pending={},last=last,error="Teste interrompido: "+str(exc),beat=0))
    finally:
        if player:
            player.release()
        if lock.isHeld():
            lock.release()
        service.stopSelf()


if __name__ == "__main__":
    run()
