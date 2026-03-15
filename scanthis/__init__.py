import os

def scan(path):
    """
    Scans a directory and returns an Indexer object.
    """
    from .scanner import CodeScanner
    from .indexer import Indexer
    
    scanner = CodeScanner()
    files = scanner.scan(path)
    
    indexer = Indexer()
    for file_path, lang in files:
        indexer.index_file(file_path, lang)
        
    return indexer
