"""Elenca in indice.json le giornate con letture: la pagina lo usa per sapere dove si può andare."""
import json, sys
from pathlib import Path

d = Path(sys.argv[1])
g = sorted(f.stem for f in d.glob("20*.json") if f.stat().st_size > 10)
(d / "indice.json").write_text(json.dumps(g, separators=(",", ":")))
print(len(g), "giornate nell'indice")
