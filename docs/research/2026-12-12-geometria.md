# Import i edycja geometrii świata (etap 9)

Status: test statyczny (czytanie struktur ZenKit) + jedna implementacja; reszta to hipotezy.

## Co jest dostępne w ZenKit

`zenkit::Mesh` trzyma `vertices`, `features` (UV, światło, normalna), `polygon_vertex_indices`, `polygon_feature_indices`, `geometry` (wielokąty: materiał, lightmapa, flagi, przedział indeksów, płaszczyzna), `lightmaps` i `bbox`/`obb`. Światowe `BspTree` odwołuje się do wielokątów po indeksach (`leaf_polygons`), portale i sektory trzymają własne dane.

## Zrobione

- Odczyt i analiza: `geometry_summary`, `geometry_analysis`, `find_polygons`, `get_polygon`, `raycast`, `uv_analysis`.
- Edycja materiałów i UV wielokątów (z undo), bo nie zmienia topologii ani przestrzeni.
- **Nowe: `export_mesh_obj`** — eksport do nowego pliku Wavefront OBJ (wierzchołki, UV z odwróconym V, normalne, grupy `usemtl`), bez nadpisywania i bez zmiany świata. Pozwala agentowi lub narzędziu zewnętrznemu obejrzeć i przetworzyć siatkę.

## Dlaczego nie ma jeszcze importu ani przesuwania wierzchołków (hipoteza)

1. Zmiana pozycji wierzchołków unieważnia: `bbox` i `obb` siatki, ramki węzłów BSP, płaszczyzny wielokątów (`plane_normal`, `plane_distance`), normalne cech, lightmapy (mapowanie i zawartość), portale oraz sektory. Gothic nie przelicza ich w czasie wczytywania; błąd daje artefakty lub awarię silnika, której offline nie wykryje.
2. Import OBJ zmienia liczbę wielokątów, więc wymaga przebudowy drzewa BSP i listy liści — to kompilator światów (zastępuje zewnętrzne narzędzia), nie edycja. Brak sprawdzonej implementacji na licencji zgodnej z projektem (AST-World-Editor i UnionProject są bez licencji i nie są używane).
3. Brak weryfikacji na prawdziwych światach — zasada „zapis niezweryfikowany pozostaje eksperymentalny".

## Plan (kolejne etapy)

1. `move_vertices` ograniczone do przesunięć, które nie zmieniają topologii, z przeliczeniem bbox/płaszczyzn/normalnych i unieważnieniem lightmap (jawny raport) — wymaga testu na prawdziwym świecie w silniku (potrzebny backend natywny lub ręczny test Jana).
2. Import wielokątów jako osobna siatka-VOb (zCVobLevelCompo/visual `.MSH`/`.MRM`), czyli geometria jako obiekty, bez dotykania BSP — najbezpieczniejsza ścieżka dodawania brył.
3. Kompilacja BSP — dopiero po decyzji o zakresie (poza 1.0 Spacera? Spacer II nie importuje geometrii, więc nie jest warunkiem 1.0).
