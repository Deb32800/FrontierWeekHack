import os
import time

MEMORY_STORE = "nearmiss-memory"
MEMORY_SCOPE = "eastport-safety"


def write(project, content, attempts=3):
    if project is None:
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
        project = AIProjectClient(endpoint=os.environ["PROJECT_ENDPOINT"], credential=DefaultAzureCredential(), allow_preview=True)
    for attempt in range(attempts):
        try:
            project.beta.memory_stores.create_memory(MEMORY_STORE, scope=MEMORY_SCOPE, content=content, kind="chat_summary")
            return True
        except Exception:
            if attempt == attempts - 1:
                return False
            time.sleep(2 * (attempt + 1))
    return False
