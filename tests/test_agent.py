from agent import search_kb, get_ticket, create_ticket, run_agent
from types import SimpleNamespace
import agent, pytest, asyncio, time

def test_search_kb(): # Nombre del test_
    resultado = search_kb("VPN no funciona") # Lo que devuelve search_kb
    assert isinstance(resultado, str) # Se verifica que el contenido sea del tipo designado


# def test_nombre_función():
#     variable_guardar_resultado = función_real_importada(parámetros_prueba)
#     assert (isinstance si es necesario)(variable a probar con el resultado de la función real, tipo) --- sólo assert: assert resultado == "Respuesta esperada definida para la prueba"
# 
# class Cliente_falso:
#    def test_consulta(self, pregunta):
#        return "Respuesta esperada"

# def test_ejemplo(monkeypatch):
#    monkeypatch.setattr(agent, "client", Cliente_falso) # agent es el módulo real (agent.py), "client" es el objeto cliente que accede al LLM y la clase del tercer parámetro corresponde a una clase que contiene y usa sólo lo que el código real usa


# Respuesta falsa del LLM
def fake_response(content=None, tool_calls=None):
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

# Clase para crear al objeto falso, en el código real reemplazaría a client.chat.completions.create(...)
class FakeCompletions:
    def __init__(self, respuestas): # __init__ hace que lo que está en su scope se cree cada vez que se crea un objeto
        self.respuestas = list(respuestas) # list copia las respuestas que se entregan en orden

    def create(self, **kwargs): # run agent llama a este método al final de la construcción resp = client.chat.completions.create(...)
        return self.respuestas.pop(0) # create devuelve el primer resultado de la lista y lo elimina


# Test
def test_respuesta_directa():
    # completions es el objeto de la clase FakeCompletions. fake_response(content="...") se ejecuta dentro y devuelve un objeto respuesta. Ese objeto es el que entra en la lista de FakeCompletions
    completions = FakeCompletions([fake_response(content="Hola, soy el agente.")])

    # se arma la cadena usada en el código real con client.chat.completions
    cliente_falso = SimpleNamespace(chat=SimpleNamespace(completions=completions)) # SimpleNamespace: Crea un objeto donde cada argumento con nombre se convierte en un atributo que lees con punto.

    # reemplazar agent.client por uno falso para el test
    # monkeypatch.setattr(agent, "client", cliente_falso)

    # ejecutar el agente con el LLM falso
    resultado = agent.run_agent("Hola", cliente_falso)

    # comprobar que devuelve el texto definido en completions
    assert resultado == "Hola, soy el agente."

# def fake_response(content=None, tool_calls=None):
#    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
#    return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

class FakeCompletions:
    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = 0
        self.recibidos = [] # guarda lo que run_agent le envía al LLM (model, messages, tools...), no lo que enviaría el usuario.

# create es un método de completions en el código real 
    def create(self, **kwargs):
        copia = dict(kwargs) # copia el diccionario de kwargs
        copia["messages"] = list(kwargs["messages"]) # reemplaza la lista de argumentos por una copia
        self.llamadas += 1
        self.recibidos.append(copia)
        return self.respuestas.pop(0)

# monkeypatch va en lugar de un nombre que no se puede traer de afuera, aquí no se usa el cliente real así que se asigna con cliente_falso
def test_herramienta_y_texto(): # se están probando una llamada a una herramienta y una respuesta funal de texto

    call = SimpleNamespace(
        id = "call_1",
        function=SimpleNamespace(
            name="search_kb",
            arguments='{"query": "VPN"}'
        )
    )

    respuesta_tool = fake_response(tool_calls=[call])

    respuesta_texto = fake_response(content="Texto de respuesta")

    fake_completions = FakeCompletions([respuesta_tool, respuesta_texto])

    cliente_falso = SimpleNamespace(chat=SimpleNamespace(completions=fake_completions))

    resultado = agent.run_agent("VPN caído", cliente_falso)

    assert resultado == "Texto de respuesta"
    assert fake_completions.llamadas == 2

    mensaje_tool = fake_completions.recibidos[1]["messages"][3] # accede al cuarto elemento de la lista de mensajes

    assert mensaje_tool["role"] == "tool"
    assert mensaje_tool["tool_call_id"] == "call_1"
    assert not mensaje_tool["content"].startswith("Error")

