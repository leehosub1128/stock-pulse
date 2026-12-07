import os
import threading
from http.server import ThreadingHTTPServer
from app.config import load_env
load_env()
from app.database import initialize
from app.http import Handler
from app.providers.market import warm_catalog
from app.providers.overseas_etf import warm_catalog as warm_etf_catalog

if __name__ == '__main__':
    initialize()
    port = int(os.getenv('PORT', '8000'))
    host = os.getenv('HOST', '127.0.0.1')
    print(f'Stock Pulse listening on {host}:{port}', flush=True)
    server = ThreadingHTTPServer((host, port), Handler)
    stop = threading.Event()
    threading.Thread(target=warm_catalog, args=(stop,), daemon=True, name='stock-catalog').start()
    threading.Thread(target=warm_etf_catalog, args=(stop,), daemon=True, name='overseas-etf-catalog').start()
    try:
        server.serve_forever()
    finally:
        stop.set()
        server.server_close()
