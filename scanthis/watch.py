import time
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

def start_watch(path, callback):
    class ChangeHandler(FileSystemEventHandler):
        def on_modified(self, event):
            if event.is_directory:
                return
            if event.src_path.endswith(('.py', '.js', '.ts', '.go', '.php')):
                # Ignore .scanthis directory
                if '.scanthis' in event.src_path or '.git' in event.src_path:
                    return
                callback(event.src_path)

    event_handler = ChangeHandler()
    observer = Observer()
    observer.schedule(event_handler, path, recursive=True)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