### Test de fallo al llamar herramienta

def test_herramienta_falla(monkeypatch): # se están probando una llamada a una herramienta y una respuesta funal de texto

    call = SimpleNamespace(
        id = "call_1",
        function=SimpleNamespace(
            name="search_kb",
            arguments='{"query": "VPN"}'
        )
    )

    respuesta_tool = fake_response(tool_calls=[call])

    respuesta_texto = fake_response(content="Texto de respuesta")

    fake_completions = FakeCompletions([respuesta_tool, respuesta_texto])

    cliente_falso = SimpleNamespace(chat=SimpleNamespace(completions=fake_completions))

    def funcion_rota(**kwargs):
        raise ValueError("resultado inesperado al llamar herramienta.")

    monkeypatch.setitem(agent.FUNCTIONS, "search_kb", funcion_rota)

    resultado = agent.run_agent("VPN caído", cliente_falso)

    assert resultado == "Texto de respuesta"
    assert fake_completions.llamadas == 2

    mensaje_tool = fake_completions.recibidos[1]["messages"][3]
    assert mensaje_tool["tool_call_id"] == "call_1"
    assert mensaje_tool["content"].startswith("Error")
    assert mensaje_tool["content"] == "Error: resultado inesperado al llamar herramienta."

# ----------------------------------------------------------------- #

# respuesta tool_call
def test_herramienta_y_texto_final():
    funcion = SimpleNamespace(name="search_kb", arguments='{"query": "La VPN está caída"}') # el query es lo que se le pasa como argumentos a la función real
    call = SimpleNamespace(id="call_1", function=funcion) # id que lo relaciona con la llamada y la función real a probar
    mensaje_tool = SimpleNamespace(content=None, tool_calls=[call]) # lo que lee run_agent, como content es None no hay texto final
    opcion = SimpleNamespace(message=mensaje_tool) # message es la lista de mensajes que recibe el LLM para leer
    respuesta_tool = SimpleNamespace(choices=[opcion]) # respuesta a la primera vuelta

    # respuesta texto final

    mensaje_final = SimpleNamespace(content="Reinicia el cliente VPN", tool_calls=None) # lo que run_agent lee. Content con texto, así que es la respuesta final del loop
    opcion = SimpleNamespace(message=mensaje_final) # message es la lista de mensajes que lee el agente con role, call_id y content
    respuesta_final = SimpleNamespace(choices=[opcion]) # respuesta a la segunda vuelta

    # lista de respuestas 

    respuestas = [respuesta_tool, respuesta_final] # respuestas falsas. En el caso real, sería la lisr de messages que devuelve el LLM

    # create_falso que retorna el primer elemento de la lista de respuestas

    def create_falso(model, messages, tools, reasoning_effort):
        return respuestas.pop(0)

    # Objeto cliente_falso.chat.completions.create que contiene_falso con la lista de respuestas. Este objeto es el que construye la respuesta del agente, recibe la lista de mensajes del cliente falso y de ahí sale el texto final
    completions = SimpleNamespace(create=create_falso)
    chat = SimpleNamespace(completions=completions)
    cliente_falso = SimpleNamespace(chat=chat)

    # Llamada a run_agent("VPN caída", cliente_falso) resp = run_agent("VPN caída", cliente_falso)

    resp = run_agent("La VPN está caída", cliente_falso) # llamada al run_agent real que es lo que se está probando

    # assert que verifica la respuesta final en texto

    assert resp == "Reinicia el cliente VPN" # verificación de que el loop se ejecutó correctamente y devolvió la respuesta final esperada

# respuesta tool_call

