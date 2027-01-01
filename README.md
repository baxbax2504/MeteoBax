# MeteoBax

La stazione meteo di Mongrando (IMONGR1): https://baxbax2504.github.io/MeteoBax/

- `index.html`: la pagina. Testi e grafici si ricavano dai dati.
- `aggiorna.py`: ogni 15 minuti circa scarica le ultime 24 ore da Weather Underground e, una volta al giorno, il riepilogo di ieri.
- `giorni/`: il dettaglio di ogni giornata, una lettura ogni 15 minuti. Lo storico arriva un po' alla volta con `recupera.yml`.
- `archivio.json`: i riepiloghi giornalieri. Al primo avvio con la chiave recupera lo storico.

La chiave API va nel secret `WU_API_KEY` (Settings, Secrets and variables, Actions). Non va mai scritta nei file: il repository è pubblico.
