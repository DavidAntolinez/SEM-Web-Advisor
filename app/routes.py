"""Rutas de la interfaz web del SEM-Web-Advisor."""

from flask import abort, jsonify, redirect, render_template, request, url_for

from app import app
from core.fuzzy import reglas
from core.ontology import clasificacion
from core.scraper import validar_url
from db import mongo


@app.get("/")
def index():
    return render_template("index.html", reglas=reglas())


@app.post("/api/audit")
def iniciar_auditoria():
    datos_json = request.get_json(silent=True) or {}
    url = request.form.get("url") or datos_json.get("url", "")
    tematica = request.form.get("tematica") or datos_json.get("tematica")

    try:
        url = validar_url(url)
    except ValueError as exc:
        if request.is_json:
            return jsonify({"error": str(exc)}), 400
        return render_template("index.html", error=str(exc), url=url, reglas=reglas()), 400

    try:
        if not mongo.disponible():
            raise RuntimeError(
                "MongoDB no está disponible. Arranca Docker con: docker compose up -d"
            )
        audit_id = mongo.crear_auditoria(url, tematica)
    except Exception as exc:
        if request.is_json:
            return jsonify({"error": str(exc)}), 503
        return render_template("index.html", error=str(exc), url=url, reglas=reglas()), 503

    if request.is_json:
        return jsonify({"id": audit_id, "status": "pending"}), 202
    return redirect(url_for("dashboard", id=audit_id))


@app.get("/dashboard")
def dashboard():
    audit = mongo.obtener_auditoria(request.args.get("id", ""))
    if not audit:
        abort(404)
    return render_template(
        "dashboard.html",
        audit_id=audit["_id"],
        url=audit["url"],
        clasificacion=clasificacion(),
    )


@app.get("/api/audit/<audit_id>")
def estado_auditoria(audit_id):
    audit = mongo.obtener_auditoria(audit_id)
    if not audit:
        return jsonify({"error": "Auditoría no encontrada"}), 404

    respuesta = {
        "id": audit["_id"],
        "url": audit["url"],
        "status": audit["status"],
        "error": audit.get("error"),
        "created_at": audit.get("created_at"),
    }
    if audit["status"] == "done":
        respuesta["report"] = mongo.obtener_reporte(audit_id)
    return jsonify(respuesta)


@app.get("/historial")
def historial():
    return render_template("historial.html", auditorias=mongo.listar_auditorias())


@app.get("/api/health")
def health():
    return jsonify({"mongo": mongo.disponible()})