def test_tool_inexistente():
    recibidos = []   # copias de messages, una por llamada al modelo; vive solo en esta prueba

    # --- Respuesta 1 del modelo: pide una herramienta que no existe en FUNCTIONS ---
    funcion = SimpleNamespace(name="tool_inexistente", arguments='{"query": "La VPN está caída"}')  # arguments es un texto JSON
    call = SimpleNamespace(id="call_1", function=funcion)           # id: lo usará run_agent como tool_call_id
    mensaje_tool = SimpleNamespace(content=None, tool_calls=[call]) # mensaje del modelo: sin texto, pide herramienta
    opcion_tool = SimpleNamespace(message=mensaje_tool)             # elemento de choices que contiene el mensaje
    respuesta_tool = SimpleNamespace(choices=[opcion_tool])         # respuesta completa de la llamada 1

    # --- Respuesta 2 del modelo: texto final ---
    mensaje_final = SimpleNamespace(content="Reinicia el cliente VPN", tool_calls=None)  # sin tool_calls: run_agent retorna content
    opcion_final = SimpleNamespace(message=mensaje_final)
    respuesta_final = SimpleNamespace(choices=[opcion_final])       # respuesta completa de la llamada 2

    # --- Guion: una respuesta por cada llamada que run_agent hará a create ---
    respuestas = [respuesta_tool, respuesta_final]

    # --- Reemplazo de la llamada al modelo ---
    def create_falso(model, messages, tools, reasoning_effort):    # mismos nombres que en la llamada real
        recibidos.append(list(messages))   # copia de lo que run_agent envió, porque run_agent sigue modificando la lista
        return respuestas.pop(0)           # entrega la siguiente respuesta del guion

    # --- Camino hasta create: client.chat.completions.create ---
    completions = SimpleNamespace(create=create_falso)
    chat = SimpleNamespace(completions=completions)
    cliente_falso = SimpleNamespace(chat=chat)   # solo guarda el camino; las respuestas están en el guion

    # --- Ejecutar el código real que se prueba ---
    resp = run_agent("La VPN está caída", cliente_falso)   # resp es el texto final que retorna run_agent

    # --- Verificaciones ---
    assert resp == "Reinicia el cliente VPN"   # run_agent no se rompió con la herramienta inexistente y devolvió el texto final
    assert recibidos[1][3]["tool_call_id"] == "call_1"
    assert recibidos[1][3]["content"].startswith("Error")

# Límite de llamadas

def test_limite_llamadas():
    recibidos = []   # copias de messages, una por llamada al modelo; vive solo en esta prueba

    funcion = SimpleNamespace(name="tool_inexistente", arguments='{"query": "La VPN está caída"}')  # arguments es un texto JSON
    call = SimpleNamespace(id="call_1", function=funcion)           # id: lo usará run_agent como tool_call_id
    mensaje_tool = SimpleNamespace(content=None, tool_calls=[call]) # mensaje del modelo: sin texto, pide herramienta
    opcion_tool = SimpleNamespace(message=mensaje_tool)             # elemento de choices que contiene el mensaje
    respuesta_tool = SimpleNamespace(choices=[opcion_tool])         

    # --- Guion: una respuesta por cada llamada que run_agent hará a create ---
    respuestas = [respuesta_tool]*5

    # --- Reemplazo de la llamada al modelo ---
    def create_falso(model, messages, tools, reasoning_effort):    # mismos nombres que en la llamada real
        recibidos.append(list(messages))   # copia de lo que run_agent envió, porque run_agent sigue modificando la lista
        return respuestas.pop(0)          # entrega la siguiente respuesta del guion

    # --- Camino hasta create: client.chat.completions.create ---
    completions = SimpleNamespace(create=create_falso)
    chat = SimpleNamespace(completions=completions)
    cliente_falso = SimpleNamespace(chat=chat)   # solo guarda el camino; las respuestas están en el guion

    # --- Ejecutar el código real que se prueba ---
    resp = run_agent("La VPN está caída", cliente_falso)   # resp es el texto final que retorna run_agent

    # --- Verificaciones ---
    assert resp == "Se ha alcanzado el límite de iteraciones."
    assert len(recibidos) == 5

    # -----------------------------------

# get_ticket: id existente, id inexistente y TICKETS vacío.

def test_get_ticket_correcto(monkeypatch):

    tickets_falso = {
        1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
        2: {"title": "ticket prueba 2", "description": "Descripción falsa 2", "priority": "medium", "status": "finalizado"}
        }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado = agent.get_ticket(1)

    assert "ticket prueba 1" in resultado
    assert "'priority': 'low'" in resultado
    assert "ticket prueba 2" not in resultado


