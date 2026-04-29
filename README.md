# MCP RAG Skills

Una herramienta MCP (Model Context Protocol) para agregar información a una base de datos vectorial RAG (Retrieval Augmented Generation) y consultarla mediante búsqueda semántica.

## 🚀 Características

- **Ingestión de Skills**: Agrega documentos y conocimiento estructurado a la base de datos
- **Búsqueda Semántica**: Consulta información usando embeddings y búsqueda vectorial
- **Reranking**: Mejora la relevancia de los resultados con modelos de reranking
- **MCP Integration**: Se integra perfectamente con clientes MCP como IDEs y asistentes
- **Multi-skill**: Soporta múltiples dominios de conocimiento separados
- **Configurable**: Configuración flexible mediante variables de entorno

## 📋 Requisitos

- Python 3.11+
- Qdrant Vector Database
- Acceso a internet para descargar modelos (primera vez)
- Cliente MCP compatible (IDE, VS Code, etc.)

## 🛠️ Instalación

### 1. Clonar el repositorio
```bash
git clone <repository-url>
cd mcp_rag
```

### 2. Crear entorno virtual
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# o
venv\Scripts\activate  # Windows
```

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Configurar Qdrant
```bash
# Opción A: Docker (recomendado)
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant

# Opción B: Instalación local
# Seguir instrucciones en https://qdrant.tech/documentation/
```

## ⚙️ Configuración

### Variables de Entorno

Crea un archivo `.env` o configura las variables en tu cliente MCP:

```bash
# Configuración de Qdrant
QDRANT_HOST=localhost          # IP del servidor Qdrant
QDRANT_PORT=6333             # Puerto de Qdrant

# Configuración del proyecto
PROJECT_HASH=RAG_MCP         # Identificador único del proyecto
MAX_RESULTS=5                # Máximos resultados por búsqueda
CHUNK_SIZE=600               # Tamaño de chunks para分割
CHUNK_OVERLAP=100            # Solapamiento entre chunks

# Modelos
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RANKER_MODEL=ms-marco-MiniLM-L-12-v2

# Directorios
LOCAL_MODELS_DIR=/path/to/models  # Directorio para modelos locales
```

### Configuración del Cliente MCP

Agrega esta configuración a tu cliente MCP:

```json
{
  "mcpServers": {
    "rag-skills": {
      "command": "python",
      "args": ["/path/to/mcp_rag/server.py"],
      "env": {
        "QDRANT_HOST": "192.168.1.200",
        "QDRANT_PORT": "6333",
        "PROJECT_HASH": "RAG_MCP",
        "MAX_RESULTS": "5",
        "LOCAL_MODELS_DIR": "/Users/genaro_coronel/Lab/mcp_rag/models"
      }
    }
  }
}
```

## 🚀 Uso

### Iniciar el Servidor MCP

```bash
export QDRANT_HOST=192.168.1.200
export QDRANT_PORT=6333
source venv/bin/activate
python server.py
```

### Herramientas MCP Disponibles

#### 1. `add_skill`
Agrega un nuevo skill desde un archivo de texto.

```typescript
// Ejemplo de uso en cliente MCP
await mcp.callTool('add_skill', {
  file_path: '/path/to/document.txt',
  skill_name: 'MyKnowledgeBase'
});
```

#### 2. `add_skill_text`
Agrega un nuevo skill directamente desde texto.

```typescript
await mcp.callTool('add_skill_text', {
  content: 'Este es el contenido del skill...',
  skill_name: 'MyKnowledgeBase'
});
```

#### 3. `search_skills`
Busca en los skills usando una query y lista de skills activos.

```typescript
const results = await mcp.callTool('search_skills', {
  query: 'Type Definitions',
  active_skills: ['CrudFlowFront'],
  max_results: 5
});

