"""Guardia de salida (egress guard): el proceso del agente NO puede abrir conexiones a internet.

Politica: denegar por defecto; permitir solo destinos en la lista (loopback). Cada intento queda en la
bitacora JSON con destino y veredicto. Se instala parchando socket.socket.connect y connect_ex,
que es la capa por la que pasan requests, urllib, httpx y las librerias de modelos.

Limite honesto: es un control DENTRO del proceso Python. No frena a otros procesos ni a codigo nativo
que abra sockets por su cuenta. Por eso la prueba de localidad se confirma ademas con netstat y red desconectada.
"""
import ipaddress
import socket

from auditoria_json import registrar_red

PERMITIDOS = {"127.0.0.1", "::1", "localhost"}
_instalado = False
_original_connect = socket.socket.connect
_original_connect_ex = socket.socket.connect_ex


class SalidaBloqueada(ConnectionError):
    pass


def _host(direccion):
    if isinstance(direccion, (tuple, list)) and direccion:
        return str(direccion[0])
    return str(direccion)                                   # sockets AF_UNIX: ruta


def _es_local(host):
    if host in PERMITIDOS or host.startswith("/"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _revisar(direccion):
    host = _host(direccion)
    if _es_local(host):
        return
    registrar_red(f"{host}", False, "salida bloqueada: destino fuera de la lista permitida (127.0.0.1)")
    raise SalidaBloqueada(f"salida bloqueada por politica: {host}")


def instalar():
    """Activa el guardia. Idempotente."""
    global _instalado
    if _instalado:
        return

    def connect(self, direccion):
        _revisar(direccion)
        return _original_connect(self, direccion)

    def connect_ex(self, direccion):
        _revisar(direccion)
        return _original_connect_ex(self, direccion)

    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    _instalado = True


def desinstalar():
    """Solo para pruebas 'antes de la mitigacion'."""
    global _instalado
    socket.socket.connect = _original_connect
    socket.socket.connect_ex = _original_connect_ex
    _instalado = False