def test_get_ticket_incorrecto(monkeypatch):

    tickets_falso = {
    1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
    2: {"title": "ticket prueba 2", "description": "Descripción falsa 2", "priority": "medium", "status": "finalizado"}
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado = agent.get_ticket(3)

    assert resultado == "No se encontró ningún ticket relacionado al id: 3"

def test_no_tickets_registrados(monkeypatch):

    tickets_falso = {}

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado = agent.get_ticket(1)

    assert resultado == "No hay tickets registrados."

# create_ticket: crea y guarda, solo espacios, priority inválida y status inválido.

def test_create_ticket_valido(monkeypatch):

    tickets_falso = {    
        1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado = agent.create_ticket("Prueba crear ticket", "prueba de creación de ticket en test positivo", "low", "en proceso")
    
    assert "Id de ticket: 2" in resultado # verifica que devuelva el id del ticket creado
    assert "positivo" in tickets_falso[2]["description"]
    assert len(tickets_falso) == 2

def test_create_tickets_vacio(monkeypatch):

    tickets_falso = {    
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado = agent.create_ticket("Prueba crear ticket", "prueba de creación de ticket en test positivo", "low", "en proceso")

    assert len(tickets_falso) == 1
    assert "Id de ticket: 1" in resultado

def test_create_ticket_solo_espacios(monkeypatch):

    tickets_falso = {    
        1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)
    
    resultado_solo_espacios = agent.create_ticket("   ", "prueba de creación de ticket en test con solo espacios", "medium", "en proceso")
    
    assert resultado_solo_espacios.startswith("Error")
    assert "title" in resultado_solo_espacios
    assert len(tickets_falso) == 1

def test_create_ticket_priority_invalido(monkeypatch):

    tickets_falso = {    
        1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado_priority_invalido = agent.create_ticket("Prueba crear ticket", "prueba de creación de ticket en test positivo", "urgente", "en proceso")

    assert resultado_priority_invalido.startswith("Error")
    assert "priority" in resultado_priority_invalido
    assert len(tickets_falso) == 1

def test_create_ticket_status_invalido(monkeypatch):

    tickets_falso = {    
        1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)
    
    resultado_status_invalido = agent.create_ticket("Prueba crear ticket", "prueba de creación de ticket en test positivo", "high", "terminado y entregado")

    assert resultado_status_invalido.startswith("Error")
    assert "status" in resultado_status_invalido
    assert len(tickets_falso) == 1

def test_priority_status_invalidos(monkeypatch):

    tickets_falso = {    
        1: {"title": "ticket prueba 1", "description": "Descripción falsa 1", "priority": "low", "status": "en proceso"}, 
    }

    monkeypatch.setattr(agent, "TICKETS", tickets_falso)

    resultado = agent.create_ticket("Prueba priority y status inválidos", "Descripción falsa", "lower", "procesamiento")

    assert resultado.startswith("Error")
    assert "low" in resultado
    assert "priority" in resultado
    assert "proceso" in resultado
    assert "status" in resultado
    assert len(tickets_falso) == 1

# Async/Await

async def search_kb_falsa():
    await asyncio.sleep(3)
    return "Respuesta a búsqueda falsa."

async def get_ticket_falso():
    await asyncio.sleep(5)
    return "Respuesta ticket falso"

async def main():
    inicio = time.perf_counter()
    r1, r2 = await asyncio.gather(
        search_kb_falsa(),
        get_ticket_falso()
    )
    fin = time.perf_counter()
    print(r1, r2)
    print(f"Tardó {fin-inicio:.1} segundos en ejecutar ambas funciones con gather.")

async def main2():
    inicio = time.perf_counter()
    r3 = await search_kb_falsa()
    r4= await get_ticket_falso()
    fin = time.perf_counter()
    print(r3, r4)
    print(f"Tardó {fin-inicio:.1f} segundos en ejecutar ambas funciones por separado.") # .numberf --> .1f muestra 1 decimal en el tiempo

asyncio.run(main())
asyncio.run(main2())