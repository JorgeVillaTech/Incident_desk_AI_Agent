from types import SimpleNamespace
import pytest

# ----- Prácticas -----

#1 SimpleNamespace

pedido = SimpleNamespace(
    cliente=SimpleNamespace(nombre="Ana"),
    items=[SimpleNamespace(producto="licencia", precio=120)]
)

assert pedido.cliente.nombre == "Ana"
assert pedido.items[0].producto == "licencia"
assert pedido.items[0].precio == 120

#2 Clase que devuelve objetos/respuestas en orden

class FakeMensajero:
    def __init__(self, lecturas):
        self.lecturas = list(lecturas) # copia de las lecturas a entregar como resultados
        self.llamadas = 0 
        self.recibidos = [] # guardar los mensajes recibidos

    def enviar(self, **kwargs):
        self.llamadas += 1
        self.recibidos.append(kwargs)
        return self.lecturas.pop(0) # Devuelve el primer mensaje y lo elimina

m = FakeMensajero(["ok-1", "ok-2"]) # respuestas que devuelve el LLM real
assert m.enviar(destino="ana") == "ok-1" # se pasa una pregunta/prompt que es destino="ana" y devuelve la primer respuesta de la lista
assert m.enviar(destino="luis") == "ok-2"
assert m.llamadas == 2
assert m.recibidos[1]["destino"] == "luis"

#3 Cadena completa de un cliente falso

def crear_ticket(cliente, titulo): # Me´todo a probar con sus argumentos correspondientes
    resp = cliente.tickets.crear(titulo=titulo, prioridad="alta") # Cadena de atributos para construir el objeto que hace la llamada y argumentos que manda
    return resp.ticket.id # Respuesta que se muestra al usuario

# Clase para objeto falso con la copia de los resultados, las llamadas y las respuestas a guardar
class FakeTickets:
    def __init__(self, resultados):
        self.resultados = list(resultados) # Resultados que yo espero de la API
        self.llamadas = 0
        self.recibidos = [] # Los datos bajo prueba que en teoría pasó el usuario como prompt

    def crear(self, **kwargs):
        self.llamadas += 1
        self.recibidos.append(kwargs) # Guarda lo que el código de prueba le pasa
        return SimpleNamespace(ticket=SimpleNamespace(id=self.resultados.pop(0))) # Devuelve los datos falsos de respuesta de la API

# Objeto del cliente con las preguntas falsas
fake_tickets = FakeTickets([20, 25])
# cliente falso para armar el objeto con el SimpleNamespace: cliente_falso.tickets.crear
cliente_falso = SimpleNamespace(tickets=fake_tickets)

assert crear_ticket(cliente_falso, "VPN caída") == 20
assert crear_ticket(cliente_falso, "Prueba") == 25
assert fake_tickets.recibidos[0] == {"titulo": "VPN caída", "prioridad": "alta"}
assert fake_tickets.llamadas == 2


###

def notificar_guardia(cliente, canal, mensaje):
    resp = cliente.mensajes.enviar(canal=canal, texto=mensaje)
    return resp.resultado.estado

class FakeMensajes:
    def __init__(self, resultados):
        self.resultados = list(resultados) # Respuestas de la API: Enviado y Fallido
        self.llamadas = 0
        self.recibidos = [] # lo que pasa el código bajo prueba

    def enviar(self, **kwargs):
        self.llamadas +=1
        self.recibidos.append(kwargs)
        estado_guardia = self.resultados.pop(0)
        return SimpleNamespace(resultado=SimpleNamespace(estado=estado_guardia))

fake_mensajes = FakeMensajes(["Enviado", "Fallido"])

cliente_falso = SimpleNamespace(mensajes=fake_mensajes)

assert notificar_guardia(cliente_falso, "email", "Hola") == "Enviado"
assert notificar_guardia(cliente_falso, "fax", "Adiós") == "Fallido"
assert fake_mensajes.recibidos[0] == {"canal": "email", "texto": "Hola"}
assert fake_mensajes.llamadas == 2

with pytest.raises(IndexError):
    notificar_guardia(cliente_falso, "instagram", "Fallo")

###

def mejor_articulo(cliente, consulta):
    resp = cliente.kb.buscar(texto=consulta, limite=3)
    return resp.articulos[0].titulo

class FakeKB:
    def __init__(self, resultados):
        self.resultados = list(resultados)
        self.llamadas = 0
        self.recibidos = []

    def buscar(self, **kwargs):
        self.llamadas += 1
        self.recibidos.append(kwargs)
        titulo_esperado = self.resultados.pop(0)
        return SimpleNamespace(articulos=[SimpleNamespace(titulo=titulo_esperado)])

fake_KB = FakeKB(["Reiniciar VPN", "Cambiar contraseña"])

cliente_falso = SimpleNamespace(kb=fake_KB)

assert mejor_articulo(cliente_falso, "Consulta 1") == "Reiniciar VPN"
assert mejor_articulo(cliente_falso, "Consulta 2") == "Cambiar contraseña"
assert fake_KB.recibidos[0] == {"texto": "Consulta 1", "limite":3}
assert fake_KB.llamadas == 2

with pytest.raises(IndexError):
    mejor_articulo(cliente_falso, "Consulta 3")

###