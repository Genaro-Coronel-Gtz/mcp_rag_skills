#!/usr/bin/env python3
import os
import sys
from typing import List, Dict, Any 

from mcp.server.fastmcp import FastMCP
from SkillManager import SkillManager

import logging

# Al inicio del archivo, antes de todo
logging.basicConfig(
    filename="/tmp/mcp_rag_debug.log",
    level=logging.DEBUG,
    format="%(asctime)s %(message)s"
)

# Wrappear stdin para loggear lo que llega
class LoggedStdin:
    def __init__(self, stream):
        self._stream = stream
    def read(self, n=-1):
        data = self._stream.read(n)
        logging.debug(f"STDIN READ: {repr(data)}")
        return data
    def readline(self):
        data = self._stream.readline()
        logging.debug(f"STDIN LINE: {repr(data)}")
        return data
    def __getattr__(self, name):
        return getattr(self._stream, name)

# Wrappear stderr para capturar prints de SkillManager
class LoggedStderr:
    def __init__(self, stream):
        self._stream = stream
    def write(self, data):
        logging.info(f"STDERR: {data.strip()}")
        return self._stream.write(data)
    def flush(self):
        return self._stream.flush()
    def __getattr__(self, name):
        return getattr(self._stream, name)

sys.stdin = LoggedStdin(sys.stdin)
sys.stderr = LoggedStderr(sys.stderr)

# Configuración del servidor MCP desde variables de entorno
MAX_RESULTS = int(os.getenv("MAX_RESULTS", "5"))

# Creamos la instancia del servidor
mcp = FastMCP("RAGSkillsServer")

# Instancia global del SkillManager
skill_manager = SkillManager()

# Pre-cargar modelos al iniciar servidor para evitar timeout en primera llamada
#print("Pre-loading models...", file=sys.stderr)
skill_manager._load_models_if_needed()
#print("Server ready with models loaded", file=sys.stderr)


@mcp.tool()
def add_skill(file_path: str, skill_name: str) -> Dict[str, Any]:
    """Agrega un nuevo skill desde un archivo de texto."""
    return skill_manager.skill_ingest(file_path, skill_name)


@mcp.tool()
def add_skill_text(content: str, skill_name: str) -> Dict[str, Any]:
    """Agrega un nuevo skill directamente desde texto (sin archivo)."""
    return skill_manager.skill_ingest_text(content, skill_name)


@mcp.tool()
def list_skills() -> List[str]:
    """Lista todos los skills disponibles."""
    return skill_manager.get_available_skills()


@mcp.tool()
def delete_skill(skill_id: str) -> bool:
    """Elimina un skill por su ID."""
    return skill_manager.delete_skill(skill_id)


@mcp.tool()
def search_skills(query: str, active_skills: List[str], max_results: int = MAX_RESULTS) -> List[Dict[str, Any]]:
    """Busca en los skills usando una query y lista de skills activos."""
    try:
        logging.info("===================================[DEBUG]===========================================")
        logging.info(f"MCP DEBUG: search_skills called with query='{query}', active_skills={active_skills}, max_results={max_results}")
        logging.info(f"MCP DEBUG: skill_manager enabled: {skill_manager.enabled}")
        logging.info(f"MCP DEBUG: skill_manager q_client exists: {skill_manager.q_client is not None}")
        
        result = skill_manager.search_skills(
            query=query.strip(), 
            active_skills_ids=active_skills,
            top_k=max_results
        )
        logging.info(f"MCP DEBUG: search_skills returned {len(result)} results")
        for i, r in enumerate(result):
            logging.info(f"MCP DEBUG: Result {i+1}: {r}")
        
        return result
    except Exception as e:
        logging.error(f"MCP DEBUG: Error en search_skills: {e}")
        import traceback
        logging.error(f"MCP DEBUG: Traceback: {traceback.format_exc()}")
        return []


if __name__ == "__main__":
    mcp.run()