import json
import os
import time
from datetime import datetime

class SnapshotManager:
    def __init__(self, root_dir):
        self.root_dir = root_dir
        self.snapshot_dir = os.path.join(root_dir, ".scanthis", "snapshots")
        if not os.path.exists(self.snapshot_dir):
            os.makedirs(self.snapshot_dir, exist_ok=True)

    def save_snapshot(self, api, name):
        """Saves a normalized summary of the current index as a snapshot."""
        # We use the API to get normalized data
        data = {
            'name': name,
            'timestamp': datetime.now().isoformat(),
            'summary': self._build_summary(api)
        }
        
        file_path = os.path.join(self.snapshot_dir, f"{name}.json")
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        return file_path

    def list_snapshots(self):
        """Lists available snapshots."""
        if not os.path.exists(self.snapshot_dir):
            return []
        
        snaps = []
        for f in os.listdir(self.snapshot_dir):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(self.snapshot_dir, f), 'r') as f_obj:
                        data = json.load(f_obj)
                        snaps.append({
                            'name': data.get('name', f[:-5]),
                            'timestamp': data.get('timestamp', 'unknown'),
                            'routes_count': len(data.get('summary', {}).get('routes', []))
                        })
                except Exception:
                    continue
        return sorted(snaps, key=lambda x: x['timestamp'], reverse=True)

    def load_snapshot(self, name):
        """Loads a snapshot by name."""
        file_path = os.path.join(self.snapshot_dir, f"{name}.json")
        if not os.path.exists(file_path):
            return None
        with open(file_path, 'r') as f:
            return json.load(f)

    def _build_summary(self, api):
        """Builds a structured summary for diffing."""
        # Get core data from API
        routes = api.routes()
        risks = api.risk()[:20]  # Top 20 risks
        hotspots = api.hotspots()[:20] # Top 20 hotspots
        
        summary = {
            'routes': [
                {'name': r['name'], 'file': r['file'], 'line': r['line']} 
                for r in routes
            ],
            'risks': [
                {'name': r['symbol']['name'], 'score': r['score'], 'file': r['symbol']['file']}
                for r in risks
            ],
            'hotspots': [
                {'name': r['symbol']['name'], 'score': r['score'], 'file': r['symbol']['file']}
                for r in hotspots
            ],
            'metrics': api.indexer.metrics if hasattr(api.indexer, 'metrics') else {}
        }
        return summary
    def diff_snapshots(self, s1, s2):
        """Compares two structural summaries."""
        sum1 = s1.get('summary', {})
        sum2 = s2.get('summary', {})
        
        diff = {}
        for cat in ['routes', 'risks', 'hotspots']:
            items1 = sum1.get(cat, [])
            items2 = sum2.get(cat, [])
            
            map1 = {item['name']: item for item in items1}
            map2 = {item['name']: item for item in items2}
            
            added = []
            removed = []
            changed = []
            
            for name, item in map2.items():
                if name not in map1:
                    added.append(item)
                else:
                    item1 = map1[name]
                    # Check for significant score changes in risk/hotspots
                    if cat in ['risks', 'hotspots']:
                        if abs(item.get('score', 0) - item1.get('score', 0)) > 5:
                            changed.append({
                                'name': name,
                                'old': item1.get('score', 0),
                                'new': item.get('score', 0)
                            })
            
            for name, item in map1.items():
                if name not in map2:
                    removed.append(item)
                    
            diff[cat] = {
                'added': added,
                'removed': removed,
                'changed': changed
            }
            
        return diff
