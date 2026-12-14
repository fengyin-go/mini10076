"""按模块字段契约登记资料；同一个业务编号重复登记按原记录返回，不重复落库。"""

from fastapi import APIRouter, HTTPException
from app.intake_fields import PAYLOADS
from app.schemas import ActionResult
from app.services import service_for

router = APIRouter(prefix="/api/intake", tags=["资料登记"])


def register(module, model):
    service = service_for(module)

    def register_entry(payload: model):
        result = service.create_entry(
            payload.model_dump(by_alias=True, exclude_none=True)
        )
        if result.missing:
            raise HTTPException(422, detail={"missing": result.missing})
        if not result.ok:
            raise HTTPException(409, detail=result.message)
        return ActionResult(
            ok=True,
            message=result.message,
            entry=result.entry,
            replayed=result.replayed,
        )

    router.add_api_route(
        "/" + module,
        register_entry,
        methods=["POST"],
        status_code=201,
        response_model=ActionResult,
        name=f"intake_{module}",
        summary=f"登记{service.ENTITY}",
    )


for module_key, payload_model in PAYLOADS.items():
    register(module_key, payload_model)
