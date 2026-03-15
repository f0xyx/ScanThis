import os
import re
import json
import hashlib

class CodeScanner:
    def __init__(self):
        self.extensions = {
            '.py': 'python',
            '.js': 'javascript',
            '.ts': 'typescript',
            '.go': 'go',
            '.php': 'php'
        }
        self.ignored_dirs = {
            '.git', '__pycache__', 'node_modules', 'venv', '.venv', 
            'dist', 'build', '.scanthis', 'vendor', 'tmp', 'temp', 'coverage'
        }
        self.default_ignore_patterns = [
            'scanthis_test.py', 'feature_check.py', '*_report.md', '*_report.json',
            'tests/examples/*', 'setup.py', '.env'
        ]
        self.cache_dir = '.scanthis'
        self.ignore_patterns = []

    def load_ignore_file(self, directory):
        ignore_file = os.path.join(directory, '.scanthisignore')
        patterns = list(self.ignored_dirs) + self.default_ignore_patterns
        if os.path.exists(ignore_file):
            try:
                with open(ignore_file, 'r') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            patterns.append(line)
            except Exception:
                pass
        self.ignore_patterns = patterns

    def should_ignore(self, path, root_dir="."):
        # Normalize paths for comparison
        abs_path = os.path.abspath(path)
        abs_root = os.path.abspath(root_dir)
        try:
            rel_path = os.path.relpath(abs_path, abs_root).replace('\\', '/')
        except Exception:
            rel_path = path.replace('\\', '/')
            
        basename = os.path.basename(path)
        
        for pattern in self.ignore_patterns:
            pattern = pattern.replace('\\', '/')
            # Exact match on basename or relative path
            if basename == pattern or rel_path == pattern:
                return True
            # Directory prefix match
            if rel_path.startswith(pattern.rstrip('/') + '/'):
                return True
            # Wildcard match
            if '*' in pattern:
                # Convert glob to regex
                regex_pattern = re.escape(pattern).replace('\\*', '.*')
                if re.match(f"^{regex_pattern}$", rel_path) or re.match(f"^{regex_pattern}$", basename):
                    return True
        return False

    def get_fingerprint(self, file_path):
        """Generate a SHA256 hash of file content."""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                # Read in chunks to handle large files
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest()
        except Exception:
            return None

    def get_cache_paths(self):
        return {
            'index': os.path.join(self.cache_dir, 'index.json'),
            'meta': os.path.join(self.cache_dir, 'meta.json')
        }

    def is_stale(self, directory):
        """
        Check if the cache is stale by comparing file mtimes.
        """
        meta_path = self.get_cache_paths()['meta']
        if not os.path.exists(meta_path):
            return True

        try:
            with open(meta_path, 'r') as f:
                meta = json.load(f)
        except Exception:
            return True

        current_mtimes = self._get_all_mtimes(directory)
        stored_mtimes = meta.get('mtimes', {})
        stored_hashes = meta.get('hashes', {})

        if current_mtimes != stored_mtimes:
            # Check hashes for files with different mtimes (to avoid false positives)
            for file_path, mtime in current_mtimes.items():
                if file_path not in stored_mtimes or stored_mtimes[file_path] != mtime:
                    new_hash = self.get_fingerprint(file_path)
                    if new_hash != stored_hashes.get(file_path):
                        return True
        
        # Check for deleted files
        if len(current_mtimes) != len(stored_mtimes):
            return True

        return False

    def _get_all_mtimes(self, directory):
        self.load_ignore_file(directory)
        mtimes = {}
        for root, dirs, files in os.walk(directory):
            # Prune ignored directories
            dirs[:] = [d for d in dirs if d not in self.ignored_dirs and not self.should_ignore(os.path.join(root, d), directory)]
            for file in files:
                file_path = os.path.join(root, file)
                if self.should_ignore(file_path, directory):
                    continue
                if self.detect_language(file_path):
                    mtimes[file_path] = os.path.getmtime(file_path)
        return mtimes

    def save_meta(self, directory):
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
        
        mtimes = self._get_all_mtimes(directory)
        hashes = {}
        for f in mtimes:
            hashes[f] = self.get_fingerprint(f)

        meta = {
            'mtimes': mtimes,
            'hashes': hashes,
            'root': os.path.abspath(directory)
        }
        with open(self.get_cache_paths()['meta'], 'w') as f:
            json.dump(meta, f, indent=2)

    def scan(self, directory):
        """
        Recursively scan directory for source files.
        Returns a list of (file_path, language).
        """
        self.load_ignore_file(directory)
        source_files = []
        for root, dirs, files in os.walk(directory):
            # Prune ignored directories
            dirs[:] = [d for d in dirs if d not in self.ignored_dirs and not self.should_ignore(os.path.join(root, d), directory)]
            
            for file in files:
                file_path = os.path.join(root, file)
                if self.should_ignore(file_path, directory):
                    continue
                lang = self.detect_language(file_path)
                if lang:
                    source_files.append((file_path, lang))
        return source_files

    def detect_language(self, file_path):
        """
        Detect language based on extension or shebang.
        """
        _, ext = os.path.splitext(file_path)
        if ext in self.extensions:
            return self.extensions[ext]
        
        # Check shebang for files without extensions or unknown ones
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                first_line = f.readline()
                if first_line.startswith('#!'):
                    if 'python' in first_line:
                        return 'python'
                    if 'node' in first_line:
                        return 'javascript'
                    if 'php' in first_line:
                        return 'php'
        except Exception:
            pass
            
        return None
