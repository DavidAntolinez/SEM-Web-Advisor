"""Sitio de demo LENTO para probar los timeouts (solo defensa / evidencias).

Rutas:
- ``/``             página de Salud bien formada. Con ``?espera=N`` tarda N s en
                    responder: sirve para provocar el **504** del sondeo previo.
- ``/estilos.css``  hoja de estilos que tarda ``DEMO_LENTO_ESPERA`` s (8 por defecto).
                    Solo el AgenteDiseno descarga las hojas CSS, así que con un
                    ``AUDIT_TIMEOUT`` menor el coordinador recibe a tiempo el inform
                    de semantico pero **no** el de diseno → auditoría ``partial`` por
                    timeout ACL.

Sin dependencias: biblioteca estándar de Python.
"""

import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ESPERA_CSS = float(os.getenv("DEMO_LENTO_ESPERA", "8"))
ESPERA_MAXIMA = 30.0

PAGINA = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Clínica Demo Lenta</title>
  <meta name="description" content="Página de demostración con una hoja de estilos lenta.">
  <link rel="canonical" href="http://demo-lento/">
  <link rel="stylesheet" href="/estilos.css">
  <script type="application/ld+json">
  {"@context": "https://schema.org", "@type": "MedicalOrganization", "name": "Clínica Demo Lenta"}
  </script>
</head>
<body>
  <main>
    <h1>Clínica Demo Lenta</h1>
    <p>El contenido carga rápido; la hoja de estilos tarda a propósito.</p>
  </main>
</body>
</html>
"""

CSS = """body { font-family: Roboto, sans-serif; color: #0B5FFF; background: #FFFFFF; }
h1 { color: #0B5FFF; }
"""


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, cuerpo: str, tipo: str) -> None:
        datos = cuerpo.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):  # noqa: N802 (nombre impuesto por http.server)
        ruta = urlparse(self.path)
        if ruta.path == "/estilos.css":
            time.sleep(ESPERA_CSS)
            return self._responder(CSS, "text/css")
        if ruta.path in {"/", "/index.html"}:
            try:
                espera = float(parse_qs(ruta.query).get("espera", ["0"])[0])
            except ValueError:
                espera = 0.0
            time.sleep(max(0.0, min(espera, ESPERA_MAXIMA)))
            return self._responder(PAGINA, "text/html")
        self.send_error(404)

    def log_message(self, formato, *args):
        print(f"[demo-lento] {self.address_string()} {formato % args}", flush=True)


if __name__ == "__main__":
    print(f"[demo-lento] escuchando en :80 (CSS tarda {ESPERA_CSS:g} s)", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 80), Manejador).serve_forever()
