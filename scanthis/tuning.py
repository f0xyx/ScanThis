import json
import os

class TuningManager:
    def __init__(self, root_dir):
        self.root_dir = root_dir
        self.config_path = os.path.join(root_dir, ".scanthis", "tuning.json")
        self.tuning = self._load()

    def _load(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            'ignored': [],
            'demoted': [],
            'pinned': [],
            'notes': {} # symbol -> note text
        }

    def _save(self):
        dot_scanthis = os.path.join(self.root_dir, ".scanthis")
        if not os.path.exists(dot_scanthis):
            os.makedirs(dot_scanthis, exist_ok=True)
        with open(self.config_path, 'w') as f:
            json.dump(self.tuning, f, indent=2)

    def ignore(self, symbol):
        if symbol not in self.tuning['ignored']:
            self.tuning['ignored'].append(symbol)
            self._save()

    def unignore(self, symbol):
        if symbol in self.tuning['ignored']:
            self.tuning['ignored'].remove(symbol)
            self._save()

    def demote(self, symbol):
        if symbol not in self.tuning['demoted']:
            self.tuning['demoted'].append(symbol)
            self._save()

    def undemote(self, symbol):
        if symbol in self.tuning['demoted']:
            self.tuning['demoted'].remove(symbol)
            self._save()

    def pin(self, symbol):
        if symbol not in self.tuning['pinned']:
            self.tuning['pinned'].append(symbol)
            self._save()

    def unpin(self, symbol):
        if symbol in self.tuning['pinned']:
            self.tuning['pinned'].remove(symbol)
            self._save()

    def add_note(self, symbol, text):
        self.tuning['notes'][symbol] = text
        self._save()

    def remove_note(self, symbol):
        if symbol in self.tuning['notes']:
            del self.tuning['notes'][symbol]
            self._save()

    def apply(self, results, score_key='score'):
        """
        Applies tuning rules to a list of symbols.
        Returns (visible_results, pinned_results)
        """
        pinned = []
        visible = []
        
        # Sort results into buckets
        for item in results:
            name = item.get('name', '')
            
            # Skip if ignored
            if name in self.tuning['ignored']:
                continue
                
            # Attach notes
            if name in self.tuning['notes']:
                item['tuning_note'] = self.tuning['notes'][name]
            
            # Apply demotion (reduce score significantly)
            if name in self.tuning['demoted']:
                item[score_key] = item.get(score_key, 0) * 0.5
                item['tuned'] = 'demoted'
                
            if name in self.tuning['pinned']:
                item['tuned'] = 'pinned'
                pinned.append(item)
            else:
                visible.append(item)
        
        # Re-sort visible results if score was changed
        visible.sort(key=lambda x: x.get(score_key, 0), reverse=True)
        pinned.sort(key=lambda x: x.get(score_key, 0), reverse=True)
        
        return visible, pinned

    def list_rules(self):
        return self.tuning
