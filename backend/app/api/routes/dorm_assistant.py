from fastapi import APIRouter, HTTPException

from app.api.deps import CurrentUser, RoleDep, SessionDep, require_role
from app.dorm_assistant import AssistantReply, run_assistant
from app.dorm_data import residence_location
from app.repair_ai import ModelUnavailable
from app.repair_models import AssistRequest, RepairRole

router = APIRouter(prefix="/dorm-assistant", tags=["dorm-assistant"])


@router.post("")
def respond(
    payload: AssistRequest, session: SessionDep, user: CurrentUser, role: RoleDep
) -> AssistantReply:
    require_role(role, RepairRole.STUDENT)
    try:
        return run_assistant(
            session, payload.text, location=residence_location(session, user)
        )
    except ModelUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="宿舍助手暂不可用，可以在我的报修中手动提交。"
        ) from exc
