import json
import os
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

PANEL = "http://pandenor.ddns.net:9010/Autoload/AutoloadMonitorChamadas"
RECIFE = timezone(timedelta(hours=-3))


def write(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")
    temp.replace(path)


def selected(rows, plate):
    if not isinstance(rows, list):
        raise ValueError("Resposta inesperada")
    result = []
    for item in rows:
        if str(item.get("IdentificacaoVeiculo", "")).strip().upper().replace("-", "") != plate:
            continue
        raw = str(item.get("Agendamento", ""))
        stamp = re.search(r"/Date\((\d+)", raw)
        agenda = datetime.fromtimestamp(int(stamp[1])/1000, RECIFE).strftime("%d/%m %H:%M") if stamp else raw
        status = str(item.get("Observacao") or "").strip()
        kind = str(item.get("EstadoProgramacaoClasseCSS") or "")
        result.append(dict(key=str(item.get("CodigoProgramacao") or "")+"|"+raw,
                           agenda=agenda, status=status, kind=kind,
                           yard=item.get("Portao") or "", nature=item.get("Natureza") or "",
                           authorized=kind=="EntradaAutorizada" and status.casefold()=="entrada autorizada"))
    return result


def run():
    from jnius import autoclass
    args = json.loads(os.environ["PYTHON_SERVICE_ARGUMENT"])
    folder, plate = Path(args["folder"]), args["plate"]
    service = autoclass("org.kivy.android.PythonService").mService
    lock = service.getSystemService("power").newWakeLock(1, "MonitorPatio:painel")
    player = None
    rows, pending, acknowledged = [], {}, set()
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
                    req = Request(PANEL+"/Home/Monitoramento?t="+str(int(time.time()*1000)),
                                  headers={"Cache-Control":"no-cache"})
                    with urlopen(req, timeout=8) as response:
                        rows = selected(json.load(response), plate)
                    last = datetime.now(RECIFE).strftime("%H:%M:%S")
                    error = ""
                    for r in rows:
                        if r["authorized"] and r["key"] not in acknowledged:
                            pending[r["key"]] = r
                except Exception:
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
