"""Scarica i dati di MeteoBax da Weather Underground e prepara dati.json, archivio.json e giorni/.

Con "recupera N" scarica invece il dettaglio di N giornate passate non ancora presenti in giorni/.

La chiave sta nel secret WU_API_KEY del repository: non va mai scritta nei file.
Senza chiave lo script non tocca nulla e il sito resta con gli ultimi dati salvati.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

STAZIONE = "IMONGR1"
ROMA = ZoneInfo("Europe/Rome")
QUI = Path(__file__).parent
BASE = "https://api.weather.com/v2/pws/"
GIORNI = QUI / "giorni"  # un file per giornata, con una lettura ogni 15 minuti
MESI_RECUPERO = 60      # quanto indietro cercare lo storico la prima volta


def chiama(percorso, **par):
    """Risposta JSON, oppure None se non ci sono dati. Gli errori non mostrano mai la chiave."""
    q = urllib.parse.urlencode(dict(stationId=STAZIONE, format="json", units="m",
                                    numericPrecision="decimal", apiKey=os.environ["WU_API_KEY"].strip(), **par))
    for prova in range(3):
        try:
            with urllib.request.urlopen(f"{BASE}{percorso}?{q}", timeout=30) as r:
                corpo = r.read()
                return json.loads(corpo) if r.status == 200 and corpo else None
        except urllib.error.HTTPError as e:
            if e.code in (204, 404):
                return None
            if e.code in (401, 403):
                sys.exit(f"Weather Underground rifiuta la chiave (errore {e.code}): controllare il secret WU_API_KEY")
            motivo = f"errore {e.code}"
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            motivo = type(e).__name__
        time.sleep(5 * (prova + 1))
    sys.exit(f"Weather Underground non risponde ({percorso}): {motivo}")


def arr(v):
    return None if v is None else round(v, 2)


def lettura(o):
    """[ora epoch, temp, rugiada, umidità, direzione, vento, raffica, pioggia, sole, pressione]"""
    m = o.get("metric") or {}
    return [o["epoch"], *map(arr, (m.get("tempAvg"), m.get("dewptAvg"), o.get("humidityAvg"), o.get("winddirAvg"),
            m.get("windspeedAvg"), m.get("windgustHigh"), m.get("precipTotal"), o.get("solarRadiationHigh"),
            m.get("pressureMax")))]


def ogni_quarto(righe):
    """Una riga ogni 15 minuti: l'ultima del quarto d'ora, con la raffica più forte."""
    q = {}
    for r in sorted(righe):
        k = r[0] // 900
        if r[1] is None:
            continue
        raff = [x for x in (r[6], q[k][6] if k in q else None) if x is not None]
        r[6] = max(raff) if raff else None
        q[k] = r
    return [q[k] for k in sorted(q)]


def file_giorno(g):
    return GIORNI / f"{g}.json"


def dettaglio(g):
    d = chiama("history/all", date=g.strftime("%Y%m%d"))
    return [lettura(o) for o in (d or {}).get("observations", [])]


def salva_giorno(g, righe):
    """Anche una giornata vuota si salva, così non viene richiesta di nuovo."""
    GIORNI.mkdir(exist_ok=True)
    scrivi(file_giorno(g), ogni_quarto([list(r) for r in righe]))


def recupera(quanti):
    """Dalla giornata più recente all'indietro. Se il servizio si ferma, resta ciò che è già arrivato."""
    tutti = json.loads((QUI / "archivio.json").read_text("utf-8"))["giorni"]
    mancanti = [d for d in sorted(tutti, reverse=True) if not file_giorno(d).exists()]
    fatti = 0
    try:
        for d in mancanti[:quanti]:
            g = date.fromisoformat(d)
            salva_giorno(g, dettaglio(g))
            fatti += 1
            time.sleep(2.5)     # limite del servizio: 30 richieste al minuto
    except SystemExit as e:
        print(f"::warning::Recupero interrotto: {e}")
    print(f"{fatti} giornate recuperate, {len(mancanti) - fatti} ancora da scaricare")


def adesso_e_24_ore():
    ora = datetime.now(ROMA)
    ieri = ora.date() - timedelta(days=1)
    righe = dettaglio(ieri)
    if righe and ora.hour >= 1 and not file_giorno(ieri).exists():
        salva_giorno(ieri, righe)
    righe += dettaglio(ora.date())
    c = ((chiama("observations/current") or {}).get("observations") or [None])[0]
    if c:
        m = c["metric"]
        righe.append([c["epoch"], *map(arr, (m.get("temp"), m.get("dewpt"), c.get("humidity"), c.get("winddir"),
                      m.get("windSpeed"), m.get("windGust"), m.get("precipTotal"), c.get("solarRadiation"),
                      m.get("pressure")))])
    righe = ogni_quarto(righe)
    return [r for r in righe if r[0] >= righe[-1][0] - 86400] if righe else []


def giorni(da, a):
    """Riepiloghi giornalieri: [max, media, min, um max, um media, um min, raffica max, raffica media, pioggia, sole]"""
    d = chiama("history/daily", startDate=da.strftime("%Y%m%d"), endDate=a.strftime("%Y%m%d"))
    fuori = {}
    for o in (d or {}).get("observations", []):
        m = o.get("metric") or {}
        if m.get("tempHigh") is None:
            continue
        fuori[o["obsTimeLocal"][:10]] = [*map(arr, (m.get("tempHigh"), m.get("tempAvg"), m.get("tempLow"),
            o.get("humidityHigh"), o.get("humidityAvg"), o.get("humidityLow"), m.get("windgustHigh"),
            m.get("windgustAvg"), m.get("precipTotal"), o.get("solarRadiationHigh")))]
    return fuori


def aggiorna_archivio(arc):
    ieri = datetime.now(ROMA).date() - timedelta(days=1)
    g = arc["giorni"]
    if not arc.get("recuperato"):
        fine, vuoti = ieri, 0
        for _ in range(MESI_RECUPERO):
            inizio = fine.replace(day=1)
            nuovi = giorni(inizio, fine)
            g.update(nuovi)
            vuoti = 0 if nuovi else vuoti + 1
            if vuoti == 3:
                break
            fine = inizio - timedelta(days=1)
            time.sleep(2.5)     # limite del servizio: 30 richieste al minuto
        arc["recuperato"] = True
    elif ieri.isoformat() not in g:
        ultimo = date.fromisoformat(max(g)) if g else ieri
        g.update(giorni(max(ultimo + timedelta(days=1), ieri - timedelta(days=29)), ieri))
    arc["giorni"] = dict(sorted(g.items()))


def scrivi(nome, d):
    (QUI / nome).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")


def main():
    if not os.environ.get("WU_API_KEY", "").strip():
        print("::warning::Manca il secret WU_API_KEY: il sito resta con gli ultimi dati salvati")
        return
    if sys.argv[1:2] == ["recupera"]:
        return recupera(int(sys.argv[2]))
    ore = adesso_e_24_ore()
    if ore:
        scrivi("dati.json", {"stazione": STAZIONE, "ore": ore})
    else:
        print("::warning::Nessuna lettura nelle ultime 24 ore: tengo quelle precedenti")
    arc = json.loads((QUI / "archivio.json").read_text("utf-8"))
    prima = json.dumps(arc)
    aggiorna_archivio(arc)
    if json.dumps(arc) != prima:
        scrivi("archivio.json", arc)
    print(f"{len(ore)} letture, {len(arc['giorni'])} giorni in archivio")


if __name__ == "__main__":
    main()
