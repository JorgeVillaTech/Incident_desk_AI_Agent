from openai import OpenAI # Importa la clase para el objeto que conecta con el LLM
from dotenv import load_dotenv # Importa la clase para leer las variable de entorno
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Literal
import json # Importa el módulo para convertir texto JSON a objetos Python
import logging # Hacer tracelog de las acciones en cada ciclo del loop 

# Llamada al modelo y definición de límites
MODELO = "gpt-6-luna" # Modelo a consumir
MAX_ITERATIONS = 5 # Máximo de iteraciones para no caer en llamadas infinitas a las tools

TICKETS = {
    1: {"title": "Fallo VPN", "description": "La VPN está caída.", "priority": "high", "status": "pendiente"}, 
    2: {"title": "Base de datos", "description": "La base de datos está bloqueada", "priority": "high", "status": "pendiente"}
} # Dict global con los tickets registrados

class TicketNuevo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=3)
    description: str = Field(min_length=10)
    priority: Literal["low", "medium", "high"]
    status: Literal["pendiente", "en proceso", "finalizado", "en revisión"]

# Definición de función de ejemplo
def search_kb(query: str) -> str: # def functionName(parameter: type) -> type returned:
    """Busca en la base de conocimientos y brinda una respuesta con pasos a seguir según el incidente reportado. Si la descripción no es clara solicita una nueva descripción""" # Docstring
    return "Lista con viñetas de los pasos a seguir para resolver el incidente o los pasos sugeridos también con viñetas." # Dato fijo de ejemplo

def get_ticket(ticket_id_requested: int) -> str:
    """Busca en el diccionario TICKETS el ticket con el ticket_id que coincida con el int ingresado y devuelve su contenido completo. Si el ticket_id recibido no coincide con ninguno de los registrados en el diccionario devuelve el mensaje 'El id ingresado no coincide con ninguno registrado, verifica e ingresa uno nuevo.'"""
    if len(TICKETS) < 1:
        return "No hay tickets registrados."
    if ticket_id_requested in TICKETS: # if dato in Dict ---> Busca la clave directamente
        return str(TICKETS[ticket_id_requested])
    else:
        return f"No se encontró ningún ticket relacionado al id: {ticket_id_requested}"
    # return "Contenido del ticket con su title, description, priority y status."

def create_ticket(title, description, priority, status) -> str:
    """Registra un nuevo ticket en el diccionario TICKETS, su ticket_id debe ser el siguiente del último elemento registrado. Su contenido está compuesto por title, description, priority y status. Debes devolver un mensaje de éxito al crearlo con el id nuevo correspondiente al nuevo ticket. En caso de error indica si falta algún argumento, si su formato es erróneo o si el ticket está repetido."""

    try:
        numero_ticket = max(TICKETS, default = 0) + 1
        nuevo_ticket = TicketNuevo(title=title, description=description, priority=priority, status=status)
        TICKETS[numero_ticket] = nuevo_ticket.model_dump()
        return f"Ticket creado con éxito. Id de ticket: {numero_ticket}"
    except ValidationError as e:
        detalles = []
        for err in e.errors():
            detalles.append(f"{err['loc'][0]}: {err['msg']}") # loc: campo que falló / msg: mensaje de Pydantic
        mensaje = "; ".join(detalles)
        return f"Error: {mensaje}"

