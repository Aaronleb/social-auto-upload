# 历史 Web 版本说明

历史 Flask 栈（已不是主线）：

- `sau_backend.py`
- `sau_backend/`

当前 Web 主线是 CLI 同源后台：

- `web_api/`（FastAPI）
- `sau_frontend/`（Vue 管理台）
- 文档见 [`docs/web-admin.md`](web-admin.md)
- 本地一键：`./start-web.sh`

## 历史 Flask 定位

- 作为过去 API / Web 封装思路的参考
- 不承诺与当前 `uploader/`、`sau_cli.py` 完全同步
- 如需依赖：`uv pip install -e ".[legacy-web]"`

## 仍然想研究旧后端时

可参考：

- `sau_backend/README.md`
- `sau_backend.py`

预期：

- 接口契约可能与 `web_api` 不一致
- 平台能力覆盖可能落后于当前 CLI
- Cookie / 素材目录语义可能不同（旧版 `cookiesFile` / `videoFile`）
