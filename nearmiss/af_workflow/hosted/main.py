"""Entry point of the NearMiss workflow when it runs inside Microsoft Foundry as a code-based hosted agent."""
import os

os.environ.setdefault("NEARMISS_HOSTED", "1")

from agent_framework.foundry import CheckpointStoreProvider, ResponsesHostServer, WorkflowTurn  # noqa: E402

import workflow  # noqa: E402
from workflow import build  # noqa: E402

MESSAGE_TYPES = [f"{t.__module__}:{t.__qualname__}" for t in (
    workflow.Report, workflow.IntakeResult, workflow.Filed, workflow.Precedent, workflow.Brief,
    workflow.WorkerQuestion, workflow.ApprovalRequest, workflow.Command, workflow.ReplayRequest)]


def new_workflow(request):
    return build(hosted=True)


async def parse_response(request):
    return WorkflowTurn(input=(await request.get_input_text()) or "STATUS")


if __name__ == "__main__":
    ResponsesHostServer(workflow=new_workflow, parse_response=parse_response,
                        checkpoint_store_provider=CheckpointStoreProvider(allowed_checkpoint_types=MESSAGE_TYPES)).run()