# Esquema de tools: descripción que sí recibe el LLM para saber qué puede pedir
tools = [{
    "type": "function", # Indica que esta herramienta es una función
    "function": { # la función lleva nombre para ser llamada, descripción de lo que hace y los argumentos que acepta
        "name": "search_kb", 
        "description": "Busca en la base de conocimientos y brinda una respuesta con pasos a seguir según el incidente reportado. Si la descripción no es clara solicita una nueva descripción.",
        "parameters": {
            "type": "object", # Formato en el que llegan los argumentos (es object porque recibe un query)
            "properties": {"query": {"type": "string"}}, # requiere un query (objeto que se define antes) que debe llegar como un string
            "required": ["query"], # el query es requerido, sin él no se puede ejecutar la función
        },
    },
},

{
    "type": "function",
    "function": {
        "name": "get_ticket",
        "description": "Busca en el diccionario global TICKETS por el id del ticket y devuelve su contenido completo. Si no coincide con ninguno responde: id ticket no encontrado, ingrese un id válido.",
        "parameters": {
            "type": "object",
            "properties": {"ticket_id_requested": {"type": "integer"}},
            "required": ["ticket_id_requested"],
        },
    },
},

{
    "type": "function",
    "function": {
        "name": "create_ticket",
        "description": "Registra un nuevo ticket en el diccionario global TICKETS con el id siguiente al último registro. El ticket debe contener title como string, description como string, priority como string entre las opciones de low, medium y high, y el status correspondiente que puede ser pendiente, en proceso, finalizado, en revisión.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "description": {"type": "string"},
                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                "status": {"type": "string", "enum": ["pendiente", "en proceso", "finalizado", "en revisión"]}
            },
            "required": ["title", "description", "priority", "status"]
        },
    },
}
]

# Registro de tools (diccionario que usa el código para encontrar qué función ejecutar cuando el LLM pide un nombre)
FUNCTIONS = {"search_kb": search_kb, "get_ticket": get_ticket, "create_ticket": create_ticket} # Dict con nombre y función de tools disponibles

# Bucle del agente
def run_agent(user_input: str, client: object) -> str:
    messages = [
        {"role": "system", "content": "Eres el agente de triage de Incident Desk. Para cada incidente que reporte el usuario, usa search_kb para buscar una solución conocida y respóndele con esa solución. Usa get_ticket para obtener la información de los tickets solicitados y create_ticket para registrar un nuevo ticket en el diccionario TICKETS. Si la herramienta devuelve un error, díselo al usuario y explica lo sucedido con una posible solución."},
        {"role": "user", "content": user_input},
    ]

    for ciclo in range(1, MAX_ITERATIONS + 1):
        resp = client.chat.completions.create(model=MODELO, messages=messages, tools=tools, reasoning_effort="none") # Llamar al modelo
        msg = resp.choices[0].message # resp: respuestas, choices: lista de respuestas posibles, [0]: la primer respuesta, message: el mensaje assistant (texto final o solicitud de tool) 
        messages.append(msg) # Se agrega la última respuesta a la lista
        if not msg.tool_calls:
            logging.info(f"[ciclo {ciclo}] respuesta final: {msg.content}") # trace log
            return msg.content        
        for call in msg.tool_calls:
            logging.info(f"[ciclo {ciclo}] el LLM pidió: {call.function.name}") # trace log
            try:
                args = json.loads(call.function.arguments) # json.loads() pasa de string a un diccionario de Python con los argumentos que eligió el LLM para pasar a la función
                resultado = FUNCTIONS[call.function.name](**args)
            except Exception as e:
                resultado = f"Error: {e}"
            logging.info(f"[ciclo {ciclo}] resultado: {resultado}") # trace log
            messages.append({"role": "tool", "tool_call_id": call.id, "content": str(resultado)}) # La lista de mensajes del historial agrega el mensaje del resultado con sus datos
    return "Se ha alcanzado el límite de iteraciones."

# Punto de entrada
if __name__ == "__main__": # permite ejecutar el archivo con uv run agent.py sin que corra al importarlo desde otro lugar.
    load_dotenv() # Lee el contenido de .env con los secretos (API keys y contraseñas)
    client = OpenAI() # Se crea el cliente, toma la API key del modelo y accede al LLM
    logging.basicConfig(filename="trace.log", level=logging.INFO) # basicConfg registra en trace.log lo que se guarde en logging.info

    print(run_agent("La VPN falla desde esta mañana. ¿Qué puedo hacer y qué prioridad tiene?", client))