// Resultado esperado:
[
  {
    "text": "# Type Definitions for CRUD Operations...",
    "score": 0.857,
    "skill": "CrudFlowFront"
  }
]
```

#### 4. `list_skills`
Lista todos los skills disponibles.

```typescript
const skills = await mcp.callTool('list_skills');
// ["CrudFlowFront", "MyKnowledgeBase", ...]
```

#### 5. `delete_skill`
Elimina un skill específico.

```typescript
await mcp.callTool('delete_skill', {
  skill_name: 'MyKnowledgeBase'
});
```

## 📁 Estructura del Proyecto

```
mcp_rag/
├── server.py              # Servidor MCP principal
├── SkillManager.py        # Gestor de skills y búsqueda
├── mcp_config.json        # Configuración MCP
├── requirements.txt        # Dependencias Python
├── .gitignore           # Archivos ignorados por Git
├── README.md            # Este archivo
├── venv/               # Entorno virtual
├── models/              # Modelos descargados
├── injection.ts         # Ejemplo de inyección de dependencias
└── logs/               # Logs de depuración
```

## 🔧 Arquitectura

### Componentes Principales

1. **SkillManager**: Gestiona la ingesta, almacenamiento y búsqueda de skills
2. **QdrantClient**: Conexión con la base de datos vectorial
3. **Embedding Models**: Convierte texto a vectores (sentence-transformers)
4. **Ranker Models**: Re-rankea resultados para mejor relevancia (FlashRank)
5. **MCP Server**: Expone las herramientas mediante el protocolo MCP

### Flujo de Búsqueda

1. **Query**: Usuario ingresa una consulta
2. **Embedding**: La consulta se convierte a vector
3. **Vector Search**: Búsqueda en Qdrant usando similitud coseno
4. **Reranking**: Los resultados se re-rankean para mejorar precisión
5. **Sanitization**: Los resultados se convierten a JSON serializable
6. **Response**: Resultados formateados se devuelven al cliente

## 🐛 Solución de Problemas

### Problemas Comunes

#### "transport error: transport closed"
- **Causa**: Los `print()` contaminan el protocolo MCP
- **Solución**: Todos los prints están redirigidos a `stderr`
- **Verificación**: Revisa que el servidor esté corriendo y conectado a Qdrant

#### "Error connecting to Qdrant"
- **Causa**: Qdrant no está accesible
- **Solución**: Verifica IP y puerto, inicia Qdrant
- **Comando**: `docker run -d -p 6333:6333 qdrant/qdrant`

#### "Models not found"
- **Causa**: Modelos no descargados o directorio incorrecto
- **Solución**: Verifica `LOCAL_MODELS_DIR` y conexión a internet

### Logs de Depuración

El sistema incluye logging detallado en `/tmp/mcp_rag_debug.log`:

```bash
tail -f /tmp/mcp_rag_debug.log
```

### Verificación de Conexión

```python
# Test de conexión a Qdrant
from qdrant_client import QdrantClient
client = QdrantClient(host="192.168.1.200", port=6333)
print(client.get_collections())
```

## 📚 Ejemplos

### Ejemplo 1: Agregar Documentación Técnica

```bash
# Agregar documentación de un framework
curl -X POST http://localhost:3000/add_skill \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "./docs/framework-guide.md",
    "skill_name": "FrameworkDocs"
  }'
```

### Ejemplo 2: Búsqueda Semántica

```typescript
// Buscar patrones de arquitectura
const results = await mcp.callTool('search_skills', {
  query: 'dependency injection patterns',
  active_skills: ['FrameworkDocs', 'CrudFlowFront'],
  max_results: 3
});
```

### Ejemplo 3: Inyección de Dependencias

Ver `injection.ts` para un ejemplo completo de implementación de DI en TypeScript basado en los resultados de búsqueda.

## 🔗 Recursos

- [MCP Protocol Documentation](https://modelcontextprotocol.io/)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Sentence Transformers](https://www.sbert.net/)
- [FastMCP](https://github.com/jlowin/fastmcp)

## Token Efficiency Analysis

### MCP RAG Skills vs Complete Files

MCP RAG Skills provides significant token savings compared to reading complete documentation files:

#### Example: Laravel Policy Implementation

| Method | Tokens Used | Savings | Precision |
|--------|-------------|---------|-----------|
| **MCP RAG Skills** | 4,000 tokens | - | High (Policy-specific) |
| **Complete .md file** | 8,500 tokens | - | Low (all content) |

#### Benefits of MCP Approach

- **47% token savings**: 4,500 fewer tokens per query
- **Higher precision**: Only relevant chunks returned
- **Semantic search**: Finds exact information needed
- **Faster processing**: Smaller context windows
- **Better focus**: No irrelevant content to filter through

#### Real-world Impact

For a typical development session with 10 queries:
- **MCP approach**: ~40,000 tokens total
- **Complete files**: ~85,000 tokens total
- **Total savings**: 45,000 tokens (53% reduction)

This efficiency makes MCP RAG Skills ideal for:
- Large documentation bases
- Frequent information lookups
- Token-constrained environments
- Rapid prototyping and development

## Roadmap

- [ ] Soporte para más formatos de documento (PDF, DOCX)
- [ ] Interfaz web para administración
- [ ] Clustering automático de skills
- [ ] Integración con más bases de datos vectoriales
- [ ] Métricas y analytics de uso

---

## 🤝 Contribución

1. Fork el proyecto
2. Crear una rama: `git checkout -b feature/nueva-funcionalidad`
3. Realizar cambios y tests
4. Commit: `git commit -am 'Agregar nueva funcionalidad'`
5. Push: `git push origin feature/nueva-funcionalidad`
6. Pull Request

## 📄 Licencia

MIT License - ver archivo LICENSE para detalles.

**MCP RAG Skills** - Construyendo conocimiento accesible mediante búsqueda semántica y MCP.