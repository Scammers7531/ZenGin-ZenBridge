"""Pakiet skryptów badawczych. Generatory mieszkają w programie (src/app/zenbridge/worldbuilder); tutaj zostaje tylko klient."""
from pathlib import Path

__path__.append(str(Path(__file__).resolve().parents[3] / "src" / "app" / "zenbridge" / "worldbuilder"))
