from types import SimpleNamespace
from agent import search_kb, run_agent

def guion_respuestas():
    # respuesta tool_call
    funcion = SimpleNamespace(name="search_kb", arguments = '{"query": "La VPN está caída"}')
    call = SimpleNamespace(id = "call_1", function=funcion)
    mensaje = SimpleNamespace(content=None, tool_calls=[call]) 
    opcion_tool = SimpleNamespace(message = mensaje)
    respuesta_tool = SimpleNamespace(choices = [opcion_tool])

    # respuesta texto final
    mensaje = SimpleNamespace(content="Reinicia la VPN", tool_calls=None)
    opcion_texto = SimpleNamespace(message = mensaje)
    respuesta_final = SimpleNamespace(choices=[opcion_texto])

    # contenedor de respuestas
    respuestas = [respuesta_tool, respuesta_final]

    return respuestas

# clase con create(**kwargs), consume las respuestas con pop(0) y guarda una lista de mensajes
class ClienteFalso():

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.recibidos = []
        completions = SimpleNamespace(create = self.create_falso)
        self.chat = SimpleNamespace(completions = completions)

    def create_falso(self, **kwargs):
        self.recibidos.append(list(kwargs["messages"]))
        return self.respuestas.pop(0)


def test_respuesta_agente():
    
    cliente_falso = ClienteFalso(guion_respuestas())

    resp = run_agent("La VPN está caída", cliente_falso)

    assert resp.startswith("Reinicia")
    assert len(cliente_falso.recibidos) == 2
    assert len(cliente_falso.recibidos[1]) == 4
    assert cliente_falso.recibidos[1][3]["role"] == "tool"
    assert cliente_falso.recibidos[1][3]["tool_call_id"] == "call_1"
    assert cliente_falso.recibidos[1][3]["content"] == search_kb("La VPN está caída")

# Se una función para las respuestas. Se crean las respuestas esperadas con el formato
# requerido según la forma esperada por el agente. Se crea una clase para el objeto del
# cliente falso. Este crea una copia de la lista de las respuestas para ser extraídas
# en cada vuelta. Se crea un array con la lista de mensajes de cada vuelta.
# Se crea el objeto del cliente como lo pide el agente: client.chat.comlpetions.create
# Donde create llama a la función local con self.NameFunction
# La función local consume lo que se le pasa en los argumentos que es la lista con las respuestas
# Se guarda el return de run_agent(user_input, ciente_falso)