"""Shared collection taxonomy for the gallery and profile picker."""
from presets import (CATALOG, OVERLAYS, CENTER, CREATIVE_FULL, CREATIVE_CENTER,
    ATELIER_FULL, ATELIER_CENTER, LEGACY_NAMES, CLOCKS, CLOCK_OVERLAYS,
    NEXUS_NAMES, ATELIER2_NAMES, SPECTRUM_NAMES)
from curated_presets import RETIRED

COLLECTIONS = ('All presets', 'Curated presets', 'My presets', 'Favorites',
    'Recently used', 'Most used', 'Dashboards', 'Media overlays', 'Media only',
    'Center-stage artwork', 'Standalone clocks', 'Clocks with artwork',
    'Audio visualizers', 'Extended hardware telemetry', 'Atelier II designs',
    'Atelier dashboards', 'Atelier artwork layouts', 'Creative dashboards',
    'Creative artwork layouts', 'Classic dashboards and overlays', 'Archived variants')

BUILTIN_GROUPS = {
    'Center-stage artwork': CENTER | CREATIVE_CENTER | ATELIER_CENTER,
    'Standalone clocks': CLOCKS - CLOCK_OVERLAYS,
    'Clocks with artwork': CLOCK_OVERLAYS,
    'Audio visualizers': SPECTRUM_NAMES,
    'Extended hardware telemetry': NEXUS_NAMES,
    'Atelier II designs': ATELIER2_NAMES,
    'Atelier dashboards': ATELIER_FULL,
    'Atelier artwork layouts': ATELIER_CENTER,
    'Creative dashboards': CREATIVE_FULL,
    'Creative artwork layouts': CREATIVE_CENTER,
    'Classic dashboards and overlays': LEGACY_NAMES - CREATIVE_FULL - CREATIVE_CENTER,
    'Archived variants': set(RETIRED),
}

def entries(data, collection, usage=None):
    usage = usage or {}
    favorites = set(data.get('favorites', []))
    groups = data.get('collections', {})
    rows = [(n, 'Media + stats' if n in OVERLAYS else 'Dashboard', False) for n,*_ in CATALOG]
    rows += [(n,d.get('mode','Dashboard'),True) for n,d in data.get('custom',{}).items() if isinstance(d,dict)]
    def key(row): return ('custom:' if row[2] else 'built:') + row[0]
    def include(row):
        n,mode,custom = row; k=key(row); archived=not custom and n in RETIRED
        if collection == 'All presets': return True
        if collection == 'Curated presets': return not custom and not archived
        if collection == 'My presets': return custom
        if collection == 'Favorites': return k in favorites
        if collection in ('Recently used','Most used'): return k in usage
        if collection.startswith('Collection: '): return k in groups.get(collection[12:],[])
        if collection == 'Archived variants': return archived
        if archived: return False
        if collection in ('Dashboards','Media overlays','Media only'):
            return mode == {'Dashboards':'Dashboard','Media overlays':'Media + stats','Media only':'Media'}[collection]
        return not custom and n in BUILTIN_GROUPS.get(collection,set())
    result = [row for row in rows if include(row)]
    if collection in ('Recently used','Most used'):
        field='last' if collection=='Recently used' else 'count'
        result.sort(key=lambda row:usage.get(key(row),{}).get(field,0),reverse=True)
    return result
