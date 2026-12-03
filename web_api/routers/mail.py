"""SMTP settings and daily digest delivery."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from web_api.schemas import ApiResponse, MailSettingsUpdate
from web_api.services.mail_config import save_settings, to_public
from web_api.services.mail_delivery import public_send_error, send_digest, send_test

router = APIRouter(prefix="/mail", tags=["mail"])


@router.get("")
async def get_mail_settings():
    return ApiResponse(data=to_public())


@router.put("")
async def update_mail_settings(body: MailSettingsUpdate):
    try:
        data = save_settings(body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=data, msg="邮件设置已保存")


@router.post("/test")
async def send_test_mail():
    try:
        data = await asyncio.to_thread(send_test)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=public_send_error(exc)) from exc
    return ApiResponse(data=data, msg="测试邮件已发送")


@router.post("/digest")
async def send_digest_mail():
    try:
        data = await asyncio.to_thread(send_digest)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=public_send_error(exc)) from exc
    return ApiResponse(data=data, msg="每日汇总已发送")
